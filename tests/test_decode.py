import io
from email.message import EmailMessage
import cv2, numpy as np, segno, pymupdf
from saydo.decode import decode_image, decode_path

TEXT = "upi://pay?pa=shop@okaxis&pn=Ravi%20Store"

def qr_png(text=TEXT, scale=6):
    buf = io.BytesIO()
    segno.make(text, error="m").save(buf, kind="png", scale=scale, border=4)
    return buf.getvalue()

def grey(png):
    return cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)

def test_clean_image():
    assert [f.text for f in decode_image(grey(qr_png()))] == [TEXT]

def test_photo_like_damage():
    img = grey(qr_png(scale=8))
    h, w = img.shape
    canvas = np.full((h * 2, w * 2), 200, np.uint8)            # code on a grey poster
    canvas[h // 2:h // 2 + h, w // 2:w // 2 + w] = img
    src = np.float32([[0, 0], [2 * w, 0], [2 * w, 2 * h], [0, 2 * h]])
    dst = np.float32([[60, 20], [2 * w - 10, 70], [2 * w - 50, 2 * h - 5], [5, 2 * h - 60]])
    warped = cv2.warpPerspective(canvas, cv2.getPerspectiveTransform(src, dst), (2 * w, 2 * h), borderValue=180)
    blurred = cv2.GaussianBlur(warped, (5, 5), 1.5)
    ok, jpg = cv2.imencode(".jpg", blurred, [cv2.IMWRITE_JPEG_QUALITY, 40])
    assert [f.text for f in decode_image(cv2.imdecode(jpg, cv2.IMREAD_GRAYSCALE))] == [TEXT]

def test_two_codes_in_one_photo():
    a, b = grey(qr_png("https://a.example")), grey(qr_png("https://b.example"))
    both = np.full((a.shape[0], a.shape[1] + b.shape[1] + 40), 255, np.uint8)
    both[:, :a.shape[1]] = a
    both[:b.shape[0], a.shape[1] + 40:] = b
    assert sorted(f.text for f in decode_image(both)) == ["https://a.example", "https://b.example"]

def test_tiny_module_grid():
    m = np.array(segno.make("https://x.example", error="l").matrix, np.uint8)  # 1 pixel per module, no border
    assert decode_image(((1 - m) * 255).astype(np.uint8))[0].text == "https://x.example"

def test_no_code():
    assert decode_image(np.full((300, 300), 255, np.uint8)) == []

def test_pdf(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Your bill is due. Scan to pay.")
    page.insert_image(pymupdf.Rect(72, 100, 272, 300), stream=qr_png())
    p = tmp_path / "bill.pdf"
    doc.save(p)
    found = decode_path(p)
    assert [f.text for f in found] == [TEXT] and found[0].where == "pdf page 1"

def test_email_attachment_and_inline(tmp_path):
    import base64
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = "refunds@amaz0n-help.in", "you@example.com", "Refund"
    msg.set_content("Scan to receive your refund")
    inline = base64.b64encode(qr_png("https://inline.example")).decode()
    msg.add_alternative(f'<p>Scan:</p><img src="data:image/png;base64,{inline}">', subtype="html")
    msg.add_attachment(qr_png(), maintype="image", subtype="png", filename="refund.png")
    p = tmp_path / "m.eml"
    p.write_bytes(msg.as_bytes())
    found = {f.text: f.where for f in decode_path(p)}
    assert found == {"https://inline.example": "email inline image 1", TEXT: "email image refund.png"}

def test_opencv_fallback_on_noisy_photo():
    import pathlib
    found = decode_path(pathlib.Path(__file__).parent / "fixtures" / "noisy_call.jpg")  # zxing misses this one
    assert [(f.text, f.attempt) for f in found] == [("tel:+913252553920", "opencv")]
