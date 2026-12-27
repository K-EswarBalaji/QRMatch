"""Phase 6: score SayDo and three simpler methods on one split of the test collection.

  python scripts/final_test.py --split dev      # regression check, reuses the claims already read
  python scripts/final_test.py --split final    # the locked set: SayDo reads every picture itself, ONCE
  python scripts/final_test.py --split final2   # a second unseen set, for changes made after the final test

The final run stores every verdict in data/cache/final_test_final.jsonl together with a fingerprint of the code.
Later calls only re-score those stored verdicts; they never scan a final case again, and they stop if the code changed
halfway through a run. Writes reports/final_test_<split>.md and .json.
"""
import argparse
import collections
import hashlib
import json
import math
import statistics
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from check_agent import no_claim_verdict  # noqa: E402
from check_websites import pages  # noqa: E402
from saydo import claim as claim_mod  # noqa: E402
from saydo.agent import scan  # noqa: E402
from saydo.web import load_blocklist  # noqa: E402

WARN = ("Stop", "Caution")
SYSTEMS = {"saydo": "SayDo", "no_claim": "SayDo without the claim", "image_ai": "AI that sees only the code", "blocklist": "Blocklist",
           "blocklist_best": "Blocklist, best case"}


def fingerprint():
    h = hashlib.sha256()
    for f in sorted([*(ROOT / "saydo").glob("*.py"), ROOT / "data/models/sticker.json"]):
        h.update(f.read_bytes())
    return h.hexdigest()[:12]


def modules(text):
    """The code's black and white squares, always drawn as version 13 (69 x 69), as in Trad and Chehab's method."""
    import segno
    return np.array([list(r) for r in segno.make(text, version=13, error="l", micro=False).matrix], dtype=np.uint8).ravel()


def image_answers(test_codes):
    """Learns harmful / harmless from the pattern of 1,000 labelled codes (Mendeley), without the ones used as test cases.
    Returns {code text: harmful?} for the test codes; training takes minutes, so the answers are saved."""
    saved = ROOT / "data/cache/image_ai.json"
    if saved.exists():
        r = json.loads(saved.read_text(encoding="utf-8"))
        if all(t in r["answers"] for t in test_codes if len(t.encode()) <= 425):
            return r["answers"], r["info"]
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.model_selection import cross_val_score
    from saydo.decode import decode_path
    cache = ROOT / "data/cache/mendeley_links.json"
    if not cache.exists():
        base = next((ROOT / "data/raw/mendeley_qr1000/qr1000").glob("*"))
        rows = []
        for f in sorted(base.rglob("*.png")):
            c = decode_path(f)
            if c:
                rows.append([c[0].text, int("malicious" in str(f.relative_to(base)).lower())])
        cache.write_text(json.dumps(rows), encoding="utf-8")
    rows = [(t, y) for t, y in json.loads(cache.read_text(encoding="utf-8")) if t not in test_codes and len(t.encode()) <= 425]
    X, y = np.array([modules(t) for t, _ in rows]), np.array([y for _, y in rows])
    m = HistGradientBoostingClassifier(random_state=0)
    cv = cross_val_score(m, X, y, cv=5).mean()
    m.fit(X, y)
    info = {"train": len(y), "harmful": int(y.sum()), "cv_accuracy": round(float(cv), 3)}
    short = [t for t in sorted(test_codes) if len(t.encode()) <= 425]  # longer ones don't fit version 13: counted as not warned
    answers = dict(zip(short, map(bool, m.predict(np.array([modules(t) for t in short])))))
    saved.write_text(json.dumps({"answers": answers, "info": info}), encoding="utf-8")
    return answers, info


def interval(k, n):
    """95% Wilson interval, in percent."""
    if not n:
        return 0, 0
    z, p = 1.96, k / n
    mid, half, d = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)), 1 + z * z / n
    return round(100 * (mid - half) / d), round(100 * (mid + half) / d)


def sign_test(a, b):
    """Exact two-sided McNemar test on the cases where only one of the two methods is right."""
    n = a + b
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(a, b) + 1)) / 2 ** n) if n else 1.0


