"""Read the claim around a QR code: who it says it is from (org) and what it says (says).

Pictures: RapidOCR reads the words (about 3.5 s on a laptop processor), then a local text model picks out
the org (about 7 s once loaded). Emails: sender, subject and body are read directly. If Ollama isn't
running, the org falls back to the line in the biggest letters, usually the header or brand.
Tesseract missed tilted photos and white-on-dark headers; the vision model (Qwen2.5-VL) took about
2 minutes a picture on this processor, so it is only a fallback when OCR finds no words at all.
OCR often drops the spaces between words ('GettheNetflixapp'), so the checks compare text without spaces.
"""
import base64
import email
import json
import re
import time
from email import policy
from html import unescape
from pathlib import Path

import cv2
import numpy as np
import requests

OLLAMA = "http://localhost:11434/api/generate"
# 3b matched 7b on 30 dev cases (org right 24 vs 24) at 10 s instead of 16 s a case
TEXT_MODEL, VISION_MODEL = "qwen2.5:3b-instruct", "qwen2.5vl:3b"
OCR_SIDE = 960  # longest side fed to OCR: smaller is faster, bigger keeps small print
# words every QR poster prints that say nothing about who it is from (OCR may drop the spaces)
BOILER = re.compile(r"scan\s*(with|using)\s*your\s*phone('s)?\s*camera\.?|scan\s*the\s*qr\s*code\s*with\s*your\s*phone\s*camera\.?", re.I)

ORG_PROMPT = ('Text found around a QR code ({where}); spaces between words may be missing:\n"""{text}"""\n'
              'Who does it CLAIM to be from: the brand, shop, organisation or person named? '
              'Copy the name as written, with normal spaces; do not judge whether it is genuine. '
              'Reply with JSON only: {{"org": "<name>"}} or {{"org": ""}} if no name is given.')
VISION_PROMPT = ('This picture contains a QR code. Reply with JSON only: {"org": "the brand, shop, organisation or person '
                 'it claims to be from", "says": "all other words in the picture, word for word"}')
_ocr = None


def _ollama(model, prompt, image=None, timeout=300):
    body = {"model": model, "prompt": prompt, "stream": False, "format": "json",
            "options": {"temperature": 0}, "keep_alive": "30m"}
    if image:
        body["images"] = [base64.b64encode(image).decode()]
    r = requests.post(OLLAMA, json=body, timeout=timeout)
    r.raise_for_status()
    return json.loads(r.json()["response"])


def ocr_lines(path):
    """Lines of text with their letter height, top to bottom."""
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR  # loads its models once (about 1 s)
        _ocr = RapidOCR()
    img = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return []
    if max(img.shape[:2]) > OCR_SIDE:
        k = OCR_SIDE / max(img.shape[:2])
        img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    res, _ = _ocr(img, use_cls=False)
    out = []
    for box, text, score in res or []:
        if float(score) < 0.5:
            continue
        ys = [p[1] for p in box]
        out.append({"text": text, "height": max(ys) - min(ys), "top": min(ys)})
    return sorted(out, key=lambda l: l["top"])


def biggest_line(lines):
    """Fallback org: the line in the biggest letters, which on posters is usually the brand or header."""
    named = [l for l in lines if len(re.sub(r"[^A-Za-z]", "", l["text"])) >= 3]
    return max(named, key=lambda l: l["height"])["text"] if named else ""


def pick_org(text, where, fallback):
    try:
        org = _ollama(TEXT_MODEL, ORG_PROMPT.format(text=text[:1500], where=where)).get("org", "")
        org = org.strip() if isinstance(org, str) else ""
        if re.match(r"scan\s*(to|here|me|now|and)\b|scan\s*to", org, re.I):  # a call to action, not a name ("Scan to donate")
            return fallback, "text_model_rejected"
        return (org, "text_model") if org else (fallback, "text_model_empty")
    except (requests.RequestException, ValueError, KeyError):
        return fallback, "biggest_line"


def read_picture(path, use_model=True):
    lines = ocr_lines(path)
    says = BOILER.sub("", " ".join(l["text"] for l in lines)).strip()
    if not says and use_model:  # nothing readable: logo-only or very blurry; slow, but better than nothing
        try:
            r = _ollama(VISION_MODEL, VISION_PROMPT, Path(path).read_bytes(), timeout=600)
            return {"org": r.get("org", ""), "says": r.get("says", ""), "how": "vision_model"}
        except (requests.RequestException, ValueError):
            return {"org": "", "says": "", "how": "nothing_read"}
    fallback = biggest_line(lines)
    org, how = pick_org(says, "a poster or sticker", fallback) if use_model else (fallback, "biggest_line")
    return {"org": org, "says": says, "how": how}


def _body_text(msg):
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    t = part.get_content()
    if part.get_content_type() == "text/html":
        t = unescape(re.sub(r"<[^>]+>", " ", t))
    return " ".join(t.split())


def read_email(path, use_model=True):
    msg = email.message_from_bytes(Path(path).read_bytes(), policy=policy.default)
    name, addr = email.utils.parseaddr(str(msg.get("From", "")))
    subject = str(msg.get("Subject", ""))
    body = BOILER.sub("", _body_text(msg)).strip()
    says = f"{subject}. {body}".strip(". ")
    if use_model:
        org, how = pick_org(f"From: {name}\nSubject: {subject}\n{body}", "an email", name)
    else:
        org, how = name, "sender_name"
    return {"org": org or name, "says": says, "sender": addr, "sender_name": name, "how": how}


def read_claim(path, use_model=True):
    """{'org', 'says', 'how', 'seconds'} for a picture or an .eml file."""
    t = time.time()
    path = Path(path)
    c = read_email(path, use_model) if path.suffix.lower() == ".eml" else read_picture(path, use_model)
    c["seconds"] = round(time.time() - t, 2)
    return c
