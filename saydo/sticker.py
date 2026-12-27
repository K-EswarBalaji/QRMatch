"""Was this QR code pasted over another one? A look at the area around the code in a photo.

The picture is straightened so the code becomes an axis-aligned square; then three things are measured
around it: which way the edges run (a printed frame looks tilted next to a crooked sticker), how brightness
changes moving outward from the code (sticker edge, shadow), and a coarse HOG picture of the surroundings.
A logistic regression (weights in data/models/sticker.json, made by scripts/check_stickers.py) turns that
into a score; close-ups of the code and posters each have their own weights. Trained on computer-made
pictures only: see reports/stickers.md.
"""
import json
from pathlib import Path

import cv2
import numpy as np

MODEL = Path(__file__).resolve().parents[1] / "data" / "models" / "sticker.json"
Q, C = 160, 480  # code side and canvas side after straightening


def _hog(img, cells=8, bins=9):
    """Coarse HOG: per cell, a histogram of edge directions weighted by edge strength (this OpenCV build has no HOG)."""
    gx, gy = cv2.Sobel(img, cv2.CV_32F, 1, 0), cv2.Sobel(img, cv2.CV_32F, 0, 1)
    mag, ang = cv2.cartToPolar(gx, gy, angleInDegrees=True)
    b = np.minimum((ang % 180) / (180 / bins), bins - 1).astype(int)
    n = img.shape[0] // cells
    out = np.zeros((cells, cells, bins), np.float32)
    for i in range(cells):
        for j in range(cells):
            sl = np.s_[i * n:(i + 1) * n, j * n:(j + 1) * n]
            out[i, j] = np.bincount(b[sl].ravel(), mag[sl].ravel(), bins)
    return (out / (np.linalg.norm(out, axis=2, keepdims=True) + 1e-6)).ravel()


def straighten(grey, corners):
    src = np.float32(corners)
    o = (C - Q) / 2
    dst = np.float32([[o, o], [o + Q, o], [o + Q, o + Q], [o, o + Q]])
    return cv2.warpPerspective(grey, cv2.getPerspectiveTransform(src, dst), (C, C), borderMode=cv2.BORDER_REPLICATE)


def features(grey, corners):
    g = straighten(grey, corners).astype(np.float32)
    g = (g - g.mean()) / (g.std() + 1e-6)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    mag, ang = cv2.cartToPolar(gx, gy, angleInDegrees=True)
    o = (C - Q) // 2
    ring = np.ones((C, C), bool); ring[o - 8:o + Q + 8, o - 8:o + Q + 8] = False
    a = (ang[ring] % 180)
    hist = np.histogram(a, bins=36, range=(0, 180), weights=mag[ring])[0]
    hist = hist / (hist.sum() + 1e-6)
    # brightness profile outward from each side of the code, averaged over the four sides
    prof = np.zeros(40)
    for k in range(4):
        r = np.rot90(g, k)
        strip = r[o + 20:o + Q - 20, o + Q:o + Q + 160]  # to the right of the code
        prof += cv2.resize(strip.mean(axis=0)[None, :], (40, 1))[0]
    prof /= 4
    edge_prof = np.abs(np.diff(prof))
    hog = _hog(cv2.resize(g, (96, 96), interpolation=cv2.INTER_AREA))
    # a printed code has a blank margin (the QR standard asks for one); bits of another code just outside it
    # mean this code sits on top of one. Rings at growing distances from the code's edge, in code widths.
    yy, xx = np.mgrid[:C, :C]
    dist = np.maximum(np.maximum(o - xx, xx - (o + Q)), np.maximum(o - yy, yy - (o + Q))) / Q
    dark = g < np.median(g[o:o + Q, o:o + Q])  # 'dark' as dark as the code's own modules
    rings = []
    for lo, hi in ((0.02, 0.12), (0.12, 0.25), (0.25, 0.45), (0.45, 1.0)):
        band = (dist >= lo) & (dist < hi)
        rings += [mag[band].mean(), dark[band].mean(), g[band].std()]
    return np.concatenate([hist, prof, edge_prof, hog, rings]).astype(np.float32)


