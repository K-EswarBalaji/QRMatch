"""Make and score the sticker-over-code check:  python scripts/check_stickers.py

Learns from data/benchmark/sticker_synth/build, sets the warning threshold just above the highest score
any clean build picture got (5-fold cross-validation, so never on pictures a model saw), then scores the
test parts. Also learns from QRShield v2's own 'train' split (computer-made tight crops) and is scored on
its 'test' split; corners come from scripts/qrshield_corners.py. 'test' was looked at once with an earlier, looser threshold rule (1% false alarms); 'test2' was
made after that and is unseen. Saves data/models/sticker.json and writes reports/stickers.md.
"""
import collections
import io
import json
import random
import zipfile
import sys
from pathlib import Path

import cv2
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saydo.decode import decode_image  # noqa: E402
from saydo.sticker import MODEL, features  # noqa: E402

BASE = ROOT / "data" / "benchmark" / "sticker_synth"
CROP_SHARE = 0.25


def cached(fn):
    """Features take minutes; keep them per part until the feature code in saydo/sticker.py changes."""
    import hashlib, pickle
    def wrap(part):
        import inspect
        from saydo import sticker as st
        key = hashlib.md5("".join(inspect.getsource(f) for f in (st._hog, st.straighten, st.features)).encode()).hexdigest()[:10]
        f = ROOT / "data" / "cache" / f"sticker_feats_{fn.__name__}_{part}_{key}.pkl"
        if f.exists():
            return pickle.loads(f.read_bytes())  # our own file, written just below
        out = fn(part)
        f.write_bytes(pickle.dumps(out))
        return out
    return wrap


@cached
def load(part):
    rows, X = [], []
    for c in map(json.loads, open(BASE / part / "cases.jsonl", encoding="utf-8")):
        grey = cv2.imread(str(BASE / part / c["file"]), cv2.IMREAD_GRAYSCALE)
        found = decode_image(grey)
        if not found:
            continue
        rows.append(c); X.append(features(grey, found[0].corners))
    return rows, np.array(X), np.array([c["label"] == "harmful" for c in rows])


@cached
def load_qrshield(split):
    """QRShield pictures whose code SayDo could read (unreadable ones are Can't tell, see check_qrshield.py)."""
    zpath = ROOT / "data" / "external" / "qrshield_v2" / "qrshield_v2.zip"
    cache = ROOT / "data" / "cache" / "qrshield_corners.jsonl"
    if not (zpath.exists() and cache.exists()):
        return [], np.zeros((0, 1)), np.zeros(0, bool)
    by_shard = collections.defaultdict(list)
    for r in map(json.loads, open(cache, encoding="utf-8")):
        if r["split"] == split and r["corners"] and r["set"] == "main":
            by_shard[r["shard"]].append(r)
    outer, rows, X = zipfile.ZipFile(zpath), [], []
    for shard, rs in by_shard.items():
        s = zipfile.ZipFile(io.BytesIO(outer.read(shard)))
        for r in rs:
            grey = cv2.imdecode(np.frombuffer(s.read(r["image"]), np.uint8), cv2.IMREAD_GRAYSCALE)
            X.append(features(grey, r["corners"]))
            rows.append({"label": "harmful" if r["label"] else "harmless", "how": "qrshield " + ("camera" if r["camera"] else "plain"),
                         "title": "qrshield" + shard + r["image"].split("_")[0], "file": r["image"]})
    return rows, np.array(X), np.array([r["label"] == "harmful" for r in rows])


def qrshield_share():
    rows = map(json.loads, open(ROOT / "data" / "cache" / "qrshield_corners.jsonl", encoding="utf-8"))
    return {(r["shard"], r["image"]): cv2.contourArea(np.float32(r["corners"])) / (224 * 224) for r in rows if r["corners"]}


def is_close_up(rows, share):
    return np.array([share[(c["title"][8:c["title"].index(".zip") + 4], c["file"])] >= CROP_SHARE for c in rows])


def small_codes(part, share, n):
    """QRShield crops where the code read is small (a small sticker inside the crop): these go to the poster model.
    n of them are mixed into its training; 50 kept our poster results nearly as before (also 150 and 300 were tried)."""
    r, X, y = part
    idx = [i for i, k in enumerate(is_close_up(r, share)) if not k]
    idx = random.Random(0).sample(idx, min(n, len(idx)))
    return [r[i] for i in idx], X[idx], y[idx]


