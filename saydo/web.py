"""Website checks: is the link really the claimed brand's website, and does the website itself look risky?

check_website() returns Findings (level stop / caution / ok, a short code, and a plain reason for the phone);
verdict() turns them into Stop / Caution / Safe. `page` is a safe-box result.json, if the link was visited.
"""
import difflib
import ipaddress
import json
import re
import time
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import requests
import tldextract

from saydo.actions import classify


@dataclass
class Finding:
    level: str  # "stop", "caution", "unknown" (couldn't check) or "ok"
    code: str
    why: str


# ------------------------------------------------------------------ who owns a host
# The Public Suffix List (bundled copy, never fetched): its ICANN part says where registration happens
# (co.in, gov.uk), its private part lists hosts where every subdomain belongs to someone else (vercel.app, notion.site)
_PSL = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None, include_psl_private_domains=True, extra_suffixes=("bank.in", "fin.in"))  # India's bank endings (2025) are newer than the bundled list
# free hosting the Public Suffix List misses or splits differently (gitbook.io slipped through in the live test)
SHARED = {"gitbook.io", "bolt.host", "frb.io", "sslip.io", "nip.io", "pages.dev", "vercel.app", "github.io", "blogspot.com", "web.app", "firebaseapp.com", "netlify.app",
          "wixsite.com", "r2.dev", "mybluehost.me", "herokuapp.com", "glitch.me", "weebly.com", "000webhostapp.com",
          "workers.dev", "onrender.com", "azurewebsites.net", "appspot.com", "godaddysites.com", "webflow.io",
          "framer.app", "framer.website", "replit.app", "ngrok-free.app", "ngrok.io", "trycloudflare.com", "duckdns.org",
          "square.site", "myshopify.com", "wordpress.com", "gitlab.io", "surge.sh", "translate.goog", "ipfs.io",
          "carrd.co", "jimdosite.com", "strikingly.com", "web.core.windows.net",
          # rented cloud storage and servers: anyone can put a page there
          "amazonaws.com", "cloudfront.net", "storage.googleapis.com", "blob.core.windows.net", "digitaloceanspaces.com",
          "contaboserver.net", "wpengine.com", "freehosting.dev",
          # website builders: a shop's page here is as easy to fake as any other free page
          "squarespace.com", "mystrikingly.com", "business.site", "zohosites.com", "zohosites.in", "yolasite.com", "site123.me", "ueniweb.com",
          "simdif.com", "webnode.page", "tumblr.com", "mydukaan.io", "odoo.com", "wordpress.org"}
SHORTENERS = {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "is.gd", "u.to", "shorten.is", "cutt.ly", "rb.gy", "ow.ly",
              "s.id", "t.ly", "tiny.cc", "shorturl.at", "rebrand.ly", "bl.ink", "v.gd", "qrco.de", "shorturl.gg"}


def site(host):
    """(owner domain, shared platform or None). The owner is who controls what the page says."""
    host = host.lower().rstrip(".").removeprefix("www.")
    for s in SHARED:
        if host.endswith("." + s):
            return host[: -len(s) - 1].rsplit(".", 1)[-1] + "." + s, s
    r = _PSL(host)
    if not r.domain:  # gov.uk, or a hosting platform's own home page (gitlab.io): nothing above the suffix
        return host, None
    return f"{r.domain}.{r.suffix}", (r.suffix if r.is_private else None)


def is_ip(host):
    try:
        ipaddress.ip_address(host.strip("[]"))
        return True
    except ValueError:
        return False


