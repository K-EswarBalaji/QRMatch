"""Rules for codes that don't open a website: payment, Wi-Fi, app install, message, call, contact, crypto.

check_code(raw, org, says) compares what the code DOES with what the poster CLAIMS (org = who it says it is,
says = the words around the code) and returns web.Findings. No internet needed, except to check an app
(its Play Store page, or the website an app file comes from). Websites go to web.check_website.
"""
import html
import json
import re
from difflib import SequenceMatcher
from pathlib import Path

import requests

from saydo.actions import classify
from saydo.web import BRANDS, GENERIC, Finding, check_website, lookup, site, verdict  # noqa: F401  (verdict re-exported)

HOME_CC = "91"  # the user's country calling code: numbers from elsewhere are unusual for local helplines

# Official Play Store app IDs. Final-set brands left out on purpose, as in web.BRANDS.
APPS = {
    "state bank of india": ["com.sbi.lotusintouch", "com.sbi.upi", "com.sbi.SBIFreedomPlus"],
    "hdfc bank": ["com.snapwork.hdfc", "com.hdfcbank.payzapp"],
    "amazon": ["in.amazon.mShop.android.shopping", "com.amazon.mShop.android.shopping"],
    "irctc": ["cris.org.in.prs.ima"], "airtel": ["com.myairtelapp"], "swiggy": ["in.swiggy.android"],
    "netflix": ["com.netflix.mediaclient"], "whatsapp": ["com.whatsapp"], "instagram": ["com.instagram.android"],
    "facebook": ["com.facebook.katana"], "phonepe": ["com.phonepe.app"],
}
RECEIVE = ["receive", "refund", "prize", "cashback", "credited", "you won", "you have won", "winner", "collect your",
           "claim your", "lucky draw", "get money", "money back"]
SECURE = ["secure", "encrypted", "protected", "private"]
CHARGE = ["charge", "per message", "per sms", "rs ", "₹", "cost", "paid", "premium"]
HELPLINE = ["customer care", "customer service", "helpline", "help line", "support", "official", "bank"]
SHOP_WORDS = GENERIC | {"store", "shop", "general", "mart", "stores", "and", "the", "pvt", "trust", "foundation"}
UPI_ID = re.compile(r"\b[a-z0-9.\-_]{2,256}@[a-z]{2,64}\b", re.I)
BTC_ETH = re.compile(r"\b(bc1[a-z0-9]{25,62}|[13][a-km-zA-HJ-NP-Z1-9]{25,34}|0x[0-9a-fA-F]{40})\b")


def words(s):
    return {w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if len(w) >= 3} - SHOP_WORDS


def same_name(a, b):
    """'Ramesh Kumar - Tea & Snacks' and 'Ramesh Kumar' name the same payee; 'Ravi General Store' and 'Fatima Shaikh' don't."""
    if words(a) & words(b):
        return True
    ca, cb = (re.sub(r"[^a-z0-9]", "", (x or "").lower()) for x in (a, b))  # OCR without spaces: 'GreenLeafCafe'
    return min(len(ca), len(cb)) >= 4 and (ca in cb or cb in ca)


def has(text, phrases):
    """Phrase search that ignores spaces, because OCR often drops them ('Collectyourrefund')."""
    t = re.sub(r"\s+", "", (text or "").lower())
    return any(re.sub(r"\s+", "", p) in t for p in phrases)


def digits(number):
    return re.sub(r"\D", "", number or "")


def phone_kind(number):
    """'tollfree', 'mobile' (home country), 'short' (4-6 digits), 'international' or 'local'."""
    n, d = (number or "").strip(), digits(number)
    if n.startswith("+") and not d.startswith(HOME_CC) or n.startswith("00") and not d[2:].startswith(HOME_CC):
        return "international"
    d = d.removeprefix(HOME_CC) if len(d) == 12 else d.lstrip("0")
    if d.startswith(("1800", "1860")):
        return "tollfree"
    if 4 <= len(d) <= 6:
        return "short"
    if len(d) == 10 and d[0] in "6789":
        return "mobile"
    return "local"