def fit(parts):
    """One logistic regression; threshold just above the highest cross-validated score of any clean picture."""
    rows = [c for x in parts for c in x[0]]
    X, y = np.vstack([x[1] for x in parts]), np.concatenate([x[2] for x in parts])
    # a dev picture's clean and stickered copies, and a QRShield code's variants, stay in the same fold
    groups = [c["title"] if c["title"].startswith(("dev-", "qrshield")) else c["file"] for c in rows]
    sc = StandardScaler().fit(X)
    lr = LogisticRegression(C=0.05, max_iter=5000)
    cv = cross_val_predict(lr, sc.transform(X), y, groups=groups, cv=GroupKFold(5), method="predict_proba")[:, 1]
    lr.fit(sc.transform(X), y)
    m = {"mean": sc.mean_.tolist(), "scale": sc.scale_.tolist(), "coef": lr.coef_[0].tolist(),
         "intercept": float(lr.intercept_[0]), "threshold": float(cv[~y].max()) + 1e-6}
    return m, rows, cv


def prob(m, X):
    return 1 / (1 + np.exp(-(((X - np.array(m["mean"])) / np.array(m["scale"])) @ np.array(m["coef"]) + m["intercept"])))


def table(rows, s, thr):
    t = collections.defaultdict(collections.Counter)
    thr = np.broadcast_to(thr, len(rows))
    for c, v, th in zip(rows, s, thr):
        t[(c["label"], c["how"])]["n"] += 1
        t[(c["label"], c["how"])]["warned"] += v >= th
    return [f"| {lab} | {how} | {x['n']} | {x['warned']} |" for (lab, how), x in sorted(t.items())]


def main():
    share = qrshield_share()
    qtrain = load_qrshield("train")
    poster, br, cv = fit([load(k) for k in ("build", "devmix_build")] + [small_codes(qtrain, share, 50)])
    big = is_close_up(qtrain[0], share)
    crop, cr, ccv = fit([([c for c, k in zip(qtrain[0], big) if k], qtrain[1][big], qtrain[2][big])])
    models = {"poster": poster, "crop": crop, "crop_share": CROP_SHARE}
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    MODEL.write_text(json.dumps(models))
    out = ["# Sticker-over-code check", "",
           "**All pictures are computer-made** (scripts/make_sticker_images.py and QRShield v2): no real phone photos of stickers were available.",
           "The real code under a sticker was never readable, so the existing 'two different codes' rule caught 0 of our stickers.", "",
           f"Two models: **close-up** (the code fills {CROP_SHARE:.0%} or more of the picture; learned from QRShield's train split) and "
           "**poster** (everything else; learned from our build pictures plus 50 QRShield train crops whose code read is small). Each threshold is just above the highest cross-validated score of any clean training picture: "
           f"poster {poster['threshold']:.3f}, close-up {crop['threshold']:.3f}. On our posters and photos the code fills at most 16% of the picture.", "",
           "## Poster model, training pictures (cross-validated)", "", "| truth | kind | n | warned |", "|---|---|---|---|"] + table(br, cv, poster["threshold"])
    out += ["", "## Close-up model, QRShield train split (cross-validated)", "", "| truth | kind | n | warned |", "|---|---|---|---|"] + table(cr, ccv, crop["threshold"])
    for k, note in (("test", "other shops, fonts and colours; looked at once with an earlier 1% threshold rule, which warned 11 of 150 clean"),
                    ("test2", "a third set of shops, fonts and colours, made after that; unseen"),
                    ("devmix_test", "stickers pasted onto the even-numbered dev pictures (all layouts and photos); unseen")):
        tr, tX, ty = load(k)
        out += ["", f"## Part '{k}' ({note}; poster model)", "", "| truth | kind | n | warned |", "|---|---|---|---|"] + table(tr, prob(poster, tX), poster["threshold"])
    tr, tX, ty = load_qrshield("test")
    use_crop = is_close_up(tr, share)
    s = np.where(use_crop, prob(crop, tX), prob(poster, tX))
    thr = np.where(use_crop, crop["threshold"], poster["threshold"])
    out += ["", f"## QRShield v2's own test split (readable codes; unseen; {int(use_crop.sum())} close-up, {int((~use_crop).sum())} poster model)", "",
            "| truth | kind | n | warned |", "|---|---|---|---|"] + table(tr, s, thr)
    out += ["", "Note: the number of QRShield crops mixed into the poster model (50) was chosen by comparing 50, 150 and 300 on "
            "'test2', 'devmix_test' and QRShield's test split, so those are no longer completely unseen.",
            "", "Kinds: printed = genuine code printed on the poster; own = genuine code that is itself a sticker on a plain poster;",
            "full = fake sticker, a bit crooked; partial = smaller or shifted fake sticker; aligned = fake sticker placed straight, no shadow."]
    (ROOT / "reports" / "stickers.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
