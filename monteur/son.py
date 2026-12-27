"""Bruitages et musique 100 % synthétisés (aucun sample, donc aucun droit d'auteur)."""
import numpy as np
from scipy.signal import butter, sosfilt
SR = 48000
rng = np.random.default_rng(84)
T = lambda d: np.arange(int(SR * d)) / SR
def filt(x, f, kind, o=2): return sosfilt(butter(o, f, kind, fs=SR, output="sos"), x)
def sweep(x, f0, f1, q=.35, n=48):
    out = np.zeros(len(x)); L = len(x) // n + 1; w = np.hanning(2 * L)
    for k in range(-1, n):
        a, b = max(0, k * L), min(len(x), (k + 2) * L)
        if b - a < 8: continue
        f = f0 * (f1 / f0) ** (max(k, 0) / n); y = filt(x[a:b], [f * (1 - q), min(f * (1 + q), 23000)], "band")
        out[a:b] += y * w[a - k * L:a - k * L + b - a]
    return out
def norm(x, p=.9): return x / (np.abs(x).max() + 1e-9) * p
def whoosh(d=.5): t = T(d); return norm(sweep(rng.normal(size=len(t)), 300, 5000) * np.sin(np.pi * t / d) ** 2)
def riser(d=1.6):
    t = T(d); e = (t / d) ** 2.5; ph = 2 * np.pi * np.cumsum(110 * 2 ** (3 * t / d)) / SR
    return norm((sweep(rng.normal(size=len(t)), 400, 9000) * 1.5 + .25 * np.sign(np.sin(ph))) * e)
def impact(d=1.6):
    t = T(d); ph = 2 * np.pi * np.cumsum(34 + 90 * np.exp(-t * 22)) / SR
    return norm(np.tanh(2.2 * np.sin(ph) * np.exp(-t * 3.2)) + filt(rng.normal(size=len(t)), 2500, "low") * np.exp(-t * 16) * .7)
def pop(d=.09): t = T(d); return norm(np.sin(2 * np.pi * np.cumsum(420 + 900 * t / d) / SR) * np.exp(-t * 45), .6)
def click(d=.04): t = T(d); return norm(filt(rng.normal(size=len(t)), 3000, "high") * np.exp(-t * 180), .5)
def glitch(d=.3):
    t = T(d); s = np.repeat(rng.uniform(80, 2800, 24), len(t) // 24 + 1)[:len(t)]; g = np.repeat(rng.random(24) > .35, len(t) // 24 + 1)[:len(t)]
    return norm(np.sign(np.sin(2 * np.pi * np.cumsum(s) / SR)) * g * .4 + rng.normal(size=len(t)) * g * .15, .5)
def shutter(d=.16): t = T(d); n = filt(rng.normal(size=len(t)), 1800, "high"); return norm(n * (np.exp(-t * 90) + .8 * np.exp(-np.abs(t - .08) * 130)), .7)
def ding(d=1.0): t = T(d); return norm(sum(np.sin(2 * np.pi * f * t) * np.exp(-t * k) for f, k in ((1318, 5), (2637, 8), (3951, 12))), .5)
SFX = dict(whoosh=whoosh, riser=riser, impact=impact, pop=pop, click=click, glitch=glitch, shutter=shutter, ding=ding)

def add(buf, x, t, g=1.):
    i = int(t * SR); j = max(0, -i); i = max(i, 0); n = min(len(x) - j, len(buf) - i)
    if n > 0: buf[i:i + n] += x[j:j + n] * g

def musique(dur, bpm=100, sections=None, tonique=45):
    """sections : [[t, énergie 0..3]] — 0 nappe, 1 basse, 2 rythme, 3 plein."""
    sections = sections or [[0, 2]]; b = 60 / bpm; out = np.zeros(int(dur * SR) + SR)
    energie = lambda t: [e for s, e in sections if s <= t + 1e-6][-1]
    hz = lambda m: 440 * 2 ** ((m - 69) / 12); accords = [(0, 3, 7, 10), (-4, 0, 3, 7), (-9, -5, -2, 3), (-2, 2, 5, 9)]
    t = T(.5); kick = np.tanh(2 * np.sin(2 * np.pi * np.cumsum(45 + 130 * np.exp(-t * 32)) / SR) * np.exp(-t * 8))
    t = T(.25); clap = norm(filt(rng.normal(size=len(t)), [900, 5500], "band") * np.exp(-t * 20)); t = T(.06); hat = norm(filt(rng.normal(size=len(t)), 7500, "high") * np.exp(-t * 75))
    bar = 4 * b; k = 0; bornes = [x[0] for x in sections] + [dur]
    for i, (deb, _) in enumerate(sections):  # la grille repart à chaque section : le drop tombe pile
        seg = np.zeros(int((bornes[i + 1] - deb) * SR) + SR); n = 0
        while n * bar < bornes[i + 1] - deb: _mesure(seg, n * bar, sections[i][1], accords[k // 2 % 4], b, hz, tonique, kick, clap, hat); n += 1; k += 1
        L = int((bornes[i + 1] - deb) * SR); q = int(deb * SR); x = seg[:L]; m = min(400, L); x[L - m:] *= np.linspace(1, 0, m); out[q:q + L] += x
    return out[:int(dur * SR)]

def _mesure(out, t0, e, ch, b, hz, tonique, kick, clap, hat):
    if e < 0: return
    bar = 4 * b; t = T(bar + .3); env = np.minimum(1, t / .05) * np.minimum(1, (bar + .3 - t) / .3)
    pad = sum(((hz(tonique + 12 + n) * t * d) % 1 - .5) for n in ch for d in (.997, 1.003)); add(out, filt(pad, 500 + 500 * e, "low") * env, t0, .055)
    if e >= 1:
        for s, l in ((0, 1.5), (1.5, 1), (2.5, 1.5)): t = T(l * b); add(out, np.tanh(1.8 * np.sin(2 * np.pi * hz(tonique - 12 + ch[0]) * t)) * np.exp(-t * 1.6), t0 + s * b, .30)
        for q in range(8): f = hz(tonique + 24 + ch[(q * 3) % 4]); t = T(.4); add(out, np.sin(2 * np.pi * f * t + 1.5 * np.sin(4 * np.pi * f * t) * np.exp(-t * 12)) * np.exp(-t * 9), t0 + q * b / 2, .08)
    if e >= 2:
        for s in (0, 1, 2, 3): add(out, kick, t0 + s * b, .55)
        for s in (1, 3): add(out, clap, t0 + s * b, .28)
        for q in range(8 if e < 3 else 16): add(out, hat, t0 + q * b * (.5 if e < 3 else .25), .10 if q % 2 else .06)
