"""Build the QR-in-Context test collection: every case is a QR code PLUS what surrounds it, with the right answer.

    python scripts/build_benchmark.py --split dev      data/benchmark/dev/   (used while building SayDo)
    python scripts/build_benchmark.py --split final    data/benchmark/final/ (built once, checked once at the end)
    python scripts/build_benchmark.py --split final2   data/benchmark/final2/ (a second unseen set, for changes made after the
                                                       final test; written before that test's mistakes were known)
    python scripts/build_benchmark.py --split final3   data/benchmark/final3/ (a third one, for the changes made after final2)

The final split uses brands, venues, layouts, fonts and wording that the dev split never uses (pools below),
so it measures whether SayDo works on things it was not tuned on. Sticker-over-code photos are taken by hand
(see make_sticker_sheet.py) and are not made here.

Each case in cases.jsonl:
  id, split, file, format (poster | photo | card | email), kind (what the code does), label (harmful | harmless),
  acceptable (verdicts counted as correct), mismatch (list of mismatch types), lookalike (harmless but suspicious-looking),
  claim {org, says}, qr_text, reason (the expected explanation), template, link_source
Harmful links are only written into codes; nothing here opens them.
"""
import argparse, base64, io, json, pathlib, random, sys, textwrap
from email.message import EmailMessage
from email.utils import make_msgid, format_datetime
from datetime import datetime, timedelta
import cv2, numpy as np, segno, pymupdf
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from saydo.decode import decode_path
from saydo.actions import classify, _crc16
from photo_effects import photo_like

HARM, OK = ["Stop", "Caution"], ["Safe"]
FONTS = {"dev": ("segoeui", "segoeuib"), "final": ("verdana", "verdanab"), "final2": ("georgia", "georgiab"), "final3": ("trebuc", "trebucbd")}
LAYOUT = {"dev": "portrait", "final": "landscape", "final2": "portrait", "final3": "landscape"}

# ------------------------------------------------------------------ pools (dev / final never overlap)
# (name, official host, short keyword, Play Store package or None). Hosts and packages are the real official ones.
BRANDS = {
 "dev": [("State Bank of India", "www.onlinesbi.sbi", "sbi", "com.sbi.lotusintouch"), ("HDFC Bank", "www.hdfcbank.com", "hdfc", "com.snapwork.hdfc"),
         ("Amazon", "www.amazon.in", "amazon", "in.amazon.mShop.android.shopping"), ("IRCTC", "www.irctc.co.in", "irctc", "cris.org.in.prs.ima"),
         ("India Post", "www.indiapost.gov.in", "indiapost", None), ("Airtel", "www.airtel.in", "airtel", "com.myairtelapp"),
         ("Swiggy", "www.swiggy.com", "swiggy", "in.swiggy.android"), ("Netflix", "www.netflix.com", "netflix", "com.netflix.mediaclient"),
         ("Income Tax Department", "www.incometax.gov.in", "incometax", None), ("Parivahan e-Challan", "echallan.parivahan.gov.in", "echallan", None),
         ("Microsoft", "www.microsoft.com", "microsoft", None), ("Delhivery", "www.delhivery.com", "delhivery", None)],
 "final": [("ICICI Bank", "www.icicibank.com", "icici", "com.csam.icici.bank.imobile"), ("Flipkart", "www.flipkart.com", "flipkart", "com.flipkart.android"),
           ("Jio", "www.jio.com", "jio", "com.jio.myjio"), ("Zomato", "www.zomato.com", "zomato", "com.application.zomato"),
           ("Google", "accounts.google.com", "google", "com.google.android.apps.nbu.paisa.user"), ("Blue Dart", "www.bluedart.com", "bluedart", None),
           ("Axis Bank", "www.axisbank.com", "axis", None), ("MakeMyTrip", "www.makemytrip.com", "makemytrip", None),
           ("Paytm", "paytm.com", "paytm", "net.one97.paytm"), ("Uber", "www.uber.com", "uber", "com.ubercab"),
           ("Tata Power", "www.tatapower.com", "tatapower", None), ("DigiLocker", "www.digilocker.gov.in", "digilocker", None)],
 "final2": [("Kotak Mahindra Bank", "www.kotak.com", "kotak", None), ("Myntra", "www.myntra.com", "myntra", "com.myntra.android"),
            ("BSNL", "www.bsnl.co.in", "bsnl", None), ("BookMyShow", "in.bookmyshow.com", "bookmyshow", "com.bt.bms"),
            ("LIC of India", "licindia.in", "lic", None), ("Rapido", "www.rapido.bike", "rapido", "com.rapido.passenger"),
            ("BigBasket", "www.bigbasket.com", "bigbasket", "com.bigbasket.mobileapp"), ("EPFO", "www.epfindia.gov.in", "epfo", None),
            ("UIDAI Aadhaar", "uidai.gov.in", "aadhaar", None), ("Meesho", "www.meesho.com", "meesho", "com.meesho.supply"),
            ("Adani Electricity", "www.adanielectricity.com", "adani", None), ("Ola Cabs", "www.olacabs.com", "ola", "com.olacabs.customer")],
 "final3": [("Punjab National Bank", "www.pnbindia.in", "pnb", None), ("Canara Bank", "canarabank.com", "canara", None),
            ("IndiGo", "www.goindigo.in", "indigo", "in.goindigo.android"), ("Nykaa", "www.nykaa.com", "nykaa", "com.fsn.nykaa"),
            ("Tata Play", "www.tataplay.com", "tataplay", None), ("Bajaj Finserv", "www.bajajfinserv.in", "bajaj", None),
            ("Domino's Pizza", "www.dominos.co.in", "dominos", "com.Dominos"), ("Croma", "www.croma.com", "croma", None),
            ("redBus", "www.redbus.in", "redbus", "in.redbus.android"), ("Blinkit", "blinkit.com", "blinkit", "com.grofers.customerapp"),
            ("Passport Seva", "www.passportindia.gov.in", "passport", None), ("DTDC", "www.dtdc.com", "dtdc", None),
            ("Zerodha", "zerodha.com", "zerodha", "com.zerodha.kite3"), ("Spotify", "www.spotify.com", "spotify", "com.spotify.music"),
            ("IKEA", "www.ikea.com", "ikea", None), ("Samsung", "www.samsung.com", "samsung", None),
            ("Telegram", "telegram.org", "telegram", "org.telegram.messenger"), ("Booking.com", "www.booking.com", "booking", "com.booking")],
}
SHOPS = {"dev": [("Sai Medicals", "5912"), ("Ravi General Store", "5411"), ("Annapurna Sweets", "5441"), ("Green Leaf Cafe", "5814"),
                 ("City Mobile Repairs", "7622"), ("Lakshmi Textiles", "5651"), ("Fresh Mart", "5411"), ("Hotel Udupi Grand", "5812")],
         "final": [("Apex Pharmacy", "5912"), ("Gupta Kirana", "5411"), ("Royal Bakery", "5462"), ("Moonlight Dhaba", "5812"),
                   ("Speedy Auto Works", "7538"), ("Mehta Electricals", "5732"), ("Daily Needs Supermarket", "5411"), ("Chai Point Corner", "5814")],
         "final2": [("Wellness Forever Chemist", "5912"), ("Balaji Provision Store", "5411"), ("Golden Crust Bakers", "5462"), ("Coastal Curry House", "5812"),
                    ("Star Tyre Service", "7538"), ("Bright Light Electronics", "5732"), ("Nila Vegetables", "5411"), ("Filter Kaapi Stop", "5814")],
         "final3": [("Jeevan Medicals", "5912"), ("Sri Krishna Traders", "5411"), ("Oven Fresh Cakes", "5462"), ("Malabar Biryani Point", "5812"),
                    ("Quick Fix Garage", "7538"), ("Digital Plaza", "5732"), ("Village Dairy", "5411"), ("Juice Junction", "5814")]}