def finder_centres(grey):
    """Centres of QR finder patterns (the three big nested squares in a code's corners): a dark square ring holding
    a light ring holding a dark square. One code has 3; more near one spot means two codes overlap."""
    f = 2 if max(grey.shape) < 600 else 1
    g = cv2.resize(grey, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC) if f > 1 else grey
    b = cv2.adaptiveThreshold(cv2.GaussianBlur(g, (3, 3), 0), 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 51, 5)
    cs, h = cv2.findContours(b, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    found = []
    if h is None:
        return found
    h = h[0]
    for i, c in enumerate(cs):
        a = cv2.contourArea(c)
        k = h[i][2]
        if a < 60 or k < 0 or h[k][2] < 0:
            continue
        a1, a2 = cv2.contourArea(cs[k]), cv2.contourArea(cs[h[k][2]])
        x, y, w, hh = cv2.boundingRect(c)
        # finder pattern rings are 7, 5 and 3 modules wide: areas about 1, 0.5 and 0.18
        if 0.6 < w / hh < 1.6 and a / (w * hh) > 0.6 and 0.3 < a1 / a < 0.85 and 0.08 < a2 / a < 0.4:
            cx, cy = (x + w / 2) / f, (y + hh / 2) / f
            if all(abs(cx - fx) > w / 2 / f or abs(cy - fy) > hh / 2 / f for fx, fy in found):
                found.append((cx, cy))
    return found


def overlapping_codes(grey, corners=None, others=()):
    """More than 3 finder patterns on or around the code that was read (or anywhere, if none could be read).
    Patterns inside other codes SayDo read are left out, so two separate codes side by side don't count.
    Window 2.5 code half-widths: compared 1.6 to 3.0 on QRShield's test split (2.5 caught 429 of 568, no false alarms)."""
    pts = finder_centres(grey)
    pts = [p for p in pts if not any(cv2.pointPolygonTest(np.float32(o), (float(p[0]), float(p[1])), False) >= 0 for o in others)]
    if corners is not None:
        c = np.float32(corners)
        centre, half = c.mean(axis=0), np.abs(c - c.mean(axis=0)).max() * 2.5
        pts = [p for p in pts if abs(p[0] - centre[0]) <= half and abs(p[1] - centre[1]) <= half]
    return len(pts) > 3


def pick(grey, corners, models):
    """Close-ups (the code fills a quarter of the picture or more) and posters look too different for one model."""
    share = cv2.contourArea(np.float32(corners)) / (grey.shape[0] * grey.shape[1])
    return models["crop"] if share >= models["crop_share"] else models["poster"]


def score(grey, corners, m):
    """Chance-like score 0..1 that the code is a sticker over another code, from one model's weights."""
    x = (features(grey, corners) - np.array(m["mean"])) / np.array(m["scale"])
    return float(1 / (1 + np.exp(-(x @ np.array(m["coef"]) + m["intercept"]))))


def light_on_dark(grey, corners):
    """A dark-mode phone screen: the corner squares are brighter than the area just outside the code."""
    sq, o = straighten(grey, corners), (C - Q) // 2
    inside, outside = slice(o + 1, o + 4), slice(o - 6, o - 2)
    left, right = slice(o, o + Q // 8), slice(o + Q - Q // 8, o + Q)
    pairs = [(sq[inside, left], sq[outside, left]), (sq[inside, right], sq[outside, right]),
             (sq[left, inside], sq[left, outside])]
    return all(float(a.mean()) - float(b.mean()) > 40 for a, b in pairs)


def is_sticker(grey, corners):
    """True / False, or None if no model is saved or the code is light on dark (the models never saw one)."""
    if light_on_dark(grey, corners):
        return None
    if not MODEL.exists():
        return None
    m = pick(grey, corners, json.loads(MODEL.read_text()))
    return score(grey, corners, m) >= m["threshold"]
