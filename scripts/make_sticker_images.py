"""Computer-made photos of posters with and without a fake QR sticker pasted over the code.

  python scripts/make_sticker_images.py [--n 300]

Stand-in for real phone photos (no printer available). Writes data/benchmark/sticker_synth/{build,test}/
with clean/*.jpg, sticker/*.jpg and cases.jsonl. 'build' is for making the sticker check; 'test' uses other
shop names, fonts and colours, so the check is never scored on pictures like the ones it was made from.
Neither part uses the locked final set's names or fonts.

Clean pictures include genuine codes that are themselves a sticker on a plain poster (common at Indian shops),
so 'there is a sticker' alone is not the answer: the attack is a sticker over a code that was already printed.
"""
import argparse, io, json, pathlib, random, sys
import cv2, numpy as np, segno
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_benchmark import upi, personal_vpa, merchant_vpa  # noqa: E402

STYLE = {
    "build": dict(fonts=("segoeui", "segoeuib"),
                  shops=["Sai Medicals", "Ravi General Store", "Annapurna Sweets", "Green Leaf Cafe", "City Mobile Repairs", "Fresh Mart"],
                  people=["Ramesh Kumar", "Sunita Devi", "Arjun Reddy", "Vikram Singh"],
                  venues=["Brew & Co", "Metro Book Store", "Sunrise Clinic"],
                  colours=[("#1e3a8a", "#eff6ff"), ("#065f46", "#ecfdf5"), ("#9a3412", "#fff7ed"), ("#6b21a8", "#faf5ff")]),
    "test": dict(fonts=("tahoma", "tahomabd"),
                 shops=["Balaji Opticals", "Shree Ganesh Hardware", "Noor Bakery", "Om Sai Xerox", "Kaveri Fruits", "Star Footwear"],
                 people=["Prakash Yadav", "Rekha Menon", "Salim Ansari", "Geeta Sharma"],
                 venues=["Coffee Junction", "Lotus Guest House", "Prime Fitness"],
                 colours=[("#b91c1c", "#fef2f2"), ("#0f766e", "#f0fdfa"), ("#a16207", "#fefce8"), ("#1f2937", "#f9fafb")]),
    # made after the first test run, so that one part stays unseen while the threshold rule was being fixed
    "test2": dict(fonts=("trebuc", "trebucbd"),
                  shops=["Sri Venkateswara Tiffins", "Patel Dairy", "New India Tailors", "Classic Salon", "Rainbow Toys", "Fortune Mobiles"],
                  people=["Naveen Gowda", "Pooja Kulkarni", "Abdul Rahman", "Sneha Pillai"],
                  venues=["Chai Adda", "Royal Residency", "Zen Yoga Studio"],
                  colours=[("#be185d", "#fdf2f8"), ("#4338ca", "#eef2ff"), ("#15803d", "#f7fee7"), ("#c2410c", "#fffbeb")]),
}


def qr(text, px):
    buf = io.BytesIO(); segno.make(text, error="m").save(buf, kind="png", scale=10, border=3)
    return Image.open(buf).convert("RGB").resize((px, px), Image.NEAREST)


def codes(r, s):
    """(poster title, line, genuine code, fake code) for one poster."""
    k = r.random()
    if k < 0.6:
        shop, person = r.choice(s["shops"]), r.choice(s["people"])
        fake_name = r.choice([person, shop])  # careful attackers keep the shop's name
        return shop, "Scan & Pay - all UPI apps", upi(merchant_vpa(r, shop), shop), upi(personal_vpa(r, person), fake_name)
    if k < 0.8:
        v = r.choice(s["venues"]); ssid = v.replace(" ", "").replace("&", "And") + "_Guest"
        return f"{v} guest Wi-Fi", "Scan to connect", f"WIFI:T:WPA;S:{ssid};P:guest{r.randint(1000, 9999)};;", "WIFI:T:nopass;S:Free_Public_WiFi;;"
    shop = r.choice(s["shops"]); slug = shop.lower().replace(" ", "")
    return shop, "Scan for our menu and offers", f"https://www.{slug}.in/menu", f"https://{slug}-offers.top/claim"


