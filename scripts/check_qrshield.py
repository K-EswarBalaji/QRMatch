"""What SayDo says about QRShield v2 (Zenodo 10.5281/zenodo.24186683, CC BY 4.0, all computer-made).

  python scripts/check_qrshield.py --split test

Uses the sticker_overlay class and the three benign classes, with code positions read once by
scripts/qrshield_corners.py. Only the 'test' split is fair: the close-up sticker model learned from 'train'.
The verdict a user would get: no code read (Can't tell), two different codes (Caution), the sticker check
(Caution), or no warning. Writes reports/qrshield.md.
"""
import argparse, collections, io, json, sys, zipfile
from pathlib import Path
import cv2, numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saydo.sticker import is_sticker, overlapping_codes  # noqa: E402

ZIP = ROOT / "data" / "external" / "qrshield_v2" / "qrshield_v2.zip"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--split", default="test")
    a = ap.parse_args()
    rows = [r for r in map(json.loads, open(ROOT / "data" / "cache" / "qrshield_corners.jsonl", encoding="utf-8")) if r["split"] == a.split]
    by_shard = collections.defaultdict(list)
    for r in rows:
        by_shard[r["shard"]].append(r)
    outer, t = zipfile.ZipFile(ZIP), collections.defaultdict(collections.Counter)
    for shard, rs in by_shard.items():
        s = zipfile.ZipFile(io.BytesIO(outer.read(shard)))
        for r in rs:
            x = t[("sticker" if r["label"] else "benign", "camera effects" if r["camera"] else "plain")]
            x["n"] += 1
            grey = cv2.imdecode(np.frombuffer(s.read(r["image"]), np.uint8), cv2.IMREAD_GRAYSCALE)
            if not r["corners"]:
                x["unreadable, codes overlap" if overlapping_codes(grey) else "no code read"] += 1
            elif r["codes"] > 1:
                x["two codes"] += 1
            elif overlapping_codes(grey, r["corners"]):  # shortcut: the cache keeps only the first code's corners
                x["codes overlap"] += 1
            elif is_sticker(grey, r["corners"]):
                x["sticker check"] += 1
            else:
                x["no warning"] += 1
    cols = ["n", "unreadable, codes overlap", "no code read", "two codes", "codes overlap", "sticker check", "no warning"]
    out = ["# SayDo on QRShield v2 (sticker overlay vs benign)", "",
           f"Split '{a.split}', all {len(by_shard)} shards in the download (12 of 24). Computer-made tight crops of the code.", "",
           "| truth | | " + " | ".join(cols) + " |", "|---" * (len(cols) + 2) + "|"]
    out += [f"| {k[0]} | {k[1]} | " + " | ".join(str(v[c]) for c in cols) + " |" for k, v in sorted(t.items())]
    out += ["", "In SayDo, 'no code read' gives Can't tell; 'unreadable, codes overlap', 'two codes', 'codes overlap' and 'sticker check' give Caution; 'no warning' leaves the verdict to the other checks."]
    (ROOT / "reports" / "qrshield.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
