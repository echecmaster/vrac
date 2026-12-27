#!/usr/bin/env python3
"""MONTEUR — moteur de montage piloté par un projet JSON.
usage : monteur.py rendu projet.json sortie.mp4 | image projet.json t sortie.png
Une transition est jouée de part et d'autre de la coupe, donc chaque image est calculable
seule : le rendu se découpe en tranches parallèles."""
import json, sys, os, subprocess, functools, math
from concurrent.futures import ProcessPoolExecutor
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
F = "/usr/share/fonts/opentype/inter/InterDisplay-%s.otf"
ease = lambda x: 1 - (1 - min(max(x, 0), 1)) ** 3
def back(x): x = min(max(x, 0), 1) - 1; return 1 + 2.7 * x ** 3 + 1.7 * x ** 2
hexc = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))

class Projet:
    def __init__(s, path):
        p = s.p = json.load(open(path)); s.W, s.H, s.fps = p.get("w", 1920), p.get("h", 1080), p.get("fps", 30)
        s.src = p["source"]; s.acc = p.get("accent", "#FFD400"); t = 0; s.cl = []
        for c in p["clips"]:
            c = dict(c); L = c["out"] - c["in"]; sp = c.get("speed", 1)
            # rampe : [[position 0..1 dans la source, vitesse], ...]
            u = np.linspace(0, 1, 400); v = np.interp(u, *zip(*sp)) if isinstance(sp, list) else np.full(400, float(sp))
            tt = np.concatenate([[0], np.cumsum(L / 399 * 2 / (v[1:] + v[:-1]))]); c["map"] = (tt, c["in"] + u * L)
            c["ramp"] = isinstance(sp, list) or sp != 1; c["t"] = t; c["d"] = round(tt[-1] * s.fps) / s.fps or 1 / s.fps; t += c["d"]; s.cl.append(c)
        s.dur = t; s.n = round(t * s.fps); s.caps = s.captions()
    def out_t(s, x):
        for c in s.cl:
            if "freeze" not in c and c["in"] <= x < c["out"]: return c["t"] + float(np.interp(x, c["map"][1], c["map"][0]))
    def captions(s):
        """Mots source -> temps de sortie, groupés en blocs courts."""
        ws = []
        for c in s.cl:
            if c.get("mute") or c.get("nocap"): continue
            for w in s.p.get("words", []):
                m = (w["s"] + w["e"]) / 2
                if c["in"] <= m < c["out"]:
                    f = lambda x: c["t"] + float(np.interp(x, c["map"][1], c["map"][0])); ws.append(dict(w=w["w"], s=f(w["s"]), e=f(w["e"]), k=w.get("k")))
        g = []
        for w in ws:
            if not g or len(g[-1]) >= 4 or w["s"] - g[-1][-1]["e"] > .5 or g[-1][-1]["w"][-1] in ".?!,;:" or sum(len(x["w"]) for x in g[-1]) > 18: g.append([])
            g[-1].append(w)
        return [dict(s=x[0]["s"], e=min(x[-1]["e"] + .35, g[i + 1][0]["s"] if i + 1 < len(g) else 1e9), w=x) for i, x in enumerate(g)]