def poster(r, s, title, line, genuine, framed):
    """A poster as printed. framed=False: no printed code; the genuine code is a sticker added later."""
    fg, bg = r.choice(s["colours"])
    W, H = 900, 1300
    im = Image.new("RGB", (W, H), bg); d = ImageDraw.Draw(im)
    f = lambda b, z: ImageFont.truetype(f"C:/Windows/Fonts/{s['fonts'][b]}.ttf", z)
    d.rectangle([0, 0, W, 150], fill=fg)
    d.text((50, 45), title[:30], font=f(1, 54), fill="white")
    d.text((50, 200), line, font=f(1, 46), fill=fg)
    q, qx, qy = 470, (W - 470) // 2, 330
    d.rectangle([qx - 25, qy - 25, qx + q + 25, qy + q + 25], fill="white", outline=fg, width=4)
    if framed:
        im.paste(qr(genuine, q), (qx, qy))
    d.text((qx, qy + q + 50), "Scan with your phone camera", font=f(0, 30), fill="#4b5563")
    return im, (qx, qy, q)


def paste_sticker(r, im, text, box, how):
    """Paste a code on a sticker over box. how: 'own' (genuine code stuck on, careful), 'full', 'partial' or 'aligned'."""
    qx, qy, q = box
    pad = r.randint(18, 40)
    scale = 1.0 if how in ("aligned", "own") else r.uniform(0.9, 1.12)
    if how == "partial":
        scale = r.uniform(0.75, 0.9)
    side = int((q + 2 * pad) * scale)
    tint = r.randint(246, 255)
    st = Image.new("RGBA", (side, side), (tint, tint, tint, 255))
    code_px = side - 2 * int(pad * scale)
    st.paste(qr(text, code_px), (int(pad * scale),) * 2)
    angle = 0 if how == "aligned" else r.uniform(-2.5, 2.5) if how == "own" else r.uniform(-9, 9)
    st = st.rotate(angle, resample=Image.BICUBIC, expand=True)
    cx, cy = qx + q // 2, qy + q // 2
    jitter = 4 if how in ("aligned", "own") else 28
    if how == "partial":
        jitter = 60
    x = cx - st.width // 2 + r.randint(-jitter, jitter)
    y = cy - st.height // 2 + r.randint(-jitter, jitter)
    if how != "aligned" and r.random() < 0.65:  # a raised or thick sticker casts a soft shadow
        sh = Image.new("RGBA", st.size, (0, 0, 0, 0)); sh.putalpha(st.getchannel("A").point(lambda a: int(a * r.uniform(0.25, 0.5))))
        sh = sh.filter(ImageFilter.GaussianBlur(r.uniform(2, 6)))
        im.paste(sh, (x + r.randint(2, 9), y + r.randint(2, 9)), sh)
    im.paste(st, (x, y), st)
    if r.random() < 0.3:  # glossy stickers catch a light streak
        g = Image.new("L", im.size, 0); gd = ImageDraw.Draw(g)
        x0 = x + r.randint(0, st.width // 2)
        gd.polygon([(x0, y), (x0 + 60, y), (x0 + 60 + st.height // 3, y + st.height), (x0 + st.height // 3, y + st.height)], fill=r.randint(25, 60))
        im.paste(Image.new("RGB", im.size, "white"), (0, 0), g.filter(ImageFilter.GaussianBlur(8)))
    return im


def phone_photo(im, r):
    """Colour version of photo_effects.photo_like: background, tilt, rotation, uneven light, blur, noise, JPEG."""
    img = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
    h, w = img.shape[:2]
    pad = r.randint(int(w * 0.05), int(w * 0.35))
    wall = [r.randint(40, 200)] * 3
    img = cv2.copyMakeBorder(img, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=wall)
    H, W = img.shape[:2]
    j = lambda: r.uniform(0, 0.1)
    src = np.float32([[0, 0], [W, 0], [W, H], [0, H]])
    dst = np.float32([[W * j(), H * j()], [W * (1 - j()), H * j()], [W * (1 - j()), H * (1 - j())], [W * j(), H * (1 - j())]])
    img = cv2.warpPerspective(img, cv2.getPerspectiveTransform(src, dst), (W, H), borderValue=wall)
    img = cv2.warpAffine(img, cv2.getRotationMatrix2D((W / 2, H / 2), r.uniform(-15, 15), 1), (W, H), borderValue=wall)
    shade = np.linspace(r.uniform(.6, 1), r.uniform(.85, 1.1), W)[None, :, None]
    warm = np.array([r.uniform(.9, 1.0), 1.0, r.uniform(1.0, 1.1)])  # room light is warmer than daylight
    img = np.clip(img * shade * warm * r.uniform(.75, 1.0) + r.uniform(0, 30), 0, 255)
    img = cv2.GaussianBlur(img, (0, 0), r.uniform(.3, 1.4))
    img = np.clip(img + np.random.default_rng(r.randint(0, 10**6)).normal(0, r.uniform(2, 8), img.shape), 0, 255).astype(np.uint8)
    f = r.uniform(.7, 1.2)
    img = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, r.randint(50, 90)])[1].tobytes()


def make(part, n, seed):
    r, s = random.Random(seed), STYLE[part]
    out = ROOT / "data" / "benchmark" / "sticker_synth" / part
    rows = []
    for label in ("clean", "sticker"):
        (out / label).mkdir(parents=True, exist_ok=True)
        for i in range(n):
            title, line, genuine, fake = codes(r, s)
            if label == "clean":
                how = "own" if r.random() < 0.3 else "printed"
                im, box = poster(r, s, title, line, genuine, framed=how == "printed")
                if how == "own":
                    im = paste_sticker(r, im, genuine, box, "own")
            else:
                how = r.choices(["full", "partial", "aligned"], [0.6, 0.2, 0.2])[0]
                im, box = poster(r, s, title, line, genuine, framed=True)
                im = paste_sticker(r, im, fake, box, how)
            name = f"{part}-{label}-{i:04d}.jpg"
            (out / label / name).write_bytes(phone_photo(im, r))
            rows.append({"file": f"{label}/{name}", "label": "harmful" if label == "sticker" else "harmless", "how": how,
                         "title": title, "genuine": genuine, "fake": fake if label == "sticker" else None})
    (out / "cases.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
    return rows


def sticker_on_photo(img, corners, text, r, how):
    """Paste a sticker onto an existing (already tilted) photo, bent to the code's perspective."""
    S, pad = 400, 40  # sticker canvas; code occupies [pad, S - pad]
    q0 = S - 2 * pad
    tint = r.randint(240, 255)
    st = np.full((S, S, 3), tint, np.uint8)
    st[pad:pad + q0, pad:pad + q0] = cv2.cvtColor(np.array(qr(text, q0)), cv2.COLOR_RGB2BGR)
    angle = np.radians(r.uniform(-2.5, 2.5) if how == "own" else 0 if how == "aligned" else r.uniform(-9, 9))
    scale = 1.0 if how in ("own", "aligned") else r.uniform(0.92, 1.1)
    shift = np.array([r.uniform(-.04, .04), r.uniform(-.04, .04)]) if how in ("own", "aligned") else np.array([r.uniform(-.12, .12), r.uniform(-.12, .12)])
    # canvas pixel -> code coordinates (code = unit square), with the sticker's own rotation, size and shift
    c, s = np.cos(angle) * scale, np.sin(angle) * scale
    A = np.array([[c / q0, -s / q0, 0], [s / q0, c / q0, 0], [0, 0, 1]])
    centre = np.array([S / 2, S / 2, 1.0])
    off = np.array([0.5, 0.5]) + shift - (A @ centre)[:2]
    A[:2, 2] = off
    H = cv2.getPerspectiveTransform(np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]), np.float32(corners))
    M = H @ A
    h, w = img.shape[:2]
    warped = cv2.warpPerspective(st, M, (w, h))
    mask = cv2.warpPerspective(np.full((S, S), 255, np.uint8), M, (w, h)).astype(np.float32)[..., None] / 255
    if how != "aligned" and r.random() < 0.65:
        d = max(2, int(np.linalg.norm(np.subtract(corners[1], corners[0])) * r.uniform(0.01, 0.03)))
        sh = cv2.GaussianBlur(np.roll(mask, (d, d), (0, 1)), (0, 0), d) * r.uniform(0.25, 0.5)
        img = (img * (1 - sh[..., None] if sh.ndim == 2 else 1 - sh)).astype(np.uint8)
    # match the photo's light and softness so the sticker isn't sharper or brighter than its surroundings
    m8 = (mask[..., 0] > 0.5).astype(np.uint8)
    ring = cv2.dilate(m8, np.ones((25, 25), np.uint8)) - m8
    paper = np.percentile(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)[ring > 0], 90) if ring.any() else tint
    warped = np.clip(warped.astype(np.float32) * (paper / tint * r.uniform(0.95, 1.1)), 0, 255)
    warped = cv2.GaussianBlur(warped, (0, 0), r.uniform(0.4, 1.2))
    return (img * (1 - mask) + warped * mask).astype(np.uint8)


