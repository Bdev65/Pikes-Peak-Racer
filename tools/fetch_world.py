#!/usr/bin/env python3
"""Fetch the wider world for the game (run by .github/workflows/fetch-world.yml):
  data/near.bin.gz + near.json    3 m elevation within ~110 m of the road (USGS 3DEP, lidar where it exists); 0 = not stored
  data/terrain_mid.bin/.json      ~100 m grid, 26 km across: the mountains around the course
  data/terrain_far.bin/.json      ~800 m grid, 170 km across: distant ranges and the plains
  data/ground.jpg + ground.json   aerial colour of the 26 km area (USDA NAIP)
  data/trees.bin + trees.json     every tree found in 1 m aerial photos within ~150 m of the road
Everything here is public domain (USGS, USDA)."""
import gzip, io, json, math, os, sys, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import requests
from PIL import Image
import fetch_course as fc

OUT = fc.OUT; log = fc.log
course = json.load(open(os.path.join(OUT, 'course.json')))
P = np.array([[c[0], c[1]] for c in course]); LAT0 = float(P[:, 0].mean()); KY = 111132.0; KX = 111320 * math.cos(math.radians(LAT0))
report = []


def tiles(b, W, H, mx):
    """Split a W x H raster over bounds b (s, w, n, e) into pieces no larger than mx."""
    s, w, n, e = b; nx, ny = math.ceil(W / mx), math.ceil(H / mx)
    for j in range(ny):
        for i in range(nx):
            x0, x1, y0, y1 = W * i // nx, W * (i + 1) // nx, H * j // ny, H * (j + 1) // ny
            yield x0, x1, y0, y1, (n - (n - s) * y1 / H, w + (e - w) * x0 / W, n - (n - s) * y0 / H, w + (e - w) * x1 / W)


def dem(b, W, H, mx=1800):
    import tifffile
    url = 'https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage'; out = np.full((H, W), np.nan)
    for x0, x1, y0, y1, (s, w, n, e) in tiles(b, W, H, mx):
        last = None
        for attempt in range(4):
            try:
                # square pixels in degrees keep the server from changing the box; resample to the wanted size afterwards
                h = y1 - y0; ww = max(1, round(h * (e - w) / (n - s)))
                r = requests.get(url, params={'bbox': f'{w},{s},{e},{n}', 'bboxSR': 4326, 'imageSR': 4326, 'size': f'{ww},{h}', 'format': 'tiff', 'pixelType': 'F32', 'interpolation': 'RSP_BilinearInterpolation', 'f': 'json'}, headers=fc.UA, timeout=300)
                r.raise_for_status(); m = r.json(); ex = m['extent']; r = requests.get(m['href'], headers=fc.UA, timeout=300); r.raise_for_status()
                a = tifffile.imread(io.BytesIO(r.content)).astype(np.float64); a = a[..., 0] if a.ndim > 2 else a; a[(a < -500) | (a > 9000)] = np.nan
                lon = w + (np.arange(x1 - x0) + 0.5) / (x1 - x0) * (e - w); lat = n - (np.arange(h) + 0.5) / h * (n - s)
                fx, fy = np.meshgrid((lon - ex['xmin']) / (ex['xmax'] - ex['xmin']) * a.shape[1] - 0.5, (ex['ymax'] - lat) / (ex['ymax'] - ex['ymin']) * a.shape[0] - 0.5)
                out[y0:y1, x0:x1] = fc.bilinear(np.nan_to_num(a, nan=float(np.nanmedian(a))), fx, fy); last = None; break
            except Exception as ex:  # noqa: BLE001
                last = ex; log(f'  dem tile failed: {ex}'); time.sleep(12)
        if last:
            raise RuntimeError(f'elevation tile failed: {last}')
    return out


