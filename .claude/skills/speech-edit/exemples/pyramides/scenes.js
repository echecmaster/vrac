import * as T from 'three';
const W = 1080, H = 1920, RED = 0xc9182f;
const R = new T.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
R.setSize(W, H); R.setPixelRatio(window.SCALE || 1);
R.shadowMap.enabled = true; R.shadowMap.type = T.PCFSoftShadowMap;
R.toneMapping = T.ACESFilmicToneMapping; R.toneMappingExposure = .62; document.body.append(R.domElement);
const rnd = (i, k = 0) => { const x = Math.sin(i * 127.1 + k * 311.7 + 3.3) * 43758.5453; return x - Math.floor(x); };
const cl = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const sm = x => { x = cl(x); return x * x * (3 - 2 * x); };
const V = (x, y, z) => new T.Vector3(x, y, z);
function tex(w, h, f) { const c = document.createElement('canvas'); c.width = w; c.height = h; f(c.getContext('2d'), w, h); const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; return t; }
// bruit fractal raccordable
const noise = (base, amp, n = 512) => { const val = (x, y, p, k) => { const xi = Math.floor(x), yi = Math.floor(y), fx = sm(x - xi), fy = sm(y - yi), h = (a, b) => rnd(((a % p) + p) % p + (((b % p) + p) % p) * 57.31, k); return (h(xi, yi) * (1 - fx) + h(xi + 1, yi) * fx) * (1 - fy) + (h(xi, yi + 1) * (1 - fx) + h(xi + 1, yi + 1) * fx) * fy; };
  return tex(n, n, g => { const d = g.createImageData(n, n); for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { let v = 0, a = .5; for (const p of [4, 9, 21, 48, 110]) { v += a * (val(x / n * p, y / n * p, p, p) - .5); a *= .72; } v += .25 * (rnd(x + y * n) - .5); v = base + amp * v; d.data.set([v, v, v, 255], (y * n + x) * 4); } g.putImageData(d, 0, 0); }); };
const stoneTex = noise(135, 130), sandTex = noise(95, 90); sandTex.wrapS = sandTex.wrapT = T.RepeatWrapping; sandTex.repeat.set(14, 14);
const stone = new T.MeshStandardMaterial({ map: stoneTex, bumpMap: stoneTex, bumpScale: 1.5, roughness: .95 });
const redM = new T.MeshStandardMaterial({ color: RED, roughness: .6, emissive: RED, emissiveIntensity: .12 });
function base(fog = .012) { const s = new T.Scene(); s.background = new T.Color(0x050506); s.fog = new T.FogExp2(0x050506, fog); s.add(new T.HemisphereLight(0xffffff, 0x222222, .12)); return s; }
function ground(s) { const g = new T.Mesh(new T.PlaneGeometry(200, 200), new T.MeshStandardMaterial({ map: sandTex, bumpMap: sandTex, bumpScale: 3, roughness: 1 })); g.rotation.x = -Math.PI / 2; g.receiveShadow = true; s.add(g); }
function spot(s, p, to, I, ang = .5) { const l = new T.SpotLight(0xffffff, I, 0, ang, .7, 1.2); l.position.copy(p); l.target.position.copy(to); l.castShadow = true; l.shadow.mapSize.set(2048, 2048); l.shadow.bias = -.0006; l.shadow.normalBias = .04; s.add(l, l.target); return l; }
function beam(s, p, len, r, o = .16) { const t = tex(512, 512, (g, w, h) => { const d = g.createImageData(w, h); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const v = y / h, hw = .06 + .44 * v, u = Math.abs(x / w - .5) / hw; const q = 255 * Math.pow(1 - sm(u), 1.3) * Math.pow(1 - v, 1.1) * (1 - .3 * v) + (rnd(x + y * w) - .5) * 3; d.data.set([q, q, q, 255], (y * w + x) * 4); } g.putImageData(d, 0, 0); });
  const m = new T.Mesh(new T.PlaneGeometry(r * 2.3, len), new T.MeshBasicMaterial({ map: t, transparent: true, opacity: o * 3, blending: T.AdditiveBlending, depthWrite: false, fog: false })); m.position.copy(p).y -= len / 2; s.add(m); }
