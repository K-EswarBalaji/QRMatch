"""Score the whole agent on the dev set, and the key experiment: SayDo with the claim vs. without it.

  python scripts/check_agent.py [--limit N]

Reuses the claims already read by check_claims.py (data/cache/claims_dev_<model>.jsonl) and the saved
safe-box visits, so nothing slow runs here. Writes reports/agent_dev.md and data/cache/agent_dev.jsonl.
"""
import argparse
import collections
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from check_websites import pages  # noqa: E402
from saydo import claim as claim_mod  # noqa: E402
from saydo.agent import scan  # noqa: E402
from saydo.rules import check_code  # noqa: E402
from saydo.web import check_website, verdict  # noqa: E402

DEV = ROOT / "data" / "benchmark" / "dev"


def no_claim_verdict(c, page):
    """The 'code only' baseline: same checks, but nothing read from the surroundings."""
    if c["kind"] == "website":
        return verdict(check_website(c["qr_text"], None, page))
    return verdict(check_code(c["qr_text"], None, ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    cases = [json.loads(l) for l in open(DEV / "cases.jsonl", encoding="utf-8")][: a.limit]
    claims_file = ROOT / "data" / "cache" / f"claims_dev_{claim_mod.TEXT_MODEL.replace(':', '_')}.jsonl"
    claims = {r["id"]: r["model"] for r in map(json.loads, open(claims_file, encoding="utf-8"))}
    seen = pages()
    cache = ROOT / "data" / "cache" / "agent_dev.jsonl"
    done = {r["id"]: r for r in map(json.loads, open(cache, encoding="utf-8"))} if cache.exists() else {}
    with open(cache, "a", encoding="utf-8") as fo:
        for i, c in enumerate(cases, 1):
            if c["id"] in done or c["id"] not in claims:
                continue
            r = scan(DEV / c["file"], visit=lambda u: seen.get(u), claim=claims[c["id"]])
            row = {"id": c["id"], "verdict": r["verdict"], "reason": r["reason"], "seconds": r.get("seconds", 0)}
            done[c["id"]] = row
            fo.write(json.dumps(row) + "\n")
            fo.flush()
            print(f"[{i}/{len(cases)}] {c['id']} {c['kind']:11} {c['label']:8} {r['verdict']:10} {r['reason'][:70]}", flush=True)

    t = collections.defaultdict(collections.Counter)
    wrong = []
    for c in cases:
        if c["id"] not in done:
            continue
        r = done[c["id"]]
        base = no_claim_verdict(c, seen.get(c["qr_text"]))
        key = c["label"]
        t[key]["n"] += 1
        t[key]["agent"] += r["verdict"] in c["acceptable"]
        t[key]["code_only"] += base in c["acceptable"]
        t[key]["agent_cant"] += r["verdict"] == "Can't tell"
        t[key]["code_only_cant"] += base == "Can't tell"
        t[key]["agent_alarm"] += r["verdict"] in ("Stop", "Caution")
        t[key]["code_only_alarm"] += base in ("Stop", "Caution")
        if r["verdict"] not in c["acceptable"]:
            wrong.append(f"- {c['id']} {c['kind']} {c['label']} -> {r['verdict']}: {r['reason'][:160]}")
    by_kind = collections.defaultdict(collections.Counter)
    for c in cases:
        if c["id"] in done:
            r = done[c["id"]]
            by_kind[c["kind"]]["n"] += 1
            by_kind[c["kind"]]["agent"] += r["verdict"] in c["acceptable"]
            by_kind[c["kind"]]["code_only"] += no_claim_verdict(c, seen.get(c["qr_text"])) in c["acceptable"]
    secs = [done[c["id"]]["seconds"] for c in cases if c["id"] in done]
    out = ["# The agent on the dev set", "",
           "Claims come from the picture or email (read by the claim reader), not from the case file. "
           "**code only** = the same checks with nothing read from the surroundings (the key experiment).", "",
           "| cases | n | agent right | code only right | agent Can't tell | code only Can't tell | agent warned | code only warned |", "|---|---|---|---|---|---|---|---|"]
    for k in ("harmful", "harmless"):
        x = t[k]
        out.append(f"| {k} | {x['n']} | {x['agent']} | {x['code_only']} | {x['agent_cant']} | {x['code_only_cant']} | {x['agent_alarm']} | {x['code_only_alarm']} |")
    out += ["", "| code type | n | agent right | code only right |", "|---|---|---|---|"]
    out += [f"| {k} | {v['n']} | {v['agent']} | {v['code_only']} |" for k, v in sorted(by_kind.items())]
    out += ["", "Warned = Stop or Caution. For harmless cases, warned = a false alarm.",
            f"Seconds per case here (claim and visit already done): median {statistics.median(secs):.1f}, slowest {max(secs):.1f}.",
            "", "## AI judge: tried and dropped (24 Dec 2026)", "",
            "A final AI step asking 'does the action fit the claim?' was tried with the local models. It was not reliable enough to change verdicts:",
            "- Qwen2.5 3B, first prompt: called only 3 of 30 harmless cases 'fits' (whole set: 22 of 193 harmless right).",
            "- Qwen2.5 3B, 'would a normal person be surprised by the kind of action?': 23 of 30 'fits' (7 false alarms in 30).",
            "- Qwen2.5 3B, naming the kind of action the claim asks for, compared by code: 32 of 193 harmless flagged; caught 55 of 80 swapped claims.",
            "- Qwen2.5 7B: 7 of 30 'fits' with the first prompt, and 473 s per case on this 16 GB laptop (memory swapping).",
            "So rules make the verdict; the model only reads who the claim is from.",
            "", "## Not right", ""] + wrong
    (ROOT / "reports" / "agent_dev.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out[:20]))


if __name__ == "__main__":
    main()