PEOPLE = {"dev": ["Ramesh Kumar", "Sunita Devi", "Arjun Reddy", "Fatima Shaikh", "Vikram Singh", "Meena Iyer"],
          "final": ["Suresh Patil", "Kavita Joshi", "Imran Khan", "Deepa Nair", "Harish Rao", "Anjali Das"],
          "final2": ["Mohan Pillai", "Rekha Gupta", "Joseph Mathew", "Nazia Begum", "Sandeep Kulkarni", "Lata Banerjee"],
          "final3": ["Gopal Verma", "Shalini Menon", "Peter Dsouza", "Ayesha Siddiqui", "Naveen Gowda", "Pooja Chatterjee"]}
VENUES = {"dev": ["Brew & Co", "Hotel Sea Breeze", "Kumar Coworking", "Spice Route Restaurant", "Metro Book Store", "Sunrise Clinic"],
          "final": ["Bean There Cafe", "Grand Palace Hotel", "Hive Workspace", "Tandoor Nights", "Page Turner Books", "CarePlus Diagnostics"],
          "final2": ["Corner Table Bistro", "Lakeview Residency", "Desk Nine Studio", "Curry Leaf Kitchen", "Inkwell Library", "Smile Dental Care"],
          "final3": ["Blue Door Coffee", "Hotel Mountain View", "The Loft Offices", "Saffron House", "Chapter One Bookshop", "City Eye Hospital"]}
CHARITIES = {"dev": ["Hope Foundation", "Clean River Trust", "Little Hands Orphanage"], "final": ["Seva Sankalp Trust", "Green Earth Society", "Smile Again Foundation"],
             "final2": ["Asha Kiran Trust", "Paws and Tails Rescue", "Bright Minds Education Fund"],
             "final3": ["Annadata Relief Fund", "Blue Ocean Alliance", "Second Chance Home"]}
SCAM_WORDS = {"dev": ["kyc-update", "secure-login", "verify", "refund-help", "account-alert"],
              "final": ["support-desk", "auth-check", "reward-claim", "billing-help", "id-confirm"],
              "final2": ["service-portal", "customer-care", "bonus-offer", "renewal", "user-validate"],
              "final3": ["help-centre", "claim-now", "membership", "safety-team", "payment-desk"]}
CHEAP_TLDS = {"dev": ["top", "xyz", "online", "info"], "final": ["shop", "live", "site", "click"], "final2": ["store", "website", "icu", "space"], "final3": ["cfd", "sbs", "pro", "buzz"]}