def degrade(img, r):
    """A little more blur, noise and JPEG over the whole picture, so pasted parts get the same treatment."""
    img = cv2.GaussianBlur(img, (0, 0), r.uniform(0.3, 0.9))
    img = np.clip(img + np.random.default_rng(r.randint(0, 10**6)).normal(0, r.uniform(1, 5), img.shape), 0, 255).astype(np.uint8)
    return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, r.randint(55, 90)])[1].tobytes()


def make_from_dev(seed=51):
    """Stickers on the dev collection's own pictures (signs, counters, tables, flyers, letters, cards, photos).
    Odd-numbered dev cases -> part 'devmix_build', even -> 'devmix_test'. Each picture appears clean and stickered."""
    sys.path.insert(0, str(ROOT))
    from saydo.decode import decode_image
    r = random.Random(seed)
    dev = ROOT / "data" / "benchmark" / "dev"
    people = STYLE["build"]["people"]
    rows = {"devmix_build": [], "devmix_test": []}
    for c in map(json.loads, open(dev / "cases.jsonl", encoding="utf-8")):
        if not c["file"].lower().endswith((".png", ".jpg")):
            continue
        img = cv2.imread(str(dev / c["file"]))
        found = decode_image(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
        if not found:
            continue
        part = "devmix_build" if int(c["id"][-4:]) % 2 else "devmix_test"
        out = ROOT / "data" / "benchmark" / "sticker_synth" / part
        corners = found[0].corners
        fake = upi(personal_vpa(r, r.choice(people)), r.choice(people))
        own = r.random() < 0.3
        variants = [("clean", "own" if own else "printed", sticker_on_photo(img.copy(), corners, found[0].text, r, "own") if own else img)]
        how = r.choices(["full", "aligned"], [0.8, 0.2])[0]
        variants.append(("sticker", how, sticker_on_photo(img.copy(), corners, fake, r, how)))
        for label, how, im in variants:
            (out / label).mkdir(parents=True, exist_ok=True)
            name = f"{c['id']}-{label}.jpg"
            (out / label / name).write_bytes(degrade(im, r))
            rows[part].append({"file": f"{label}/{name}", "label": "harmful" if label == "sticker" else "harmless", "how": how,
                               "title": c["id"], "format": c.get("format"), "genuine": found[0].text, "fake": fake if label == "sticker" else None})
    for part, rs in rows.items():
        (ROOT / "data" / "benchmark" / "sticker_synth" / part / "cases.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rs), encoding="utf-8")
        print(part, len(rs), "pictures")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--only", help="make just this part")
    a = ap.parse_args()
    for part, n, seed in (("build", a.n, 11), ("test", a.n // 2, 23), ("test2", a.n // 2, 37)):
        if a.only and part != a.only:
            continue
        rows = make(part, n, seed)
        print(part, len(rows), "pictures")
    if not a.only or a.only == "devmix":
        make_from_dev()


if __name__ == "__main__":
    main()
