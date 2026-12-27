"""Scènes composées avec le détourage (k = secondes depuis le déclenchement, coordonnées en fraction d'image)
et habillages posés par-dessus l'image finale."""
import math, functools, numpy as np, cv2
import monteur as M

def pose(im, fg, al): a = al[..., None]; return (im * (1 - a) + fg * a).astype(np.uint8)
def glow(im, layer, s=14, g=1.3):
    sm = cv2.resize(layer, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA); return cv2.add(im, cv2.add(layer, cv2.convertScaleAbs(cv2.resize(cv2.GaussianBlur(sm, (0, 0), s / 4), im.shape[1::-1]), alpha=g)))

# ---------- décors 100 % graphiques ----------
def synth(W, H, k):
    im = np.zeros((H, W, 3), np.uint8); hz = int(H * .60); y = np.linspace(0, 1, hz)[:, None]
    im[:hz] = (np.array([70, 10, 25]) * (1 - y) + np.array([170, 40, 235]) * y)[:, None].astype(np.uint8)
    r = np.random.default_rng(3); [cv2.circle(im, (int(a * W), int(b * hz * .7)), 2, (255, 240, 230), -1) for a, b in r.random((90, 2))]
    cx, cy, R = int(W * .74), int(H * .40), int(H * .27); yy, xx = np.mgrid[cy - R:cy + R, cx - R:cx + R]; m = (xx - cx) ** 2 + (yy - cy) ** 2 < R * R; v = (yy - cy + R) / (2 * R)
    m &= ~((v > .45) & (((v * 14 + k * .6) % 1) < (v - .4) * .9)); sun = np.stack([60 + 120 * v, 210 - 160 * v, 255 + 0 * v], -1); y1 = min(cy + R, hz); h = y1 - (cy - R)
    z = im[cy - R:y1, cx - R:cx + R]; z[m[:h]] = sun[:h][m[:h]]; im[hz:] = (40, 5, 22); ln = np.zeros_like(im)
    for q in range(-26, 27): cv2.line(ln, (int(W / 2 + q * 34), hz), (int(W / 2 + q * 330), H), (255, 60, 235), 2, cv2.LINE_AA)
    for q in range(14): d = ((q + 1 - (k * 3) % 1) / 14) ** 2.6; cv2.line(ln, (0, int(hz + d * (H - hz))), (W, int(hz + d * (H - hz))), (255, 200, 60), 2)
    return glow(im, ln, 12, 1.2)
def espace(W, H, k):
    im = np.zeros((H, W, 3), np.uint8); im[:] = (38, 10, 14); r = np.random.default_rng(5); L = np.zeros_like(im)
    for a, b, z0, c in r.random((420, 4)):
        z = (z0 - k * .55) % 1 + .04; f = lambda z: (int(W / 2 + (a - .5) * W * .5 / z), int(H / 2 + (b - .5) * H * .5 / z)); cv2.line(L, f(z), f(z + .05), (255, 220 - int(90 * c), 255 - int(150 * c)), max(1, int(2.6 * (1 - z))), cv2.LINE_AA)
    return glow(im, L, 10, 1.1)