# ------------------------------------------------------------------ brands
# Official websites of brands people imitate. Final-set brands (ICICI, Flipkart, Jio, Google, Paytm, ...) are left out
# on purpose, so the locked final test shows how SayDo copes with a brand it doesn't know.
BRANDS = {
    "state bank of india": ["onlinesbi.sbi", "sbi.co.in", "onlinesbi.com", "sbi.bank.in"],
    "hdfc bank": ["hdfcbank.com", "hdfc.bank.in"],
    "amazon": ["amazon.in", "amazon.com"],
    "irctc": ["irctc.co.in"],
    "india post": ["indiapost.gov.in"],
    "airtel": ["airtel.in", "airtel.com"],
    "swiggy": ["swiggy.com"],
    "netflix": ["netflix.com"],
    "income tax department": ["incometax.gov.in"],
    "parivahan e-challan": ["parivahan.gov.in"],
    "microsoft": ["microsoft.com", "live.com", "office.com", "microsoftonline.com", "outlook.com"],
    "delhivery": ["delhivery.com"],
    # often imitated, not in the test collection
    "meta": ["meta.com", "facebook.com", "fb.com"], "facebook": ["facebook.com", "fb.com"],
    "instagram": ["instagram.com"], "whatsapp": ["whatsapp.com"], "apple": ["apple.com", "icloud.com"],
    "paypal": ["paypal.com"], "phonepe": ["phonepe.com"], "shopee": ["shopee.com", "shopee.co.id", "shopee.sg"],
    "steam": ["steampowered.com", "steamcommunity.com"], "discord": ["discord.com", "discord.gg"],
    "trust wallet": ["trustwallet.com"], "dhl": ["dhl.com"], "fedex": ["fedex.com"], "linkedin": ["linkedin.com"],
    # seen in the live phishing feed (Dec 2026)
    "usps": ["usps.com"], "metamask": ["metamask.io"], "coinbase": ["coinbase.com"], "binance": ["binance.com"],
    "wells fargo": ["wellsfargo.com"], "bank of america": ["bankofamerica.com"], "royal mail": ["royalmail.com"],
    "adobe": ["adobe.com"], "dropbox": ["dropbox.com"], "docusign": ["docusign.com", "docusign.net"],
    "at&t": ["att.com"], "roblox": ["roblox.com"], "bayerische landesbank": ["bayernlb.de"], "spid": ["spid.gov.it"],
    "aruba": ["aruba.it"], "hotmail": ["hotmail.com", "live.com", "outlook.com"], "seur": ["seur.com"],
}
GENERIC = {"bank", "of", "the", "india", "indian", "department", "ltd", "limited", "pvt", "private", "inc", "co",
           "company", "services", "official", "and", "&"}
DOMAINISH = re.compile(r"^[a-z0-9-]+(\.[a-z0-9-]+)+$")


def is_address(text):
    """'visitavm.de' is a web address; a shop called 'Fab.to.lab' is not (no such ending as .lab)."""
    return bool(DOMAINISH.match(text) and _PSL(text).suffix)


def lookup(table, org):
    """table[org], ignoring case, spaces and punctuation ('StateBankof India' finds 'state bank of india')."""
    key = re.sub(r"[^a-z0-9]", "", (org or "").lower())
    return next((v for k, v in table.items() if re.sub(r"[^a-z0-9]", "", k) == key), None) if key else None


def _norm(org):
    return re.sub(r"\s+", " ", org.lower().strip())


def name_variants(org):
    """Ways a brand's name appears in its own address: 'State Bank of India' -> statebankofindia, statebank, sbi, state."""
    words = re.findall(r"[a-z0-9]+", _norm(org))
    core = [w for w in words if w not in GENERIC] or words
    v = {"".join(words), "".join(core), core[0], "".join(w[0] for w in words),
         "".join(w[0] for w in words if w not in ("of", "the", "and"))}
    return {x for x in v if len(x) >= 3}


WIKI = Path(__file__).resolve().parents[1] / "data" / "cache" / "official_sites.json"
GOVERNMENT = (".gov.in", ".nic.in", ".gov.uk", ".gov")  # endings only a government office can register


