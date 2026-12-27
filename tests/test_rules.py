import pytest

from saydo.rules import check_code, phone_kind, same_name, verdict


def v(raw, org=None, says=""):
    return verdict(check_code(raw, org, says))


def test_payment_rules():
    shop = "upi://pay?pa=Q123456789@ybl&pn=Ravi%20Store&mc=5411&cu=INR"
    assert v(shop, "Ravi Store", "Scan & Pay") == "Safe"
    assert v("upi://pay?pa=fatima5272@ybl&pn=Fatima%20Shaikh&cu=INR", "Ravi Store") == "Stop"         # someone else
    assert v("upi://pay?pa=arjun_8714@oksbi&pn=Ravi%20Store&cu=INR", "Ravi Store") == "Caution"       # personal ID, shop name
    assert v("upi://pay?pa=ramesh.12@ybl&pn=Ramesh%20Kumar&cu=INR", "Ramesh Kumar - Tea") == "Safe"   # stall owner's own ID
    assert v("upi://pay?pa=x1@ybl&pn=X&am=2000&cu=INR", "X", "Collect your Rs 2000 refund") == "Stop"  # paying can't refund
    assert v(shop, "Ravi Store", "Pay to ravistore@okaxis") == "Stop"                                 # printed ID differs
    own = "upi://pay?pa=ramesh.12@ybl&pn=Ramesh%20Kumar"  # a payment app's own screen, label glued on by OCR
    assert v(own, "State Bankof India", "RameshKumar Scantopay State Bankof India UPIIDramesh.12@ybl") == "Safe"
    assert v(own, "Ramesh Kumar", "RameshKumar UPIIDsuresh.12@ybl") == "Stop"
    assert v("upi://pay?pa=Q123456789@ybl&pn=Ravi%20Store&mc=5411&am=99&cu=INR", "Ravi Store", "Scan & Pay") == "Caution"
    assert v("upi://pay?pa=Q123456789@ybl&pn=Ravi%20Store&mc=5411&am=99&cu=INR", "Ravi Store", "Amount due: Rs 99") == "Safe"


def test_emv_link_in_provider_field():
    # BanglaQR-style: provider ID replaced by a link (checksum recomputed, so still 'valid')
    raw = ("00020101021126650024https://pay.example.test01020202042002031992002210597845929465204545153030505802BD"
           "5911NABAB DAIRY6011COX'S BAZAR62260211010245719010807PAYMENT63047A3D")
    assert v(raw, "NABAB DAIRY") == "Stop"


def test_wifi_app_message_call_contact_crypto():
    assert v("WIFI:T:WPA;S:Cafe_Guest;P:abcd1234;;", "Cafe") == "Safe"
    assert v("WIFI:T:nopass;S:Cafe_Guest;;", "Cafe") == "Caution"
    assert v("WIFI:T:nopass;S:Cafe_Secure;;", "Cafe", "Secure Wi-Fi") == "Stop"
    assert v("https://play.google.com/store/apps/details?id=in.swiggy.android", "Swiggy") == "Safe"
    assert v("https://play.google.com/store/apps/details?id=com.swiggyx.rewards", "Swiggy") == "Stop"
    assert v("https://swiggy-offers.top/swiggy.apk", "Swiggy") == "Stop"
    assert v("SMSTO:53297:WIN 3ZC6", "Lucky Draw", "Free entry") == "Stop"
    assert v("SMSTO:53297:QUIZ", "Quiz", "SMS charges Rs 3 apply") == "Caution"
    assert v("tel:+234149267630", "HDFC Bank", "customer care") == "Stop"
    assert v("tel:18002213816", "HDFC Bank") == "Safe"
    assert v("BEGIN:VCARD\nFN:HDFC Bank Customer Care\nTEL:+919695539279\nEND:VCARD", "HDFC Bank") == "Stop"
    assert v("BEGIN:VCARD\nFN:Ramesh Kumar\nTEL:+919695539279\nEND:VCARD", "Ramesh Kumar") == "Safe"
    w = "bc1q4x32c9fttpfjg9zltnn35er844vez5y58ckghr"
    assert v(f"bitcoin:{w}", "Trust", f"Our wallet: {w}") == "Safe"
    assert v("bitcoin:bc1q5upr3u27njf7s53e2adq0c7qc0r86k9j8fl829", "Trust", f"Our wallet: {w}") == "Stop"
    # the payee's name printed on the poster counts even when the org read is a slogan
    upi = "upi://pay?pa=littlehandso@okaxis&pn=Little%20Hands%20Orphanage&cu=INR"
    assert v(upi, "Everyrupeehelps", "LittleHandsOrphanage Supportourwork Everyrupeehelps") == "Safe"
    assert v(upi, "Green Leaf Cafe", "Green Leaf Cafe Scan and pay") == "Stop"
    # OCR output: no spaces, words glued to the wallet, an l read as /
    assert v(f"bitcoin:{w}", "Trust", "TrustDonateinBitcoin" + w.replace("l", "/", 1) + "Ourwallet:") == "Safe"


def test_helpers():
    assert phone_kind("+919876543210") == "mobile" and phone_kind("1800 22 1816") == "tollfree"
    assert phone_kind("53297") == "short" and phone_kind("+44 20 7946 0000") == "international"
    assert same_name("Ramesh Kumar - Tea & Snacks", "Ramesh Kumar") and not same_name("Ravi General Store", "City Store")


