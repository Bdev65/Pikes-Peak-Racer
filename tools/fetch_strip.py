#!/usr/bin/env python3
"""Unroll the road out of the aerial photos: data/strip.png has one row every 5 m along course.json and one column every
0.5 m across it (81 columns, -20 m left to +20 m right). Used by tools/align_road.py to put the course on the real pavement."""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import fetch_course as fc

course = json.load(open(os.path.join(fc.OUT, 'course.json'))); P = np.array([[c[0], c[1]] for c in course]); LAT0 = float(P[:, 0].mean()); KY = 111132.0; KX = 111320 * math.cos(math.radians(LAT0))
xy = np.c_[P[:, 1] * KX, P[:, 0] * KY]; L = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]; st = np.arange(0, L[-1], 5.0); X = np.interp(st, L, xy[:, 0]); Y = np.interp(st, L, xy[:, 1])
k = np.ones(5) / 5; sx = np.convolve(np.pad(X, 2, mode='edge'), k, 'valid'); sy = np.convolve(np.pad(Y, 2, mode='edge'), k, 'valid'); tx, ty = np.gradient(sx), np.gradient(sy); n = np.hypot(tx, ty) + 1e-9
off = np.arange(-40, 41) * 0.5; GX = X[:, None] + (ty / n)[:, None] * off; GY = Y[:, None] - (tx / n)[:, None] * off
out = np.zeros((len(st), 81, 3), np.uint8); T = 1500.0; ix, iy = np.floor(GX / T).astype(int), np.floor(GY / T).astype(int)
cells = sorted(set(zip(ix.ravel().tolist(), iy.ravel().tolist())))
print(len(st), 'stations,', len(cells), 'photo tiles', flush=True)
for i, j in cells:
    m = (ix == i) & (iy == j); b = (GY[m].min() / KY - 2e-5, GX[m].min() / KX - 2e-5, GY[m].max() / KY + 2e-5, GX[m].max() / KX + 2e-5); H = max(8, round((b[2] - b[0]) * KY / 0.6)); W = max(8, round(H * (b[3] - b[1]) / (b[2] - b[0])))
    for attempt in range(3):
        try:
            a, g = fc.naip(b, W, H); lon, lat = GX[m] / KX, GY[m] / KY; fx = (lon - g[1]) / (g[3] - g[1]) * a.shape[1] - 0.5; fy = (g[2] - lat) / (g[2] - g[0]) * a.shape[0] - 0.5
            out[m] = np.clip(np.stack([fc.bilinear(a[..., c], fx, fy) for c in range(3)], -1), 0, 255).astype(np.uint8); break
        except Exception as ex:  # noqa: BLE001
            print('  tile failed:', ex, flush=True)
Image.fromarray(out).save(os.path.join(fc.OUT, 'strip.png')); print('done', out.shape)
