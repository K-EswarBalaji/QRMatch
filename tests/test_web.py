from datetime import date

import saydo.web as web
from saydo.web import brand_check, check_website, site, verdict


def codes(url, org=None, page=None, blocklist=None):
    return {f.code for f in check_website(url, org, page, blocklist, lookups=False) if f.level != "ok"}


def test_site_owner():
    assert site("www.onlinesbi.sbi") == ("onlinesbi.sbi", None)
    assert site("echallan.parivahan.gov.in") == ("parivahan.gov.in", None)
    assert site("www.gov.uk") == ("gov.uk", None)
    assert site("a.b.verification-center.vercel.app") == ("verification-center.vercel.app", "vercel.app")


def test_brand_known():
    assert brand_check("State Bank of India", "www.onlinesbi.sbi").level == "ok"
    assert brand_check("HDFC Bank", "hdfc-kyc-update.online").code == "imitates_brand"
    assert brand_check("Airtel", "airtel.in.airtel-kyc-update.info").code == "imitates_brand"
    assert brand_check("Netflix", "dormuko-lazvani-kavzelo.pages.dev").code == "site_not_brand"


def test_brand_unknown_and_domain_claims():
    assert brand_check("ICICI Bank", "www.icicibank.com").level == "ok"
    assert brand_check("ICICI Bank", "icici-auth-check.live").code == "imitates_brand"
    assert brand_check("Green Leaf Cafe", "menu.example.com").level == "caution"
    assert brand_check("ICICI Bank", "icicibank.pages.dev").code == "imitates_brand"  # name on free hosting
    assert brand_check("webmd.com", "www.webmd.com").level == "ok"


def test_link_structure():
    assert "hidden_host" in codes("https://indiapost.gov.in@indiapost-refund-help.top/")
    assert {"ip_address", "odd_port"} <= codes("http://117.253.152.81:57429/i")
    assert "shortener" in codes("https://u.to/9NbeIQ")
    assert "blocklisted" in codes("https://bad.example/x/", blocklist={"https://bad.example/x"})
    assert codes("https://www.incometax.gov.in/?utm_source=x", "Income Tax Department") == set()


def test_page_evidence():
    meta = {"final_url": "https://verification-governance-center.vercel.app/accounts-center",
            "title": "Accounts Center | Meta Verified", "asks_for": [], "click": {"asks_for": ["password"]}}
    c = codes("https://verification-governance-center.vercel.app/", page=meta)
    assert {"page_shows_other_brand", "asks_secrets", "free_hosting"} <= c
    warn = {"final_url": "https://x.pages.dev/", "title": "Suspected Phishing | Cloudflare", "text": ""}
    assert "flagged_phishing" in codes("https://x.pages.dev/", page=warn)
    bank = {"final_url": "https://www.hdfcbank.com/login", "title": "HDFC Bank", "asks_for": ["password"]}
    assert codes("https://www.hdfcbank.com/", "HDFC Bank", page=bank) == set()  # own login page is normal


def test_age_and_verdict(monkeypatch):
    monkeypatch.setattr(web, "registered", lambda owner: "2026-12-18")
    assert web.age_check("ceorsber.click", today=date(2026, 12, 23)).code == "new_website"
    monkeypatch.setattr(web, "registered", lambda owner: "1997-04-10")
    assert web.age_check("hdfcbank.com", today=date(2026, 12, 23)).level == "ok"
    assert verdict([]) == "Safe"
    assert verdict(check_website("https://a.pages.dev/", lookups=False)) == "Caution"


def test_no_claim_brand_in_address_and_cant_tell():
    assert "imitates_brand" in codes("https://irctc.co.in.irctc-verify.top/login")
    assert codes("https://www.irctc.co.in/") == set()
    assert codes("https://office-supplies.example.com/") == set()
    dead = {"final_url": "chrome-error://chromewebdata/", "error": "net::ERR_NAME_NOT_RESOLVED"}
    assert verdict(check_website("https://cssbattle.dev/", "cssbattle.dev", dead, lookups=False)) == "Can't tell"


def test_login_alone_is_normal_without_claim():
    login = {"final_url": "https://findagrave.com/login", "title": "Find a Grave", "asks_for": ["password"]}
    assert codes("https://findagrave.com/", page=login) == set()
    assert "free_hosting" in codes("https://abc.s3.us-east-2.amazonaws.com/x/index.html")


def test_known_brand_site_with_unknown_claim():
    # the claim reader picked a non-brand ("Yourparcel"); the link is Amazon's real site, so nothing to fear
    assert brand_check("Yourparcel", "www.amazon.in").level == "ok"
    assert brand_check("Ramesh Stores", "best-offers.top").level == "caution"


def test_live_misses_dec_2026():
    # three harmful links SayDo called Safe in the 23 Dec live test
    assert site("mtmsckxloguzz.gitbook.io") == ("mtmsckxloguzz.gitbook.io", "gitbook.io")
    assert site("foo.notion.site")[1] == "notion.site"  # from the Public Suffix List
    assert site("gitlab.io") == ("gitlab.io", None)  # the platform's own home page (false alarm, 25 Dec live run 5)
    page = {"final_url": "https://mtmsckxloguzz.gitbook.io/", "title": "l𝗼𝗴i𝒏 | M𝐞tåMäsk®us", "asks_for": []}
    assert "page_shows_other_brand" in codes("https://mtmsckxloguzz.gitbook.io/", page=page)
    page = {"final_url": "http://bas.api.usps.zda.com/", "title": "Usps.Web", "asks_for": []}
    assert verdict(check_website("http://bas.api.usps.zda.com/", None, page, lookups=False)) == "Stop"