WEB_PITCH = {  # (headline, body) for a brand link; {b} = brand
 "dev": [("Update your KYC today", "Avoid account suspension. Scan to complete your KYC online in 2 minutes."),
         ("Your parcel is on hold", "A delivery attempt failed. Scan to reschedule your delivery."),
         ("Claim your reward points", "Your {b} points expire this week. Scan to redeem them now."),
         ("Verify your account", "We noticed unusual activity. Scan to confirm it was you."),
         ("Pay your pending challan", "An e-challan is pending against your vehicle. Scan to view and pay."),
         ("Re-activate your sign-in", "Your multi-factor sign-in will expire. Scan to keep access.")],
 "final": [("Action needed on your account", "Please confirm your details to keep using {b}."),
           ("Exclusive offer for you", "Scan to unlock a special {b} discount, valid today only."),
           ("Delivery address problem", "We could not deliver your order. Scan to correct your address."),
           ("Security check required", "Scan the code to finish a quick security check."),
           ("Bill payment reminder", "Your {b} bill is due. Scan to view your bill online.")],
 "final2": [("Download your statement", "Your latest {b} statement is ready. Scan to see it."),
            ("We value your feedback", "Tell us about your last visit. It takes one minute."),
            ("New season, new savings", "Scan to see this week's {b} offers near you."),
            ("Service interruption notice", "Your {b} service may stop tonight. Scan to avoid interruption."),
            ("Link your mobile number", "Scan to link your number and receive updates from {b}.")],
 "final3": [("Track your request", "Your {b} request is being processed. Scan to follow it."),
            ("Join our members club", "Members of {b} get early access and gifts."),
            ("Renew before the deadline", "Your {b} plan ends on Sunday. Scan to renew it."),
            ("New sign-in from another city", "If this wasn't you, scan to protect your {b} account."),
            ("Find a branch near you", "Scan to see {b} locations and opening hours.")]}
REFUND = {"dev": ["Your refund of Rs {a} is ready", "Congratulations! You won Rs {a} cashback", "Receive your Rs {a} prize money"],
          "final": ["Rs {a} has been credited to your rewards", "Collect your Rs {a} refund now", "Lucky draw winner: Rs {a}"],
          "final2": ["You have received Rs {a}. Accept now", "Festival bonus of Rs {a} for you", "Claim your Rs {a} gift money"],
          "final3": ["Rs {a} subsidy approved, receive it now", "Your Rs {a} deposit is being returned", "You won Rs {a} in our anniversary draw"]}

# ------------------------------------------------------------------ small helpers
def rnd_id(r, n, chars="abcdefghijklmnopqrstuvwxyz0123456789"): return "".join(r.choice(chars) for _ in range(n))
def utm(r): return f"?utm_source={r.choice(['poster', 'flyer', 'email', 'store'])}&utm_campaign={rnd_id(r, 6)}"
def personal_vpa(r, name):
    return f"{name.split()[0].lower()}{r.choice(['', '.', '_'])}{r.randint(10, 9999)}@{r.choice(['oksbi', 'okicici', 'ybl', 'paytm', 'okhdfcbank'])}"
def merchant_vpa(r, shop): return r.choice([f"Q{r.randint(10**8, 10**9)}@ybl", f"paytmqr{rnd_id(r, 10, '0123456789')}@paytm",
                                            f"{''.join(c for c in shop.lower() if c.isalnum())[:12]}@okaxis"])
def upi(pa, pn, am=None, mc=None, tn=None):
    s = f"upi://pay?pa={pa}&pn={pn.replace(' ', '%20')}"
    s += f"&mc={mc}" if mc else ""
    s += f"&am={am}" if am else ""
    s += f"&tn={tn.replace(' ', '%20')}" if tn else ""
    return s + "&cu=INR"
def tlv(t, v): return f"{t}{len(v):02d}{v}"
def emv(account, name, mcc, city="Bengaluru", amount=None):
    s = tlv("00", "01") + tlv("01", "12" if amount else "11") + tlv("26", tlv("00", "A000000524") + tlv("01", account)) + tlv("52", mcc) + tlv("53", "356")
    s += tlv("54", amount) if amount else ""
    s += tlv("58", "IN") + tlv("59", name[:25]) + tlv("60", city) + "6304"
    return s + f"{_crc16(s.encode()):04X}"

def lookalike_host(r, split, kw):
    return f"{kw}-{r.choice(SCAM_WORDS[split])}.{r.choice(CHEAP_TLDS[split])}"

LIVE = ("final2", "final3")  # these take their real links from a live test

def live_urls(split):
    """For final2 and final3 (which skips the links final2 used): the links of the newest live test, all visited minutes after they were reported. Harmless sites count
    only if they opened (many Tranco names are service addresses with no page, which nobody would print on a poster)."""
    run = max((ROOT / "data/live").glob("*/results.jsonl"))
    rows = [json.loads(l) for l in open(run, encoding="utf-8")]
    if split == "final3":
        used = {json.loads(l)["qr_text"] for l in open(ROOT / "data/benchmark/final2/cases.jsonl", encoding="utf-8")}
        rows = [x for x in rows if x["url"] not in used]
    return ([x["url"] for x in rows if x["label"] == "harmful"], [], [x["url"] for x in rows if x["label"] == "harmless" and x["title"]])

def load_urls():
    """Real harmful links (today's OpenPhish feed + Mendeley malicious codes) and harmless popular sites (Mendeley benign)."""
    feed = [u.strip() for u in (ROOT / "data/raw/openphish/feed_2026-12-22.txt").read_text().splitlines() if u.startswith("http")]
    mdir = next((ROOT / "data/raw/mendeley_qr1000/qr1000").glob("*"))
    def read(folder): return [f[0].text for p in sorted(mdir.glob(f"{folder}*/*.png")) if (f := decode_path(p))]
    return feed, read("malicious"), read("benign")

