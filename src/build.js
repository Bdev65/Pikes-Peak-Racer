// Builds ../index.html from template.html and the fetched data in ../data (see tools/fetch_course.py).
const fs = require('fs'), d = __dirname, data = d + '/../data/';
const MI = 1609.344;
let t = fs.readFileSync(d + '/template.html', 'utf8');
const course = JSON.parse(fs.readFileSync(data + 'course.json', 'utf8'));
const places = fs.existsSync(data + 'places.json') ? JSON.parse(fs.readFileSync(data + 'places.json', 'utf8')) : [];

// ---- move the mapped road onto the pavement seen in the aerial photos (tools/align_road.py), with its measured half width as a 4th value
const HALF0 = 4.4;
if (fs.existsSync(data + 'align.json')) { const A = JSON.parse(fs.readFileSync(data + 'align.json', 'utf8')), k = 111320 * Math.cos(course.reduce((a, p) => a + p[0], 0) / course.length * Math.PI / 180), xy = course.map(p => [p[1] * k, p[0] * 111132]), L = [0]; for (let i = 1; i < xy.length; i++) L.push(L[i - 1] + Math.hypot(xy[i][0] - xy[i - 1][0], xy[i][1] - xy[i - 1][1]));
  const at = s => { let i = 1, lo = 1, hi = L.length - 1; while (lo < hi) { const m = lo + hi >> 1; if (L[m] < s) lo = m + 1; else hi = m; } i = lo; const f = Math.min(1, Math.max(0, (s - L[i - 1]) / (L[i] - L[i - 1] || 1))); return [xy[i - 1][0] + f * (xy[i][0] - xy[i - 1][0]), xy[i - 1][1] + f * (xy[i][1] - xy[i - 1][1]), course[i - 1][2] + f * (course[i][2] - course[i - 1][2])]; }, n = A.off.length, P = []; for (let i = 0; i < n; i++) P.push(at(i * A.step));
  const sm = P.map((p, i) => { let x = 0, y = 0; for (let q = -2; q <= 2; q++) { const w = P[Math.min(n - 1, Math.max(0, i + q))]; x += w[0]; y += w[1]; } return [x / 5, y / 5]; }), end = course[course.length - 1]; course.length = 0;
  for (let i = 0; i < n; i++) { const a = sm[Math.max(0, i - 1)], b = sm[Math.min(n - 1, i + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, rx = (b[1] - a[1]) / l, ry = -(b[0] - a[0]) / l; course.push([+((P[i][1] + ry * A.off[i]) / 111132).toFixed(6), +((P[i][0] + rx * A.off[i]) / k).toFixed(6), +P[i][2].toFixed(1), A.half[i]]); } course.push([end[0], end[1], end[2], HALF0]); console.log('course aligned to the photographed pavement:', n, 'points'); }

// ---- places traced from aerial photos (src/sites): the course is moved onto the photographed road there
const sites = fs.existsSync(d + '/sites') ? fs.readdirSync(d + '/sites').filter(f => /\.json$/.test(f) && !/\.trees\.json$/.test(f)).map(f => { const s = JSON.parse(fs.readFileSync(d + '/sites/' + f, 'utf8')), g = JSON.parse(fs.readFileSync(d + '/../' + s.photo, 'utf8'));
  s.geo = [g.north, g.west, (g.north - g.south) / s.size[1], (g.east - g.west) / s.size[0]]; s.photo_size = s.size; const tf = d + '/sites/' + f.replace('.json', '.trees.json'); if (fs.existsSync(tf)) { const l = JSON.parse(fs.readFileSync(tf, 'utf8')), u = Buffer.alloc(l.length * 5); l.forEach((q, i) => { u.writeUInt16LE(q[0], i * 5); u.writeUInt16LE(q[1], i * 5 + 2); u[i * 5 + 4] = Math.round(q[2] * 40); }); s.wood = u.toString('base64'); } delete s.note; delete s.photo; delete s.size; return s; }) : [];
for (const s of sites) { s.auto = s.road_px ? 1 : 0; const half = s.half_m || 0; if (s.road_px) s.course = s.road_px; delete s.road_px; delete s.half_m; const ll = p => [s.geo[0] - p[1] * s.geo[2], s.geo[1] + p[0] * s.geo[3]], c = s.course.map(ll), k = Math.cos(c[0][0] * Math.PI / 180), near = p => { let b = 0, m = 1e9; course.forEach((q, i) => { const e = Math.hypot(q[0] - p[0], (q[1] - p[1]) * k); if (e < m) { m = e; b = i; } }); return b; };
  const i0 = near(c[0]), i1 = near(c[c.length - 1]), old = course.slice(i0, i1 + 1), out = [], n = old.length - 1, L = [0]; for (let i = 1; i < c.length; i++) L.push(L[i - 1] + Math.hypot(c[i][0] - c[i - 1][0], (c[i][1] - c[i - 1][1]) * k));
  for (let q = 0; q <= n; q++) { const x = q / n * L[L.length - 1]; let j = 1; while (j < L.length - 1 && L[j] < x) j++; const f = (x - L[j - 1]) / (L[j] - L[j - 1]); out.push([+(c[j - 1][0] + f * (c[j][0] - c[j - 1][0])).toFixed(6), +(c[j - 1][1] + f * (c[j][1] - c[j - 1][1])).toFixed(6), old[q][2], half || (s.name === 'Glen Cove' ? 3.7 : old[q][3])]); }
  course.splice(i0, i1 - i0 + 1, ...out); delete s.course; console.log('site', s.name, 'replaces course points', i0, 'to', i1); }

// ---- start line. The race starts at the highway's Mile 7 marker. OpenStreetMap has the Mile 8 marker but not Mile 7,
// so the line is placed one mile of road below Mile 8. The game draws its start line 40 m into the course, so the
// course is trimmed to begin 40 m before that point (this also drops the junction stub at the very start of the fetched road).
const LEAD = 40; let TRIM = 0;
(function () {
  const m8 = places.find(p => p.tags.highway === 'milestone' && p.tags.distance === '8 mi'); if (!m8) { console.log('no Mile 8 marker: start line left at the start of the data'); return; }
  const startM = (m8.mile - 1) * MI, trim = startM - LEAD; if (!(trim > 0)) return;
  const k = 111320 * Math.cos(course[0][0] * Math.PI / 180), dist = (a, b) => Math.hypot((b[1] - a[1]) * k, (b[0] - a[0]) * 111132);
  let acc = 0, i = 1; for (; i < course.length; i++) { const d = dist(course[i - 1], course[i]); if (acc + d >= trim) { const f = (trim - acc) / d, a = course[i - 1], b = course[i]; course.splice(0, i, [+(a[0] + f * (b[0] - a[0])).toFixed(6), +(a[1] + f * (b[1] - a[1])).toFixed(6), +(a[2] + f * (b[2] - a[2])).toFixed(1), a[3]]); break; } acc += d; }
  for (const p of places) p.mile = +(p.mile - trim / MI).toFixed(3);
  TRIM = trim;
  let len = 0; for (let q = 1; q < course.length; q++) len += dist(course[q - 1], course[q]);
  console.log('start line at ' + (startM / MI).toFixed(3) + ' mi of the fetched road; course trimmed by ' + Math.round(trim) + ' m; start to end of road ' + ((len - LEAD) / 1000).toFixed(2) + ' km; first point', course[0]);
})();

// ---- landmarks: only names whose position comes from the data
const lm = [];
const pick = (name, test) => { const c = places.filter(p => p.name === name && (!test || test(p))).sort((a, b) => a.off_m - b.off_m)[0]; return c ? c.mile : null; };
for (const [name, label, start, test] of [
  ['Halfway Picnic Grounds', 'Halfway Picnic Grounds', 1], ['Glen Cove', 'Glen Cove', 1, p => p.tags.place],
  ["Devil's Playground", "Devil's Playground", 1, p => p.tags.amenity], ['Little Pikes Peak', 'Little Pikes Peak', 0], ['Boulder Park', 'Boulder Park', 1]]) {
  const m = pick(name, test); if (m != null) lm.push([m, label, start]);
}
for (const p of places) if (p.mile > 0.05 && p.tags.highway === 'milestone' && /^\d+ mi$/.test(p.tags.distance || '')) lm.push([p.mile, 'Mile ' + parseInt(p.tags.distance) + (p.name ? ' · ' + p.name : ''), 0]);
// A practice start at the first stack of hairpins between Glen Cove and Devil's Playground, found from the road shape
(function () {
  const lo = pick('Glen Cove', p => p.tags.place), hi = pick("Devil's Playground", p => p.tags.amenity); if (lo == null || hi == null) return;
  const k = 111320 * Math.cos(course[0][0] * Math.PI / 180), xy = course.map(p => [(p[1] - course[0][1]) * k, (p[0] - course[0][0]) * 111132]);
  const rs = [xy[0]], dist = [0]; let acc = 0, tot = 0;
  for (let i = 1; i < xy.length; i++) { const s = Math.hypot(xy[i][0] - xy[i - 1][0], xy[i][1] - xy[i - 1][1]); acc += s; tot += s; if (acc >= 10) { rs.push(xy[i]); dist.push(tot); acc = 0; } }
  const hd = []; for (let i = 1; i < rs.length; i++) hd.push(Math.atan2(rs[i][0] - rs[i - 1][0], rs[i][1] - rs[i - 1][1]));
  const hair = [];
  for (let i = 0; i + 8 < hd.length; i++) { let s = 0; for (let q = i; q < i + 8; q++) { let a = hd[q + 1] - hd[q]; a = Math.atan2(Math.sin(a), Math.cos(a)); s += a; }
    const m = dist[i + 4] / MI; if (Math.abs(s) > 2.3 && m > lo && m < hi && (!hair.length || m - hair[hair.length - 1] > 0.08)) hair.push(m); }
  for (let i = 0; i < hair.length; i++) if (hair.filter(m => m >= hair[i] && m < hair[i] + 0.5).length >= 3) { lm.push([+(hair[i] - 0.06).toFixed(3), 'The switchbacks', 1]); break; }
  console.log('hairpins between Glen Cove and Devil\'s Playground at miles', hair.map(m => m.toFixed(2)).join(', '));
})();
lm.sort((a, b) => a[0] - b[0]);
console.log(lm.map(l => l[0].toFixed(2) + '  ' + l[1] + (l[2] ? '  [start]' : '')).join('\n'));

// ---- terrain
let terrain = 'null';
if (fs.existsSync(data + 'terrain.bin')) {
  const h = JSON.parse(fs.readFileSync(data + 'terrain.json', 'utf8')), bin = fs.readFileSync(data + 'terrain.bin');
  const pack = (h, bin) => { if (bin.length !== h.width * h.height * 2) throw new Error('terrain grid does not match its header'); return { south: h.south, west: h.west, north: h.north, east: h.east, width: h.width, height: h.height, b64: bin.toString('base64') }; };
  const T = pack(h, bin);
  if (fs.existsSync(data + 'terrain_outer.bin')) T.outer = pack(JSON.parse(fs.readFileSync(data + 'terrain_outer.json', 'utf8')), fs.readFileSync(data + 'terrain_outer.bin'));
  // fine relief beside the road: the difference between 3 m elevation and the 20 m grid above, on ~6 m cells within ~80 m of the road, in 0.25 m steps
  if (fs.existsSync(data + 'near.bin.gz')) { const nh = JSON.parse(fs.readFileSync(data + 'near.json', 'utf8')), nb = require('zlib').gunzipSync(fs.readFileSync(data + 'near.bin.gz')), nq = new Uint16Array(nb.buffer, nb.byteOffset, nb.length / 2), cg = new Uint16Array(bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.length));
    const near = (la, lo) => { const x = (lo - nh.west) / (nh.east - nh.west) * nh.width - 0.5, y = (nh.north - la) / (nh.north - nh.south) * nh.height - 0.5, i = Math.floor(x), j = Math.floor(y); if (i < 0 || j < 0 || i >= nh.width - 1 || j >= nh.height - 1) return NaN; const u = x - i, v = y - j, n = j * nh.width + i, a = nq[n], b = nq[n + 1], c = nq[n + nh.width], e = nq[n + nh.width + 1]; return a && b && c && e ? ((a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + e * u) * v) / 10 : NaN; };
    const cr = (a, b, c, e, t) => b + 0.5 * t * (c - a + t * (2 * a - 5 * b + 4 * c - e + t * (3 * (b - c) + e - a))), cl = (v, a, b) => v < a ? a : v > b ? b : v, coarse = (la, lo) => { const W = h.width, H = h.height, fc = cl((lo - h.west) / (h.east - h.west) * W - 0.5, 1, W - 2.001), fr = cl((h.north - la) / (h.north - h.south) * H - 0.5, 1, H - 2.001), c = fc | 0, r = fr | 0, u = fc - c, v = fr - r, g = q => { const n = (r + q) * W + c - 1; return cr(cg[n], cg[n + 1], cg[n + 2], cg[n + 3], u); }; return cr(g(-1), g(0), g(1), g(2), v) / 10; };
    const kx = 111320 * Math.cos(course[0][0] * Math.PI / 180), ky = 111132, W6 = Math.round((nh.east - nh.west) * kx / 6), H6 = Math.round((nh.north - nh.south) * ky / 6), dist = new Float32Array(W6 * H6).fill(1e9), dx = (nh.east - nh.west) / W6, dy = (nh.north - nh.south) / H6;
    for (const p of course) { const x = (p[1] - nh.west) / dx - 0.5, y = (nh.north - p[0]) / dy - 0.5; for (let j = Math.max(0, Math.floor(y) - 15); j <= Math.min(H6 - 1, y + 16); j++) for (let i = Math.max(0, Math.floor(x) - 15); i <= Math.min(W6 - 1, x + 16); i++) { const d = Math.hypot((i - x) * dx * kx, (j - y) * dy * ky), n = j * W6 + i; if (d < dist[n]) dist[n] = d; } }
    const TS = 16, ids = [], cells = []; let big = 0, mean = 0, cnt = 0;
    for (let tj = 0; tj * TS < H6; tj++) for (let ti = 0; ti * TS < W6; ti++) { const d = Buffer.alloc(TS * TS); let any = false; for (let j = 0; j < TS; j++) for (let i = 0; i < TS; i++) { const x = ti * TS + i, y = tj * TS + j; if (x >= W6 || y >= H6) continue; const ds = dist[y * W6 + x]; if (ds > 82) continue; const la = nh.north - (y + 0.5) * dy, lo = nh.west + (x + 0.5) * dx; let s = 0, c = 0; for (const [a, b] of [[0, 0], [-0.25, -0.25], [0.25, -0.25], [-0.25, 0.25], [0.25, 0.25]]) { const z = near(la + a * dy, lo + b * dx); if (z === z) { s += z; c++; } } if (!c) continue; const r = (s / c - coarse(la, lo)) * Math.min(1, Math.max(0, (82 - ds) / 20)), q = cl(Math.round(r * 4), -127, 127); if (Math.abs(r) > big) big = Math.abs(r); mean += Math.abs(r); cnt++; d.writeInt8(q, j * TS + i); if (q) any = true; } if (any) { ids.push(tj * Math.ceil(W6 / TS) + ti); cells.push(d); } }
    T.fine = { south: nh.south, west: nh.west, north: nh.north, east: nh.east, w: W6, h: H6, tw: Math.ceil(W6 / TS), ids, b64: Buffer.concat(cells).toString('base64') }; console.log('fine relief:', ids.length, 'tiles, mean', (mean / cnt).toFixed(2), 'm, largest', big.toFixed(1), 'm');
    // road height from the same fine data, across the middle of the road
    let moved = 0; for (let i = 0; i < course.length; i++) { const a = course[Math.max(0, i - 1)], b = course[Math.min(course.length - 1, i + 1)], ex = (b[1] - a[1]) * kx, ey = (b[0] - a[0]) * ky, l = Math.hypot(ex, ey) || 1; let s = 0, c = 0; for (const o of [-2, 0, 2]) { const z = near(course[i][0] - ex / l * o / ky, course[i][1] + ey / l * o / kx); if (z === z) { s += z; c++; } } if (c) { moved += Math.abs(s / c - course[i][2]); course[i][2] = +(s / c).toFixed(1); } } console.log('road height changed by', (moved / course.length).toFixed(2), 'm on average'); }
  // the mountains around, and everything out to the horizon
  for (const [k, f] of [['mid', 'terrain_mid'], ['far', 'terrain_far']]) if (fs.existsSync(data + f + '.bin')) T[k] = pack(JSON.parse(fs.readFileSync(data + f + '.json', 'utf8')), fs.readFileSync(data + f + '.bin'));
  if (fs.existsSync(data + 'ground.jpg')) { const g = JSON.parse(fs.readFileSync(data + 'ground.json', 'utf8')); T.ground = { south: g.south, west: g.west, north: g.north, east: g.east, src: 'data:image/jpeg;base64,' + fs.readFileSync(data + 'ground.jpg').toString('base64') }; }
  if (fs.existsSync(data + 'trees.bin')) { const g = JSON.parse(fs.readFileSync(data + 'trees.json', 'utf8')); T.trees = { south: g.south, west: g.west, north: g.north, east: g.east, b64: fs.readFileSync(data + 'trees.bin').toString('base64') }; }
  terrain = JSON.stringify(T);
}
// ---- mapped features, tree map, spectator areas
const rd = f => fs.existsSync(data + f) ? JSON.parse(fs.readFileSync(data + f, 'utf8')) : null;
const inSite = p => sites.some(s => { const x = (p[1] - s.geo[1]) / s.geo[3], y = (s.geo[0] - p[0]) / s.geo[2]; return x > s.rect[0] - 5 && x < s.rect[2] + 5 && y > s.rect[1] - 5 && y < s.rect[3] + 5; });
const feats = (rd('features.json') || []).filter(f => !f.pts.every(inSite)).map(f => ({ k: f.kind[0], t: f.tags, p: f.pts }));
const vegSrc = rd('veg.json'), veg = vegSrc ? { step: vegSrc.step_m, half: vegSrc.half, stations: vegSrc.stations, course_m: vegSrc.course_m, trim: TRIM, b64: vegSrc.bits } : null;
// spectator areas named in the hill climb's guides, placed by landmark or by the elevation the guides give
const cumM = [0]; { const k = 111320 * Math.cos(course[0][0] * Math.PI / 180); for (let i = 1; i < course.length; i++) cumM.push(cumM[i - 1] + Math.hypot((course[i][1] - course[i - 1][1]) * k, (course[i][0] - course[i - 1][0]) * 111132)); }
const mileAtFt = ft => { for (let i = 1; i < course.length; i++) if (course[i][2] >= ft * 0.3048) return cumM[i] / MI; return null; };
const m9 = places.find(p => p.tags.highway === 'milestone' && p.tags.distance === '9 mi');
const spect = [[m9 ? m9.mile : null, '9 Mile'], [pick('Halfway Picnic Grounds'), 'Halfway Picnic Grounds'], [mileAtFt(10900), 'Ski Area'], [pick('Glen Cove', p => p.tags.place), 'Glen Cove'], [mileAtFt(11656), 'Cove Creek'], [pick("Devil's Playground", p => p.tags.amenity), "Devil's Playground"]].filter(a => a[0] != null).map(a => [+a[0].toFixed(3), a[1]]);
console.log('spectator areas:', spect.map(a => a[1] + ' ' + a[0]).join(', '), '| features', feats.length, '| tree map', veg ? veg.stations + ' stations' : 'none');
let s = '[\n'; for (let i = 0; i < course.length; i += 6) s += course.slice(i, i + 6).map(p => JSON.stringify(p)).join(',') + (i + 6 < course.length ? ',\n' : '\n'); s += ']';
t = t.replace('/*COURSE*/', () => s).replace('/*LANDMARKS*/', () => JSON.stringify(lm)).replace('/*TERRAIN*/', () => terrain).replace('/*FEATURES*/', () => JSON.stringify(feats)).replace('/*SITES*/', () => JSON.stringify(sites)).replace('/*VEG*/', () => JSON.stringify(veg)).replace('/*SPECTATE*/', () => JSON.stringify(spect));
fs.writeFileSync(d + '/../index.html', t); console.log('bytes', t.length);