def rayons(W, H, k, c1=(20, 165, 240), c2=(10, 120, 225)):
    s = 4; yy, xx = np.mgrid[0:H // s, 0:W // s]; a = np.arctan2(yy - H / s * .5, xx - W / s * .5) + k * .5
    return cv2.resize(np.where(((a * 9 / np.pi) % 1 < .5)[..., None], c1, c2).astype(np.uint8), (W, H), interpolation=cv2.INTER_LINEAR)
def vert(W, H, k): im = np.empty((H, W, 3), np.uint8); im[:] = (64, 220, 0); return im
DECORS = dict(synth=synth, espace=espace, rayons=rayons, vert=vert)

# ---------- scènes ----------
def s_decor(im, al, k, o, R):
    H, W = im.shape[:2]; a = al * al * (3 - 2 * al); bg = DECORS[o["mode"]](W, H, k); e = M.ease(k / .3)
    if o.get("wipe") and e < 1: bg = np.where((np.arange(W)[None, :, None] < e * W), bg, im)
    if o["mode"] != "vert": bg = bg.copy(); w = cv2.GaussianBlur(cv2.resize(al, (240, 135)), (0, 0), 2.5); rim = cv2.resize(w, (W, H)); im = cv2.addWeighted(im, .88, bg, .0, 0); im = np.clip(im + bg * ((1 - rim) * .55 * al)[..., None], 0, 255)
    return pose(bg, im, a)
def s_texte(im, al, k, o, R):
    """Texte géant glissé derrière le sujet."""
    H, W = im.shape[:2]; bg = cv2.convertScaleAbs(im, alpha=1 - o.get("dim", .45) * M.ease(k / .15)); s = M.sprite(o["text"], int(o.get("size", 430) * H / 1080), o.get("color", "#FFFFFF"))[0]
    M.paste(bg, s, W * (o.get("x", .5) + o.get("vx", 0) * k), H * o.get("y", .36), 1 + .6 * (1 - M.back(k / .28)) + .03 * k, min(1, k / .08)); return pose(bg, im, al)
def s_contour(im, al, k, o, R):
    """Aura lumineuse multicolore qui se propage."""
    s = cv2.resize(al, (640, 360)); L = np.zeros((360, 640, 3), np.uint8); bg = cv2.convertScaleAbs(im, alpha=.5)
    for q in range(5):
        r = ((k * 1.6 + q / 5) % 1); d = 3 + int(95 * r); m = cv2.dilate(s, cv2.getStructuringElement(2, (2 * d + 1,) * 2)); c = cv2.findContours((m > .5).astype(np.uint8), 0, 1)[0]
        col = cv2.cvtColor(np.uint8([[[int((q * 36 + k * 90) % 180), 220, 255]]]), cv2.COLOR_HSV2BGR)[0, 0]; cv2.drawContours(L, c, -1, tuple(int(v * (1 - r) ** 1.2) for v in col), 3, cv2.LINE_AA)
    return pose(glow(bg, cv2.resize(L, im.shape[1::-1]), 10, 1.6), im, al)
def s_clones(im, al, k, o, R):
    H, W = im.shape[:2]; bg = cv2.GaussianBlur(cv2.resize(cv2.convertScaleAbs(im, alpha=.45), None, fx=.25, fy=.25), (0, 0), 5); bg = cv2.resize(bg, (W, H))
    for q, (dx, sc) in enumerate(((-.36, .78), (.36, .78), (-.20, .9), (.20, .9))):
        e = M.back((k - (.12 if q < 2 else 0)) / .35)
        if e <= 0: continue
        A = np.float32([[sc, 0, W * (.5 - .5 * sc + dx * e)], [0, sc, H * (1 - sc)]]); g = cv2.warpAffine(im, A, (W, H)); bg = pose(bg, cv2.convertScaleAbs(g, alpha=.62 if q < 2 else .8), cv2.warpAffine(al, A, (W, H)))
    return pose(bg, im, al)
def carte(dst, img, cx, cy, w, k, rot=0, bord=12, col=(255, 255, 255)):
    H, W = dst.shape[:2]; pw = int(W * w); ph = int(pw * img.shape[0] / img.shape[1]); e = M.back(k / .3); im = cv2.copyMakeBorder(cv2.resize(img, (pw, ph), interpolation=cv2.INTER_AREA), bord, bord, bord, bord, cv2.BORDER_CONSTANT, value=col); h2, w2 = im.shape[:2]
    A = cv2.getRotationMatrix2D((w2 / 2, h2 / 2), rot + 25 * (1 - min(e, 1)), max(e, .01)); A[0, 2] += W * cx - w2 / 2; A[1, 2] += H * cy - h2 / 2; m = cv2.warpAffine(np.ones((h2, w2), np.float32), A, (W, H), flags=cv2.INTER_LINEAR)
    sh = cv2.resize(cv2.GaussianBlur(cv2.resize(m, (480, 270)), (0, 0), 6), (W, H)); return pose((dst * (1 - .55 * sh[..., None])).astype(np.uint8), cv2.warpAffine(im, A, (W, H)), m)
def s_image(im, al, k, o, R):
    """Autocollant de Tibo sur rayons, à l'endroit pointé."""
    H, W = im.shape[:2]; f, a = R.brut(o["src"]); st = cv2.dilate(a, np.ones((23, 23))); b = rayons(W, H, k); b = pose(pose(b, np.full_like(b, 255), st), f, a); return pose(carte(im, b, .80, .28, .31, k, -5 + 2 * math.sin(k * 3)), im, al) if o.get("derriere", 1) else carte(im, b, .80, .28, .31, k, -5)
def s_cible(im, al, k, o, R):
    H, W = im.shape[:2]; x, y, w = W * .80, H * .28, W * .31 * M.back(k / .3); h = w * 9 / 16; L = np.zeros_like(im); c = M.hexc(R.P.acc)[::-1]; n = 14
    for a, b, p, q in ((-1, -1, 1, -1), (1, -1, 1, 1), (1, 1, -1, 1), (-1, 1, -1, -1)):
        for j in range(n): u = (j + (k * 2) % 1) / n; v = min(u + .5 / n, 1); f = lambda u: (int(x + w / 2 * (a + (p - a) * u)), int(y + h / 2 * (b + (q - b) * u))); cv2.line(L, f(u), f(v), c, 6)
    im = glow(im, L, 8, 1); s = M.sprite("IMAGE ?", int(66 * H / 1080), "#FFFFFF")[0]; M.paste(im, s, x, y, 1 + .06 * math.sin(k * 9), min(1, k * 6)); return im
def s_reaction(im, al, k, o, R):
    """Incrustation derrière la main : Tibo réagit à lui-même."""
    f, _ = R.brut(o["src"] + k); f = f[int(.02 * f.shape[0]):int(.92 * f.shape[0]), int(.12 * f.shape[1]):int(.88 * f.shape[1])]; out = carte(im, M.grade(f, "neutre"), .19, .27, .33, k, -3, 10, M.hexc(R.P.acc)[::-1]); return pose(out, im, al)
def s_droste(im, al, k, o, R):
    """Je me regarde me regarder… : mise en abyme infinie."""
    H, W = im.shape[:2]; r = .34; cx, cy = .19, .27; base = im.copy()
    for _ in range(4):
        w, h = int(W * r), int(H * r); x, y = int(W * cx - w / 2), int(H * cy - h / 2); im = base.copy(); cv2.rectangle(im, (x - 9, y - 9), (x + w + 9, y + h + 9), M.hexc(R.P.acc)[::-1], -1); im[y:y + h, x:x + w] = cv2.resize(prev if _ else base, (w, h), interpolation=cv2.INTER_AREA); prev = im
    z = (1 / r) ** min(k / o.get("d", .9), 1.0); u = (z - 1) / (1 / r - 1); X = (W * cx - W * r / 2) * u; Y = (H * cy - H * r / 2) * u; vw = W / z; vh = H / z; px = (W * cx - W * r / 2) / (1 - r) * (1 - 1 / z); py = (H * cy - H * r / 2) / (1 - r) * (1 - 1 / z)
    return cv2.warpAffine(im, np.float32([[z, 0, -px * z], [0, z, -py * z]]), (W, H), flags=cv2.INTER_LINEAR)
def eclair(L, a, b, r, w=4, col=(255, 210, 120)):
    p = np.array([a, b], float)
    for _ in range(6): m = (p[1:] + p[:-1]) / 2; d = p[1:] - p[:-1]; m += np.stack([-d[:, 1], d[:, 0]], 1) * r.normal(0, .17, (len(m), 1)); q = np.empty((len(p) + len(m), 2)); q[::2] = p; q[1::2] = m; p = q
    cv2.polylines(L, [p.astype(np.int32)], False, col, w, cv2.LINE_AA)
def s_energie(im, al, k, o, R):
    """Boule d'énergie entre les paumes, puis explosion au clap."""
    H, W = im.shape[:2]; K = o["clap"]; L = np.zeros_like(im); r = np.random.default_rng(int(k * 25)); cx, cy = W * .655, H * .44
    if k < K:
        g = M.ease(k / .5); im = cv2.convertScaleAbs(im, alpha=1 - .45 * g); q = max(0, 1 - max(0, k - (K - .25)) / .25); a, b = (cx - W * .125 * q, cy - H * .03), (cx + W * .135 * q, cy + H * .06)
        for n in range(5): eclair(L, a, b, r, int(r.integers(2, 6)), (255, 200, 90) if n % 2 else (255, 120, 220))
        rad = H * (.035 + .075 * g) * (1 + .1 * math.sin(k * 40)); cv2.circle(L, (int(cx), int(cy)), int(rad), (255, 190, 110), -1, cv2.LINE_AA); cv2.circle(L, (int(cx), int(cy)), int(rad * .62), (255, 255, 255), -1, cv2.LINE_AA)
        for n in range(14): t = r.random() * 6.28; d = rad * (1.4 + 2 * r.random()); cv2.circle(L, (int(cx + d * math.cos(t)), int(cy + d * math.sin(t))), int(r.integers(2, 6)), (255, 220, 170), -1)
        return glow(im, L, 34, 1.7)
    e = (k - K) / .7
    if e < 1:
        cx, cy = W * .70, H * .50; d = np.random.default_rng(1)
        for rr in (1, .72): cv2.circle(L, (int(cx), int(cy)), int(W * .95 * M.ease(e) * rr) + 1, tuple(int(v * (1 - e)) for v in (255, 200, 120)), max(1, int(46 * (1 - e))), cv2.LINE_AA)
        for _ in range(110): t = d.random() * 6.28; s = W * (.15 + .7 * d.random()) * M.ease(e); p = (int(cx + s * math.cos(t)), int(cy + s * math.sin(t) + 260 * e * e)); cv2.circle(L, p, int(1 + 7 * (1 - e) * d.random()), tuple(int(v * (1 - e)) for v in ((90, 200, 255) if d.random() > .4 else (255, 190, 110))), -1)
        im = glow(im, L, 24, 1.5); im = cv2.addWeighted(im, 1, np.full_like(im, 255), max(0, 1 - e * 4) * .9, 0)
    return im
def s_haltere(im, al, k, o, R):
    """Haltère 3D en rotation au-dessus de l'index."""
    H, W = im.shape[:2]; cx, cy = W * .80, H * .25 + 10 * math.sin(k * 4); sc = H * .14 * max(M.back(k / .4), .01); n = 28; t = np.linspace(0, 2 * np.pi, n + 1); F = []; or_ = np.array([40, 190, 255.]); gris = np.array([150, 140, 135.])
    def cyl(x0, x1, r, c):
        A = np.stack([np.full(n + 1, x0), r * np.cos(t), r * np.sin(t)], 1); B = A.copy(); B[:, 0] = x1; F.append((A[:-1], c)); F.append((B[:-1], c)); [F.append((np.array([A[i], A[i + 1], B[i + 1], B[i]]), c)) for i in range(n)]
    cyl(-1.0, 1.0, .13, gris)
    for s in (-1, 1):
        for a, b, r, c in ((.62, .88, .82, or_), (.90, 1.12, .62, np.array([45, 45, 52.])), (1.14, 1.3, .40, or_)): cyl(*sorted((s * a, s * b)), r, c)
    a, b = .85 * math.sin(k * 4.5), .45; Q = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]]) @ np.eye(3); Q = np.array([[math.cos(b), -math.sin(b), 0], [math.sin(b), math.cos(b), 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, math.cos(.35), -math.sin(.35)], [0, math.sin(.35), math.cos(.35)]]) @ Q
    L = np.zeros_like(im); cv2.circle(L, (int(cx), int(cy)), int(H * .13 * M.ease(k / .3)), (10, 75, 120), -1); im = cv2.add(im, cv2.resize(cv2.GaussianBlur(cv2.resize(L, (480, 270)), (0, 0), 16), (W, H))); lum = np.array([-.4, -.7, .6]); G = []
    for p, c in F: q = p @ Q.T; N = np.cross(q[1] - q[0], q[2] - q[1]); N = N / (np.linalg.norm(N) + 1e-9); N = N if N[2] > 0 else -N; i = max(N @ lum, 0); G.append((q[:, 2].mean(), q, np.clip(c * (.35 + .75 * i) + 210 * i ** 14, 0, 255)))
    for _, q, c in sorted(G, key=lambda g: g[0]): cv2.fillPoly(im, [np.stack([cx + q[:, 0] * sc, cy + q[:, 1] * sc], 1).astype(np.int32)], tuple(map(float, c)), cv2.LINE_AA)
    return im