# ------------------------------------------------------------------ one function per kind
def payment(f, org, says):
    out, name, payee = [], f.get("name", ""), f.get("payee", "")
    if has(says, RECEIVE):
        out.append(Finding("stop", "pays_not_receives", "Scanning a payment code always SENDS money from you. It can't give you a refund, prize or cashback."))
    if any(re.match(r"https?://|www\.", x, re.I) for x in (payee, f.get("provider", ""))):
        out.append(Finding("stop", "link_inside_payment", "This payment code hides a web link where the payment provider or the shop's account should be."))
    if f.get("checksum_ok") is False:
        out.append(Finding("stop", "checksum_broken", "The payment code's built-in check number is wrong, so someone changed it by hand."))
    # OCR glues the label on: 'UPI ID: ravi@ybl' reads as 'UPIIDravi@ybl', which still names the same account
    printed = {m.lower() for m in UPI_ID.findall(says or "")}
    if printed and not printed & {label + payee.lower() for label in ("", "upiid", "upi", "id", "vpa")}:
        out.append(Finding("stop", "payee_differs_from_poster", f"The poster shows the UPI ID {sorted(printed)[0]}, but the code pays {payee}."))
    compact = lambda x: re.sub(r"[^a-z0-9]", "", (x or "").lower())
    # the payee's full name printed in the poster's own words is no mismatch (reader may have picked a slogan as org)
    if org and name and not same_name(org, name) and not (len(compact(name)) >= 8 and compact(name) in compact(says)):
        out.append(Finding("stop", "payee_not_claimed", f"The poster is for {org}, but the money goes to {name}."))
    local = payee.split("@")[0].lower()
    merchant = f.get("merchant_code") or re.match(r"(q\d{6,}|paytmqr|bharatpe|\d{8,})", local)
    if name and payee and not merchant and not (words(name) & words(re.sub(r"[^a-z]", " ", local)) or
                                                 any(w in local for w in words(name) if len(w) >= 4)):
        out.append(Finding("caution", "personal_account", f"The name says {name}, but {payee} looks like an ordinary personal account. Check the name your UPI app shows before paying."))
    amount = f.get("amount", "")
    if amount and amount.split(".")[0] not in re.findall(r"\d+", says.replace(",", "")):
        out.append(Finding("caution", "amount_prefilled", f"The code fills in Rs {amount}, an amount the poster doesn't show."))
    if f.get("is_mandate"):
        out.append(Finding("caution", "autopay_mandate", "This sets up repeated automatic payments, not a single payment."))
    return out


def wifi(f, org, says):
    out = []
    if f["security"] == "none":
        if has(says, SECURE):
            out.append(Finding("stop", "claims_secure_but_open", "The poster says the Wi-Fi is secure, but this network has no password."))
        else:
            out.append(Finding("caution", "open_network", f"'{f['ssid']}' has no password; anyone nearby could run a network with that name and watch what you do."))
        if org and not same_name(org, f["ssid"].replace("_", " ")):
            out.append(Finding("caution", "network_not_venue", f"The network name '{f['ssid']}' doesn't belong to {org}. Ask the staff for their network."))
    elif f["security"] == "WEP":
        out.append(Finding("caution", "weak_wifi", "This network uses WEP, an old kind of Wi-Fi lock that is easy to break."))
    return out


PLAY_CACHE = Path(__file__).resolve().parents[1] / "data" / "cache" / "play_store.json"


def play_store(app_id):
    """{'title', 'developer', 'installs'} from the app's public Play Store page, {} if there is no such app, None if unknown."""
    cache = json.loads(PLAY_CACHE.read_text(encoding="utf-8")) if PLAY_CACHE.exists() else {}
    if app_id not in cache:
        try:
            r = requests.get("https://play.google.com/store/apps/details", params={"id": app_id, "hl": "en", "gl": "IN"}, timeout=8)
            if r.status_code == 404:
                cache[app_id] = {}
            else:
                r.raise_for_status()
                title = re.search(r'<meta property="og:title" content="([^"]*)', r.text)
                dev = re.search(r'/store/apps/dev(?:eloper)?\?id=[^"]*"[^>]*><span>([^<]*)', r.text)
                n = re.search(r">([\d.,]+)([KMB]?)\+<", r.text)
                if not (title and dev):
                    return None
                cache[app_id] = {"title": html.unescape(title[1]).removesuffix(" - Apps on Google Play"), "developer": html.unescape(dev[1]),
                                 "installs": int(float(n[1].replace(",", "")) * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[n[2]]) if n else 0}
        except (requests.RequestException, ValueError):
            return None
        PLAY_CACHE.parent.mkdir(parents=True, exist_ok=True)
        PLAY_CACHE.write_text(json.dumps(cache, indent=0, sort_keys=True), encoding="utf-8")
    return cache[app_id]


def store_check(app_id, org):
    """For companies not in APPS. A fake can copy a name, but not millions of installs, so a name alone is never enough."""
    s = play_store(app_id)
    if s == {}:
        return Finding("caution", "app_not_in_store", f"The Play Store has no app called {app_id}, so this can't be {org}'s app.")
    if s:
        compact = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
        by_org, named = same_name(org, s["developer"]), compact(s["title"]).startswith(compact(org))
        named = named or len(compact(org)) >= 5 and compact(org) in compact(app_id)  # com.olacabs.customer
        if by_org and s["installs"] >= 1_000_000 or named and s["installs"] >= 10_000_000:
            return Finding("ok", "app_confirmed", f"The Play Store lists it as '{s['title']}' by {s['developer']}, with {s['installs']:,}+ installs.")
        return Finding("caution", "app_unconfirmed", f"The Play Store lists this app as '{s['title']}' by {s['developer']}. QRMatch couldn't confirm that it is {org}'s app.")
    return Finding("caution", "app_unconfirmed", f"QRMatch couldn't confirm that {app_id} is {org}'s app; check the developer's name in the store.")


