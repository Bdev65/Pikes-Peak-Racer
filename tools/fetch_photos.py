#!/usr/bin/env python3
"""Fetch aerial photos (USDA NAIP, public domain) of key places along the course into data/photos/.
Used as a reference for tracing the real layout. Run by .github/workflows/fetch-photos.yml."""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import fetch_course as fc

D = os.path.join(fc.OUT, 'photos')
course = json.load(open(os.path.join(fc.OUT, 'course.json')))
places = json.load(open(os.path.join(fc.OUT, 'places.json')))
cum = [0.0]
for a, b in zip(course, course[1:]):
    cum.append(cum[-1] + fc.dist(a, b))


def at_mile(m):
    i = min(range(len(cum)), key=lambda k: abs(cum[k] - m * 1609.344))
    return course[i][0], course[i][1]


def place(name, key=None):
    c = sorted((p for p in places if p['name'] == name and (key is None or key in p['tags'])), key=lambda p: p['off_m'])
    return (c[0]['lat'], c[0]['lon']) if c else None


SITES = {'start': (at_mile(0.25), 260), 'nine_mile': (at_mile(2.24), 260), 'halfway': (place('Halfway Picnic Grounds') or at_mile(2.6), 260),
         'ski_area': (at_mile(4.59), 300), 'glen_cove': (fc.GLEN_COVE, 260), 'cove_creek': (at_mile(6.23), 260),
         'devils_playground': (place("Devil's Playground", 'amenity') or at_mile(8.7), 320), 'boulder_park': (place('Boulder Park') or at_mile(11.0), 260),
         'summit': (at_mile(12.35), 320)}

os.makedirs(D, exist_ok=True)
for name, (c, half) in SITES.items():
    dlat = half / 111132; dlon = half / (111320 * math.cos(math.radians(c[0])))
    try:
        a, g = fc.naip((c[0] - dlat, c[1] - dlon, c[0] + dlat, c[1] + dlon), 1200, int(1200 * dlat / dlon))
        im = Image.fromarray(np.clip(a[..., :3], 0, 255).astype(np.uint8))
        im.save(os.path.join(D, name + '.jpg'), quality=88)
        json.dump({'south': g[0], 'west': g[1], 'north': g[2], 'east': g[3], 'width': im.size[0], 'height': im.size[1]}, open(os.path.join(D, name + '.json'), 'w'))
        print(name, im.size, flush=True)
    except Exception as ex:  # noqa: BLE001
        print(name, 'failed:', ex, flush=True)
