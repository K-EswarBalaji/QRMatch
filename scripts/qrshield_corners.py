"""Read every sticker_overlay and benign picture in the QRShield v2 download once and save where the code is.

  python scripts/qrshield_corners.py   -> data/cache/qrshield_corners.jsonl (shard, image, split, label, cls, camera, corners or null)
Reading is the slow part; check_stickers.py and check_qrshield.py reuse this file.
"""
import csv, io, json, sys, zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import cv2, numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
ZIP = ROOT / "data" / "external" / "qrshield_v2" / "qrshield_v2.zip"
OUT = ROOT / "data" / "cache" / "qrshield_corners.jsonl"


def one_shard(name):
    from saydo.decode import decode_image
    s = zipfile.ZipFile(io.BytesIO(zipfile.ZipFile(ZIP).read(name)))
    rows = []
    for r in csv.DictReader(io.TextIOWrapper(s.open("manifest.csv"), encoding="utf-8")):
        if not (r["cls"].startswith("benign") or r["family"] == "sticker_overlay"):
            continue
        grey = cv2.imdecode(np.frombuffer(s.read(r["image"]), np.uint8), cv2.IMREAD_GRAYSCALE)
        found = decode_image(grey)
        rows.append({"shard": name, "image": r["image"], "set": r["set"], "split": r["split"], "label": int(r["label"]),
                     "cls": r["cls"], "camera": r["camera"] == "True", "codes": len({f.text for f in found}),
                     "corners": found[0].corners if found else None})
    return rows


def main():
    shards = sorted(x for x in zipfile.ZipFile(ZIP).namelist() if x.startswith("qrshield_v2/shard500/shard_"))
    with ProcessPoolExecutor(4) as ex, open(OUT, "w", encoding="utf-8") as fo:
        for rows in ex.map(one_shard, shards):
            fo.write("".join(json.dumps(x) + "\n" for x in rows)); fo.flush()
            print(rows[0]["shard"], len(rows), flush=True)


if __name__ == "__main__":
    main()