def app(f, org, says):
    if f.get("source") == "direct_file":
        out = [Finding("stop", "apk_outside_store", "This downloads an app file from outside the app store; fake banking apps spread this way.")]
        if org:
            out += [x for x in check_website(f["url"], org, lookups=False) if x.level == "stop"]
        return out
    app_id = f.get("app_id", "")
    official = lookup(APPS, org)
    if official:
        return [] if app_id in official else [Finding("stop", "app_not_brand", f"{app_id} is not {org}'s official app.")]
    if org:
        return [store_check(app_id, org)]
    return []


def message(f, org, says):
    if f.get("channel") != "sms":
        return []
    k = phone_kind(f.get("number"))
    if k == "short":
        if has(says, CHARGE):
            return [Finding("caution", "paid_message", f"This texts the short number {f['number']}, which is charged; the poster states the price.")]
        return [Finding("stop", "paid_message_not_disclosed", f"This texts the short number {f['number']}, which is usually charged, and the poster doesn't say so.")]
    if k == "international":
        return [Finding("caution", "international_sms", f"This texts the international number {f['number']}, which may be costly.")]
    return []


def call(f, org, says):
    k = phone_kind(f.get("number"))
    if k == "international":
        level = "stop" if org and (lookup(BRANDS, org) or lookup(APPS, org) or has(says, HELPLINE)) else "caution"
        return [Finding(level, "international_number", f"A local helpline would not use the international number {f['number']}.")]
    return []


def contact(f, org, says):
    label = " ".join([f.get("name", ""), f.get("org", "")])
    mobiles = [p for p in f.get("phones", []) if phone_kind(p) in ("mobile", "international")]
    brandish = has(label, HELPLINE) or any(has(label, [b]) for b in BRANDS)
    if brandish and mobiles:
        return [Finding("stop", "brand_name_on_personal_number", f"This saves the ordinary number {mobiles[0]} as '{f.get('name')}', so later calls from it would look official.")]
    return []


def crypto(f, org, says):
    # OCR drops spaces and reads l as / or |, so words run into the wallet; search the address itself
    text = re.sub(r"\s+", "", says or "").replace("/", "l").replace("|", "l")
    printed = set(re.findall(BTC_ETH.pattern.replace(r"\b", ""), text))
    addr, n = f.get("address", ""), len(f.get("address", ""))
    # OCR misreads a letter or two of a long wallet and mixes up look-alikes (0/o, 1/l/i, 9/g); a swapped wallet differs almost everywhere
    fold = lambda x: x.lower().translate(str.maketrans("oliqgce", "0119900"))
    found = n and any(SequenceMatcher(None, fold(addr), fold(text[i:i + n])).ratio() > 0.9 for i in range(max(1, len(text) - n + 1)))
    # the end of a long wallet can be cut off by the poster's edge or the photo; 25+ matching characters can't be faked
    found = found or any(len(p) < n and SequenceMatcher(None, addr[:len(p)].lower(), p.lower()).ratio() > 0.9 for p in printed)
    if printed and not found:
        return [Finding("stop", "wallet_differs_from_poster", "The wallet in the code is different from the one printed on the poster.")]
    if not printed and not found:
        return [Finding("caution", "crypto_unverified", "Crypto payments can't be undone, and the poster shows no wallet to compare with.")]
    return []


def text(a, org, says):
    """Plain text is harmless, but a long scrambled string can't be called Safe: old Paytm codes, tickets and passes look like this."""
    raw = re.sub(r"\s", "", a.get("text", ""))
    if len(raw) >= 40 and re.fullmatch(r"[A-Za-z0-9+/=_-]+", raw) and all(re.search(c, raw) for c in ("[a-z]", "[A-Z]", "[0-9]")):
        return [Finding("unknown", "scrambled", "This code is scrambled, so only the app it was made for can read it. "
                        "Open it only inside that app, and check the name and amount it shows before you pay.")]
    return []


RULES = {"text": text, "payment": payment, "wifi": wifi, "app_install": app, "message": message, "call": call, "contact": contact, "crypto": crypto}


def check_code(raw, org=None, says=""):
    a = classify(raw)
    if a.kind == "website":
        return check_website(raw, org)
    rule = RULES.get(a.kind)
    return rule(a.fields | {"text": a.raw}, org, says or "") if rule else []