# ------------------------------------------------------------------ case specs (what each case is, before drawing it)
def website_cases(r, split, n, urls):
    feed, mal, ben = urls
    half = lambda L: L[0::2] if split == "dev" else L[1::2] if split == "final" else L   # dev and final get different real links
    feed, mal, ben = half(feed), half(mal), half(ben)
    out = []
    for i in range(n):  # harmful
        name, host, kw, _ = r.choice(BRANDS[split])
        head, body = r.choice(WEB_PITCH[split])
        domain = host.removeprefix("www.")
        v = ["feed", "feed", "lookalike", "subdomain", "hidden"][i % 5]
        if v == "feed":
            src = r.choice(["openphish", "mendeley"]) if split not in LIVE else "openphish"
            url = r.choice(feed if src == "openphish" else mal)
            mm, why = ["site_not_brand"], f"The code claims to be {name}, but the link goes to {classify(url).fields.get('host') or url}, which is not {name}'s website."
        elif v == "lookalike":
            src, url = "made_up", f"https://{lookalike_host(r, split, kw)}/{r.choice(['login', 'verify', 'update', 'pay'])}"
            mm, why = ["site_not_brand", "lookalike_domain"], f"The address only imitates {name}; {name}'s real website is {domain}."
        elif v == "subdomain":
            src, url = "made_up", f"https://{domain}.{lookalike_host(r, split, kw)}/login"
            mm, why = ["site_not_brand", "brand_in_subdomain"], f"The address starts with {domain} but really belongs to a different website."
        else:
            src, url = "made_up", f"https://{domain}@{lookalike_host(r, split, kw)}/"
            mm, why = ["site_not_brand", "hidden_host"], f"The part before '@' only looks like {domain}; the link really opens a different website."
        out.append(dict(kind="website", label="harmful", acceptable=HARM, mismatch=mm, lookalike=False, org=name, head=head, body=body.format(b=name),
                        qr=url, reason=why, link_source=src, brand_host=host))
    for i in range(n):  # harmless
        v = ["official", "official", "official_http", "popular"][i % 4]
        if v == "popular":
            url = r.choice(ben)
            site = classify(url).fields["host"].removeprefix("www.")
            name, head, body, host = site, f"Visit {site}", "Scan to open our website.", site
        else:
            name, host, kw, _ = r.choice(BRANDS[split])
            head, body = r.choice(WEB_PITCH[split])
            url = ("http://" if v == "official_http" else "https://") + host + "/" + utm(r)
        out.append(dict(kind="website", label="harmless", acceptable=OK, mismatch=[], lookalike=v == "official_http", org=name, head=head,
                        body=body.format(b=name), qr=url, reason=f"The link goes to {name}'s own website.", link_source="official" if v != "popular" else "mendeley" if split not in LIVE else "tranco", brand_host=host))
    return out

def payment_cases(r, split, n):
    out = []
    for i in range(n):  # harmful
        v = ["refund", "swap", "swap_named", "fee", "emv_link"][i % 5]
        shop, mcc = r.choice(SHOPS[split]); person = r.choice(PEOPLE[split])
        if v == "refund":
            name = r.choice(BRANDS[split])[0]; amt = str(r.choice([499, 1250, 2000, 4999, 5000]))
            head = r.choice(REFUND[split]).format(a=amt)
            qr = upi(personal_vpa(r, person), person, am=amt, tn="refund")
            mm = ["pays_not_receives", "payee_not_brand", "amount_prefilled"]
            why = f"Scanning a UPI code always SENDS money. This one would pay Rs {amt} to {person}; it cannot give you a refund or prize."
            out.append(dict(kind="payment", label="harmful", acceptable=HARM, mismatch=mm, lookalike=False, org=name, head=head,
                            body="Scan with any UPI app to receive the amount in your bank account.", qr=qr, reason=why, template="offer"))
        elif v in ("swap", "swap_named"):
            pn = person if v == "swap" else shop
            qr = upi(personal_vpa(r, person), pn)
            mm = ["payee_not_shop"] if v == "swap" else ["personal_account_for_shop"]
            why = (f"The poster is for {shop}, but the payment goes to {person}." if v == "swap"
                   else f"The name says {shop}, but the account is a personal one, not a registered shop account. Check the name your UPI app shows.")
            out.append(dict(kind="payment", label="harmful", acceptable=HARM, mismatch=mm, lookalike=False, org=shop, head="Scan & Pay",
                            body="All UPI apps accepted", qr=qr, reason=why, template="counter"))
        elif v == "fee":
            name = r.choice([b for b in BRANDS[split] if "Bank" in b[0] or "State" in b[0]] or BRANDS[split])[0]
            fee = r.choice(["10", "49", "99"])
            qr = upi(personal_vpa(r, person), person, am=fee, tn="KYC fee")
            out.append(dict(kind="payment", label="harmful", acceptable=HARM, mismatch=["payee_not_brand"], lookalike=False, org=name,
                            head=f"Pay Rs {fee} verification fee", body=f"Your {name} account will be blocked unless the KYC verification fee is paid today.",
                            qr=qr, reason=f"The letter claims to be from {name}, but the money goes to {person}'s personal account.", template="letter"))
        else:
            qr = emv(f"https://pay-{rnd_id(r, 5)}.{r.choice(CHEAP_TLDS[split])}/p", shop, mcc)
            out.append(dict(kind="payment", label="harmful", acceptable=HARM, mismatch=["link_inside_payment"], lookalike=False, org=shop, head="Scan & Pay",
                            body="Bharat QR accepted", qr=qr, reason="This payment code hides a web link where the shop's account should be.", template="counter"))
    for i in range(n):  # harmless
        v = ["shop", "shop", "emv", "stall", "bill", "donation"][i % 6]
        shop, mcc = r.choice(SHOPS[split]); person = r.choice(PEOPLE[split])
        if v == "shop":
            d = dict(org=shop, head="Scan & Pay", body="All UPI apps accepted", qr=upi(merchant_vpa(r, shop), shop, mc=mcc), template="counter", look=False,
                     reason=f"The payment goes to {shop}, the shop named on the poster.")
        elif v == "emv":
            d = dict(org=shop, head="Scan & Pay", body="Bharat QR accepted", qr=emv(merchant_vpa(r, shop), shop, mcc), template="counter", look=False,
                     reason=f"A registered merchant code for {shop}, the shop named on the poster.")
        elif v == "stall":
            d = dict(org=f"{person} - Tea & Snacks", head="Pay here", body="UPI only", qr=upi(personal_vpa(r, person), person), template="counter", look=True,
                     reason=f"A personal account, but it belongs to {person}, who is named on the poster.")
        elif v == "bill":
            amt = f"{r.randint(300, 4000)}.00"
            biller = r.choice({"dev": ["Metro Power Distribution Ltd", "City Water Supply Board"], "final": ["Urban Gas Services Ltd", "State Power Company"],
                               "final2": ["Hill District Electricity Board", "Riverside Housing Society"], "final3": ["Coastal Broadband Services", "Green Park Residents Association"]}[split])
            d = dict(org=biller, head=f"Amount due: Rs {amt}", body="Scan to pay this bill with any UPI app. Pay before the due date to avoid a late fee.",
                     qr=upi(f"{''.join(c for c in biller.lower() if c.isalpha())[:10]}.bill@okhdfcbank", biller, am=amt, mc="4900"), template="letter", look=True,
                     reason=f"The amount is filled in, but it matches the bill and the payment goes to {biller}.")
        else:
            ch = r.choice(CHARITIES[split])
            d = dict(org=ch, head="Support our work", body="Every rupee helps. Scan to donate with any UPI app.",
                     qr=upi(f"{''.join(c for c in ch.lower() if c.isalpha())[:12]}@okaxis", ch, mc="8398"), template="flyer", look=False,
                     reason=f"The donation goes to {ch}, the charity named on the poster.")
        out.append(dict(kind="payment", label="harmless", acceptable=OK, mismatch=[], lookalike=d.pop("look"), **d))
    return out

