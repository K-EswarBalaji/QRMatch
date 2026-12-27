"""Phase 1 check: how many codes are found, read and sorted into the right action type.

    python scripts/check_phase1.py [--bangla N]      writes reports/phase1_check.md

Sets:
  generated   all action types, known answers, with photo-like damage (seeded, rebuilt each run)
  mendeley    1,000 harmful/harmless link QR images (all should be 'website')
  banglaqr    sample of 50,000 merchant payment QR images (all should be 'payment')
  surfaces    real photos of QR codes on flat and curved surfaces (reads only; no answers given)
"""
import argparse, collections, csv, pathlib, random, sys, time
import cv2, numpy as np, segno
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saydo.decode import decode_image, decode_path
from saydo.actions import classify
from photo_effects import photo_like

RAW = ROOT / "data" / "raw"
GEN = ROOT / "data" / "generated" / "phase1"
rng = random.Random(1611)

# ------------------------------------------------------------------ generated set
def payloads():
    r = lambda n: "".join(rng.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(n))
    shops = ["Ravi Store", "Apollo Pharmacy", "Brew & Co", "City Parking", "Green Mart", "Sai Medicals"]
    yield from (("website", f"https://{r(8)}.{rng.choice(['com','in','top','xyz','co.in'])}/{r(5)}?id={r(10)}") for _ in range(30))
    yield from (("website", f"www.{r(7)}.in/{r(4)}") for _ in range(10))
    yield from (("payment", f"upi://pay?pa={r(8)}@{rng.choice(['ybl','okaxis','paytm','oksbi'])}&pn={rng.choice(shops).replace(' ', '%20')}"
                 + (f"&am={rng.randint(10, 9999)}" if rng.random() < .5 else "") + "&cu=INR") for _ in range(30))
    def tlv(t, v): return f"{t}{len(v):02d}{v}"
    yield from (("payment", tlv("00", "01") + tlv("01", "11") + tlv("26", tlv("00", "A000000524") + tlv("01", f"{r(8)}@okaxis"))
                 + tlv("52", "5411") + tlv("53", "356") + tlv("58", "IN") + tlv("59", rng.choice(shops)) + tlv("60", "Pune") + tlv("63", "1A2B"))
                for _ in range(10))
    yield from (("wifi", f"WIFI:T:{rng.choice(['WPA', 'WEP', 'nopass'])};S:{rng.choice(['Brew_Guest', 'Free_Public_WiFi', 'Airport WiFi'])} {r(3)};P:{r(10)};;") for _ in range(40))
    yield from (("app_install", rng.choice([f"https://{r(8)}.com/app/{r(5)}.apk", f"https://play.google.com/store/apps/details?id=com.{r(6)}",
                                            f"market://details?id=com.{r(6)}"])) for _ in range(40))
    yield from (("message", rng.choice([f"SMSTO:5{rng.randint(1000, 9999)}:JOIN {r(4).upper()}", f"mailto:{r(6)}@{r(5)}.com?subject=Hello"])) for _ in range(20))
    yield from (("call", f"tel:+{rng.choice(['91', '44', '882'])}{rng.randint(10**8, 10**10)}") for _ in range(20))
    yield from (("contact", f"BEGIN:VCARD\nVERSION:3.0\nFN:{rng.choice(['SBI Customer Care', 'Ravi Kumar', 'HDFC Help'])}\nTEL:+91{rng.randint(10**9, 10**10 - 1)}\nEND:VCARD") for _ in range(40))
    yield from (("crypto", rng.choice([f"bitcoin:bc1q{r(38)}?amount=0.0{rng.randint(1, 9)}", "ethereum:0x" + "".join(rng.choice("0123456789abcdef") for _ in range(40))])) for _ in range(40))

