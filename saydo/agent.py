"""One scan, start to finish: decode -> read the claim (+ safe visit at the same time) -> checks -> decide.

Rules choose the checks for each kind of code (an AI planning each step took about 10 s a step on this
laptop's processor). The local text model reads who the claim is from; rules make the verdict. An AI judge
of "does the action fit the claim" was tried and dropped: the 3B model wrongly flagged 17-23% of harmless
dev cases and the 7B model was too slow on 16 GB RAM (see reports/agent_dev.md). Every step is in `steps`.
"""
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2

from saydo import claim as claim_mod
from saydo import sticker
from saydo.actions import classify
from saydo.decode import decode_path
from saydo.rules import check_code
from saydo.web import Finding, brand_check, check_website, verdict


def describe(a):
    f = a.fields
    return {"website": lambda: f"opens the website {f.get('url')}",
            "payment": lambda: f"pays {f.get('name') or '?'} ({f.get('payee')})" + (f" Rs {f['amount']}" if f.get("amount") else ""),
            "wifi": lambda: f"joins the Wi-Fi network '{f.get('ssid')}' ({'no password' if f.get('security') == 'none' else 'with password'})",
            "app_install": lambda: f"installs the app {f.get('app_id') or f.get('url')}",
            "message": lambda: f"sends a message to {f.get('number') or f.get('to')}",
            "call": lambda: f"calls {f.get('number')}",
            "contact": lambda: f"saves the contact '{f.get('name')}' with {', '.join(f.get('phones', []))}",
            "crypto": lambda: f"sends {f.get('coin')} to {f.get('address')}",
            }.get(a.kind, lambda: f"{a.kind}: {a.raw[:80]}")()


PHOTO = (".png", ".jpg", ".jpeg", ".webp")


def sticker_check(path, code, others=()):
    """Photos only: do another code's corner squares show around this one, as when a sticker is pasted over it?
    Caution, never Stop: a shop's genuine code can itself be a sticker. No false alarms on 158 real photos."""
    if path.suffix.lower() not in PHOTO or code.where != "image":
        return None
    grey = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if grey is None:
        return None
    if sticker.overlapping_codes(grey, code.corners, [o.corners for o in others if o.where == code.where]):
        return Finding("caution", "codes_overlap", "Parts of another QR code show around this one, as when a sticker is pasted over a real code. "
                       "Check the name your payment app shows before paying, or ask the staff.")
    return None  # sticker.is_sticker (the learned look check) is not used: it warned on 19 of 158 clean real photos


def sender_check(c):
    """An email that names a known brand but comes from a domain that isn't the brand's."""
    domain = (c.get("sender") or "").rpartition("@")[2]
    if not (domain and c.get("org")):
        return None
    f = brand_check(c["org"], domain)
    if f.level == "stop":
        return Finding("stop", "sender_not_brand", f"The email says it is from {c['org']}, but it was sent from {domain}.")
    return None


def scan(path, visit=None, claim=None, use_model=True, on_step=None):
    """visit(url) -> safe-box result dict or None; claim = an already-read claim (tests and scoring reuse it);
    on_step(steps) is called after each step, so the phone can show progress."""
    t0, steps = time.time(), []

    def step(plan, tool, result):
        steps.append({"plan": plan, "tool": tool, "result": result, "at": round(time.time() - t0, 1)})
        if on_step:
            on_step(list(steps))

    path = Path(path)
    codes = decode_path(path)
    step("Find and read the QR code", "decode", [c.text[:120] for c in codes] or "no QR code found")
    if not codes:
        grey = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE) if path.suffix.lower() in PHOTO else None
        if grey is not None and sticker.overlapping_codes(grey):
            step("Look for codes on top of each other", "sticker_check", "more than one code's corner squares")
            return {"verdict": "Caution", "steps": steps,
                    "reason": "Two QR codes seem to overlap here, as when a sticker is pasted over a real code. Don't pay with it; ask the staff."}
        return {"verdict": "Can't tell", "reason": "No QR code could be read. Try a closer, steadier photo.", "steps": steps}
    a = classify(codes[0].text)
    action_text = describe(a)
    step("Work out what scanning would do", "classify", action_text)

    with ThreadPoolExecutor(2) as pool:  # reading the claim and visiting the link run at the same time
        c_job = pool.submit(lambda: claim or claim_mod.read_claim(path, use_model=use_model))
        p_job = pool.submit(visit, a.fields["url"]) if a.kind == "website" and visit else None
        c = c_job.result()
        step("Read who the surroundings claim to be from", "read_claim", {"org": c.get("org"), "says": c.get("says", "")[:200]})
        page = p_job.result() if p_job else None
        if p_job:
            step("Open the link in the safe box", "safe_visit",
                 {k: (page or {}).get(k) for k in ("final_url", "title", "asks_for", "error")} if page else "visit failed")

    if a.kind == "website":
        findings = check_website(a.fields["url"], c.get("org"), page)
        step("Check the website against the claim", "website_checks", [f.code for f in findings])
    else:
        findings = check_code(a.raw, c.get("org"), c.get("says", ""))
        step(f"Check the {a.kind.replace('_', ' ')} against the claim", f"{a.kind}_rules", [f.code for f in findings])
    if f := sender_check(c):
        findings.append(f)
        step("Check who sent the email", "sender_check", f.code)
    if len({x.text for x in codes}) > 1:
        findings.append(Finding("caution", "two_codes", "There are two different QR codes here; one may be a sticker over the other."))
        step("Look for a second code", "decode", "two different codes")
    if f := sticker_check(path, codes[0], codes[1:]):
        findings.append(f)
        step("Look for a sticker pasted over the code", "sticker_check", f.code)

    v = verdict(findings)
    reason = next((f.why for f in findings if f.level == "stop"), "")
    reason = reason or next((f.why for f in findings if f.level in ("caution", "unknown")), "") or "What the code does matches what it claims."
    out = {"verdict": v, "reason": reason, "action": action_text, "claim": c,
           "findings": [f.__dict__ for f in findings], "steps": steps, "seconds": round(time.time() - t0, 1)}
    if v != "Stop" and a.kind == "payment" and a.fields.get("name"):  # on Stop this would name the scammer as the right payee
        out["check_before_paying"] = f"Before paying, check that your UPI app shows the name '{a.fields['name']}'."
    return out