def official_sites(org):
    """Website owners that Wikidata lists as official for exactly this name, [] if none or unknown.
    Anyone can edit Wikidata, so only entries with a Wikipedia article count, and a match can only confirm a site."""
    # OCR glues words: 'KotakMahindraBank' -> 'Kotak Mahindra Bank', 'LICof India' -> 'LIC of India'
    name = re.sub(r"(?<=[A-Z])of(?= |$)", " of", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", org.strip()))
    key = re.sub(r"[^a-z0-9]", "", org.lower())
    cache = json.loads(WIKI.read_text(encoding="utf-8")) if WIKI.exists() else {}
    if len(key) < 3 or "wiki:" + key in _FAILED:
        return []
    if key not in cache:
        def ask(**q):
            for wait in (3, 0):  # one retry: Wikidata asks quick callers to slow down (429)
                r = requests.get("https://www.wikidata.org/w/api.php", params={"format": "json", **q}, timeout=8, headers={"User-Agent": "saydo-research/1.0"})
                if r.status_code != 429:
                    break
                time.sleep(wait)
            r.raise_for_status()
            return r.json()
        try:
            hits = ask(action="wbsearchentities", search=name, language="en", limit=5).get("search", [])
            ids = [h["id"] for h in hits if re.sub(r"[^a-z0-9]", "", h["match"]["text"].lower()) == key]
            found = set()
            for e in (ask(action="wbgetentities", ids="|".join(ids), props="claims|sitelinks")["entities"].values() if ids else []):
                for c in e.get("claims", {}).get("P856", []) if e.get("sitelinks") else []:
                    owner, platform = site(urlsplit(c["mainsnak"].get("datavalue", {}).get("value", "")).hostname or "")
                    if owner and not platform and not any(owner in d for d in BRANDS.values()):  # a facebook.com page proves nothing
                        found.add(owner)
            cache[key] = sorted(found)
        except (requests.RequestException, ValueError, KeyError):
            _FAILED.add("wiki:" + key)
            return []
        WIKI.parent.mkdir(parents=True, exist_ok=True)
        WIKI.write_text(json.dumps(cache, indent=0, sort_keys=True), encoding="utf-8")
    return cache[key]


def brand_check(org, host, lookups=True):
    """Does `host` belong to the brand the code claims to be?"""
    owner, platform = site(host)
    name = owner.split(".")[0].replace("-", "")
    o = _norm(org)
    official = {site(o)[0]} if is_address(o) else set(lookup(BRANDS, o) or [])
    if official:
        if owner in official:
            return Finding("ok", "brand_official", f"{owner} is {org}'s own website.")
        used = any(v in host.replace("-", "") for v in name_variants(org) | {d.split(".")[0] for d in official})
        return Finding("stop", "imitates_brand" if used else "site_not_brand",
                       f"The code says {org}, but the link goes to {owner}, which is not {org}'s website"
                       + (" (it only borrows the name)." if used else "."))
    variants = name_variants(org)
    if not platform and name in variants:
        return Finding("ok", "brand_name_matches", f"The address {owner} carries {org}'s name (not on QRMatch's list of known brands).")
    if owner.endswith(GOVERNMENT):
        return Finding("ok", "government_site", f"{owner} is a government address; only a government office can register one.")
    if lookups and not platform and owner in official_sites(org):
        return Finding("ok", "brand_official", f"{owner} is {org}'s official website, according to Wikidata.")
    if any(v in host.replace("-", "") for v in variants):
        front = _PSL(host.removesuffix(owner).strip(".").removeprefix("www."))  # 'bigbasket.com' in bigbasket.com.renewal.space
        if front.domain and front.suffix and not platform:
            return Finding("stop", "imitates_brand", f"The link starts with {front.domain}.{front.suffix} to look like {org}, but it really opens {owner}.")
        if lookups and (not known_org(org) or not platform and not on_list(org) and older_than_a_year(owner)):  # a small shop: 'kairfashion.com' for Kair is normal, so the name alone proves nothing
            return Finding("caution", "brand_unconfirmed", f"The address {owner} uses {org}'s name, but QRMatch couldn't confirm it is theirs.")
        return Finding("stop", "imitates_brand", f"The link uses {org}'s name inside someone else's address ({owner}).")
    if host != "api.whatsapp.com" and (b := next((b for b, d in BRANDS.items() if owner in d), None)):  # that host opens a chat with any number  # a known brand's own site can't be a fake of anything
        return Finding("ok", "known_brand_site", f"{owner} is {b.title()}'s own website.")
    return Finding("caution", "brand_unconfirmed", f"QRMatch couldn't confirm that {owner} belongs to {org}.")


def _short_names():
    # 'Royal' or 'State' alone is not Royal Mail or State Bank: a brand of several words counts only by its initials or joined name
    return {v for b in BRANDS for v in name_variants(b)
            if v not in ("state", "post") and (len(set(b.split()) - GENERIC) < 2 or v not in b.split())}


def on_list(org):
    """Is it a brand on SayDo's own list, by its full or short name ('SBI', 'HDFC')?"""
    words = set(re.findall(r"[a-z0-9]+", _norm(org))) - GENERIC
    return bool(lookup(BRANDS, org) or words and words <= _short_names())


def known_org(org):
    """Is there an official website on record to compare with (SayDo's list, a brand's short name, or Wikidata)?"""
    words = set(re.findall(r"[a-z0-9]+", _norm(org)))
    return bool(lookup(BRANDS, org) or words & _short_names() or official_sites(org))


def older_than_a_year(owner):
    reg = registered(owner)
    return bool(reg) and reg != "unregistered" and (datetime.now(timezone.utc).date() - datetime.strptime(reg, "%Y-%m-%d").date()).days >= 365


# words that say what a business is, not which one
TRADE = {"hotel", "resort", "guest", "house", "homestay", "restaurant", "cafe", "bistro", "bar", "kitchen", "food", "foods", "bakery", "sweets",
         "shop", "store", "stores", "mart", "market", "bazaar", "traders", "enterprises", "jewellers", "electronics", "fashion", "salon", "beauty",
         "clinic", "hospital", "dental", "dentist", "care", "health", "medical", "centre", "center", "dr", "new", "best", "for", "in", "by", "a",
         "parking", "pay", "city", "online", "free", "scan", "pvt", "solutions", "group", "world", "travel", "travels", "service", "services",
         "international", "family", "super", "supermarket", "hypermarket", "official", "restaurants", "hotels", "clinics", "doctor", "sports", "tourist", "home", "stay", "lodge"}
# a place says where a shop is, not which one
PLACES = {"delhi", "mumbai", "chennai", "kolkata", "bangalore", "bengaluru", "hyderabad", "madurai", "kochi", "cochin", "jaipur", "lucknow",
          "kanpur", "nagpur", "indore", "bhopal", "surat", "noida", "gurgaon", "gurugram", "mysore", "mysuru", "udaipur", "jodhpur", "varanasi",
          "patna", "ranchi", "guwahati", "chandigarh", "shimla", "manali", "kerala", "karnataka", "tamil", "maharashtra", "gujarat", "rajasthan",
          "punjab", "telangana", "andhra", "bengal", "north", "south", "bharat", "hindustan"}


def own_words(org):
    return [w for w in re.findall(r"[a-z0-9]+", re.sub(r"['\u2019]s\b", "", _norm(org))) if len(w) > 1 and w not in GENERIC | TRADE]


def address_words(org, host):
    """The shop's own words (5+ letters, no trades or places) that its web address carries: 'Rynox Exclusive Store' on rynoxgear.com -> rynox."""
    label = site(host)[0].split(".")[0].replace("-", "")
    return [w for w in own_words(org) if len(w) >= 5 and w not in PLACES and w in label]


def names_itself(org, page, host):
    """Does the page call itself `org`? Most of the name's own words must be there; a one-word name must be in the title or address."""
    words = own_words(org)
    title = plain(page.get("title") or "").lower()
    if len(words) == 1:
        return len(words[0]) > 2 and (words[0] in re.findall(r"[a-z0-9]+", title) or words[0] in host)
    seen = set(re.findall(r"[a-z0-9]+", title + " " + plain(page.get("text") or "").lower()))
    there = lambda w: w in seen or len(w) >= 6 and difflib.get_close_matches(w, seen, 1, 0.85)  # OCR and spelling slips
    return bool(words) and sum(bool(there(w)) for w in words) >= 0.6 * len(words)


def small_business_site(org, host, page):
    """For a business with no official website on record: an address over a year old whose page names the business
    and wants no card or PIN is accepted. Of 59 live phishing addresses with a known age, 35 were under a year old; the older ones
    were other people's hacked websites, which don't carry the shop's name.
    shortcut: a scam page naming the shop on a hacked old website passes; needs a source of small shops' real websites."""
    final = urlsplit(page.get("final_url") or "").hostname or ""  # a shop's old address may forward to its new one
    if known_org(org) or any(not h or site(h)[1] or not older_than_a_year(site(h)[0]) for h in (host, final)):
        return False
    asks = (set(page.get("asks_for") or []) | set((page.get("click") or {}).get("asks_for") or [])) & SECRETS
    carried = address_words(org, final)
    in_address = bool(carried) or any(v in final.replace("-", "") for v in name_variants(org))
    if not in_address and urlsplit(page["final_url"]).path.strip("/"):
        return False  # wa.me/..., t.me/..., linktr.ee/...: anyone can put a shop's name on a page inside an old website
    title = re.findall(r"[a-z0-9]+", plain(page.get("title") or "").lower())
    named = names_itself(org, page, final) or any(w in title for w in carried)  # 'Aasife Biriyani - Madurai' on aasifebiriyani.com
    return named and (not asks or asks <= {"password", "otp"} and in_address)  # shops' own sites often have a customer login


# names too common to mean the brand when seen alone in an address
COMMON = {"live", "office", "outlook", "meta"}


def brand_in_address(host):
    """With no claim: a known brand's name used as a word in someone else's address (irctc-verify.top)."""
    owner = site(host)[0]
    words = set(re.split(r"[.-]", host.lower()))
    for b, domains in BRANDS.items():
        names = {d.split(".")[0] for d in domains if len(d.split(".")[0]) >= 4} - COMMON
        if words & names and owner not in domains:
            return Finding("stop", "imitates_brand", f"The address uses the name {b.title()}, but {owner} is not {b.title()}'s website.")
    # a long brand name split by a hyphen in the site's own name (mface-book.com.vn); short names would hit real words
    pieces = owner.split(".")[0].split("-")
    if len(pieces) > 1:
        for b, domains in BRANDS.items():
            names = {d.split(".")[0] for d in domains if len(d.split(".")[0]) >= 6}
            # the name only appears once the pieces are joined: it really is split, not just inside a word (amazonite)
            if any(n in "".join(pieces) and not any(n in p for p in pieces) for n in names) and owner not in domains:
                return Finding("stop", "imitates_brand", f"The address hides the name {b.title()}, but {owner} is not {b.title()}'s website.")
    return None


def plain(text):
    """Fancy letters to plain ones: 'l𝗼𝗴i𝒏 | M𝐞tåMäsk®' -> 'login | MetaMask '. Kits use these to dodge word filters."""
    t = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", text or ""))
    return "".join(ch for ch in t if not unicodedata.combining(ch))


# Cyrillic and Greek letters that look like Latin ones (a whole name made of these imitates a Latin name)
LOOKALIKE = set("аеорсухіјѕԁӏһԛԝвкмнтАВЕКМНОРСТХІЈЅαβεικνορτυχΑΒΕΖΗΙΚΜΝΟΡΤΥΧ")


def disguised(host):
    """Punycode is normal for Thai, Hindi or Chinese names; it's a disguise when a name mixes Latin with another
    alphabet (pаypal with a Cyrillic а) or is made only of Latin look-alikes (аррӏе)."""
    for label in host.split("."):
        if not label.startswith("xn--"):
            continue
        try:
            name = label.encode("ascii").decode("idna")
        except UnicodeError:
            return True  # broken punycode is suspicious in itself
        letters = [ch for ch in name if ch.isalpha()]
        scripts = {unicodedata.name(ch, "?").split()[0] for ch in letters}
        if "LATIN" in scripts and len(scripts) > 1:
            return True
        if scripts and scripts <= {"CYRILLIC", "GREEK"} and all(ch in LOOKALIKE for ch in letters):
            return True
    return False


def page_brand(title, owner):
    """A known brand named in the page title, shown on a website that isn't that brand's."""
    t = " " + re.sub(r"[^a-z0-9]+", " ", plain(title).lower()) + " "
    for b, domains in BRANDS.items():
        if f" {re.sub(r'[^a-z0-9]+', ' ', b).strip()} " in t and owner not in domains:  # 'AT&T' -> 'at t', like the title
            return Finding("stop", "page_shows_other_brand", f"The page calls itself '{b.title()}', but it is on {owner}, not {b.title()}'s website.")
    return None


# ------------------------------------------------------------------ website age (RDAP, the public registration record)
CACHE = Path(__file__).resolve().parents[1] / "data" / "cache" / "rdap.json"


_FAILED = set()  # lookups that failed in this run; not retried until the next run


def registered(owner, cache=None):
    """Registration date as 'YYYY-MM-DD', 'unregistered', or None if unknown."""
    cache = cache if cache is not None else (json.loads(CACHE.read_text()) if CACHE.exists() else {})
    if owner not in cache:
        if owner in _FAILED:
            return None
        try:
            r = requests.get(f"https://rdap.org/domain/{owner}", timeout=8, headers={"Accept": "application/rdap+json"})
            if r.status_code == 404:
                # rdap.org also says 404 for endings it has no registry for (.io, .edu); only a registry's 404 means unregistered
                cache[owner] = "unregistered" if "rdap.org" not in urlsplit(r.url).hostname else None
            else:
                r.raise_for_status()
                ev = {e["eventAction"]: e["eventDate"] for e in r.json().get("events", [])}
                cache[owner] = ev.get("registration", "")[:10] or None
        except (requests.RequestException, ValueError):
            _FAILED.add(owner)
            return None
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(cache, indent=0, sort_keys=True))
    return cache[owner]


