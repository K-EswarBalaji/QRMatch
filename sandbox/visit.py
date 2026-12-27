"""Open one link like a phone would and write what happened to /out.

Runs only inside the safe-box container. Usage: visit.py URL [OUT_DIR]
Writes result.json, screenshot.png, page.html and, if it clicked, after_click.png. Downloads are recorded, never saved.
"""
import json
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

PHONE_UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36")
# fields a phishing page asks for; matched against input name/id/placeholder/autocomplete
ASKS = {
    "password": ["password", "passwd", "pwd"],
    "card": ["card", "cc-number", "cvv", "cvc", "expiry"],
    "otp": ["otp", "one-time", "verification code"],
    "upi_pin": ["upi pin", "upipin", "mpin"],
    "login_id": ["email", "username", "user id", "userid", "mobile", "phone"],
    # identity details fake "verification" forms collect before asking for the password
    "personal": ["full name", "fullname", "first name", "last name", "birth", "dob", "aadhaar", "aadhar",
                 "pan number", "pan card", "ssn", "national id"],
}

FIELDS_JS = """() => [...document.querySelectorAll('input, textarea')].map(e => ({
  type: (e.type || '').toLowerCase(),
  text: [e.name, e.id, e.placeholder, e.autocomplete, e.getAttribute('aria-label')]
        .filter(Boolean).join(' ').toLowerCase()}))"""


SECRETS = {"password", "card", "otp", "upi_pin"}
# words on the button a scam page puts in front of its form
GO_WORDS = ["start", "verif", "continue", "next", "log in", "login", "sign in", "claim", "get started",
            "proceed", "confirm", "unlock", "submit", "open", "view", "access", "redeem", "apply", "pay"]
# the visible button-like element whose text best matches GO_WORDS, else the biggest one
MAIN_BUTTON_JS = """(words) => {
  const els = [...document.querySelectorAll('button, [role=button], input[type=submit], input[type=button], a')]
    .filter(e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
      return r.width > 20 && r.height > 15 && s.visibility !== 'hidden' && s.display !== 'none'; });
  const text = e => (e.innerText || e.value || e.getAttribute('aria-label') || '').trim().toLowerCase();
  const area = e => { const r = e.getBoundingClientRect(); return r.width * r.height; };
  let best = els.filter(e => words.some(w => text(e).includes(w)))
                .sort((a, b) => area(b) - area(a))[0];
  if (!best) best = els.filter(e => e.tagName !== 'A').sort((a, b) => area(b) - area(a))[0];
  if (!best) return null;
  document.querySelectorAll('[data-saydo-click]').forEach(e => e.removeAttribute('data-saydo-click'));
  best.setAttribute('data-saydo-click', '1');
  return text(best).slice(0, 80);
}"""


def asks_for(fields):
    found = set()
    for f in fields:
        if f["type"] == "password":
            found.add("password")
        for what, words in ASKS.items():
            if any(w in f["text"] for w in words):
                found.add(what)
    return sorted(found)


def look(page):
    """What the page shows right now: address, title, and which secrets its form fields ask for."""
    fields = page.evaluate(FIELDS_JS)
    return {"final_url": page.url, "title": page.title(), "inputs": len(fields), "asks_for": asks_for(fields)}


def click_main(page, out):
    """Click the main button once (never type) and look again; scam forms often hide behind it."""
    label = page.evaluate(MAIN_BUTTON_JS, GO_WORDS)
    if label is None:
        return {"button": None}
    c = {"button": label}
    try:
        page.click("[data-saydo-click]", timeout=5000)
        page.wait_for_timeout(3000)
        page = page.context.pages[-1]  # follow the button if it opened a new tab
    except Exception as e:
        c["error"] = f"{type(e).__name__}: {str(e).splitlines()[0][:200]}"
    try:
        c.update(look(page))
        page.screenshot(path=str(out / "after_click.png"))
    except Exception as e:  # the click may have closed or replaced the page
        c["error"] = c.get("error") or f"{type(e).__name__}: {str(e).splitlines()[0][:200]}"
    return c


def visit(url, out):
    out.mkdir(parents=True, exist_ok=True)
    r = {"url": url, "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
         "hops": [], "downloads": [], "error": None}
    hosts = set()
    with sync_playwright() as p:
        # the container is the sandbox; Chromium's own one needs privileges we dropped
        browser = p.chromium.launch(chromium_sandbox=False)
        ctx = browser.new_context(user_agent=PHONE_UA, viewport={"width": 412, "height": 915},
                                  is_mobile=True, has_touch=True, accept_downloads=False)
        page = ctx.new_page()
        page.set_default_timeout(10000)  # screenshots and clicks, so one visit stays well inside the 90 s limit
        page.on("request", lambda q: hosts.add(urlsplit(q.url).hostname or ""))
        page.on("response", lambda s: r["hops"].append({"url": s.url, "status": s.status})
                if s.request.is_navigation_request() and s.frame == page.main_frame else None)
        page.on("download", lambda d: r["downloads"].append(
            {"url": d.url, "file": d.suggested_filename}))
        try:
            # not "load": ad-heavy sites never finish loading every tracker
            page.goto(url, timeout=20000, wait_until="domcontentloaded")
            page.wait_for_timeout(3000)  # let JS redirects and late forms appear
        except Exception as e:  # dead sites are a result, not a crash
            r["error"] = f"{type(e).__name__}: {str(e).splitlines()[0][:200]}"
        try:
            r.update(look(page))
            r["text"] = page.inner_text("body")[:3000] if page.query_selector("body") else ""
            (out / "page.html").write_text(page.content()[:2_000_000], encoding="utf-8")
            page.screenshot(path=str(out / "screenshot.png"))
        except Exception as e:
            r["error"] = r["error"] or f"{type(e).__name__}: {str(e).splitlines()[0][:200]}"
        if "title" in r and not SECRETS & set(r["asks_for"]):
            r["click"] = click_main(page, out)
        r["hosts"] = sorted(h for h in hosts if h)
        browser.close()
    r["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    (out / "result.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    return r


if __name__ == "__main__":
    res = visit(sys.argv[1], Path(sys.argv[2] if len(sys.argv) > 2 else "/out"))
    print(json.dumps({k: res.get(k) for k in ("final_url", "title", "asks_for", "error")}
                     | {"after_click": (res.get("click") or {}).get("asks_for")}))
