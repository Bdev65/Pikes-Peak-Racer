#!/usr/bin/env python3
"""Pick out individual trees in an aerial photo: python tools/find_trees.py data/glen_cove src/sites/glen_cove.trees.json
Dark, not-too-blue blobs, one tree per local peak of darkness. Output: [[px, py, crown radius in m], ...] in photo pixels."""
import json, math, sys
import numpy as np
from PIL import Image

base, out = sys.argv[1], sys.argv[2]
g = json.load(open(base + '.json')); im = np.asarray(Image.open(base + '.jpg').convert('RGB')).astype(float); H, W = im.shape[:2]
mx = (g['east'] - g['west']) * 111320 * math.cos(math.radians(g['north'])) / W; my = (g['north'] - g['south']) * 111132 / H
lum = im.mean(axis=2)


def blur(a, sx, sy):
    for ax, s in ((0, sy), (1, sx)):
        r = max(1, int(3 * s)); k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2); k /= k.sum(); a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, r, mode='edge'), k, 'valid'), ax, a)
    return a


dark = np.clip((92 - lum) / 45, 0, 1); dark[(lum < 14) | (im[..., 2] > im[..., 1] + 14)] *= 0.5
s = blur(dark, 1.0 / mx, 1.0 / my); wide = blur(dark, 9 / mx, 9 / my)
ys, xs = np.where(s > 0.34); o = np.argsort(-s[ys, xs]); taken = np.zeros((H, W), bool); trees = []
for k in o:
    y, x = ys[k], xs[k]
    if taken[y, x]:
        continue
    r = 3.5 + 0.8 * min(1, wide[y, x]); rx, ry = r / mx, r / my; y0, y1, x0, x1 = max(0, int(y - ry)), min(H, int(y + ry) + 1), max(0, int(x - rx)), min(W, int(x + rx) + 1)
    yy, xx = np.ogrid[y0:y1, x0:x1]; taken[y0:y1, x0:x1] |= ((xx - x) / rx) ** 2 + ((yy - y) / ry) ** 2 <= 1
    trees.append([int(x), int(y), round(float(1.2 + 1.6 * s[y, x]), 1)])
json.dump(trees, open(out, 'w'), separators=(',', ':')); print(len(trees), 'trees')
