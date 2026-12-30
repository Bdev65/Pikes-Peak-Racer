#!/usr/bin/env python3
"""Find the real pavement in data/strip.png: writes data/align.json = {"step": 5, "off": [m right of course.json], "half": [half width m]}.
Tarmac is grey (low colour saturation) between tan verges; a smooth path through the best match is found by dynamic programming."""
import json, os
import numpy as np
from PIL import Image
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data'); im = np.asarray(Image.open(os.path.join(D, 'strip.png')).convert('RGB')).astype(float); N, W, _ = im.shape
lum = im.mean(2); warm = (im[..., 0] - im[..., 2]) / (lum + 1)                          # tan earth is warm, tarmac nearly neutral, trees dark
g3 = lambda a: np.apply_along_axis(lambda v: np.convolve(np.pad(v, 2, mode='edge'), np.ones(5) / 5, 'valid'), 0, a)
lit = np.clip((lum - 78) / 18, 0, 1); lm, wm = g3(lum * lit) / (g3(lit) + 1e-3), g3(warm * lit) / (g3(lit) + 1e-3); lit = g3(lit)
base = np.stack([np.percentile(np.where(lit > 0.5, wm, np.nan)[max(0, i - 25):i + 26], [8, 80], axis=None, method='linear') if False else (np.nanpercentile(np.where(lit > 0.5, wm, np.nan)[max(0, i - 25):i + 26], 10), np.nanpercentile(np.where(lit > 0.5, wm, np.nan)[max(0, i - 25):i + 26], 75)) for i in range(N)])
lo, hi = base[:, :1], np.maximum(base[:, 1:], base[:, :1] + 0.08); grey = np.clip((lo + 0.62 * (hi - lo) - wm) / (0.42 * (hi - lo)), 0, 1) * np.clip((lit - 0.35) / 0.3, 0, 1)
grey = grey * (0.25 + 0.75 * np.clip((168 - lm) / 22, 0, 1)) * np.clip((lm - 88) / 18, 0, 1)      # tarmac is also darker than the pale gravel up high
cs = np.c_[np.zeros(N), np.cumsum(grey, 1)]; widths = list(range(6, 13)); best = np.full((N, W), -9.0); bw = np.zeros((N, W), int)      # half widths 3.0 to 6 m in 0.5 m cells
for h in widths:
    for c in range(h + 3, W - h - 3):
        ins = (cs[:, c + h + 1] - cs[:, c - h]) / (2 * h + 1); out = ((cs[:, c - h] - cs[:, c - h - 3]) + (cs[:, c + h + 4] - cs[:, c + h + 1])) / 6
        s = ins - out + 0.012 * h - 0.002 * abs(c - 40); m = s > best[:, c]; best[m, c] = s[m]; bw[m, c] = h
S = best.copy(); B = np.zeros((N, W), int); K = 2; pen = [0.05 * abs(d) for d in range(-K, K + 1)]
for i in range(1, N):
    opts = np.stack([np.r_[np.full(max(0, -d), -1e9), S[i - 1][max(0, d):W + min(0, d)], np.full(max(0, d), -1e9)] - pen[d + K] for d in range(-K, K + 1)]); k = opts.argmax(0); B[i] = k - K; S[i] = best[i] + opts.max(0)
c = int(S[-1].argmax()); path = [c]
for i in range(N - 1, 0, -1):
    c = c + B[i][c]; path.append(c)
path = np.array(path[::-1]); hw = bw[np.arange(N), path] * 0.5; sc = best[np.arange(N), path]
sm = lambda a, r: np.convolve(np.pad(a, r, mode='edge'), np.hanning(2 * r + 3)[1:-1] / np.hanning(2 * r + 3).sum(), 'valid')
for a_, b_ in ((3238, 3324),):      # pale gravel beside the road fools the detector here: carry straight on between good ends
    path = path.astype(float); path[a_:b_] = np.linspace(path[a_ - 1], path[b_], b_ - a_); hw[a_:b_] = 4.5
off = sm((path - 40) * 0.5, 4); half = np.clip(sm(np.array([np.median(hw[max(0, i - 6):i + 7]) for i in range(N)]), 6), 3.4, 5.4)
json.dump({'step': 5, 'off': [round(float(x), 2) for x in off], 'half': [round(float(x), 2) for x in half]}, open(os.path.join(D, 'align.json'), 'w'), separators=(',', ':'))
print('stations', N, '| offset mean |x|', round(np.abs(off).mean(), 2), 'max', round(np.abs(off).max(), 1), 'm | half width', round(half.min(), 1), round(half.mean(), 2), round(half.max(), 1), '| weak match', round(float((sc < 0.25).mean()) * 100), '%')
v = im.astype(np.uint8).copy()
for i in range(N):
    for x in (off[i], off[i] - half[i], off[i] + half[i]):
        q = int(round(x / 0.5)) + 40
        if 0 <= q < W: v[i, q] = (255, 0, 255) if x == off[i] else (0, 255, 255)
Image.fromarray(np.concatenate([im.astype(np.uint8), v], 1)).save('/tmp/align.png')
