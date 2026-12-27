import pytest
from saydo.actions import classify

@pytest.mark.parametrize("raw,kind", [
    ("https://city-parking-pay.top/meter", "website"),
    ("HTTP://Example.com", "website"),
    ("www.brewandco.in/menu", "website"),
    ("bit.ly/3xYz", "website"),
    ("https://example.com/files/track.apk", "app_install"),
    ("https://play.google.com/store/apps/details?id=com.bluedart", "app_install"),
    ("https://apps.apple.com/in/app/swiggy/id989540920", "app_install"),
    ("market://details?id=com.whatsapp", "app_install"),
    ("upi://pay?pa=rahul123@ybl&pn=Apollo&am=4999&cu=INR", "payment"),
    ("UPI://PAY?PA=shop@okaxis", "payment"),
    ("phonepe://pay?pa=x@ybl&pn=X", "payment"),
    ("WIFI:T:WPA;S:Brew&Co;P:secret;;", "wifi"),
    ("WIFI:S:Free_Public_WiFi;T:nopass;;", "wifi"),
    ("SMSTO:56767:JOIN", "message"),
    ("sms:+919876543210?body=hi", "message"),
    ("mailto:help@bank.com?subject=KYC", "message"),
    ("MATMSG:TO:a@b.com;SUB:hi;BODY:there;;", "message"),
    ("tel:+447700900123", "call"),
    ("BEGIN:VCARD\nVERSION:3.0\nFN:SBI Customer Care\nTEL:+919999999999\nEND:VCARD", "contact"),
    ("MECARD:N:Doe,John;TEL:123;;", "contact"),
    ("bitcoin:bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq?amount=0.01", "crypto"),
    ("ethereum:0x89205A3A3b2A69De6Dbf7f01ED13B2108B2c43e7@1?value=1e18", "crypto"),
    ("0x89205A3A3b2A69De6Dbf7f01ED13B2108B2c43e7", "crypto"),
    ("geo:12.97,77.59", "other"),
    ("whatsapp://send?text=hi", "other"),
    ("Table 7 - thank you!", "text"),
])
def test_kind(raw, kind):
    assert classify(raw).kind == kind

def test_upi_fields():
    f = classify("upi://pay?pa=rahul123@ybl&pn=Apollo%20Pharmacy&am=4999&cu=INR&mc=5912").fields
    assert f == {"scheme": "upi", "payee": "rahul123@ybl", "name": "Apollo Pharmacy", "amount": "4999", "currency": "INR",
                 "note": "", "merchant_code": "5912", "is_mandate": False}

def test_wifi_escapes_and_open_network():
    f = classify(r"WIFI:T:nopass;S:Cafe\;Guest;H:true;;").fields
    assert f == {"ssid": "Cafe;Guest", "security": "none", "has_password": False, "hidden": True}
    assert classify("WIFI:T:WPA;S:Home;P:pw;;").fields["security"] == "WPA"

def test_sms_fields():
    assert classify("SMSTO:56767:JOIN NOW").fields == {"channel": "sms", "number": "56767", "body": "JOIN NOW"}

def test_vcard_fields():
    f = classify("BEGIN:VCARD\r\nFN:SBI Customer Care\r\nTEL;TYPE=cell:+919999999999\r\nEND:VCARD").fields
    assert f["name"] == "SBI Customer Care" and f["phones"] == ["+919999999999"]

def test_emv_merchant_qr():
    def t(tag, v): return f"{tag}{len(v):02d}{v}"
    acct = t("00", "A000000524") + t("01", "shop@okaxis")
    raw = t("00", "01") + t("01", "12") + t("26", acct) + t("52", "5411") + t("53", "356") + t("54", "250.00") \
        + t("58", "IN") + t("59", "Ravi Store") + t("60", "Pune") + t("63", "ABCD")
    a = classify(raw)
    assert a.kind == "payment" and a.fields["scheme"] == "emv"
    assert a.fields["payee"] == "shop@okaxis" and a.fields["name"] == "Ravi Store" and a.fields["amount"] == "250.00"

def test_bare_bitcoin_address():
    a = classify("bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq")
    assert a.kind == "crypto" and a.fields["coin"] == "bitcoin"

def _emv_with_crc(body):
    from saydo.actions import _crc16
    s = body + "6304"
    return s + f"{_crc16(s.encode()):04X}"

def test_emv_checksum():
    def t(tag, v): return f"{tag}{len(v):02d}{v}"
    body = t("00", "01") + t("26", t("01", "shop@okaxis")) + t("59", "Ravi Store")
    good = _emv_with_crc(body)
    assert classify(good).fields["checksum_ok"] is True
    tampered = good.replace("shop@okaxis", "fake@okaxis")   # account swapped, checksum not recomputed
    assert classify(tampered).fields["checksum_ok"] is False
    assert classify(body).fields["checksum_ok"] is None     # no checksum at all

def test_known_crc_value():
    from saydo.actions import _crc16
    assert _crc16(b"123456789") == 0x29B1  # standard check value for CRC-16/CCITT-FALSE

def test_hidden_host_trick():
    f = classify("https://sbi.co.in@evil.top/login").fields
    assert f["host"] == "evil.top" and f["hides_host"] is True
    assert classify("https://sbi.co.in/login").fields["hides_host"] is False
