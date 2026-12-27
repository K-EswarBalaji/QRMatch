"""Sort a decoded QR text into what scanning it would DO (its action) and pull out the details.

Kinds: website, payment, wifi, app_install, message, call, contact, crypto, text, other.
(The design PDF groups message + call as one action type; text = plain words, nothing happens.)
"""
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit, parse_qs, unquote

@dataclass
class Action:
    kind: str
    raw: str
    fields: dict = field(default_factory=dict)

def _q(query):
    """Query string to {lowercase key: first value}; UPI apps treat keys case-insensitively."""
    return {k.lower(): v[0] for k, v in parse_qs(query, keep_blank_values=True).items()}

# ---------------------------------------------------------------- Wi-Fi / MECARD style "KEY:value;KEY:value;;"
def _split_fields(body):
    """Split 'T:WPA;S:my\\;net;P:x;;' honouring backslash escapes. Returns {KEY: value}."""
    out, key, buf, i = {}, None, [], 0
    while i < len(body):
        c = body[i]
        if c == "\\" and i + 1 < len(body):
            buf.append(body[i + 1]); i += 2; continue
        if c == ":" and key is None:
            key = "".join(buf).upper(); buf = []
        elif c == ";":
            if key is not None:
                out.setdefault(key, "".join(buf))
            key, buf = None, []
        else:
            buf.append(c)
        i += 1
    if key is not None:
        out.setdefault(key, "".join(buf))
    return out

def _wifi(raw):
    f = _split_fields(raw[5:])
    sec = (f.get("T") or "nopass").upper()
    if sec in ("", "NOPASS", "NONE"):
        sec = "none"
    return Action("wifi", raw, {"ssid": f.get("S", ""), "security": sec,
                                "has_password": bool(f.get("P")), "hidden": f.get("H", "").lower() == "true"})

# ---------------------------------------------------------------- payments
def _upi(raw):
    q = _q(urlsplit(raw).query)
    return Action("payment", raw, {"scheme": "upi", "payee": q.get("pa", ""), "name": q.get("pn", ""),
                                   "amount": q.get("am", ""), "currency": q.get("cu", ""), "note": q.get("tn", ""),
                                   "merchant_code": q.get("mc", ""), "is_mandate": urlsplit(raw).netloc.lower() == "mandate"})

def _emv_tlv(s):
    """EMV merchant QR (used by BharatQR and others): ID(2) + length(2) + value, repeated."""
    out, i = {}, 0
    while i + 4 <= len(s):
        tag, n = s[i:i + 2], s[i + 2:i + 4]
        if not (tag.isdigit() and n.isdigit()) or i + 4 + int(n) > len(s):
            return None
        out[tag] = s[i + 4:i + 4 + int(n)]
        i += 4 + int(n)
    return out if i == len(s) else None

def _crc16(data: bytes):
    """CRC-16/CCITT-FALSE, the checksum EMV payment codes end with (tag 63)."""
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc

def _crc_ok(raw):
    """True/False if the code ends with a checksum; None if it has none. A wrong checksum means it was changed by hand."""
    if len(raw) < 8 or raw[-8:-4] != "6304":
        return None
    return f"{_crc16(raw[:-4].encode('utf-8')):04X}" == raw[-4:].upper()

def _emv(raw):
    t = _emv_tlv(raw)
    if not t or t.get("00") != "01":
        return None
    accounts = {k: v for k, v in t.items() if 26 <= int(k) <= 51}
    payee = provider = ""
    for v in accounts.values():  # nested TLV: 00 = provider ID (com.bkash, A000000524), the rest hold the account
        sub = _emv_tlv(v) or {}
        provider = provider or sub.get("00", "")
        rest = [x for k, x in sorted(sub.items()) if k != "00"]
        payee = payee or next((x for x in rest if "@" in x), "") or max(rest, key=len, default="")
    return Action("payment", raw, {"scheme": "emv", "payee": payee, "provider": provider, "name": t.get("59", ""), "amount": t.get("54", ""),
                                   "currency": t.get("53", ""), "merchant_code": t.get("52", ""), "city": t.get("60", ""),
                                   "checksum_ok": _crc_ok(raw)})

# ---------------------------------------------------------------- messages, calls, contacts
def _sms(raw):
    low = raw.lower()
    if low.startswith(("smsto:", "mmsto:")):
        num, _, body = raw[6:].partition(":")
    else:  # sms:+91..?body=hi
        p = urlsplit(raw)
        num, body = (p.path or p.netloc), _q(p.query).get("body", "")
    return Action("message", raw, {"channel": "sms", "number": num.strip(), "body": unquote(body)})

def _mail(raw):
    if raw.upper().startswith("MATMSG:"):
        f = _split_fields(raw[7:])
        return Action("message", raw, {"channel": "email", "to": f.get("TO", ""), "subject": f.get("SUB", ""), "body": f.get("BODY", "")})
    p = urlsplit(raw)
    q = _q(p.query)
    return Action("message", raw, {"channel": "email", "to": unquote(p.path), "subject": q.get("subject", ""), "body": q.get("body", "")})