def test_live_misses_run3():
    # harmful links called Safe in the 25 Dec live test
    assert "imitates_brand" in codes("https://mface-book.com.vn/apmv0tak33")
    assert not codes("https://www.amazonite-jewels.com/")  # a brand inside a word, no hyphen split: left alone
    page = {"final_url": "http://att-bonus.com.mx/", "title": "AT&T | Bonus", "asks_for": []}
    assert "page_shows_other_brand" in codes("http://att-bonus.com.mx/", page=page)
    assert site("security-server-stat-vzqx.bolt.host")[1] == "bolt.host"
    page = {"final_url": "http://kkwin.baby/app", "title": "Web Site Blocked", "asks_for": []}
    assert verdict(check_website("http://kkwin.baby/app", None, page, lookups=False)) == "Can't tell"


def test_native_script_names_are_not_disguises():
    assert not web.disguised("xn--12c1ezaww.com")                 # Thai name (false alarm in the 25 Dec live test)
    assert web.disguised("xn--pypal-4ve.com")                      # pаypal with a Cyrillic а
    assert web.disguised("xn--80ak6aa92e.com")                     # аррӏе, all Cyrillic look-alikes
    assert not web.disguised("xn--h2brj9c.com")                    # Hindi


def test_poster_that_only_prints_its_own_address():
    go = lambda url, final, org, title="Home": verdict(check_website(url, org, {"title": title, "final_url": final}, lookups=False))
    assert go("https://www.notion.so/", "https://www.notion.com/", "notion.so") == "Safe"
    assert go("https://avm.de/", "https://avm.de/", "Visitavm.de") == "Safe"
    assert go("https://notion-help.top/", "https://notion.top/", "notion.so") == "Stop"
    assert go("https://kozow.com/", "https://x7.top/", "kozow.com", "Microsoft sign in") == "Stop"  # the page is still checked


def test_company_not_on_the_list(monkeypatch):
    from saydo import web
    monkeypatch.setattr(web, "official_sites", lambda org: ["licindia.in"] if "LIC" in org else [])
    level = lambda org, host: web.brand_check(org, host).level
    assert level("LIC of India", "licindia.in") == "ok"
    assert level("LIC of India", "lic-india-bonus.top") == "stop"
    assert level("EPFO", "www.epfindia.gov.in") == "ok"
    assert level("EPFO", "epfindia.gov.in.claim-help.top") != "ok"
    assert level("Some Shop", "unrelated.com") == "caution"


def test_each_bank_in_address_has_its_own_owner():
    assert site("www.kotak.bank.in")[0] == "kotak.bank.in"
    assert brand_check("State Bank of India", "sbi.bank.in").level == "ok"
    assert brand_check("State Bank of India", "other.bank.in").level == "stop"


def test_small_shop_website(monkeypatch):
    """A genuine small shop's own website is Safe; the same name on a new, card-asking or someone else's page is not."""
    from saydo import web
    monkeypatch.setattr(web, "official_sites", lambda org: [])
    monkeypatch.setattr(web, "registered", lambda owner, cache=None: "2026-12-20" if owner == "kairoffers.com" else "2012-08-25")
    page = lambda host, title, asks=(): {"final_url": f"https://{host}/", "title": title, "text": "", "asks_for": list(asks)}
    v = lambda host, org, title, asks=(): web.verdict(web.check_website(f"https://{host}/", org, page(host, title, asks)))
    assert v("kairfashion.com", "Kair", "Kair Fashion", ["password"]) == "Safe"
    assert v("dixitdentalcare.com", "Dr. Dixit's Dental Clinic", "Dixit Dental Care, Pune") == "Safe"
    assert v("kairfashion.com", "Kair", "Kair Fashion", ["card"]) == "Caution"
    assert v("kairoffers.com", "Kair", "Kair Fashion") == "Caution"
    assert v("oldsite.com", "Hotel Snow View", "Hotel Lake View") == "Caution"
    assert v("kair.com.kair-renewal.space", "Kair", "Kair Fashion") == "Stop"
    assert v("masswheels.in", "Mass Wheels Royal Showroom", "Royal Enfield | Mass Wheels Kannur") == "Safe"  # 'Royal' is not Royal Mail
    assert v("fabtolab.com", "Fab.to.lab", "Fab.to.Lab") == "Safe"
    assert v("sbi-help.com", "SBI", "SBI help") == "Stop"
    assert v("kair.pages.dev", "Kair", "Kair Fashion") == "Caution"
    chat = {"final_url": "https://t.me/kair_help", "title": "Telegram: Kair", "text": "", "asks_for": []}
    assert web.verdict(web.check_website("https://t.me/kair_help", "Kair", chat)) == "Caution"
    assert web.brand_check("Kair", "api.whatsapp.com").level == "caution"
    assert v("aasifebiriyani.com", "Aasife Biriyani - Madurai (Anna Nagar)", "Aasife Biriyani | Order Online", ["otp"]) == "Safe"
    assert v("aasifebiriyani.com", "Aasife Biriyani - Madurai (Anna Nagar)", "Aasife Biriyani | Order Online", ["card"]) == "Caution"
    assert v("oldsite.com", "Aasife Biriyani", "Aasife Biriyani", ["otp"]) == "Caution"  # a hacked site doesn't carry the name
    assert v("maduraitours.com", "Aasife Biriyani - Madurai", "Madurai Tours") == "Caution"  # sharing a city proves nothing
    dead = {"error": "TimeoutError", "final_url": ""}
    assert web.verdict(web.check_website("https://dreamsmall.com/", "Dreams Mall", dead)) == "Can't tell"
    assert web.verdict(web.check_website("https://othershop.com/", "Dreams Mall", dead)) == "Caution"
    assert v("kair.squarespace.com", "Kair", "Kair Fashion") == "Caution"
