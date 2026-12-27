"""Find and read every QR code in a photo, screenshot, PDF or email.

decode_path(path) -> list[Found]   (images, .pdf, .eml)
decode_image(img) -> list[Found]   (numpy BGR/grey array or PIL image)
"""
import email, email.policy, io, pathlib, re, base64
from dataclasses import dataclass
import cv2, numpy as np, zxingcpp
from PIL import Image

QR = [zxingcpp.BarcodeFormat.QRCode, zxingcpp.BarcodeFormat.MicroQRCode]
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}

@dataclass
class Found:
    text: str
    where: str          # e.g. "image", "pdf page 2", "email attachment bill.png"
    corners: list       # 4 (x, y) points in that image
    attempt: str        # which reading attempt succeeded

def _read(img):
    return zxingcpp.read_barcodes(img, formats=QR, text_mode=zxingcpp.TextMode.Plain, try_denoise=True)

def _attempts(grey):
    """Cheap first, then fixes for small, blurry, low-contrast or huge photos."""
    yield "as is", grey, 1.0
    h, w = grey.shape
    if max(h, w) < 1200:
        yield "enlarged", cv2.resize(grey, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC), 0.5
    yield "contrast", cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(grey), 1.0
    yield "sharpened", cv2.addWeighted(grey, 1.8, cv2.GaussianBlur(grey, (0, 0), 3), -0.8, 0), 1.0
    for size in (1600, 1200, 800):  # big phone photos: a code bent around a curve often reads at one size but not another
        if max(h, w) > size * 1.25:
            f = size / max(h, w)
            yield f"shrunk to {size}", cv2.resize(grey, None, fx=f, fy=f, interpolation=cv2.INTER_AREA), 1 / f

def decode_image(img, where="image"):
    if isinstance(img, Image.Image):
        img = np.array(img.convert("L"))
    grey = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if grey.dtype != np.uint8:
        grey = cv2.normalize(grey, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    if min(grey.shape) < 60:  # tiny module grids: enlarge without blurring and add a white border
        k = max(1, 240 // min(grey.shape))
        grey = cv2.copyMakeBorder(cv2.resize(grey, None, fx=k, fy=k, interpolation=cv2.INTER_NEAREST), 4 * k, 4 * k, 4 * k, 4 * k,
                                  cv2.BORDER_CONSTANT, value=255)
    found, seen, before = [], set(), 0
    for name, im, scale in _attempts(grey):
        for b in _read(im):
            if b.text in seen:
                continue
            seen.add(b.text)
            p = b.position
            pts = [(round(q.x * scale), round(q.y * scale)) for q in (p.top_left, p.top_right, p.bottom_right, p.bottom_left)]
            found.append(Found(b.text, where, pts, name))
        if found and len(found) == before:
            break  # stop once an extra attempt finds nothing new, so a second code (e.g. a sticker over a code) isn't missed
        before = len(found)
    if not found:  # last resort: OpenCV's reader copes with some noisy, slightly blurred codes zxing misses
        ok, texts, pts, _ = cv2.QRCodeDetectorAruco().detectAndDecodeMulti(grey)
        if ok:
            for t, q in zip(texts, pts):
                if t and t not in seen:
                    seen.add(t)
                    found.append(Found(t, where, [tuple(map(round, xy)) for xy in q], "opencv"))
    return found

def _image_bytes(data, where):
    arr = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE)
    if arr is None:  # formats OpenCV can't open (e.g. some GIFs)
        try:
            arr = np.array(Image.open(io.BytesIO(data)).convert("L"))
        except Exception:
            return []
    return decode_image(arr, where)

def _pdf_bytes(data, where):
    import pymupdf
    out = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for i, page in enumerate(doc, 1):
            pix = page.get_pixmap(dpi=200, colorspace=pymupdf.csGRAY)
            arr = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width)
            out += decode_image(arr, f"{where} page {i}")
    return out

DATA_URI = re.compile(r"data:image/[a-z+]+;base64,([A-Za-z0-9+/=\s]+)", re.I)

def _email_bytes(data):
    msg = email.message_from_bytes(data, policy=email.policy.default)
    out = []
    for part in msg.walk():
        ctype = part.get_content_type()
        name = part.get_filename() or ctype
        if ctype.startswith("image/"):
            out += _image_bytes(part.get_payload(decode=True), f"email image {name}")
        elif ctype == "application/pdf" or name.lower().endswith(".pdf"):
            out += _pdf_bytes(part.get_payload(decode=True), f"email attachment {name}")
        elif ctype == "text/html":
            for j, m in enumerate(DATA_URI.finditer(part.get_content()), 1):  # images embedded in the HTML itself
                out += _image_bytes(base64.b64decode(m.group(1)), f"email inline image {j}")
    return out

def decode_path(path):
    path = pathlib.Path(path)
    ext = path.suffix.lower()
    data = path.read_bytes()
    if ext in IMG_EXT:
        return _image_bytes(data, "image")
    if ext == ".pdf":
        return _pdf_bytes(data, "pdf")
    if ext == ".eml":
        return _email_bytes(data)
    raise ValueError(f"unsupported file type: {ext}")