# ---------- image ----------
@functools.lru_cache(600)
def sprite(txt, size, col, weight="Black", stroke=0, shadow=True, box=None):
    f = ImageFont.truetype(F % weight, size); l, t, r, b = f.getbbox(txt, stroke_width=stroke); a, d = f.getmetrics(); m = size // 3 + 8
    im = Image.new("RGBA", (r - l + 2 * m, a + d + 2 * m)); dr = ImageDraw.Draw(im)
    if box: dr.rounded_rectangle((m // 3, m // 2, im.width - m // 3, im.height - m // 2), size // 5, fill=hexc(box) + (255,))
    dr.text((m - l, m), txt, font=f, fill=hexc(col) + (255,), stroke_width=stroke, stroke_fill=(8, 8, 12, 255)); x = np.array(im)
    if shadow and not box:
        al = cv2.GaussianBlur(x[..., 3], (0, 0), size / 9).astype(np.float32) * .75; k = x[..., 3:4] / 255.
        x = np.dstack([x[..., :3] * k, np.maximum(x[..., 3], al)]).astype(np.uint8)
    return cv2.cvtColor(x, cv2.COLOR_RGBA2BGRA), r - l
def paste(im, sp, cx, cy, sc=1., op=1.):
    if op <= .01 or sc <= .02: return
    if abs(sc - 1) > .004: sp = cv2.resize(sp, None, fx=sc, fy=sc, interpolation=cv2.INTER_LINEAR)
    h, w = sp.shape[:2]; x, y = int(cx - w / 2), int(cy - h / 2); X0, Y0, X1, Y1 = max(x, 0), max(y, 0), min(x + w, im.shape[1]), min(y + h, im.shape[0])
    if X1 <= X0 or Y1 <= Y0: return
    s = sp[Y0 - y:Y1 - y, X0 - x:X1 - x]; a = s[..., 3:].astype(np.float32) * (op / 255); r = im[Y0:Y1, X0:X1]; r[:] = (r * (1 - a) + s[..., :3] * a).astype(np.uint8)

GRADES = {  # contraste, saturation, ombres BGR, hautes lumières BGR
    "cine": (1.10, 1.10, (10, 3, -5), (-9, 2, 9)), "punch": (1.14, 1.25, (3, 0, 2), (-3, 1, 4)),
    "froid": (1.12, .85, (16, 5, -8), (6, 1, -5)), "nb": (1.25, 0., (0, 0, 0), (0, 0, 0)), "neutre": (1., 1., (0, 0, 0), (0, 0, 0)), "brut": (.86, .72, (12, 12, 12), (-10, -10, -10))}
@functools.lru_cache(8)
def lut(g):
    c, _, lo, hi = GRADES[g]; x = np.arange(256) / 255.; s = np.clip(.5 + (x - .5) * c + .04 * np.sin((x - .5) * 2 * np.pi), 0, 1) * 255
    return np.dstack([np.clip(s + lo[i] * (1 - x) ** 2 + hi[i] * x ** 2, 0, 255) for i in range(3)]).astype(np.uint8)
def grade(im, g):
    if g == "neutre": return im
    sat = GRADES[g][1]
    if sat != 1: y = cv2.cvtColor(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR); im = cv2.addWeighted(im, sat, y, 1 - sat, 0)
    return cv2.LUT(im, lut(g))
@functools.lru_cache(2)
def vignette(W, H):
    y, x = np.mgrid[0:H, 0:W]; r = ((x / W - .5) ** 2 + (y / H - .5) ** 2) * 2; return cv2.merge([np.clip(255 * (1 - .55 * r ** 1.3), 0, 255).astype(np.uint8)] * 3)
def bloom(im, a=.22):
    s = cv2.resize(im, None, fx=.125, fy=.125, interpolation=cv2.INTER_AREA); s = cv2.GaussianBlur(cv2.subtract(s, (165,) * 3), (0, 0), 7)
    return cv2.addWeighted(im, 1, cv2.resize(s, im.shape[1::-1]), a * 3, 0)
def cam(im, z, fx, fy, dx=0, dy=0, rot=0):
    H, W = im.shape[:2]; z = max(z, 1.0); cx = min(max(fx * W, W / 2 / z), W - W / 2 / z); cy = min(max(fy * H, H / 2 / z), H - H / 2 / z)
    M = cv2.getRotationMatrix2D((cx, cy), rot, z); M[0, 2] += W / 2 - cx + dx; M[1, 2] += H / 2 - cy + dy
    return cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
def rgb(im, d):
    d = int(d)
    if d < 1: return im
    o = im.copy(); o[:, d:, 2] = im[:, :-d, 2]; o[:, :-d, 0] = im[:, d:, 0]; return o
def radial(im, a, n=7):
    s = cv2.resize(im, None, fx=.5, fy=.5); acc = np.zeros(s.shape, np.float32)
    for k in range(n): acc += cam(s, 1 + a * k / n, .5, .5)
    return cv2.resize((acc / n).astype(np.uint8), im.shape[1::-1])
def glitchf(im, a, seed):
    r = np.random.default_rng(seed); o = rgb(im, 6 + 26 * a); H = im.shape[0]
    for _ in range(int(4 + 12 * a)): y = r.integers(0, H - 20); h = r.integers(6, 90); o[y:y + h] = np.roll(o[y:y + h], int(r.normal() * 130 * a), 1)
    return o
def trans(im, kind, x, side, seed):
    """x : 0 loin de la coupe -> 1 sur la coupe ; side -1 avant, +1 après."""
    W = im.shape[1]; e = x ** 2
    if kind == "whip": im = cam(im, 1.02, .5, .5, dx=-side * -1 * e * W * .45 if side < 0 else e * W * .45); k = int(3 + e * 190); return cv2.blur(im, (k, 1))
    if kind == "zoom": return radial(cam(im, 1 + e * (.9 if side < 0 else .5), .5, .5), .45 * e)
    if kind == "spin": return radial(cam(im, 1 + .6 * e, .5, .5, rot=-side * 28 * e), .25 * e)
    if kind == "glitch": return glitchf(im, x, seed)
    if kind == "flash": return cv2.addWeighted(im, 1, np.full_like(im, 255), (.95 if side > 0 else .3) * e, 0)
    if kind == "noir": return (im * (1 - e)).astype(np.uint8)
    return im
TD = dict(whip=.17, zoom=.2, spin=.22, glitch=.14, flash=.22, noir=.4)

def titre(im, o, t, P):
    k = t - o["t"]; d = o["dur"]
    if not 0 <= k < d: return
    W, H = P.W, P.H; out = min(1, (d - k) / .2); st = o.get("style", "big"); y = o.get("y", .5) * H; u = H / 1080; col = o.get("color", "#FFFFFF")
    if st == "big":
        if o.get("dim", .45): im[:] = cv2.convertScaleAbs(im, alpha=1 - o.get("dim", .45) * ease(k / .2) * out)
        lines = o["text"].split("\n"); sz = int(o.get("size", 150) * u); i = 0
        for r, ln in enumerate(lines):
            ws = [(w.strip("*"), P.acc if w.startswith("*") else col) for w in ln.split()]; sp = [sprite(w, sz, c) for w, c in ws]; gap = sz * .27
            x = o.get("x", .5) * W - (sum(q[1] for q in sp) + gap * (len(sp) - 1)) / 2
            for s, wd in sp: a = (k - i * .07) / .26; paste(im, s, x + wd / 2, y + (r - (len(lines) - 1) / 2) * sz * 1.08, 1 + .8 * (1 - back(a)) + .02 * k, min(1, max(a, 0) * 2) * out); x += wd + gap; i += 1
    elif st == "label":
        s, wd = sprite(o["text"], int(o.get("size", 54) * u), o.get("tcol", "#0A0A0E"), box=P.acc); e = back(k / .3) * out; paste(im, s, o.get("x", .5) * W, y, max(e, 0), min(1, k / .1))
    elif st == "lower":
        e = ease(k / .4) * min(1, (d - k) / .25); x0 = int(W * .06); yy = int(o.get("y", .8) * H); cv2.rectangle(im, (x0, yy - int(58 * u)), (x0 + int(9 * u), yy - int(58 * u) + int(116 * u * e)), hexc(P.acc)[::-1], -1)
        for tx, sz, dy, w in ((o["text"], 64, -24, "Black"), (o.get("sub", ""), 34, 34, "Medium")):
            if tx: s, wd = sprite(tx, int(sz * u), col, w); paste(im, s, x0 + 34 * u + wd / 2 - (1 - e) * 90 * u, yy + dy * u, 1, e)
    elif st == "count":
        v = o["from"] + (o["to"] - o["from"]) * ease(k / (d * .35)); s, _ = sprite(o.get("fmt", "%d") % v, int(o.get("size", 210) * u), P.acc, shadow=True); paste(im, s, o.get("x", .5) * W, y, back(k / .3), out)
def legendes(im, t, P):
    if any(a <= t < b for a, b in P.p.get('sanslegende', [])): return
    for c in P.caps:
        if c["s"] <= t < c["e"]:
            sz = int(P.p.get("capsize", 74) * P.H / 1080); it = [(sprite(w["w"].upper() if P.p.get("upper", True) else w["w"], sz, P.acc if (w["s"] <= t < w["e"] or w.get("k") and t >= w["s"]) else "#FFFFFF", stroke=max(2, sz // 13)), w) for w in c["w"]]; gap = sz * .36
            x = P.W / 2 - (sum(s[1] for s, _ in it) + gap * (len(it) - 1)) / 2; p = back((t - c["s"]) / .16)
            for (s, wd), w in it:
                a = (t - w["s"]) / .14; paste(im, s, x + wd / 2, P.H * P.p.get("capy", .85), (.82 + .18 * p) * (1 + (.13 * math.sin(math.pi * a) if 0 < a < 1 else 0)), 1); x += wd + gap
            return

class Rendu:
    def __init__(s, P): s.P = P; s.mk = cv2.VideoCapture(P.p["mask"]) if P.p.get("mask") else None; s.mpos = -1; s.aux = {}; s.cap = cv2.VideoCapture(P.src); s.pos = -1; s.last = None; s.sf = s.cap.get(5); s.N = int(s.cap.get(7))
    def lire(s, t):
        k = min(max(int(t * s.sf + .01), 0), s.N - 1)
        if k == s.pos: return s.last.copy()
        if not 0 < k - s.pos < 40: s.cap.set(cv2.CAP_PROP_POS_FRAMES, k); s.pos = k - 1
        while s.pos < k:
            ok = s.cap.grab(); s.pos += 1
        ok, f = s.cap.retrieve()
        if ok: s.last = f if f.shape[1::-1] == (s.P.W, s.P.H) else cv2.resize(f, (s.P.W, s.P.H))
        return s.last.copy()
    def masque(s, t):
        k = min(max(int(t * 25 + .01), 0), s.N - 1)
        if k != s.mpos:
            if k != s.mpos + 1: s.mk.set(cv2.CAP_PROP_POS_FRAMES, k)
            s.mraw = s.mk.read()[1][..., 0]; s.mpos = k
        a = cv2.resize(s.mraw, (s.P.W, s.P.H), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255; return np.clip(a * 1.2 - .12, 0, 1)
    def brut(s, t):
        """Image + masque pris ailleurs dans le rush (lecteur séparé, mis en cache)."""
        k = int(t * 25 + .01)
        if s.aux.get("k") != k: q = s.aux.get("R") or Rendu(s.P); s.aux = dict(R=q, k=k, v=(q.lire(t), q.masque(t)))
        return s.aux["v"]
    def image(s, n):
        P = s.P; t = n / P.fps; i = max(k for k, c in enumerate(P.cl) if c["t"] <= t + 1e-6); c = P.cl[i]; k = t - c["t"]; x = k / c["d"]
        st = c["freeze"] if "freeze" in c else float(np.interp(k, *c["map"])); im = s.lire(st); fx = c.get("fx", []); z0, z1 = c.get("zoom", [1, 1]); f = c.get("focus", [.5, .5])
        for o in c.get("scenes", []):
            if o["t"] <= t < o.get("fin", 1e9): im = effets.SCENES[o["scene"]](im, s.masque(st), t - o["t"], o, s)
        z = z0 + (z1 - z0) * (ease(k / .35) if "punch" in fx else x); dx = dy = 0
        if "crop" in c: a, b, w = c["crop"]; H, W = im.shape[:2]; im = cv2.resize(im[int(b * H):int((b + w) * H), int(a * W):int((a + w) * W)], (W, H), interpolation=cv2.INTER_CUBIC)
        imp = [t - h for h in P.p.get("hits", []) if 0 <= t - h < .45]
        if imp: a = math.exp(-imp[-1] * 9); dx = 26 * a * math.sin(imp[-1] * 70); dy = 20 * a * math.cos(imp[-1] * 83); z = max(z, 1.03) + .07 * a
        if "hand" in fx: dx += 5 * math.sin(t * 1.7); dy += 4 * math.sin(t * 2.3 + 1); z = max(z, 1.02)
        if z > 1.001 or dx or dy: im = cam(im, z, *f, dx, dy)
        g0 = c.get("grade", P.p.get("grade", "cine")); src = im; im = grade(im, g0)
        for a, g in c.get("volets", []):  # volet de colorimétrie qui balaie l'image
            if t >= a: X = int(P.W * ease((t - a) / .32)); im = np.hstack([grade(src[:, :X], g), im[:, X:]]) if X else im; (0 < X < P.W and cv2.line(im, (X, 0), (X, P.H), (255, 255, 255), 8))
        if g0 != "brut": im = bloom(im, P.p.get("bloom", .22))
        if imp: im = rgb(im, 14 * math.exp(-imp[-1] * 9))
        im = cv2.multiply(im, vignette(P.W, P.H), scale=1 / 255)
        for kind, dist, side in ((c.get("trans"), k, 1), (P.cl[i + 1].get("trans") if i + 1 < len(P.cl) else P.p.get("fin", "noir"), c["d"] - k, -1)):
            if kind in TD and dist < TD[kind]: im = trans(im, kind, 1 - dist / TD[kind], side, n)
        if "bars" in fx: h = int(P.H * .11 * ease(k / .4)); im[:h] = 0; im[P.H - h:] = 0
        for o in P.p.get("titles", []): titre(im, o, t, P)
        if not any(o.get("style", "big") == "big" and o["t"] <= t < o["t"] + o["dur"] and not o.get("keepcap") for o in P.p.get("titles", [])): legendes(im, t, P)
        for o in P.p.get("habillages", []):
            if o["t"] <= t < o["t"] + o["dur"]: effets.HABILLAGES[o["hab"]](im, t - o["t"], o["dur"], o, P)
        if P.p.get("progress"): cv2.rectangle(im, (0, P.H - 7), (int(P.W * t / P.dur), P.H), hexc(P.acc)[::-1], -1)
        return im

def tranche(a):
    path, i0, i1, out = a; cv2.setNumThreads(1); P = Projet(path); R = Rendu(P)
    e = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{P.W}x{P.H}", "-r", str(P.fps), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-threads", "2", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", out], stdin=subprocess.PIPE)
    for n in range(i0, i1): e.stdin.write(R.image(n).tobytes())
    e.stdin.close()
    if e.wait(): raise RuntimeError(out)
    return out

# ---------- son ----------
def mixage(P, out):
    import son, soundfile as sf
    from scipy.ndimage import uniform_filter1d, maximum_filter1d
    from analyse import pcm
    S = son.SR; src = pcm(P.src, S, 2, P.p.get("voix")); N = int(P.dur * S); voix = np.zeros((N + S, 2), np.float32); fd = int(.008 * S)
    for c in P.cl:
        if c.get("mute") or "freeze" in c: continue
        n = int(c["d"] * S); q = np.interp(np.arange(n) / S, *c["map"]) * S; x = np.stack([np.interp(q, np.arange(len(src)), src[:, k]) for k in (0, 1)], 1) if c["ramp"] else src[int(c["in"] * S):int(c["in"] * S) + n].copy()
        r = np.ones(len(x)); m = min(fd, len(x) // 2); r[:m] = np.linspace(0, 1, m); r[len(x) - m:] = np.linspace(1, 0, m); i = int(c["t"] * S); voix[i:i + len(x)] += (x * (r * c.get("gain", 1))[:, None]).astype(np.float32)
    voix = voix[:N]; rms = np.sqrt(uniform_filter1d((voix.mean(1) ** 2).astype(np.float64), int(.05 * S)) + 1e-12)
    act = rms > np.percentile(rms, 95) * .12  # niveau de la parole seule, ramené à une cible fixe
    voix = np.tanh(voix * min(P.p.get("voixcible", .16) / np.sqrt((rms[act] ** 2).mean()), 20)); fxb = np.zeros(N); auto = dict(whip=("whoosh", .32, -.25), zoom=("whoosh", .32, -.25), spin=("whoosh", .32, -.25), glitch=("glitch", .22, -.1), flash=("shutter", .3, -.02))
    for c in P.cl:
        if c.get("trans") in auto: nme, g, off = auto[c["trans"]]; son.add(fxb, son.SFX[nme](), c["t"] + off, g)
    for h in P.p.get("hits", []): son.add(fxb, son.impact(), h, .55)
    for s in P.p.get("sfx", []): x = son.SFX[s["name"]](*([s["d"]] if "d" in s else [])); son.add(fxb, x, s["t"] - (len(x) / S if s.get("endsat") else 0), s.get("gain", .4))
    mix = voix + fxb[:, None] * P.p.get("sfxgain", 1); mu = P.p.get("music")
    if mu:
        m = son.musique(P.dur, mu.get("bpm", 100), mu.get("sections"), mu.get("root", 45)); e = np.sqrt(uniform_filter1d((voix.mean(1) ** 2).astype(np.float64), int(.05 * S))); on = maximum_filter1d((e > .02).astype(np.float32), int(.45 * S))
        duck = 1 - (1 - mu.get("duck", .28)) * uniform_filter1d(on, int(.25 * S)); m = m * duck * mu.get("gain", .5); m[-2 * S:] *= np.linspace(1, 0, 2 * S); mix = mix + m[:, None]
    sf.write(out, np.clip(mix, -4, 4).astype(np.float32), S, subtype="FLOAT")

def rendu(path, out, j=4):
    P = Projet(path); tmp = out + ".tmp"; os.makedirs(tmp, exist_ok=True); st = 150; ps = [(path, a, min(a + st, P.n), f"{tmp}/{a:07d}.mp4") for a in range(0, P.n, st)]
    print(f"{P.dur:.1f}s, {P.n} images, {len(ps)} tranches", flush=True); mixage(P, tmp + "/mix.wav")
    with ProcessPoolExecutor(j) as ex:
        for k, _ in enumerate(ex.map(tranche, ps), 1): print(f"{k}/{len(ps)}", flush=True) if k % 5 == 0 or k == len(ps) else None
    open(tmp + "/l.txt", "w").writelines(f"file '{os.path.abspath(p[3])}'\n" for p in ps)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", tmp + "/l.txt", "-i", tmp + "/mix.wav", "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "-shortest", out], check=True)

import effets
if __name__ == "__main__":
    if sys.argv[1] == "rendu": rendu(*sys.argv[2:4])
    else: P = Projet(sys.argv[2]); cv2.imwrite(sys.argv[4], Rendu(P).image(int(float(sys.argv[3]) * P.fps)))