def s_heros(im, al, k, o, R):
    """Arrêt sur image : sujet découpé, contour blanc, décor rayonnant."""
    H, W = im.shape[:2]; e = M.ease(k / .25); bg = rayons(W, H, k); [M.paste(bg, M.sprite(t, int(z * H / 1080), "#0B0B10", shadow=False)[0], W * x, H * .30, 1.5 - .5 * M.back((k - r) / .3), min(1, max(0, k - r) * 10)) for t, x, z, r in (("TIBO", .165, 270, 0), ("INSHAPE", .825, 122, .12))]
    z = 1 + .07 * e; A = np.float32([[z, 0, W * (1 - z) / 2], [0, z, 0]]); f = cv2.warpAffine(im, A, (W, H), borderMode=cv2.BORDER_REPLICATE); a = cv2.warpAffine(al, A, (W, H)); return pose(pose(bg, np.full_like(bg, 255), cv2.dilate(a, np.ones((25, 25)))), f, a)
SCENES = {n[2:]: f for n, f in list(globals().items()) if n.startswith("s_")}

# ---------- habillages ----------
def h_viseur(im, k, d, o, P):
    H, W = im.shape[:2]; c = (235, 235, 235); m = 70; l = 90
    for x, y, a, b in ((m, m, 1, 1), (W - m, m, -1, 1), (m, H - m, 1, -1), (W - m, H - m, -1, -1)): cv2.line(im, (x, y), (x + a * l, y), c, 4); cv2.line(im, (x, y), (x, y + b * l), c, 4)
    if (k * 2) % 1 < .6: cv2.circle(im, (m + 48, m + 52), 14, (40, 40, 240), -1, cv2.LINE_AA)
    for t, x, y in (("REC", 175, 122), ("RUSH BRUT", W - 235, 122), ("00:00:%02d:%02d" % (int(k), int(k * 25) % 25), W - 255, H - 122)): M.paste(im, M.sprite(t, 38, "#F2F2F2", "Bold")[0], x, y)