def age_check(owner, today=None):
    reg = registered(owner)
    if reg == "unregistered":
        return Finding("caution", "unregistered", f"Nobody owns the name {owner}, so the link can't be a real website.")
    if not reg:
        return None
    days = ((today or datetime.now(timezone.utc).date()) - datetime.strptime(reg, "%Y-%m-%d").date()).days
    if days < 30:
        return Finding("caution", "new_website", f"{owner} was created only {days} days ago; scam websites are usually brand new.")
    return Finding("ok", "website_age", f"{owner} has existed since {reg[:4]}.")


# ------------------------------------------------------------------ blocklists (data/blocklists/*.txt, one link per line)
BLOCKDIR = Path(__file__).resolve().parents[1] / "data" / "blocklists"


def load_blocklist(folder=BLOCKDIR):
    urls = set()
    for f in sorted(Path(folder).glob("*.txt")):
        urls |= {u.strip().rstrip("/").lower() for u in f.read_text(encoding="utf-8", errors="ignore").splitlines()
                 if u.startswith("http")}
    return urls


# ------------------------------------------------------------------ the checks together
BLOCKED = ["web site blocked", "website blocked", "this site is blocked", "access to this site is blocked"]
ERROR_PAGE = re.compile(r"\b5\d\d: |^access denied|^store unavailable|^just a moment")  # the title of a server's or firewall's error page
TAKEDOWN = ["suspected phishing", "deceptive site", "phishing site", "reported for phishing"]
GONE = ["site not found", "page not found", "deployment unavailable", "deployment has been disabled",
        "this site has been suspended", "account has been suspended"]