function stars(s) { const a = []; for (let i = 0; i < 500; i++) a.push((rnd(i) - .5) * 160, rnd(i, 1) * 90 + 6, -80); const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(a, 3)); s.add(new T.Points(g, new T.PointsMaterial({ color: 0x999999, size: .16, fog: false }))); }
function venus(s, x, y, z, r) { const t = tex(512, 512, (g) => { g.fillStyle = '#d81a34'; g.fillRect(0, 0, 512, 512); g.globalAlpha = .1; for (let i = 0; i < 90; i++) { g.fillStyle = i % 2 ? '#7a0a18' : '#ff5a6c'; g.beginPath(); g.ellipse(rnd(i) * 512, rnd(i, 2) * 512, 60 + rnd(i, 3) * 160, 6 + rnd(i, 4) * 16, -.25, 0, 7); g.fill(); } });
  const m = new T.Mesh(new T.CircleGeometry(r, 128), new T.MeshBasicMaterial({ map: t, fog: false, toneMapped: false })); m.position.set(x, y, z); s.add(m);
  const gl = tex(256, 256, (g) => { const q = g.createRadialGradient(128, 128, 70, 128, 128, 128); q.addColorStop(0, 'rgba(216,26,52,.55)'); q.addColorStop(1, 'rgba(216,26,52,0)'); g.fillStyle = q; g.fillRect(0, 0, 256, 256); });
  const h = new T.Mesh(new T.PlaneGeometry(r * 3.4, r * 3.4), new T.MeshBasicMaterial({ map: gl, transparent: true, depthWrite: false, fog: false, toneMapped: false })); h.position.set(x, y, z - .1); s.add(h); return [m, h]; }
function pyramid(s, n, b, x = 0, z = 0, top = 0) { const im = new T.InstancedMesh(new T.BoxGeometry(1, 1, 1), stone.clone(), 4 * n * n); im.castShadow = im.receiveShadow = true; const o = new T.Object3D(), c = new T.Color(); let k = 0;
  for (let l = 0; l < n - top; l++) { const m = n - l; for (let i = 0; i < m; i++) for (let j = 0; j < m; j++) { if (i && j && i < m - 1 && j < m - 1) continue;
    const jx = (rnd(k) - .5) * .08, jz = (rnd(k, 1) - .5) * .08; o.position.set(x + (i - (m - 1) / 2 + jx) * b, (l + .5) * b * .78, z + (j - (m - 1) / 2 + jz) * b); o.scale.set(b * (.93 + rnd(k, 5) * .05), b * .77, b * (.93 + rnd(k, 6) * .05)); o.updateMatrix(); im.setMatrixAt(k, o.matrix); im.setColorAt(k, c.setScalar(.55 + rnd(k, 2) * .45)); k++; } }
  im.count = k; s.add(im); return n * b * .78; }
const cam = (x, y, z, lx, ly, lz, f = 40) => { const c = new T.PerspectiveCamera(f, W / H, .1, 400); c.position.set(x, y, z); c.lookAt(lx, ly, lz); return c; };
function limb(g, m, a, b, r0, r1) { const d = b.clone().sub(a), c = new T.Mesh(new T.CylinderGeometry(r1, r0, d.length(), 24), m); c.position.copy(a).addScaledVector(d, .5); c.quaternion.setFromUnitVectors(V(0, 1, 0), d.normalize()); const j = new T.Mesh(new T.SphereGeometry(r1, 24, 16), m); j.position.copy(b); g.add(c, j); }
function giant(m, hands) { const g = new T.Group(), torso = new T.Mesh(new T.LatheGeometry([[0, 4.1], [.62, 4.15], [.66, 4.5], [.56, 5.1], [.74, 5.9], [.95, 6.5], [.86, 6.85], [.3, 7.08], [.2, 7.4], [0, 7.4]].map(p => new T.Vector2(...p)), 48), m); torso.scale.z = .6; g.add(torso);
  const h = new T.Mesh(new T.SphereGeometry(.46, 40, 32), m); h.scale.set(.86, 1.3, .95); h.position.y = 7.95; g.add(h);
  for (const q of [-1, 1]) { limb(g, m, V(q * .34, 4.4, 0), V(q * .42, 2.2, .05), .36, .25); limb(g, m, V(q * .42, 2.2, .05), V(q * .45, 0, 0), .25, .15);
    const sh = V(q * .92, 6.55, 0), ha = hands ? hands[q < 0 ? 0 : 1] : V(q * 1.35, 3.7, .1), el = hands ? sh.clone().lerp(ha, .5).add(V(q * .55, -.35, 0)) : V(q * 1.3, 5.1, 0);
    limb(g, m, sh, sh, .25, .27); limb(g, m, sh, el, .25, .19); limb(g, m, el, ha, .19, .13); const f = new T.Mesh(new T.SphereGeometry(.2, 16, 16), m); f.scale.y = 1.5; f.position.copy(ha); g.add(f); }
  g.traverse(o => { o.castShadow = o.receiveShadow = true; }); return g; }