def road_distance(b, W, H):
    """Distance in metres from each cell to the road (exact near it, capped)."""
    s, w, n, e = b; d = np.full((H, W), 1e9, np.float32); R = 170; cx, cy = (e - w) * KX / W, (n - s) * KY / H; ry, rx = int(R / cy) + 1, int(R / cx) + 1
    for la, lo in P:
        x, y = (lo - w) / (e - w) * W - 0.5, (n - la) / (n - s) * H - 0.5; x0, x1, y0, y1 = max(0, int(x) - rx), min(W, int(x) + rx), max(0, int(y) - ry), min(H, int(y) + ry)
        yy, xx = np.ogrid[y0:y1, x0:x1]; np.minimum(d[y0:y1, x0:x1], np.hypot((xx - x) * cx, (yy - y) * cy).astype(np.float32), out=d[y0:y1, x0:x1])
    return d


def save_grid(a, b, name, src):
    q = np.clip(np.round(np.nan_to_num(a, nan=float(np.nanmin(a))) * 10), 0, 65535).astype('<u2'); q.tofile(os.path.join(OUT, name + '.bin'))
    json.dump({'south': b[0], 'west': b[1], 'north': b[2], 'east': b[3], 'width': q.shape[1], 'height': q.shape[0], 'units': 'decimetres above sea level, uint16, north row first', 'source': src}, open(os.path.join(OUT, name + '.json'), 'w'), indent=1)


def around(c, half):
    return c[0] - half / KY, c[1] - half / KX, c[0] + half / KY, c[1] + half / KX