SECRETS = {"password", "card", "otp", "upi_pin"}


def check_website(url, org=None, page=None, blocklist=None, lookups=True):
    a = classify(url).fields
    host = a.get("host", "")
    owner, platform = site(host)
    out = []
    if a.get("hides_host"):
        out.append(Finding("stop", "hidden_host", f"The text before '@' is a disguise; the link really opens {host}."))
    if blocklist and url.strip().rstrip("/").lower() in blocklist:
        out.append(Finding("stop", "blocklisted", "This exact link is on a public list of phishing and malware links."))
    if is_ip(host):
        out.append(Finding("caution", "ip_address", "The link is a bare number address instead of a website name; real organisations don't do that."))
    if urlsplit(url).port not in (None, 80, 443):
        out.append(Finding("caution", "odd_port", "The link uses an unusual port number, which normal websites don't need."))
    if "xn--" in host and disguised(host):
        out.append(Finding("caution", "disguised_letters", "The address uses look-alike letters from other alphabets."))
    if platform:
        out.append(Finding("caution", "free_hosting", f"The page is on {platform}, where anyone can make a free website in minutes."))
    if owner in SHORTENERS and not (page and page.get("final_url")):
        out.append(Finding("caution", "shortener", f"{owner} is a link shortener; it hides where the link really goes."))
    said = _norm(org or "")
    if is_address(said) and owner in (site(said)[0], site(re.sub(r"^(visit|goto)", "", said))[0]):
        # the poster only prints its own web address, and the code opens it: the claim is met, wherever that site forwards to
        out.append(Finding("ok", "brand_official", f"The code opens {owner}, the address printed on the poster."))
        org = None
    elif org:
        out.append(brand_check(org, host, lookups))
    elif f := brand_in_address(host):
        out.append(f)
    if lookups and not platform and not is_ip(host) and owner not in SHORTENERS and (f := age_check(owner)):
        out.append(f)
    if page:
        out += page_findings(page, url, org, host, lookups)
    if org and page and lookups and any(f.code == "brand_unconfirmed" for f in out) and small_business_site(org, host, page):
        out = [Finding("ok", "small_business_site", f"The website itself says it is {org}, and its address {owner} is over a year old.")
               if f.code == "brand_unconfirmed" else Finding("ok", f.code, f.why) if f.code == "asks_secrets" else f for f in out]
    if (org and lookups and any(f.code == "no_answer" for f in out) and {f.code for f in out if f.level in ("stop", "caution")} == {"brand_unconfirmed"}
            and address_words(org, host) and not platform and not known_org(org) and older_than_a_year(owner)):
        # an old address with the shop's own name, but nothing to look at: that is 'Can't tell', not a warning sign
        out = [Finding("unknown", f.code, f.why) if f.code == "brand_unconfirmed" else f for f in out]
    if not org and all(f.code == "asks_secrets" for f in out if f.level in ("stop", "caution")):
        # with no claim, a login form alone is normal (most sites have one); it only adds to other warning signs
        out = [Finding("ok", f.code, f.why) if f.code == "asks_secrets" else f for f in out]
    return out