const body = new T.MeshStandardMaterial({ color: 0x141416, roughness: .7 });

const S = {
  // t = secondes depuis le début de l'idée, d = durée, k = secondes depuis le mot clé
  pyramide() { const s = base(.006); ground(s); stars(s); venus(s, 0, 22.5, -45, 9); pyramid(s, 26, .82); spot(s, V(-16, 40, 22), V(0, 5, 0), 900, .42); beam(s, V(0, 60, -6), 62, 17, .10);
    return (t, d, k, rev) => { const p = rev ? 1 - t / d : t / d; const z = 47 - 5 * sm(p); return [s, cam(-3 + 1.5 * p, 3.2, z, 0, 13.2, 0)]; }; },
  blocs() { const s = base(.02); ground(s); spot(s, V(-7, 22, 10), V(0, 2, 0), 420, .5); beam(s, V(0, 26, -3), 26, 8, .12); const B = [], n = 6; let i = 0;
    for (let l = 0; l < n; l++) for (let a = 0; a < n - l; a++) for (let b = 0; b < n - l; b++) { if (a && b && a < n - l - 1 && b < n - l - 1) continue; const last = l === n - 1; const m = new T.Mesh(new T.BoxGeometry(1.42, 1.12, 1.42), last ? redM : stone); m.castShadow = m.receiveShadow = true; s.add(m); B.push({ m, x: (a - (n - l - 1) / 2) * 1.5, y: l * 1.15 + .56, z: (b - (n - l - 1) / 2) * 1.5, land: last ? 1.75 : l * .28 + rnd(i) * .3, i: i++ }); }
    return (t) => { for (const q of B) { const e = q.land - t; q.m.position.set(q.x, q.y + (e > 0 ? 22 * e * (1 + e) : .18 * Math.exp(9 * e) * Math.abs(Math.sin(e * 22))), q.z); const r = Math.max(0, e); q.m.rotation.set(r * (rnd(q.i, 3) - .5) * 3, r * (rnd(q.i, 4) - .5) * 2, r * (rnd(q.i, 5) - .5) * 3); }
      return [s, cam(7.5 - t * .6, 5.2, 19 - t * .4, 0, 5.4, 0)]; }; },
  cordes() { const s = base(.02); ground(s); const a = .36, ramp = new T.Group(); ramp.rotation.z = a; s.add(ramp); for (let i = 0; i < 26; i++) for (let j = 0; j < 4; j++) { const r = new T.Mesh(new T.BoxGeometry(2.3, 1.72, 7 + rnd(i * 4 + j) * .3), stone); r.position.set(-26 + i * 2.36 + (j % 2) * 1.18, -.88 - j * 1.78 - rnd(i, j) * .05, 0); r.receiveShadow = r.castShadow = true; ramp.add(r); } ramp.position.y = 2.2;
    const b = new T.Mesh(new T.BoxGeometry(4.2, 3.2, 3.6), stone); b.castShadow = b.receiveShadow = true; ramp.add(b); spot(s, V(-9, 22, 14), V(0, 3, 0), 520, .5); beam(s, V(-1, 26, -4), 28, 9, .10); let ropes = [];
    return (t, d, k) => { const q = k - .22, x = q < 0 ? -2.4 + t * .55 : -2.4 + (t - q) * .55 - 2.6 * q * q; b.position.set(x, 1.62, 0); ropes.forEach(o => { ramp.remove(o); o.geometry.dispose(); }); ropes = [];
      const add = p => { const m = new T.Mesh(new T.TubeGeometry(new T.CatmullRomCurve3(p), 80, .13, 10), redM); m.castShadow = true; ramp.add(m); ropes.push(m); };
      for (const z of [-.8, .8]) { const A = V(x + 2.1, 1.9, z), C = V(16, 5.2, z); if (q < 0) { const p = []; for (let i = 0; i <= 12; i++) { const u = i / 12, v = A.clone().lerp(C, u); v.y += Math.sin(t * 60 + i) * .02 * Math.max(0, 1 - Math.abs(q) * 3); p.push(v); } add(p); }
        else { const e = 1 - Math.exp(-q * 7), M = A.clone().lerp(C, .28); const p1 = [], p2 = []; for (let i = 0; i <= 12; i++) { const u = i / 12, w = Math.sin(u * 7 + q * 16 + z) * u * e; const v = A.clone().lerp(M, u * (1 - .35 * e)); v.y += w * .9 - u * u * e * .6; v.y = Math.max(.15, v.y); p1.push(v); const y = C.clone().lerp(M, u * (1 - .55 * e)); y.y += w * 1.4 + u * e * 1.2; p2.push(y); } add(p1); add(p2); } }
      return [s, cam(-3.4, 5.2, 24 - t * .5, -.9, 5.4, 0)]; }; },
  geants() { const s = base(.004); ground(s); stars(s); const [m, h] = venus(s, 0, 11, -30, 10.5); pyramid(s, 14, .5, 0, 6); const rim = new T.PointLight(RED, 500, 0, 1.4); rim.position.set(0, 13, -20); s.add(rim); spot(s, V(-10, 26, 26), V(0, 3, 6), 260, .3);
    [[-4.3, -3, 1.45, .12], [0, -6, 1.95, 0], [4.4, -3, 1.4, -.12]].forEach(([x, z, c, r]) => { const g = giant(body); g.position.set(x, 0, z); g.scale.setScalar(c); g.rotation.y = r; s.add(g); });
    return (t, d, k) => { const on = k < 0 ? .10 : .10 + .9 * sm(k / .22); m.material.color.setScalar(on); h.material.opacity = on; rim.intensity = 500 * on; return [s, cam(0, 1.6, 34 - t * 1.6, 0, 11.6, 0)]; }; },
  construit() { const s = base(.004); ground(s); stars(s); const top = 12 * .8 * .78, n = 12; pyramid(s, n, .8, 0, 0, 2); const by = (n - 2) * .8 * .78; venus(s, 0, 12, -30, 9); const rim = new T.PointLight(RED, 380, 0, 1.4); rim.position.set(0, 16, -14); s.add(rim); spot(s, V(-12, 26, 20), V(0, 7, 0), 520, .4);
    const cap = new T.Mesh(new T.ConeGeometry(1.35, 1.75, 4), stone); cap.rotation.y = Math.PI / 4; cap.castShadow = true; s.add(cap); let G;
    const N = 160, pg = new T.BufferGeometry(); pg.setAttribute('position', new T.Float32BufferAttribute(new Float32Array(N * 3), 3)); const dust = new T.Points(pg, new T.PointsMaterial({ color: 0xffffff, size: .12, transparent: true })); s.add(dust);
    return (t, d, k) => { const lift = k < 0 ? 2.4 * Math.pow(cl(-k / .35), 1.4) : 0, y = by + .87 + lift; cap.position.set(0, y, 0); if (G) s.remove(G); const sc = 1.75, gz = -3.2; G = giant(body, [V(-1.0 / sc, (y - .1) / sc, 3.2 / sc), V(1.0 / sc, (y - .1) / sc, 3.2 / sc)]); G.scale.setScalar(sc); G.position.z = gz; s.add(G);
      const a = pg.attributes.position; for (let i = 0; i < N; i++) { const e = Math.max(0, k), th = rnd(i) * 6.28, v = 2 + rnd(i, 1) * 5; a.setXYZ(i, Math.cos(th) * (1 + v * e * .7), by + .1 + rnd(i, 2) * 2 * e - e * e * 2, Math.sin(th) * (1 + v * e * .7)); } a.needsUpdate = true; dust.material.opacity = k > 0 ? cl(1 - k * 1.4) : 0;
      const sh = k > 0 ? .16 * Math.exp(-k * 9) * Math.sin(k * 70) : 0; return [s, cam(0, 3.5 + sh, 30 - t * .8, 0, 10.4 + sh, 0)]; }; },
  secret() { const s = base(.01); const desk = new T.Mesh(new T.PlaneGeometry(60, 60), new T.MeshStandardMaterial({ color: 0x1b1b1d, map: sandTex, roughness: .8 })); desk.receiveShadow = true; s.add(desk);
    const L = []; const paper = tex(1024, 1400, (g) => { g.fillStyle = '#dcd6c8'; g.fillRect(0, 0, 1024, 1400); g.fillStyle = '#2a2a2a'; for (let r = 0; r < 19; r++) { let x = 100; while (x < 850) { const w = 40 + rnd(r * 31 + x) * 120; if (x + w > 930) break; for (let q = x; q < x + w - 14; q += 17) g.fillRect(q, 150 + r * 62, 12, 20); if (rnd(r * 7 + x, 3) > .32) L.push([x - 8, 150 + r * 62 - 10, w + 6, 42]); x += w + 14; } } });
    const sheet = (z, r, m) => { const p = new T.Mesh(new T.BoxGeometry(7.3, 10, .04), m); p.position.z = z; p.rotation.z = r; p.castShadow = p.receiveShadow = true; s.add(p); return p; }; const pm = new T.MeshStandardMaterial({ map: paper, roughness: .9 }); sheet(.05, .16, new T.MeshStandardMaterial({ color: 0xaaa598 })); const P = sheet(.12, -.07, pm);
    const ink = new T.MeshStandardMaterial({ color: 0x050505, roughness: .4 }), bars = L.map(([x, y, w, h], i) => { const m = new T.Mesh(new T.BoxGeometry(1, h / 140, .012), ink); P.add(m); return { m, x: (x - 512) / 140, y: (700 - y - h / 2) / 140, w: w / 140, at: i * .011 }; });
    const wax = new T.Mesh(new T.CylinderGeometry(.95, 1.05, .22, 48), new T.MeshStandardMaterial({ color: 0xb01226, roughness: .5 })); wax.rotation.x = Math.PI / 2; wax.castShadow = true; P.add(wax); const tri = new T.Mesh(new T.ConeGeometry(.55, .12, 3), wax.material); tri.rotation.x = Math.PI / 2; tri.position.y = .13; tri.rotation.set(0, 0, 0); wax.add(tri); spot(s, V(-5, 7, 13), V(0, 0, 0), 240, .5);
    return (t, d, k, rev) => { const g = rev ? 1.2 + t : t; for (const b of bars) { const u = sm((g - b.at) / .16); b.m.visible = u > 0; b.m.scale.x = Math.max(.001, b.w * u); b.m.position.set(b.x + b.w * u / 2, b.y, .025); } const w = rev ? 1 : cl(k / .1); wax.visible = rev || k >= 0; wax.position.set(1.5, -2.6, .1 + 4 * (1 - w)); return [s, cam(-1.4 + g * .25, -7.5 + g * .3, 15.5 - g * .5, 0, 1.6, 0, 42)]; }; },
};
const cache = {}; window.shot = (name, t, d, k, rev) => { const f = cache[name] ||= S[name](); const [s, c] = f(t, d, k, rev); R.render(s, c); return R.domElement.toDataURL('image/jpeg', .95); };
window.ready = true;
