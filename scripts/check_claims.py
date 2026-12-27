"""Score the claim reader on the dev set -> reports/claim_reading.md

  python scripts/check_claims.py [--limit N]

For each case: is the org read from the picture or email the org the case was made with? And is the
final verdict still right when SayDo uses the claim it read instead of the true one?
Results are saved per case in data/cache/claims_dev.jsonl, so a stopped run picks up where it was.
"""
import argparse
import collections
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import saydo.claim as claim  # noqa: E402
from saydo.claim import read_claim  # noqa: E402
from saydo.rules import check_code, verdict  # noqa: E402

DEV = ROOT / "data" / "benchmark" / "dev"


def norm(s):
    return " ".join(re.findall(r"[a-z0-9]+", (s or "").lower()))


def org_right(read, truth):
    """Same name, ignoring case, punctuation and spaces (OCR often drops spaces)."""
    r, t = norm(read).replace(" ", ""), norm(truth).replace(" ", "")
    return bool(t) and t in r and len(r) <= len(t) + 15


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--model", default=claim.TEXT_MODEL, help="Ollama text model that picks the org")
    a = ap.parse_args()
    claim.TEXT_MODEL = a.model
    CACHE = ROOT / "data" / "cache" / f"claims_dev_{a.model.replace(':', '_')}.jsonl"
    cases = [json.loads(l) for l in open(DEV / "cases.jsonl", encoding="utf-8")][: a.limit]
    done = {}
    if CACHE.exists():
        done = {r["id"]: r for r in map(json.loads, open(CACHE, encoding="utf-8"))}
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE, "a", encoding="utf-8") as fo:
        for i, c in enumerate(cases, 1):
            if c["id"] in done:
                continue
            path = DEV / c["file"]
            r = {"id": c["id"], "model": read_claim(path), "rule": read_claim(path, use_model=False)}
            done[c["id"]] = r
            fo.write(json.dumps(r) + "\n")
            fo.flush()
            print(f"[{i}/{len(cases)}] {c['id']} {c['format']:6} truth={c['claim']['org']!r} model={r['model']['org']!r} "
                  f"rule={r['rule']['org']!r} {r['model']['seconds']}s", flush=True)

    rows = collections.defaultdict(collections.Counter)
    secs = collections.defaultdict(list)
    wrong = []
    for c in cases:
        r = done[c["id"]]
        truth_v = verdict(check_code(c["qr_text"], c["claim"]["org"], c["claim"]["says"]))
        for how in ("model", "rule"):
            got = r[how]
            ok = org_right(got["org"], c["claim"]["org"])
            v = verdict(check_code(c["qr_text"], got["org"], got["says"]))
            rows[(how, c["format"])]["n"] += 1
            rows[(how, c["format"])]["org"] += ok
            rows[(how, c["format"])]["verdict"] += v in c["acceptable"]
            rows[(how, c["format"])]["same"] += v == truth_v
            secs[how].append(got["seconds"])
            if how == "model" and not ok:
                wrong.append(f"- {c['id']} {c['format']}: truth {c['claim']['org']!r}, read {got['org']!r} ({got['how']})")
    out = [f"# Claim reading on the dev set ({len(cases)} cases, text model {a.model})", "",
           "**model** = OCR + local text model picks the org; **rule** = OCR + biggest line of text (emails: sender name). "
           "'Verdict right' uses the claim read from the picture; the checks are the same as in phase 3.", "",
           "| reader | format | cases | org right | verdict right | same verdict as with the true claim |", "|---|---|---|---|---|---|"]
    for (how, fmt), n in sorted(rows.items()):
        out.append(f"| {how} | {fmt} | {n['n']} | {n['org']} | {n['verdict']} | {n['same']} |")
    for how in ("model", "rule"):
        tot = collections.Counter()
        for (h, _), n in rows.items():
            if h == how:
                tot.update(n)
        out.append(f"| **{how}** | **all** | {tot['n']} | {tot['org']} | {tot['verdict']} | {tot['same']} |")
    out += ["", "Seconds per case: " + ", ".join(
        f"{h} median {statistics.median(s):.1f}, slowest {max(s):.1f}" for h, s in secs.items()), "",
        "## Org read wrong by the model reader", ""] + wrong
    (ROOT / "reports" / f"claim_reading_{a.model.replace(':', '_')}.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out[:20]))


if __name__ == "__main__":
    main()
