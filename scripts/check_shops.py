"""Re-check saved small-shop visits without opening anything, plus two harmful pairings made from saved pages:
a shop's name with another shop's website, and a shop's name with a real phishing page from the live tests.

  python scripts/check_shops.py [seed ...]
"""
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from saydo.web import check_website, verdict  # noqa: E402


def load(folder):
    f = next((ROOT / "data").glob(f"**/{folder}/result.json"), None)
    return json.loads(f.read_text(encoding="utf-8")) if f else {"error": "not visited"}


def lines(f):
    return [json.loads(l) for l in open(f, encoding="utf-8")]


def main():
    for seed in sys.argv[1:] or ["1"]:
        shops = lines(ROOT / "data" / "live" / f"shops_{seed}.jsonl")
        phish = [r for f in sorted((ROOT / "data" / "live").glob("2*/results.jsonl")) for r in lines(f) if r["label"] == "harmful"]
        n = len(shops)
        sets = {"own website": [(s["name"], s) for s in shops],
                "another shop's website": [(s["name"], shops[(i + k) % n]) for k in (1, 7, 13) for i, s in enumerate(shops)],
                "phishing page": [(shops[i % n]["name"], r) for i, r in enumerate(phish)]}
        for label, pairs in sets.items():
            c = collections.Counter()
            for name, r in pairs:
                found = check_website(r["url"], name, load(r["folder"]))
                v = verdict(found)
                c[v] += 1
                if (v in ("Stop", "Caution")) == (label == "own website"):
                    print("  ", v, "|", name, "|", r["url"][:70], "|", "; ".join(f.code for f in found if f.level in ("stop", "caution") or label != "own website"))
            print(f"seed {seed}, {label}: {dict(c)}")


if __name__ == "__main__":
    main()