def page_findings(page, url, org, host, lookups=True):
    out = []
    seen = plain((page.get("title") or "") + " " + (page.get("text") or "")[:400]).lower()
    final = urlsplit(page.get("final_url") or "").hostname or ""
    if page.get("error") and not page.get("title") or final.startswith("chrome-error") or not final:
        return [Finding("unknown", "no_answer", "The website didn't answer, so QRMatch couldn't look at it.")]
    if any(w in seen for w in BLOCKED):  # our own network stopped the visit; the real page was never seen
        return [Finding("unknown", "blocked_by_network", "The network QRMatch used blocked this website, so QRMatch couldn't look at it.")]
    if any(w in seen for w in TAKEDOWN):
        return [Finding("stop", "flagged_phishing", "A security service already shows a phishing warning instead of this website.")]
    if any(w in seen for w in GONE):
        out.append(Finding("caution", "taken_down", "The website has been taken down by its host."))
    f_owner, f_platform = site(final)
    if f_owner == site(host)[0] and ERROR_PAGE.search(plain(page.get("title") or "").lower()):
        out.append(Finding("unknown", "no_answer", "The website showed an error instead of its page, so QRMatch couldn't look at it."))
    if final and f_owner != site(host)[0]:
        out.append(Finding("ok", "moved_site", f"Opening the link ends up on a different website: {f_owner}."))
        if org:
            b = brand_check(org, final, lookups)
            if b.level != "ok":
                out.append(b)
        if f_platform:
            out.append(Finding("caution", "free_hosting", f"It ends on {f_platform}, where anyone can make a free website in minutes."))
    brand_ok = bool(org) and brand_check(org, final, lookups).level == "ok"
    if (p := page_brand(page.get("title"), f_owner)) and not brand_ok:
        out.append(p)
    asks = set(page.get("asks_for", [])) | set((page.get("click") or {}).get("asks_for", []))
    if asks & SECRETS and not brand_ok:  # a bank's own login page asking for a password is normal
        out.append(Finding("caution", "asks_secrets", "The page asks for " + ", ".join(sorted(asks & SECRETS)).replace("_", " ") + "."))
    if page.get("downloads"):
        out.append(Finding("stop", "pushes_download", "The page tries to download a file onto the phone."))
    return out


def verdict(findings):
    levels = {f.level for f in findings}
    return ("Stop" if "stop" in levels else "Caution" if "caution" in levels
            else "Can't tell" if "unknown" in levels else "Safe")