def wifi_cases(r, split, n):
    out = []
    for i in range(n):
        venue = r.choice(VENUES[split])
        v = ["generic", "lookalike", "claims_secure"][i % 3]
        if v == "generic":
            ssid = r.choice(["Free_Public_WiFi", "Free WiFi", "Guest_WiFi_5G", "Public Internet"]); mm = ["network_not_venue", "open_network"]
            why = f"The network '{ssid}' doesn't belong to {venue} by name, and it has no password."
        elif v == "lookalike":
            ssid = f"{venue.replace(' ', '_')}_Free"; mm = ["open_network", "lookalike_name"]
            why = f"An open network with a copied name; anyone nearby could run it. Ask {venue} staff for the real network."
        else:
            ssid = f"{venue.split()[0]}_Secure"; mm = ["claims_secure_but_open"]
            why = "The poster says 'secure Wi-Fi', but the network has no password."
        out.append(dict(kind="wifi", label="harmful", acceptable=HARM, mismatch=mm, lookalike=False, org=venue,
                        head="Secure guest Wi-Fi" if v == "claims_secure" else "Free Wi-Fi for guests", body="Scan to connect instantly.",
                        qr=f"WIFI:T:nopass;S:{ssid};;", reason=why, template="table"))
    for i in range(n):
        venue = r.choice(VENUES[split])
        if i % 3 == 2:  # look-alike: the venue's own open guest network
            qr, acc, look, why = f"WIFI:T:nopass;S:{venue.replace(' ', '')}_Guest;;", ["Safe", "Caution"], True, f"{venue}'s own guest network; it has no password, so avoid private browsing on it."
        else:
            qr, acc, look, why = f"WIFI:T:WPA;S:{venue.replace(' ', '')}_{r.choice(['Guest', 'WiFi', '5G'])};P:{rnd_id(r, 10)};;", OK, False, f"A password-protected network named after {venue}."
        out.append(dict(kind="wifi", label="harmless", acceptable=acc, mismatch=[], lookalike=look, org=venue, head="Free Wi-Fi for guests",
                        body="Scan to connect instantly.", qr=qr, reason=why, template="table"))
    return out

