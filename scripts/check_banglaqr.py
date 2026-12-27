"""Test the payment rules on BanglaQR-Quish, a dataset SayDo's rules were not written from -> reports/banglaqr_rules.md

  python scripts/check_banglaqr.py [--n 500]

Harmful codes are real-format merchant codes altered by (a) a web link put in the provider field or
(b) payment redirected to another account. The poster's claim is the original merchant's name.
"""
import argparse
import collections
import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saydo.actions import classify  # noqa: E402
from saydo.decode import decode_path  # noqa: E402
from saydo.rules import check_code, verdict  # noqa: E402

BASE = ROOT / "data" / "raw" / "banglaqr"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=500, help="codes per attack type; twice as many harmless")
    n = ap.parse_args().n
    rows = list(csv.DictReader(open(BASE / "metadata.csv", encoding="utf-8-sig")))
    by_type = collections.defaultdict(list)
    for r in rows:
        by_type[r["attack_type"]].append(r)
    rnd = random.Random(7)
    sample = [r for t, rs in sorted(by_type.items()) for r in rnd.sample(rs, 2 * n if t == "benign_valid" else n)]
    text = lambda r: (decode_path(BASE / r["label"] / r["label"] / f"{r['image_name']}.png") or [None])[0]
    names = {}
    counts, misses = collections.Counter(), collections.Counter()
    for r in sample:
        d = text(r)
        if d is None:
            counts[(r["attack_type"], "unreadable")] += 1
            continue
        src = r["source_benign_image_name"] or r["image_name"]
        if src not in names:  # the merchant the poster would show: the name in the original, unaltered code
            o = text({"label": "benign", "image_name": src}) if src != r["image_name"] else d
            names[src] = classify(o.text).fields.get("name", "") if o else ""
        v = verdict(check_code(d.text, names[src], ""))
        counts[(r["attack_type"], v)] += 1
    out = ["# Payment rules on BanglaQR-Quish (not used to write the rules)", "",
           f"Random sample, seed 7: {n} codes per attack type and {2 * n} harmless codes.", "",
           "| code type | Stop | Caution | Safe | unreadable |", "|---|---|---|---|---|"]
    for t in sorted(by_type):
        out.append(f"| {t} | " + " | ".join(str(counts[(t, v)]) for v in ("Stop", "Caution", "Safe", "unreadable")) + " |")
    out += ["", "A redirected payment keeps the merchant's name and only changes the account number, so nothing in the "
            "code itself gives it away. Catching it needs the photo: a sticker over the real code, or an account number "
            "printed on the poster that differs from the one in the code."]
    (ROOT / "reports" / "banglaqr_rules.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