def h_onde(im, k, d, o, P):
    """Forme d'onde du rush : le blanc est repéré puis supprimé."""
    H, W = im.shape[:2]; n = 96; r = np.random.default_rng(2); h = r.uniform(.25, 1, n) * (.6 + .4 * np.sin(np.arange(n) * .7)); a, b = 34, 66; c = o["cut"]; e = M.ease((k - c) / .18) if k > c else 0; y0 = int(H * .84); g = (W * .8) / n; cv2.rectangle(im, (0, y0 - 105), (W, y0 + 105), (18, 14, 14), -1); L = np.zeros_like(im[y0 - 105:y0 + 105])
    for i in range(n):
        s = a <= i < b
        if s and e >= 1: continue
        x = W * .1 + i * g; x += (b - a) / 2 * g * e * (1 if i < a else -1 if i >= b else 0); v = 6 if s else int(78 * abs(h[i])); col = (70, 70, 255) if s else M.hexc(P.acc)[::-1]; cv2.rectangle(L, (int(x), 105 - v), (int(x + g * .6), 105 + v), col, -1)
    im[y0 - 105:y0 + 105] = cv2.add(im[y0 - 105:y0 + 105], L)
    if e < 1: x0, x1 = W * .1 + a * g + (b - a) / 2 * g * e, W * .1 + b * g - (b - a) / 2 * g * e; cv2.rectangle(im, (int(x0), y0 - 92), (int(x1), y0 + 92), (70, 70, 255), 4); (k > .25 and M.paste(im, M.sprite("BLANC", 56, "#FF4646")[0], W / 2, y0 - 50, 1 - e))