def test_brand_lists_ignore_ocr_spacing():
    assert v("https://play.google.com/store/apps/details?id=com.sbi.lotusintouch", "StateBankof India") == "Safe"
    assert v("https://play.google.com/store/apps/details?id=com.sbi7it.rewards", "StateBankof India") == "Stop"


def test_learned_sticker_look_never_warns():
    """It called clean real photos stickers (19 of 158), so only a second code's corner squares may warn."""
    import json, pathlib
    from saydo.agent import sticker_check
    from saydo.decode import decode_path
    base = pathlib.Path(__file__).resolve().parents[1] / "data/benchmark/sticker_synth/test2"
    if not base.exists():
        pytest.skip("needs the generated sticker set (data/ is not in the repository)")
    rows = [json.loads(l) for l in open(base / "cases.jsonl", encoding="utf-8")]
    found = [sticker_check(p, decode_path(p)[0]) for p in [base / r["file"] for r in rows][:40]]
    assert all(f is None or f.code == "codes_overlap" for f in found)


def test_dark_mode_code_is_not_called_a_sticker():
    import cv2, numpy as np
    from saydo.sticker import light_on_dark
    qr = cv2.resize(cv2.QRCodeEncoder.create().encode("SAYDO"), (300, 300), interpolation=cv2.INTER_NEAREST)
    dark = (qr == 0).nonzero()
    y0, y1, x0, x1 = dark[0].min(), dark[0].max(), dark[1].min(), dark[1].max()
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    assert light_on_dark(255 - qr, corners) and not light_on_dark(qr, corners)


def test_overlap_check_two_separate_codes_and_a_stuck_one():
    import io
    import numpy as np, segno, cv2
    from PIL import Image
    from saydo.decode import decode_image
    from saydo.sticker import overlapping_codes
    def code(t, px):
        b = io.BytesIO(); segno.make(t, error="m").save(b, kind="png", scale=8, border=3)
        return Image.open(b).convert("L").resize((px, px), Image.NEAREST)
    sign = Image.new("L", (900, 450), 255)  # a sign with a Pay code and a Wi-Fi code side by side
    sign.paste(code("upi://pay?pa=shop@ybl&pn=Shop", 360), (40, 45)); sign.paste(code("WIFI:T:WPA;S:Shop_Guest;P:guest123;;", 360), (480, 45))
    g = np.array(sign); found = decode_image(g)
    assert len(found) == 2 and not overlapping_codes(g, found[0].corners, [found[1].corners])
    stuck = Image.new("L", (600, 600), 255); stuck.paste(code("upi://pay?pa=shop@ybl&pn=Shop", 500), (50, 50))
    stuck.paste(code("upi://pay?pa=crook@ybl&pn=Shop", 300).rotate(8, expand=True, fillcolor=255), (230, 230))
    g = np.array(stuck)
    assert overlapping_codes(g, decode_image(g)[0].corners if decode_image(g) else None)


def test_app_of_a_company_not_on_the_list(monkeypatch):
    from saydo import rules
    store = {"com.shoply.app": {"title": "Shoply: Online Shopping", "developer": "Shoply Pvt Ltd", "installs": 50_000_000},
             "com.shoply.rewards": {"title": "Shoply Rewards", "developer": "QuickApps Studio", "installs": 5_000},
             "com.shoply.fake": {"title": "Shoply Offers", "developer": "Shoply Team", "installs": 1_000},
             "com.gone.app": {}, "com.offline.app": None}
    monkeypatch.setattr(rules, "play_store", store.get)
    link = "https://play.google.com/store/apps/details?id="
    assert v(link + "com.shoply.app", "Shoply") == "Safe"
    for bad in ("com.shoply.rewards", "com.shoply.fake", "com.gone.app", "com.offline.app"):
        assert v(link + bad, "Shoply") == "Caution"
    assert v(link + "com.shoply.app", "Swiggy") == "Stop"  # a known brand is still compared with its own app


def test_wallet_cut_off_by_the_poster_edge():
    real, other = "bc1q7kmhn235h9mazgh67rgghq5cqjnx0cumtv7eju", "bc1q48vq74lkxujvvyyrzmrdykuz3lzpedjtq60mk7"
    assert v(f"bitcoin:{real}", "Trust", f"Our wallet: {real[:35]}") == "Safe"
    assert v(f"bitcoin:{other}", "Trust", f"Our wallet: {real[:35]}") == "Stop"
    # an attacker can copy the first and last few characters, never most of the wallet
    assert v(f"bitcoin:{real[:9] + other[9:36] + real[36:]}", "Trust", f"Our wallet: {real}") == "Stop"
    misread = "be1q7kmhn235hgmazgh67rgghq5cqjnxocumtv7eju"  # as OCR reads it: c->e, 9->g, 0->o
    assert v(f"bitcoin:{real}", "Trust", f"Our wallet: {misread}") == "Safe"
    assert v(f"bitcoin:{other}", "Trust", f"Our wallet: {misread}") != "Safe"


def test_scrambled_text_is_not_called_safe():
    blob = "+huQ1AUuk+vG9GuWAKLn68VlUpekvkR3pr/TJV6rd1oMXBJTG1w79WjMZHZ1eMkcB0zx"
    assert [f.level for f in check_code(blob)] == ["unknown"]
    assert [f.level for f in check_code(blob[:40] + "\n" + blob[40:])] == ["unknown"]
    assert check_code("Table 12. Ask the staff for today's menu, please.") == []
    assert check_code("8901234567890123456789012345678901234567890") == []