def near():
    b = fc.bounds_for(course, 200); H = round((b[2] - b[0]) * KY / 3); W = round((b[3] - b[1]) * KX / 3); a = dem(b, W, H); z = a[int((b[2] - fc.SUMMIT[0]) / (b[2] - b[0]) * H), int((fc.SUMMIT[1] - b[1]) / (b[3] - b[1]) * W)]
    d = road_distance(b, W, H); q = np.where(d < 110, np.clip(np.round(a * 10), 1, 65535), 0).astype('<u2')
    with gzip.open(os.path.join(OUT, 'near.bin.gz'), 'wb', 9) as f:
        f.write(q.tobytes())
    json.dump({'south': b[0], 'west': b[1], 'north': b[2], 'east': b[3], 'width': W, 'height': H}, open(os.path.join(OUT, 'near.json'), 'w'))
    # how much real fine detail is in there: spread around a 15 m average
    k = 5; m = a[:H // k * k, :W // k * k].reshape(H // k, k, W // k, k); rough = float(np.mean(m.std(axis=(1, 3))[d[:H // k * k:k, :W // k * k:k] < 60])); report.append(f'near: {W} x {H} at 3 m, summit reads {z:.0f} m, mean spread inside 15 m cells {rough:.2f} m')


def mid():
    b = around((38.878, -105.045), 13000); save_grid(dem(b, 260, 260), b, 'terrain_mid', 'USGS 3DEP'); report.append('mid grid ok')


def far():
    b = around((38.86, -105.05), 85000); a = dem(b, 212, 212, 120); save_grid(a, b, 'terrain_far', 'USGS 3DEP'); report.append(f'far grid ok, {np.nanmin(a):.0f} to {np.nanmax(a):.0f} m')


def ground():
    b = around((38.878, -105.045), 13000); a, g = fc.naip(b, 1536, round(1536 * (b[2] - b[0]) / (b[3] - b[1]))); im = Image.fromarray(np.clip(a[..., :3], 0, 255).astype(np.uint8)).resize((1024, 1024), Image.LANCZOS)
    im.save(os.path.join(OUT, 'ground.jpg'), quality=72); json.dump({'south': g[0], 'west': g[1], 'north': g[2], 'east': g[3]}, open(os.path.join(OUT, 'ground.json'), 'w')); report.append(f'ground colour ok, mean {a[..., :3].mean():.0f}')


def trees():
    b = fc.bounds_for(course, 170); s, w, n, e = b; H = round((n - s) * KY); W = round((e - w) * KX); d = road_distance(b, W // 4, H // 4); found = []
    from fetch_course import dist  # noqa: F401

    def blur(a, r):
        k = np.exp(-0.5 * (np.arange(-3 * r, 3 * r + 1) / r) ** 2); k /= k.sum(); R = 3 * r
        for ax in (0, 1):
            c = np.pad(a, [(R, R) if i == ax else (0, 0) for i in (0, 1)], mode='edge'); a = sum(k[i] * np.take(c, range(i, i + a.shape[ax]), axis=ax) for i in range(len(k)))
        return a
    for x0, x1, y0, y1, tb in tiles(b, W, H, 1100):
        if d[y0 // 4:y1 // 4, x0 // 4:x1 // 4].min() > 150:
            continue
        try:
            a, g = fc.naip(tb, x1 - x0, round((x1 - x0) * (tb[2] - tb[0]) / (tb[3] - tb[1])))
        except Exception as ex:  # noqa: BLE001
            log(f'  tree tile skipped: {ex}'); continue
        h, wd = a.shape[:2]; lum = a[..., :3].mean(axis=2); dark = np.clip((92 - lum) / 45, 0, 1); dark[(a[..., 2] > a[..., 1] + 14)] *= 0.5
        if a.shape[2] >= 4:      # deep rock shadow is dark too, but does not reflect infrared the way needles do
            dark[(a[..., 3] - a[..., 0]) / (a[..., 3] + a[..., 0] + 1) < 0.04] *= 0.35
        sm, wide = blur(dark, 1), blur(dark, 8); my, mx = (g[2] - g[0]) * KY / h, (g[3] - g[1]) * KX / wd; ys, xs = np.where(sm > 0.36); o = np.argsort(-sm[ys, xs], kind='stable'); tk = np.zeros((h, wd), bool)
        for q in o:
            y, x = ys[q], xs[q]
            if tk[y, x]:
                continue
            r = 3.5 + 0.9 * min(1, wide[y, x]); ry, rx = r / my, r / mx; a0, a1, c0, c1 = max(0, int(y - ry)), min(h, int(y + ry) + 1), max(0, int(x - rx)), min(wd, int(x + rx) + 1); yy, xx = np.ogrid[a0:a1, c0:c1]
            tk[a0:a1, c0:c1] |= ((yy - y) / ry) ** 2 + ((xx - x) / rx) ** 2 <= 1
            la, lo = g[2] - (y + 0.5) / h * (g[2] - g[0]), g[1] + (x + 0.5) / wd * (g[3] - g[1]); fx, fy = int((lo - w) / (e - w) * (W // 4)), int((n - la) / (n - s) * (H // 4))
            if 0 <= fx < W // 4 and 0 <= fy < H // 4 and 6 < d[fy, fx] < 150:
                found.append((lo, la, sm[y, x]))
        log(f'  {len(found)} trees so far')
    F = np.array(found); u = np.zeros((len(F), 5), np.uint8); X = np.clip((F[:, 0] - w) / (e - w) * 65535, 0, 65535).astype('<u2'); Y = np.clip((n - F[:, 1]) / (n - s) * 65535, 0, 65535).astype('<u2')
    u[:, 0], u[:, 1], u[:, 2], u[:, 3], u[:, 4] = X & 255, X >> 8, Y & 255, Y >> 8, np.clip(F[:, 2] * 255, 0, 255); u.tofile(os.path.join(OUT, 'trees.bin')); json.dump({'south': s, 'west': w, 'north': n, 'east': e, 'count': len(F)}, open(os.path.join(OUT, 'trees.json'), 'w')); report.append(f'{len(F)} trees')


for fn in (near, mid, far, ground, trees):
    try:
        log('== ' + fn.__name__); fn()
    except Exception as ex:  # noqa: BLE001
        traceback.print_exc(); report.append(f'{fn.__name__} FAILED: {ex}')
open(os.path.join(OUT, 'world_report.md'), 'w').write('\n'.join('- ' + r for r in report) + '\n'); log('\n'.join(report))
