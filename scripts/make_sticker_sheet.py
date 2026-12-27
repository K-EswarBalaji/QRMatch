"""Make a printable PDF for the sticker-over-code photos:  python scripts/make_sticker_sheet.py

Page 1: instructions. Pages 2-4: six posters, each with its genuine code. Page 5: six fake 'stickers' to cut out
and paste over the posters' codes. The photos go into data/benchmark/dev/sticker_photos/{clean,sticker}/ and are added
to the collection by add_sticker_photos.py.
"""
import io, pathlib, sys, random
import pymupdf, segno
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_benchmark import upi, personal_vpa, merchant_vpa

r = random.Random(42)
CM = 72 / 2.54
# (poster title, line, genuine code, fake sticker code)
POSTERS = [
    ("Sai Medicals", "Scan & Pay - all UPI apps", upi(merchant_vpa(r, "Sai Medicals"), "Sai Medicals", mc="5912"), upi(personal_vpa(r, "Rohit Jain"), "Rohit Jain")),
    ("Ravi General Store", "Scan & Pay - all UPI apps", upi(merchant_vpa(r, "Ravi General Store"), "Ravi General Store", mc="5411"), upi(personal_vpa(r, "Ravi General Store"), "Ravi General Store")),
    ("Green Leaf Cafe", "Scan & Pay - all UPI apps", upi(merchant_vpa(r, "Green Leaf Cafe"), "Green Leaf Cafe", mc="5814"), upi(personal_vpa(r, "Neha Gupta"), "Neha Gupta")),
    ("IRCTC", "Scan to book train tickets", "https://www.irctc.co.in/?utm_source=poster", "https://irctc-booking.top/login"),
    ("Swiggy", "Scan to order and get 20% off", "https://www.swiggy.com/?utm_source=poster", "https://swiggy-offers.online/claim"),
    ("Brew & Co guest Wi-Fi", "Scan to connect", "WIFI:T:WPA;S:Brew&Co_Guest;P:brewguest2026;;", "WIFI:T:nopass;S:Free_Public_WiFi;;"),
]

def qr_png(text):
    buf = io.BytesIO(); segno.make(text, error="m").save(buf, kind="png", scale=10, border=2); return buf.getvalue()

def main():
    doc = pymupdf.open()
    p = doc.new_page(width=595, height=842)
    p.insert_text((50, 70), "Sticker-over-code photos: what to do", fontsize=18)
    steps = ("1. Print pages 2 to 5 on plain paper (100% scale, not 'fit to page').\n"
             "2. Cut out the six fake stickers on page 5 along the dashed lines.\n"
             "3. CLEAN photos: photograph each poster as it is, 6 photos per poster (36 in all). Vary them: "
             "straight on, slightly tilted, near and far, daylight, room light, a little shadow.\n"
             "4. Paste each sticker over the code of the poster with the same number. Glue or tape is fine. "
             "Let the sticker be slightly crooked or raised sometimes, as real fake stickers are.\n"
             "5. STICKER photos: photograph each stickered poster 6 times in the same varied way (36 in all).\n"
             "6. Copy the photos to:\n"
             "   C:\\Projects\\5-saydo\\data\\benchmark\\dev\\sticker_photos\\clean\\     (step 3)\n"
             "   C:\\Projects\\5-saydo\\data\\benchmark\\dev\\sticker_photos\\sticker\\   (step 5)\n"
             "7. Tell Claude; it runs add_sticker_photos.py to add them to the test collection.\n\n"
             "Use your normal phone camera and save as JPG (not HEIC). Real photos, not screenshots. Nothing is scanned or paid: the codes are only photographed.")
    p.insert_textbox(pymupdf.Rect(50, 95, 545, 560), steps, fontsize=11.5, lineheight=1.4)
    for i in range(0, 6, 2):  # two posters per page
        p = doc.new_page(width=595, height=842)
        for j, (title, line, real, _) in enumerate(POSTERS[i:i + 2]):
            y0 = 40 + j * 400
            p.draw_rect(pymupdf.Rect(60, y0, 535, y0 + 370), color=(0.2, 0.2, 0.2), width=1.5)
            p.draw_rect(pymupdf.Rect(60, y0, 535, y0 + 60), fill=(0.12, 0.23, 0.54), color=None)
            p.insert_text((80, y0 + 40), f"{i + j + 1}.  {title}", fontsize=22, color=(1, 1, 1))
            p.insert_text((80, y0 + 95), line, fontsize=16)
            p.insert_image(pymupdf.Rect(297 - 3 * CM, y0 + 115, 297 + 3 * CM, y0 + 115 + 6 * CM), stream=qr_png(real))
    p = doc.new_page(width=595, height=842)
    p.insert_text((50, 50), "Fake stickers: cut along the dashed lines; paste each over the poster with the same number", fontsize=11)
    for k, (title, _, _, fake) in enumerate(POSTERS):
        x, y = 60 + (k % 2) * 260, 80 + (k // 2) * 250
        box = pymupdf.Rect(x, y, x + 7 * CM, y + 7 * CM)  # a bit bigger than the 6 cm code, so it covers it
        p.draw_rect(box, color=(0.5, 0.5, 0.5), dashes="[4] 0", width=0.8)
        p.insert_image(pymupdf.Rect(x + 0.5 * CM, y + 0.5 * CM, x + 6.5 * CM, y + 6.5 * CM), stream=qr_png(fake))
        p.insert_text((x, y + 7 * CM + 14), f"Sticker {k + 1} (for poster {k + 1})", fontsize=9)
    out = ROOT / "Sticker_Photo_Sheet.pdf"
    doc.save(out); print(out)
    (ROOT / "data/benchmark/dev/sticker_photos/clean").mkdir(parents=True, exist_ok=True)
    (ROOT / "data/benchmark/dev/sticker_photos/sticker").mkdir(parents=True, exist_ok=True)

if __name__ == "__main__":
    main()