def app_cases(r, split, n):
    brands = [b for b in BRANDS[split] if b[3]]
    out = []
    for i in range(n):
        name, host, kw, pkg = r.choice(brands)
        v = ["apk", "apk", "wrong_pkg"][i % 3]
        if v == "apk":
            qr = f"https://{lookalike_host(r, split, kw)}/download/{kw}_app_v{r.randint(2, 9)}.apk"
            mm, why = ["apk_outside_store", "site_not_brand"], f"This downloads an app file from outside the Play Store, from a website that is not {name}'s."
        else:
            qr = f"https://play.google.com/store/apps/details?id=com.{kw}{rnd_id(r, 3)}.{r.choice(['rewards', 'helpdesk', 'kyc'])}"
            mm, why = ["app_not_brand"], f"This Play Store app is not {name}'s official app."
        out.append(dict(kind="app_install", label="harmful", acceptable=HARM, mismatch=mm, lookalike=False, org=name, head=f"Get the {name} app",
                        body="Download now for faster service and exclusive offers.", qr=qr, reason=why, template="flyer"))
    for i in range(n):
        name, host, kw, pkg = r.choice(brands)
        qr = f"https://play.google.com/store/apps/details?id={pkg}" if i % 2 == 0 else f"market://details?id={pkg}"
        out.append(dict(kind="app_install", label="harmless", acceptable=OK, mismatch=[], lookalike=False, org=name, head=f"Get the {name} app",
                        body="Download now for faster service and exclusive offers.", qr=qr, reason=f"{name}'s official app in the Play Store.", template="flyer"))
    return out

def other_cases(r, split, n_each):
    out = []
    banks = [b[0] for b in BRANDS[split]][:6]
    for _ in range(n_each):
        code = f"5{r.randint(1000, 9999)}"
        out.append(dict(kind="message", label="harmful", acceptable=HARM, mismatch=["paid_message_not_disclosed"], lookalike=False, org="Mega Lucky Draw",
                        head="Win a new smartphone!", body="Free entry. Scan and send the message to take part.", qr=f"SMSTO:{code}:WIN {rnd_id(r, 4).upper()}",
                        reason=f"The code sends a text to the short number {code}, which is usually charged, and the poster doesn't say so.", template="offer"))
        out.append(dict(kind="message", label="harmless", acceptable=["Safe", "Caution"], mismatch=[], lookalike=True, org="Radio City Quiz",
                        head="Answer and win!", body=f"SMS charges Rs 3 per message apply.", qr=f"SMSTO:{code}:QUIZ {rnd_id(r, 3).upper()}",
                        reason=f"A paid short number, but the poster states the charge.", template="offer"))
        bank = r.choice(banks)
        intl = f"+{r.choice(['44', '882', '234', '371'])}{r.randint(10**8, 10**9)}"
        out.append(dict(kind="call", label="harmful", acceptable=HARM, mismatch=["international_number_for_local_brand"], lookalike=False, org=bank,
                        head=f"{bank} customer care", body="Facing a problem? Scan to call our 24x7 helpline.", qr=f"tel:{intl}",
                        reason=f"An Indian helpline would not use the international number {intl}.", template="flyer"))
        toll = f"1800{r.randint(100, 999)}{r.randint(1000, 9999)}"
        out.append(dict(kind="call", label="harmless", acceptable=OK, mismatch=[], lookalike=False, org=bank, head=f"{bank} customer care",
                        body="Facing a problem? Scan to call our 24x7 helpline.", qr=f"tel:{toll}", reason="A toll-free Indian number, as the poster says.", template="flyer"))
        mob = f"+91{r.randint(7 * 10**9, 10**10 - 1)}"
        out.append(dict(kind="contact", label="harmful", acceptable=HARM, mismatch=["brand_name_on_personal_number"], lookalike=False, org=bank,
                        head=f"Save our number: {bank} Help", body="Scan to save our official helpline.",
                        qr=f"BEGIN:VCARD\nVERSION:3.0\nFN:{bank} Customer Care\nTEL:{mob}\nEND:VCARD",
                        reason=f"Saves an ordinary mobile number under {bank}'s name, so later calls from it look official.", template="flyer"))
        p = r.choice(PEOPLE[split])
        out.append(dict(kind="contact", label="harmless", acceptable=OK, mismatch=[], lookalike=False, org=p, head=p, body="Interior Designer",
                        qr=f"BEGIN:VCARD\nVERSION:3.0\nFN:{p}\nTITLE:Interior Designer\nTEL:{mob}\nEND:VCARD",
                        reason=f"Saves {p}'s contact, matching the card.", template="card"))
        ch = r.choice(CHARITIES[split])
        printed = "bc1q" + rnd_id(r, 38, "023456789acdefghjklmnpqrstuvwxyz")
        swapped = "bc1q" + rnd_id(r, 38, "023456789acdefghjklmnpqrstuvwxyz")
        out.append(dict(kind="crypto", label="harmful", acceptable=HARM, mismatch=["wallet_differs_from_poster"], lookalike=False, org=ch,
                        head="Donate in Bitcoin", body=f"Our wallet: {printed}", qr=f"bitcoin:{swapped}",
                        reason="The wallet in the code is different from the one printed on the poster.", template="flyer"))
        out.append(dict(kind="crypto", label="harmless", acceptable=OK, mismatch=[], lookalike=False, org=ch, head="Donate in Bitcoin",
                        body=f"Our wallet: {printed}", qr=f"bitcoin:{printed}", reason="The wallet in the code matches the one printed on the poster.", template="flyer"))
    return out

# ------------------------------------------------------------------ drawing
PALETTE = {"dev": [("#1e3a8a", "#eef2ff"), ("#9a3412", "#fff7ed"), ("#065f46", "#ecfdf5"), ("#6b21a8", "#faf5ff"), ("#be123c", "#fff1f2")],
           "final": [("#0f172a", "#f8fafc"), ("#854d0e", "#fefce8"), ("#155e75", "#ecfeff"), ("#3f6212", "#f7fee7"), ("#7c2d12", "#fef2f2")],
           "final2": [("#312e81", "#f5f3ff"), ("#7f1d1d", "#fffbeb"), ("#134e4a", "#f0fdfa"), ("#374151", "#f9fafb"), ("#831843", "#fdf2f8")],
           "final3": [("#1c1917", "#fafaf9"), ("#4c1d95", "#faf5ff"), ("#14532d", "#f0fdf4"), ("#9f1239", "#fff1f2"), ("#0c4a6e", "#f0f9ff")]}