def build_generated():
    GEN.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, (kind, text) in enumerate(payloads()):
        q = segno.make(text, error=rng.choice("lmq"))
        img = (1 - np.array(q.matrix, np.uint8)) * 255
        img = cv2.resize(cv2.copyMakeBorder(img, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255), None, fx=6, fy=6, interpolation=cv2.INTER_NEAREST)
        name = f"{i:04d}_{kind}.jpg"
        (GEN / name).write_bytes(photo_like(img, rng).tobytes())
        rows.append((name, kind, text))
    with open(GEN / "answers.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("file", "kind", "text"), *rows])
    return rows

# ------------------------------------------------------------------ runners
def run(items):
    """items: (path, expected_kind or None, expected_text or None). Returns per-item results."""
    out = []
    for path, kind, text in items:
        found = decode_path(path)
        got = [classify(f.text) for f in found]
        out.append({"file": path.name, "read": bool(found), "kinds": [a.kind for a in got], "texts": [f.text for f in found],
                    "expect": kind, "text_ok": (text in [f.text for f in found]) if text else None,
                    "kind_ok": (kind in [a.kind for a in got]) if kind else None})
    return out

def summary(name, res, note=""):
    n = len(res)
    read = sum(r["read"] for r in res)
    kinds = collections.Counter(k for r in res for k in r["kinds"])
    lines = [f"### {name}", note, "", f"- Images: {n}", f"- At least one code read: **{read} ({read / n:.1%})**"]
    if res and res[0]["expect"]:
        ok = sum(bool(r["kind_ok"]) for r in res)
        lines.append(f"- Read **and** sorted into the right action type: **{ok} ({ok / n:.1%})**")
    if res and res[0]["text_ok"] is not None:
        t = sum(bool(r["text_ok"]) for r in res)
        lines.append(f"- Read text exactly matches what was encoded: {t} ({t / n:.1%})")
    lines.append("- Action types found: " + ", ".join(f"{k} {v}" for k, v in kinds.most_common()))
    return lines

def by_kind(res):
    lines = ["", "| Action type | Images | Read and sorted correctly |", "|---|---|---|"]
    groups = collections.defaultdict(list)
    for r in res:
        groups[r["expect"]].append(r)
    for k, g in sorted(groups.items()):
        ok = sum(bool(r["kind_ok"]) for r in g)
        lines.append(f"| {k} | {len(g)} | {ok} ({ok / len(g):.0%}) |")
    return lines

def failures(res, k=8):
    bad = [r for r in res if r["kind_ok"] is False or (r["kind_ok"] is None and not r["read"])]
    if not bad:
        return []
    out = ["", f"Examples of failures ({len(bad)} total):", ""]
    for r in bad[:k]:
        out.append(f"- `{r['file']}`: expected {r['expect']}, got {r['kinds'] or 'nothing read'}"
                   + (f" from `{r['texts'][0][:70]}`" if r["texts"] else ""))
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bangla", type=int, default=5000, help="BanglaQR sample size (0 = all)")
    a = ap.parse_args()
    report = ["# Phase 1 check: finding, reading and sorting QR codes", "", f"Run on {time.strftime('%Y-%m-%d %H:%M')}.", ""]
    t0 = time.time()

    rows = build_generated()
    res = run([(GEN / f, k, t) for f, k, t in rows])
    report += summary("Generated codes with photo-like damage", res,
                      "Every action type, placed on a poster and tilted, rotated, blurred, unevenly lit, noisy and JPEG-compressed.") + by_kind(res) + failures(res) + [""]

    mdir = next((RAW / "mendeley_qr1000" / "qr1000").glob("*"))
    items = [(p, "website", None) for p in sorted(mdir.rglob("*.png"))]
    res = run(items)
    report += summary("Mendeley 1,000 harmful and harmless link QR images", res) + failures(res) + [""]

    bq = RAW / "banglaqr"
    imgs = sorted(bq.glob("benign/**/*.png")) + sorted(bq.glob("malicious/**/*.png"))
    if imgs:
        if a.bangla:
            imgs = random.Random(7).sample(imgs, min(a.bangla, len(imgs)))
        res = run([(p, "payment", None) for p in imgs])
        report += summary(f"BanglaQR-Quish ({len(imgs):,} images sampled from 50,000)", res,
                          "Merchant payment codes in the EMV format; harmful ones have a changed account or an injected link.") + failures(res) + [""]

    sdir = RAW / "qr_surfaces" / "qr_codes_in_surfaces"
    photos = sorted(p for p in sdir.rglob("*") if p.parent.name == "images" and p.suffix.lower() in (".jpg", ".jpeg", ".png")) if sdir.exists() else []
    if photos:
        import json, functools
        @functools.cache
        def original(folder, oid):  # the clean code each photo shows; its text is the right answer
            f = decode_path(folder / "bitmaps" / f"{oid}.png")
            return f[0].text if f else None
        def expected(p):
            ann = p.parent.parent / "annotations" / f"{p.stem}.json"
            return original(p.parent.parent, json.loads(ann.read_text())["id_original"]) if ann.exists() else None
        res = run([(p, None, expected(p)) for p in photos])
        groups = collections.defaultdict(list)
        for p, r in zip(photos, res):
            groups[p.relative_to(sdir).parts[0]].append(r)
        report += [f"### Real photos of QR codes on different surfaces ({len(photos)} photos)", "",
                   "'flat' and 'random' are real phone photos (random = bent, folded, curved surfaces); 'synthetic_small' are small"
                   " computer-made codes. The right text comes from the clean original each photo shows (photos without an annotation have no answer).", "",
                   "| Folder | Photos | Code read | Read text is exactly right |", "|---|---|---|---|"]
        for g, rs in sorted(groups.items()):
            ok = sum(r["read"] for r in rs)
            known = [r for r in rs if r["text_ok"] is not None]
            right = f"{sum(r['text_ok'] for r in known)} of {len(known)} ({sum(r['text_ok'] for r in known) / len(known):.0%})" if known else "no answers"
            report.append(f"| {g} | {len(rs)} | {ok} ({ok / len(rs):.0%}) | {right} |")
        miss = [r["file"] for r in res if not r["read"]]
        report.append(f"- Photos with no code read: {len(miss)}" + (f" (e.g. {', '.join(miss[:5])})" if miss else ""))
        report.append("- Action types found: " + ", ".join(f"{k} {v}" for k, v in collections.Counter(k for r in res for k in r["kinds"]).most_common()))
        report.append("")

    report.append(f"Total time: {time.time() - t0:.0f} s.")
    out = ROOT / "reports" / "phase1_check.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))

if __name__ == "__main__":
    main()
