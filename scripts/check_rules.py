"""Score the payment, Wi-Fi, app, message, call, contact and crypto rules on the dev set -> reports/code_rules.md

  python scripts/check_rules.py

Dev set only: the final set stays locked until phase 6.
"""
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saydo.rules import check_code, verdict  # noqa: E402


def main():
    cases = [c for c in map(json.loads, open(ROOT / "data/benchmark/dev/cases.jsonl", encoding="utf-8"))
             if c["kind"] != "website"]
    rows, wrong = collections.Counter(), []
    for c in cases:
        f = check_code(c["qr_text"], c["claim"]["org"], c["claim"]["says"])
        v = verdict(f)
        ok = v in c["acceptable"]
        rows[(c["kind"], c["label"], ok)] += 1
        if not ok:
            wrong.append((c, v, f))
    out = ["# Payment, Wi-Fi, app and other code rules on the dev test collection", "",
           "| code type | harmful right | harmless right |", "|---|---|---|"]
    for kind in sorted({k for k, _, _ in rows}):
        cell = lambda lab: f"{rows[(kind, lab, True)]} / {rows[(kind, lab, True)] + rows[(kind, lab, False)]}"
        out.append(f"| {kind} | {cell('harmful')} | {cell('harmless')} |")
    out += ["", f"Not right: {len(wrong)} of {len(cases)}", ""]
    for c, v, f in wrong:
        out.append(f"- {c['id']} {c['kind']} {c['label']} `{c['qr_text'][:70]!r}` ({c['claim']['org']}) -> {v}: "
                   + "; ".join(x.why for x in f)[:250])
    (ROOT / "reports" / "code_rules.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