def _vcard(raw):
    f = {"name": "", "org": "", "phones": [], "emails": [], "urls": []}
    for line in re.split(r"\r?\n", raw):
        key, _, val = line.partition(":")
        key = key.split(";")[0].upper()
        if key == "FN" or (key == "N" and not f["name"]):
            f["name"] = val.replace(";", " ").strip()
        elif key == "ORG":
            f["org"] = val.strip()
        elif key == "TEL":
            f["phones"].append(val.strip())
        elif key == "EMAIL":
            f["emails"].append(val.strip())
        elif key == "URL":
            f["urls"].append(val.strip())
    return Action("contact", raw, f)

def _mecard(raw):
    g = _split_fields(raw[7:])
    return Action("contact", raw, {"name": g.get("N", "").replace(",", " ").strip(), "org": g.get("ORG", ""),
                                   "phones": [g["TEL"]] if g.get("TEL") else [], "emails": [g["EMAIL"]] if g.get("EMAIL") else [],
                                   "urls": [g["URL"]] if g.get("URL") else []})

# ---------------------------------------------------------------- crypto
COINS = ("bitcoin", "ethereum", "litecoin", "bitcoincash", "dogecoin", "monero", "tron", "solana", "ripple")
BARE_CRYPTO = [("bitcoin", re.compile(r"^(bc1[a-z0-9]{25,62}|[13][a-km-zA-HJ-NP-Z1-9]{25,34})$")),
               ("ethereum", re.compile(r"^0x[0-9a-fA-F]{40}$"))]

def _crypto(raw):
    coin, _, rest = raw.partition(":")
    addr, _, query = rest.partition("?")
    addr = addr.lstrip("/").split("@")[0]  # ethereum:0xabc@1 (chain id)
    q = _q(query)
    return Action("crypto", raw, {"coin": coin.lower(), "address": addr, "amount": q.get("amount", q.get("value", "")),
                                  "label": unquote(q.get("label", q.get("message", "")))})

# ---------------------------------------------------------------- websites and apps
APP_STORE_HOSTS = ("play.google.com", "apps.apple.com", "itunes.apple.com", "apps.samsung.com", "appgallery.huawei.com")
DOMAIN = re.compile(r"^(www\.)?([a-z0-9-]+\.)+[a-z]{2,24}(:\d+)?([/?#]\S*)?$", re.I)

def _web(raw, url):
    p = urlsplit(url)
    host = (p.hostname or "").lower()
    path = p.path.lower()
    if path.endswith((".apk", ".xapk", ".apks", ".ipa")):
        return Action("app_install", raw, {"source": "direct_file", "url": url, "host": host})
    if host in APP_STORE_HOSTS and ("/store/apps" in path or "/app/" in path):
        return Action("app_install", raw, {"source": "app_store", "url": url, "host": host,
                                           "app_id": _q(p.query).get("id", path.rstrip("/").split("/")[-1])})
    # 'https://sbi.co.in@evil.top' really goes to evil.top; the part before @ only looks like the host
    return Action("website", raw, {"url": url, "host": host, "scheme": p.scheme.lower(), "hides_host": p.username is not None})

def classify(raw: str) -> Action:
    s = raw.strip()
    low = s.lower()
    scheme = low.split(":", 1)[0] if ":" in low else ""
    if scheme in ("http", "https"):
        return _web(raw, s)
    if low.startswith("upi:"):
        return _upi(s)
    if scheme in ("paytmmp", "phonepe", "tez", "gpay", "bhim") and "pa=" in low:
        return _upi(s)  # app-specific links carrying the same UPI fields
    if low.startswith("wifi:"):
        return _wifi(s)
    if low.startswith(("smsto:", "mmsto:", "sms:", "mms:")):
        return _sms(s)
    if low.startswith(("mailto:", "matmsg:")):
        return _mail(s)
    if scheme in ("tel", "callto"):
        return Action("call", raw, {"number": s.split(":", 1)[1].strip()})
    if low.startswith("begin:vcard"):
        return _vcard(s)
    if low.startswith("mecard:"):
        return _mecard(s)
    if scheme in COINS:
        return _crypto(s)
    if scheme == "market":
        return Action("app_install", raw, {"source": "app_store", "url": s, "host": "market", "app_id": _q(urlsplit(s).query).get("id", "")})
    if scheme in ("itms-apps", "itms-appss"):
        return Action("app_install", raw, {"source": "app_store", "url": s, "host": "apple", "app_id": urlsplit(s).path.rstrip("/").split("/")[-1]})
    if scheme == "intent":
        return Action("other", raw, {"type": "android_intent"})
    if low.startswith("geo:"):
        return Action("other", raw, {"type": "location"})
    if low.startswith(("begin:vevent", "begin:vcalendar")):
        return Action("other", raw, {"type": "calendar"})
    if s.startswith("000201") and (emv := _emv(s)):
        return emv
    for coin, rx in BARE_CRYPTO:
        if rx.match(s):
            return Action("crypto", raw, {"coin": coin, "address": s, "amount": "", "label": ""})
    if " " not in s and DOMAIN.match(s):
        return _web(raw, "https://" + s)  # bare 'www.shop.com/x': phones open it as a website
    if re.match(r"^[a-z][a-z0-9+.-]{1,20}:", low):
        return Action("other", raw, {"type": "app_link", "scheme": scheme})
    return Action("text", raw, {})