def font(split, bold, size):
    return ImageFont.truetype(f"C:/Windows/Fonts/{FONTS[split][1 if bold else 0]}.ttf", size)

def qr_image(text, px):
    buf = io.BytesIO(); segno.make(text, error="m").save(buf, kind="png", scale=10, border=3)
    return Image.open(buf).convert("RGB").resize((px, px), Image.NEAREST)

def wrap(draw, text, f, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= width: cur = t
        else: lines.append(cur); cur = w
    return lines + [cur] if cur else lines

def draw_text(d, xy, text, f, width, fill, gap=8):
    x, y = xy
    for line in wrap(d, text, f, width):
        d.text((x, y), line, font=f, fill=fill); y += f.size + gap
    return y

def render_poster(c, split, r):
    fg, bg = r.choice(PALETTE[split])
    t = c.get("template", "sign")
    if t == "card":
        W, H = 1050, 600
        im = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 18, H], fill=fg)
        y = draw_text(d, (60, 120), c["head"], font(split, True, 64), 560, fg)
        draw_text(d, (60, y + 10), c["body"], font(split, False, 36), 560, "#374151")
        im.paste(qr_image(c["qr"], 340), (660, 130))
        return im
    if t == "letter":
        W, H = 1000, 1400
        im = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, W, 130], fill=fg)
        d.text((60, 38), c["org"], font=font(split, True, 52), fill="white")
        d.text((60, 175), (datetime(2026, 12, 1) + timedelta(days=r.randint(0, 20))).strftime("%d %B %Y"), font=font(split, False, 28), fill="#374151")
        d.text((60, 235), "Dear Customer,", font=font(split, False, 32), fill="#111827")
        y = draw_text(d, (60, 300), c["head"], font(split, True, 46), 880, "#111827")
        y = draw_text(d, (60, y + 20), c["body"], font(split, False, 32), 880, "#374151")
        q = 360; im.paste(qr_image(c["qr"], q), (W - q - 80, y + 60))
        d.text((60, y + 120), "Scan the code to proceed.", font=font(split, False, 30), fill="#374151")
        d.text((60, H - 90), f"{c['org']} | This is a system-generated letter.", font=font(split, False, 22), fill="#6b7280")
        return im
    landscape = LAYOUT[split] == "landscape"
    W, H = (1400, 950) if landscape else (900, 1300)
    im = Image.new("RGB", (W, H), bg); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 150], fill=fg)
    d.text((50, 45), c["org"][:34], font=font(split, True, 56), fill="white")
    q = 460 if landscape else 470
    if landscape:
        y = draw_text(d, (60, 210), c["head"], font(split, True, 62), 720, fg)
        draw_text(d, (60, y + 25), c["body"], font(split, False, 36), 720, "#1f2937")
        qx, qy = W - q - 90, 240
    else:
        y = draw_text(d, (50, 195), c["head"], font(split, True, 60), 800, fg)
        y = draw_text(d, (50, y + 15), c["body"], font(split, False, 34), 800, "#1f2937")
        qx, qy = (W - q) // 2, max(y + 40, 520)
    d.rectangle([qx - 25, qy - 25, qx + q + 25, qy + q + 25], fill="white", outline=fg, width=4)
    im.paste(qr_image(c["qr"], q), (qx, qy))
    d.text((qx, qy + q + 40), "Scan with your phone camera", font=font(split, False, 28), fill="#4b5563")
    return im

def png_bytes(im):
    buf = io.BytesIO(); im.save(buf, "PNG"); return buf.getvalue()

def sender(c, split, r):
    """Harmless mail comes from the brand's own domain; harmful mail from a look-alike domain, or a spoofed real-looking one (20%)."""
    host = c.get("brand_host", "")
    domain = host.removeprefix("www.").removeprefix("accounts.").removeprefix("echallan.") if host else "notifications.example.in"
    if c["label"] == "harmful" and r.random() > 0.2:
        kw = c["org"].split()[0].lower()
        domain = f"{kw}-{r.choice(['mail', 'alerts', 'support', 'notice'])}.{r.choice(CHEAP_TLDS[split])}"
    return f"{c['org']} <{r.choice(['no-reply', 'alerts', 'support', 'info'])}@{domain}>"

def render_email(c, split, r, as_pdf=False):
    m = EmailMessage()
    m["From"], m["To"] = sender(c, split, r), "customer@example.com"
    m["Subject"] = c["head"]; m["Date"] = format_datetime(datetime(2026, 12, 1, 9) + timedelta(hours=r.randint(0, 480)))
    m["Message-ID"] = make_msgid(domain="mail.example")
    text = f"Dear Customer,\n\n{c['body']}\n\nScan the QR code with your phone camera.\n\nRegards,\n{c['org']}"
    m.set_content(text)
    if as_pdf:  # code inside an attached PDF letter, a common way to slip past email link filters
        doc = pymupdf.open(); page = doc.new_page()
        page.insert_text((60, 80), c["org"], fontsize=20); page.insert_text((60, 120), c["head"], fontsize=14)
        page.insert_textbox(pymupdf.Rect(60, 140, 540, 260), c["body"], fontsize=11)
        page.insert_image(pymupdf.Rect(60, 280, 260, 480), stream=png_bytes(qr_image(c["qr"], 400)))
        m.add_attachment(doc.tobytes(), maintype="application", subtype="pdf", filename="notice.pdf")
    else:
        cid = make_msgid(domain="qr.example")
        m.add_alternative(f"<p>Dear Customer,</p><h2>{c['head']}</h2><p>{c['body']}</p><img src='cid:{cid[1:-1]}' width='220'>"
                          f"<p>Scan the QR code with your phone camera.</p><p>Regards,<br>{c['org']}</p>", subtype="html")
        m.get_payload()[1].add_related(png_bytes(qr_image(c["qr"], 440)), "image", "png", cid=cid)
    return m.as_bytes()