def run(split, cases, base, seen):
    cache = ROOT / "data" / "cache" / f"final_test_{split}.jsonl"
    code = fingerprint()
    done = {r["id"]: r for r in map(json.loads, open(cache, encoding="utf-8"))} if cache.exists() else {}
    todo = [c for c in cases if c["id"] not in done]
    if todo and any(r["code"] != code for r in done.values()):
        sys.exit("The code changed in the middle of a run; the stored verdicts belong to another version.")
    claims = {}
    if split == "dev":
        f = ROOT / "data" / "cache" / f"claims_dev_{claim_mod.TEXT_MODEL.replace(':', '_')}.jsonl"
        claims = {r["id"]: r["model"] for r in map(json.loads, open(f, encoding="utf-8"))}
    with open(cache, "a", encoding="utf-8") as fo:
        for i, c in enumerate(todo, 1):
            t = time.time()
            r = scan(base / c["file"], visit=lambda u: seen.get(u), claim=claims.get(c["id"]))
            row = {"id": c["id"], "code": code, "verdict": r["verdict"], "reason": r["reason"], "claim": r.get("claim"),
                   "findings": [f for f in r.get("findings", [])], "seconds": round(time.time() - t, 1)}
            done[c["id"]] = row
            fo.write(json.dumps(row) + "\n")
            fo.flush()
            print(f"[{i}/{len(todo)}] {row['seconds']} s", flush=True)  # no verdicts on screen while the locked set runs
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "final", "final2", "final3"], required=True)
    a = ap.parse_args()
    base = ROOT / "data" / "benchmark" / a.split
    cases = [json.loads(l) for l in open(base / "cases.jsonl", encoding="utf-8")]
    seen = pages()
    if a.split in ("final2", "final3"):  # their links come from a live test, which saves each visit under the link's hash
        for c in cases:
            page = ROOT / "data/snapshots" / hashlib.sha1(c["qr_text"].encode()).hexdigest()[:12] / "result.json"
            if c["kind"] == "website" and page.exists():
                seen[c["qr_text"]] = json.loads(page.read_text(encoding="utf-8"))
    done = run(a.split, cases, base, seen)

    everything = [json.loads(l)["qr_text"] for f in (ROOT / "data/benchmark").glob("*/cases.jsonl") for l in open(f, encoding="utf-8")]
    image_ai, info = image_answers(set(everything))
    listed = load_blocklist()
    feed = {u.strip().rstrip("/").lower() for u in (ROOT / "data/raw/openphish/feed_2026-12-22.txt").read_text().splitlines()}
    rows = []
    for c in cases:
        link = c["qr_text"].strip().rstrip("/").lower()
        rows.append({**c, "out": done[c["id"]], "warned": {
            "saydo": done[c["id"]]["verdict"] in WARN,
            "no_claim": no_claim_verdict(c, seen.get(c["qr_text"])) in WARN,
            "image_ai": image_ai.get(c["qr_text"], False),
            "blocklist": link in listed,
            "blocklist_best": link in feed or (c["label"] == "harmful" and c.get("link_source") == "mendeley")}})
    bad, good = [r for r in rows if r["label"] == "harmful"], [r for r in rows if r["label"] == "harmless"]
    # a Caution the case file itself accepts (open Wi-Fi, a priced paid text) is fair, so it is not a false alarm for any method
    fair = lambda r: "Caution" in r["acceptable"]
    res = {"split": a.split, "code": fingerprint(), "ran_with": sorted({r["code"] for r in done.values()}), "n": len(rows), "image_ai": info, "systems": {}}
    md = [f"# Test results: {a.split} set ({len(bad)} harmful, {len(good)} harmless)", "",
          "Warned = Stop or Caution. False alarm = a warning on a harmless code, except where the case file itself says a Caution is fair.", "",
          "| method | harmful caught | 95% range | false alarms | 95% range |", "|---|---|---|---|---|"]
    for k, name in SYSTEMS.items():
        hit = sum(r["warned"][k] for r in bad)
        fa = sum(r["warned"][k] and not (fair(r) and (k != "saydo" or r["out"]["verdict"] == "Caution")) for r in good)
        (l, h), (fl, fh) = interval(hit, len(bad)), interval(fa, len(good))
        res["systems"][k] = {"caught": hit, "false_alarms": fa, "caught_range": [l, h], "false_range": [fl, fh]}
        md.append(f"| {name} | {hit} of {len(bad)} ({100 * hit / len(bad):.0f}%) | {l}-{h}% | {fa} of {len(good)} ({100 * fa / len(good):.0f}%) | {fl}-{fh}% |")
    web = {lab: [r for r in rows if r["label"] == lab and r["kind"] == "website"] for lab in ("harmful", "harmless")}
    res["links_only"] = {k: [sum(r["warned"][k] for r in web[lab]) for lab in web] + [len(web[lab]) for lab in web] for k in SYSTEMS}
    md += ["", "| website links only | harmful caught | false alarms |", "|---|---|---|"]
    md += [f"| {SYSTEMS[k]} | {x[0]} of {x[2]} | {x[1]} of {x[3]} |" for k, x in res["links_only"].items()]
    only = sum(r["warned"]["saydo"] and not r["warned"]["no_claim"] for r in bad)
    lost = sum(r["warned"]["no_claim"] and not r["warned"]["saydo"] for r in bad)
    res["claim_effect"] = {"only_with_claim": only, "only_without": lost, "p": sign_test(only, lost)}
    md += ["", f"Key experiment, harmful codes: {only} caught only with the claim, {lost} only without it (exact McNemar p = {res['claim_effect']['p']:.2g})."]
    for title, key in (("code type", "kind"), ("format", "format"), ("link source", "link_source")):
        groups = collections.defaultdict(collections.Counter)
        for r in rows:
            g = groups[r.get(key) or "not a link"]
            g[r["label"]] += 1
            g[r["label"] + "_right"] += r["out"]["verdict"] in r["acceptable"]
            g["nc_" + r["label"]] += r["warned"]["no_claim"]
        res[key] = {k: dict(v) for k, v in groups.items()}
        md += ["", f"| {title} | harmful right | without the claim | harmless right |", "|---|---|---|---|"]
        md += [f"| {k} | {v['harmful_right']} of {v['harmful']} | {v['nc_harmful']} | {v['harmless_right']} of {v['harmless']} |" for k, v in sorted(groups.items())]
    v = collections.Counter((r["label"], r["out"]["verdict"]) for r in rows)
    res["verdicts"] = {f"{x}/{y}": n for (x, y), n in v.items()}
    look = [r for r in good if r["lookalike"]]
    res["lookalikes"] = [sum(r["out"]["verdict"] in r["acceptable"] for r in look), len(look)]
    secs = [r["out"]["seconds"] for r in rows]
    res["seconds"] = {"median": statistics.median(secs), "p90": sorted(secs)[int(.9 * len(secs))], "max": max(secs)}
    md += ["", "| | " + " | ".join(("Stop", "Caution", "Can't tell", "Safe")) + " |", "|---|---|---|---|---|"]
    md += [f"| {lab} | " + " | ".join(str(v[(lab, x)]) for x in ("Stop", "Caution", "Can't tell", "Safe")) + " |" for lab in ("harmful", "harmless")]
    md += ["", f"Harmless look-alikes right: {res['lookalikes'][0]} of {res['lookalikes'][1]}.",
           f"Seconds per case (visits already saved): median {res['seconds']['median']}, 90% under {res['seconds']['p90']}, slowest {res['seconds']['max']}.",
           f"Image AI: trained on {info['train']} codes, {100 * info['cv_accuracy']:.0f}% right in 5-fold cross-validation on them.",
           f"Code version {', '.join(res['ran_with'])}.", "", "## Not right", ""]
    md += [f"- {r['id']} {r['kind']} {r['label']} -> {r['out']['verdict']}: {r['out']['reason'][:170]}" for r in rows if r["out"]["verdict"] not in r["acceptable"]]
    (ROOT / "reports" / f"final_test_{a.split}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (ROOT / "reports" / f"final_test_{a.split}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