def h_egaliseur(im, k, d, o, P):
    H, W = im.shape[:2]; n = 56; b = 60 / o.get("bpm", 128); p = math.exp(-((k % b) / b) * 3.2); e = M.ease(k / .3) * min(1, (d - k) / .2); L = np.zeros((H // 3, W, 3), np.uint8); h = H // 3; r = np.random.default_rng(int(k * 12)).random(n)
    for i in range(n):
        v = int(h * .8 * e * (.12 + p * (.35 + .5 * r[i]) * (.5 + .5 * abs(math.cos(i / n * math.pi))))); c = cv2.cvtColor(np.uint8([[[int(i / n * 150 + k * 40) % 180, 210, 255]]]), cv2.COLOR_HSV2BGR)[0, 0]; cv2.rectangle(L, (int(i * W / n) + 5, h - v), (int((i + 1) * W / n) - 5, h), tuple(map(int, c)), -1)
    im[H - h:] = glow(im[H - h:], L, 16, .3)
def h_coche(im, k, d, o, P):
    """Pastille « consigne exécutée »."""
    H, W = im.shape[:2]; e = max(M.back(k / .28) * min(1, (d - k) / .15), 0); s, w = M.sprite(o["text"], 50, "#0A0A0E", box=P.acc); x = W * o.get("x", .5); y = int(H * o.get("y", .1)); M.paste(im, s, x, y, e)
    if e > .3:
        cx = int(x - (s.shape[1] / 2 + 30) * e); cv2.circle(im, (cx, y), int(42 * e), (14, 10, 10), -1, cv2.LINE_AA); q = min(1, max(0, (k - .1) / .12))
        if q > 0: cv2.polylines(im, [np.int32([(cx - 18, y), (cx - 4, y + 15), (cx + 20, y - 15)][:3 if q >= 1 else 2])], False, M.hexc(P.acc)[::-1], 9, cv2.LINE_AA)
def h_liste(im, k, d, o, P):
    H, W = im.shape[:2]; out = min(1, (d - k) / .2)
    for i, (t, x) in enumerate(o["items"]):
        q = k - t
        if q < 0: continue
        y = int(H * (.24 + i * .15)); X = W * .69 + (1 - M.back(q / .3)) * W * .3; s, w = M.sprite(x, 104, "#FFFFFF"); cv2.circle(im, (int(X - 10), y), int(40 * M.back(q / .25)) if out == 1 else 0, M.hexc(P.acc)[::-1], -1, cv2.LINE_AA); M.paste(im, s, X + 70 + w / 2, y, 1, out)
        if q > .08 and out == 1: cv2.polylines(im, [np.int32([(X - 28, y), (X - 14, y + 16), (X + 12, y - 15)])], False, (14, 10, 10), 9, cv2.LINE_AA)
def h_crt(im, k, d, o, P):
    """Extinction façon écran cathodique."""
    H, W = im.shape[:2]; e = k / d; src = cv2.addWeighted(im, 1 + e, im, 0, 60 * e); im[:] = 0
    h = max(4, int(H * (1 - M.ease(e / .45)))); w = W if e < .45 else max(4, int(W * (1 - M.ease((e - .45) / .4)))); f = cv2.resize(src, (w, h), interpolation=cv2.INTER_AREA)
    if e >= .4: f[:] = 255
    if e < .88: im[H // 2 - h // 2:H // 2 - h // 2 + h, W // 2 - w // 2:W // 2 - w // 2 + w] = f
HABILLAGES = {n[2:]: f for n, f in list(globals().items()) if n.startswith("h_")}