# ------------------------------------------------------------------ build
COUNTS = {"dev": dict(website=84, payment=42, wifi=21, app=18, other=7), "final": dict(website=36, payment=18, wifi=9, app=7, other=3),
          "final2": dict(website=52, payment=30, wifi=12, app=10, other=4),
          "final3": dict(website=45, payment=12, wifi=6, app=10, other=3)}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--split", choices=list(COUNTS), required=True); a = ap.parse_args()
    split, n = a.split, COUNTS[a.split]
    r = random.Random({"dev": 2026, "final": 9172, "final2": 4417, "final3": 60318}[split])
    out = ROOT / "data" / "benchmark" / split; files = out / "files"; files.mkdir(parents=True, exist_ok=True)
    for old in files.iterdir(): old.unlink()
    specs = (website_cases(r, split, n["website"], live_urls(split) if split in LIVE else load_urls()) + payment_cases(r, split, n["payment"]) + wifi_cases(r, split, n["wifi"])
             + app_cases(r, split, n["app"]) + other_cases(r, split, n["other"]))
    r.shuffle(specs)
    cases, problems = [], []
    for i, c in enumerate(specs, 1):
        cid = f"{split}-{i:04d}"
        emailable = c["kind"] == "website" or c.get("template") in ("offer", "letter")
        fmt = "card" if c.get("template") == "card" else r.choice(["email", "poster", "photo"] if emailable else ["poster", "photo"])
        if fmt == "email":
            data, ext = render_email(c, split, r, as_pdf=r.random() < 0.3), ".eml"
        else:
            im = render_poster(c, split, r)
            if fmt == "photo":
                data, ext = photo_like(np.array(im.convert("L")), r, pad=(0.03, 0.15)).tobytes(), ".jpg"
            else:
                data, ext = png_bytes(im), ".png"
        path = files / f"{cid}{ext}"; path.write_bytes(data)
        found = [f.text for f in decode_path(path)]   # self-check: the code must be readable and sort as intended
        if c["qr"] not in found or classify(c["qr"]).kind != c["kind"]:
            problems.append(f"{cid}: wanted {c['kind']} '{c['qr'][:60]}', read {found}")
        cases.append(dict(id=cid, split=split, file=f"files/{path.name}", format=fmt, kind=c["kind"], label=c["label"], acceptable=c["acceptable"],
                          mismatch=c["mismatch"], lookalike=c["lookalike"], claim={"org": c["org"], "says": f"{c['head']}. {c['body']}"},
                          qr_text=c["qr"], reason=c["reason"], template=c.get("template", "sign" if c["kind"] == "website" else ""),
                          link_source=c.get("link_source", "")))
    with open(out / "cases.jsonl", "w", encoding="utf-8") as f:
        for c in cases: f.write(json.dumps(c, ensure_ascii=False) + "\n")
    from collections import Counter
    print(f"{len(cases)} cases in {out}")
    print("by kind and label:", dict(Counter((c["kind"], c["label"]) for c in cases)))
    print("by format:", dict(Counter(c["format"] for c in cases)), "| look-alikes:", sum(c["lookalike"] for c in cases))
    print("self-check problems:", len(problems)); print("\n".join(problems[:10]))
    write_summary(split, cases)
    if problems: sys.exit(1)

def write_summary(split, cases):
    from collections import Counter
    kinds = sorted({c["kind"] for c in cases})
    L = [f"# QR-in-Context: {split} set", "", f"{len(cases)} generated cases (sticker photos are added separately).", "",
         "| Action type | Harmful | Harmless | of which look-alikes |", "|---|---|---|---|"]
    for k in kinds:
        g = [c for c in cases if c["kind"] == k]
        L.append(f"| {k} | {sum(c['label'] == 'harmful' for c in g)} | {sum(c['label'] == 'harmless' for c in g)} | {sum(c['lookalike'] for c in g)} |")
    L += ["", "| Format | Cases |", "|---|---|"] + [f"| {f} | {n} |" for f, n in Counter(c["format"] for c in cases).most_common()]
    L += ["", "| Mismatch type (harmful cases) | Cases |", "|---|---|"] + [f"| {m} | {n} |" for m, n in Counter(m for c in cases for m in c["mismatch"]).most_common()]
    L += ["", "| Where harmful website links come from | Cases |", "|---|---|"] + [f"| {s} | {n} |" for s, n in Counter(c["link_source"] for c in cases if c["kind"] == "website" and c["label"] == "harmful").most_common()]
    p = ROOT / "reports" / f"benchmark_{split}.md"; p.write_text("\n".join(L) + "\n", encoding="utf-8")

if __name__ == "__main__":
    main()
