#!/usr/bin/env python3
"""Montage « discours affiche » : orateur N&B sur un cercle, une image par idée, mots au rythme de la voix.

  transcribe clip.mp4 words.json [--start S --end E]
  check   plan.json                    vérifie le plan avant rendu
  render  plan.json [--from S --to E]  rend la vidéo (ou un extrait)
  sheet   video.mp4 planche.png [--every 0.5]
  compare brut.mp4 monte.mp4 sortie.mp4 --title "Titre" [--start S]
Format du plan : voir SKILL.md.
"""
import argparse, functools, importlib.util, json, math, os, re, shutil, subprocess, sys, tempfile, wave
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = os.environ.get("SPEECH_EDIT_HOME", os.path.expanduser("~/.speech-edit"))
MODELS = os.path.join(ROOT, "models")
W, H, FPS = 1080, 1920, 30
MARGIN = 84
PAPER, BLACK = (233, 228, 217), (10, 10, 11)
LAYOUTS = ("poster", "circle", "full", "cover", "low")
EFFECTS = (None, "slice", "dim", "strike")
clamp = lambda x, a=0.0, b=1.0: max(a, min(b, x))
smooth = lambda p: (lambda q: q * q * (3 - 2 * q))(clamp(p))


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def probe(path):
    j = json.loads(run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type:format=duration",
                        "-of", "json", path], capture_output=True, text=True).stdout)
    return float(j["format"]["duration"]), any(s["codec_type"] == "audio" for s in j["streams"])


def norm(w):
    return re.sub(r"[^\w]", "", w.lower())


# ------------------------------------------------------------ transcription
def transcribe(src, out, start, end):
    import sherpa_onnx
    d = os.path.join(MODELS, "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8")
    rec = sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=f"{d}/encoder.int8.onnx", decoder=f"{d}/decoder.int8.onnx", joiner=f"{d}/joiner.int8.onnx",
        tokens=f"{d}/tokens.txt", num_threads=os.cpu_count(), model_type="nemo_transducer")
    end = end or probe(src)[0]
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "a.wav")
        run(["ffmpeg", "-v", "error", "-ss", str(start), "-to", str(end), "-i", src, "-vn", "-ac", "1", "-ar", "16000", wav])
        with wave.open(wav) as f:
            pcm = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float32) / 32768
    words, pos, size = [], 0, 16000 * 60
    while pos < len(pcm):
        stop = min(len(pcm), pos + size)
        if stop < len(pcm):  # couper au moment le plus calme des 10 dernières secondes
            tail = pcm[stop - 160000:stop].reshape(-1, 3200)
            stop = stop - 160000 + int((tail ** 2).mean(1).argmin()) * 3200 + 1600
        s = rec.create_stream()
        s.accept_waveform(16000, pcm[pos:stop])
        rec.decode_stream(s)
        first = True
        for tok, ts in zip(s.result.tokens, s.result.timestamps):
            ts += pos / 16000
            if first or tok.startswith((" ", "▁")):
                words.append({"text": tok.strip(" ▁"), "start": round(ts, 2), "end": 0})
            else:
                words[-1]["text"] += tok
            words[-1]["end"] = round(ts + 0.08, 2)
            first = False
        pos = stop
    merged = []
    for w in words:  # ponctuation isolée → mot précédent
        if merged and not norm(w["text"]):
            merged[-1]["text"] += w["text"]
        elif norm(w["text"]):
            merged.append(w)
    for i, w in enumerate(merged):
        nxt = merged[i + 1]["start"] if i + 1 < len(merged) else len(pcm) / 16000
        w["end"] = round(min(nxt, max(w["end"], w["start"] + 0.3)), 2)
    json.dump({"source": src, "trim": [start, end], "words": merged}, open(out, "w"), ensure_ascii=False, indent=1)
    for i, w in enumerate(merged):
        print(f"{i:3d} {w['start']:7.2f} {w['end']:7.2f}  {w['text']}")


# ------------------------------------------------------------------- plan
def load_plan(path):
    base = os.path.dirname(os.path.abspath(path))
    full = lambda p: p if os.path.isabs(p) else os.path.join(base, p)
    plan = json.load(open(path))
    data = json.load(open(full(plan["words"])))
    words, errors, warns = data["words"], [], []
    plan["input"], plan["output"] = full(plan["input"]), full(plan.get("output", "final.mp4"))
    plan["trim"] = data["trim"]
    plan["duration"] = data["trim"][1] - data["trim"][0]
    a = plan.get("accent", "#C9182F").lstrip("#")
    plan["accent"] = tuple(int(a[i:i + 2], 16) for i in (0, 2, 4))
    beats, expect = plan["beats"], 0
    for i, b in enumerate(beats):
        tag = f"idée {i + 1}"
        lo, hi = b["words"]
        if lo != expect or not lo <= hi < len(words):
            errors.append(f"{tag} : mots {lo}-{hi}, attendu un début à {expect} (aucun mot sauté ni répété)")
            break
        expect = hi + 1
        b["w"] = words[lo:hi + 1]
        b["start"] = 0.0 if i == 0 else b["w"][0]["start"]
        b["end"] = words[hi + 1]["start"] if hi + 1 < len(words) else plan["duration"]
        keys = [k for k, w in enumerate(b["w"]) if norm(w["text"]) == norm(b.get("key", ""))]
        if not keys:
            errors.append(f"{tag} : le mot clé « {b.get('key')} » n'est pas dans la phrase")
            continue
        b["ki"] = keys[-1]
        b["kt"] = b["w"][b["ki"]]["start"]
        b.setdefault("bg", "black")
        b.setdefault("motion", "MOVE")
        b.setdefault("effect", None)
        if b["bg"] not in ("paper", "black", "accent"):
            errors.append(f"{tag} : fond inconnu {b['bg']}")
        if b["effect"] not in EFFECTS:
            errors.append(f"{tag} : effet inconnu {b['effect']}")
        if b.get("custom"):
            b["custom"] = full(b["custom"])
        if b.get("image"):
            b["image"] = full(b["image"])
        if b.get("sequence"):
            b["sequence"] = full(b["sequence"])
        for k in ("custom", "image", "sequence"):
            if b.get(k) and not os.path.exists(b[k]):
                errors.append(f"{tag} : fichier manquant {b[k]}")
        if b.get("speaker") and b["speaker"] not in LAYOUTS:
            errors.append(f"{tag} : cadrage orateur inconnu {b['speaker']}")
        if not (b.get("speaker") or b.get("image") or b.get("custom") or b.get("sequence")):
            warns.append(f"{tag} : ni orateur ni image, texte seul")
        d = b["end"] - b["start"]
        if not 0.8 <= d <= 4:
            warns.append(f"{tag} : dure {d:.1f}s (viser 1 à 3 s)")
        if b["end"] - b["kt"] < 0.35:
            warns.append(f"{tag} : mot clé visible seulement {b['end'] - b['kt']:.2f}s, le mettre plus tôt ou allonger l'idée")
        p = beats[i - 1] if i else None
        if p and p["bg"] == b["bg"] and all(p.get(k) == b.get(k) for k in ("speaker", "image", "custom", "sequence")) \
                and norm(p.get("key", "")) != norm(b["key"]):
            warns.append(f"{tag} : même visuel que la précédente")
    if not errors:
        if expect != len(words):
            errors.append(f"les mots {expect}-{len(words) - 1} ne sont dans aucune idée")
        share = sum(b["end"] - b["start"] for b in beats if b.get("speaker")) / plan["duration"]
        if share < 0.25:
            warns.append(f"orateur visible {share:.0%} du temps (minimum conseillé 25 %)")
        f, l = beats[0], beats[-1]
        if not f.get("speaker") or (f.get("speaker"), f["bg"]) != (l.get("speaker"), l["bg"]):
            warns.append("le début et la fin ne montrent pas le même plan de l'orateur : pas de boucle")
    plan["sfx"] = [dict(s, file=full(s["file"])) for s in plan.get("sfx", [])]
    errors += [f"son manquant {s['file']}" for s in plan["sfx"] if not os.path.exists(s["file"])]
    return plan, errors, warns


# ----------------------------------------------------------------- texte
@functools.lru_cache(None)
def font(size, weight):
    f = ImageFont.truetype(os.path.join(MODELS, "Inter.ttf"), size)
    f.set_variation_by_axes([32, weight])
    return f


@functools.lru_cache(512)
def word_img(text, size, weight, color, shadow, blur):
    f, pad = font(size, weight), 40
    im = Image.new("RGBA", (int(f.getlength(text)) + 2 * pad, int(size * 1.35) + 2 * pad), color + (0,))
    if shadow:
        ImageDraw.Draw(im).text((pad, pad), text, font=f, fill=(0, 0, 0, 200))
        im = im.filter(ImageFilter.GaussianBlur(12))
    ImageDraw.Draw(im).text((pad, pad), text, font=f, fill=color + (255,))
    return im.filter(ImageFilter.GaussianBlur(blur)) if blur else im


def layout_text(b):
    """Positions [(mot, x, y, taille, graisse)] : petits mots, mot clé seul et en grand."""
    small, ws = b.get("small", 62), b["w"]
    label = lambda w: re.sub(r"[.,;:]+$", "", w["text"])
    kf = b.get("big", 176)
    while font(kf, 700).getlength(label(ws[b["ki"]])) > W - 2 * MARGIN:
        kf -= 4
    lines, space = [], font(small, 350).getlength(" ")

    def flow(items):
        cur, cw = [], 0
        for w in items:
            n = font(small, 350).getlength(label(w))
            if cur and cw + space + n > W - 2 * MARGIN:
                lines.append((cur, small, cw)); cur, cw = [], 0
            cw += n + (space if cur else 0)
            cur.append(w)
        if cur:
            lines.append((cur, small, cw))
    flow(ws[:b["ki"]])
    lines.append(([ws[b["ki"]]], kf, font(kf, 700).getlength(label(ws[b["ki"]]))))
    flow(ws[b["ki"] + 1:])
    height = sum(s * 1.18 for _, s, _ in lines)
    default = {"poster": 0.24, "circle": 0.23, "full": 0.74, "cover": 0.76, "low": 0.2}.get(b.get("speaker"), 0.24)
    y = clamp(b.get("text_y", default) * H - height / 2, 0.085 * H, 0.82 * H - height)
    out = []
    for ws_, s, lw in lines:
        big = ws_[0] is ws[b["ki"]]
        wt = 700 if big else 350
        x = (W - lw) / 2 if b.get("align", "center") == "center" else MARGIN
        for w in ws_:
            out.append((w, label(w), x, y, s, wt, big))
            x += font(s, wt).getlength(label(w)) + space
        y += s * 1.18
    return out, y


# ------------------------------------------------------------------ images
@functools.lru_cache(12)
def picture(path, accent_only=False):
    return ImageOps.fit(ImageOps.exif_transpose(Image.open(path)).convert("RGB"), (int(W * 1.2), int(H * 1.2)), Image.LANCZOS)


@functools.lru_cache(4)
def backdrop(kind, accent):
    base = {"paper": PAPER, "black": BLACK, "accent": accent}[kind]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.hypot((xx - W / 2) / W, (yy - H * .42) / H)[..., None]
    grain = np.random.default_rng(1).normal(0, 2.2, (H, W, 1))
    glow = 14 if kind == "black" else 0
    a = np.array(base, np.float32) * (1 - (0.05 if kind == "paper" else .45) * np.clip(r - .25, 0, 1) * 2) + glow * np.clip(.6 - r, 0, 1)
    return Image.fromarray(np.clip(a + grain, 0, 255).astype(np.uint8))


def zoomed(im, z):
    iw, ih = im.size
    cw, ch = iw / z, ih / z
    return im.resize((W, H), Image.BICUBIC, box=((iw - cw) / 2, (ih - ch) / 2, (iw + cw) / 2, (ih + ch) / 2))


@functools.lru_cache(16)
def custom_fn(path):
    spec = importlib.util.spec_from_file_location("custom_" + re.sub(r"\W", "_", path), path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.draw


def speaker(canvas, b, n, G):
    f = Image.open(f"{G['tmp']}/f{n + 1:05d}.jpg")
    m = Image.open(f"{G['tmp']}/m{n:05d}.png").resize(f.size, Image.BICUBIC)
    g = ImageOps.autocontrast(f.convert("L"), cutoff=(1, 1)).convert("RGB")
    x0, top, x1, head = G["box"][n]
    lay = b["speaker"]
    cx = head if lay == "circle" else (x0 + x1) / 2
    t = n / FPS
    push = 1 + (0.004 if b["motion"] == "HOLD" else 0.018) * (t - b["start"])
    if lay == "circle":
        R, cy = int(330 * push), int(H * .57)
        s = R * 2 / max(1, (f.height - top) * .72)
        side = 2 * R / s
        box = (cx - side / 2, top - side * .14, cx + side / 2, top + side * .86)
        disc = Image.new("RGB", (2 * R, 2 * R), G["accent"] if b["bg"] != "accent" else PAPER)
        disc.paste(g.transform((2 * R, 2 * R), Image.EXTENT, box, Image.BICUBIC), (0, 0),
                   m.transform((2 * R, 2 * R), Image.EXTENT, box, Image.BICUBIC))
        mask = Image.new("L", (4 * R, 4 * R)); ImageDraw.Draw(mask).ellipse((4, 4, 4 * R - 4, 4 * R - 4), fill=255)
        canvas.paste(disc, (W // 2 - R, cy - R), mask.resize((2 * R, 2 * R), Image.LANCZOS))
        return
    if lay == "cover":  # plan serré plein cadre, sans détourage
        s = H / f.height * 1.02 * push
        half = W / 2 / s
        cx = clamp(head, half, f.width - half)
        canvas.paste(g.transform((W, H), Image.EXTENT, (cx - half, (f.height - H / s) / 2, cx + half, (f.height + H / s) / 2), Image.BICUBIC))
        canvas.paste((0, 0, 0), (0, 0), Image.linear_gradient("L").resize((W, H)).point(lambda v: int(max(0, v - 110) * 1.45)))
        return
    if lay == "low":  # gros plan posé en bas, fondu dans le noir : laisse la place au texte au-dessus du visage
        hh = int(H * .66)
        s = hh / f.height * push
        half = W / 2 / s
        cx = clamp(head, half, f.width - half)
        fade = Image.linear_gradient("L").resize((W, 256)).crop((0, 0, W, 255))
        mask = Image.new("L", (W, hh), 255); mask.paste(fade, (0, 0))
        canvas.paste(g.transform((W, hh), Image.EXTENT, (cx - half, f.height - hh / s, cx + half, f.height), Image.BICUBIC), (0, H - hh), mask)
        return
    ytop = H * (.40 if lay == "poster" else .20)
    s = (H - ytop) / (f.height - top) * push
    if lay == "poster":
        R, cy = 440, int(H * .59)
        ring = Image.new("L", (R * 4, R * 4)); ImageDraw.Draw(ring).ellipse((2, 2, R * 4 - 2, R * 4 - 2), fill=255)
        canvas.paste(G["accent"] if b["bg"] != "accent" else PAPER, (W // 2 - R, cy - R), ring.resize((2 * R, 2 * R), Image.LANCZOS))
    # EXTENT : zoom sans tremblement (positions non entières) ; le bas reste collé au bord
    y_src = f.height - H / s
    box = (cx - W / 2 / s, y_src, cx + W / 2 / s, f.height)
    canvas.paste(g.transform((W, H), Image.EXTENT, box, Image.BICUBIC), (0, 0), m.transform((W, H), Image.EXTENT, box, Image.BICUBIC))


# ------------------------------------------------------------------- rendu
G = {}


def init(g):
    G.update(g)


def frame(n):
    t = n / FPS
    b = next(b for b in reversed(G["beats"]) if b["start"] <= t + 1e-6)
    c = backdrop(b["bg"], G["accent"]).copy()
    kp = t - b["kt"]
    visual = bool(b.get("image") or b.get("custom") or b.get("sequence"))
    shown = kp >= -1e-6 or b.get("reveal") == "start"
    if b.get("image") and shown:
        t0 = b["start"] if b.get("reveal") == "start" else b["kt"]
        im = zoomed(picture(b["image"]), 1 + (.003 if b["motion"] == "HOLD" else .022) * (t - t0))
        if b["effect"] == "dim" and kp > 0:  # les lumières s'éteignent par paliers
            im = im.point(lambda v, k=1 - .26 * min(3, 1 + int(kp / .16)): int(v * k))
        shade = Image.linear_gradient("L").resize((W, H)).transpose(Image.FLIP_TOP_BOTTOM).point(lambda v: int(v * .55))
        im.paste((0, 0, 0), (0, 0), shade)
        if b["effect"] == "slice" and kp > 0:
            g = int(46 * (1 - (1 - clamp(kp / .25)) ** 3))
            cut = int(H * .55)
            c.paste(im.crop((0, 0, W, cut)), (-g, -g // 2)); c.paste(im.crop((0, cut, W, H)), (g, cut + g // 2))
        else:
            c = im
    if b.get("sequence"):  # dossier 0000.jpg, 0001.jpg… : une image par 1/30 s depuis le début de l'idée
        k = min(n - math.ceil(b["start"] * FPS - 1e-6), len(os.listdir(b["sequence"])) - 1)
        c = Image.open(f"{b['sequence']}/{max(0, k):04d}.jpg").convert("RGB").resize((W, H), Image.LANCZOS)
        c = Image.blend(c, Image.effect_noise((W, H), 40).convert("RGB"), .035)
    if b.get("custom"):
        c = custom_fn(b["custom"])(c, dict(t=t - b["start"], key=kp, duration=b["end"] - b["start"], accent=G["accent"], w=W, h=H)) or c
    if b.get("speaker"):
        speaker(c, b, n, G)
    on_photo = (b.get("image") or b.get("speaker") in ("full", "cover", "low") or b.get("custom") or b.get("sequence")) and (shown or b.get("sequence"))
    light = b["bg"] == "paper" and not (visual and shown) and not b.get("sequence")
    ink = (22, 22, 22) if light else (250, 250, 248)
    if b["bg"] == "paper" and G.get("header"):
        d, f, hc = ImageDraw.Draw(c), font(24, 600), (22, 22, 22) if light else (250, 250, 248)
        d.text((MARGIN, 118), G["header"][0], font=f, fill=hc)
        if len(G["header"]) > 1:
            d.text((W - MARGIN, 118), G["header"][1], font=f, fill=hc, anchor="ra")
        d.line((MARGIN, 158, W - MARGIN, 158), fill=hc, width=2)
    placed, _ = b["layout"]
    for w, label, x, y, s, wt, big in placed:
        p = (t - w["start"]) / .14
        if p < -1e-6:
            continue
        # la 1re image du mot est déjà visible : jamais en avance, jamais en retard
        a = .35 + .65 * clamp(p)
        col = G["accent"] if big and b["bg"] != "accent" else ink
        im = word_img(label, s, wt, col, bool(on_photo), int(8 * (1 - clamp(p))))
        if a < 1:
            im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
        px, py = int(x) - 40, int(y) - 40
        if big and b["effect"] == "slice" and not b.get("image") and kp > .12:
            g, cut = int(20 * smooth((kp - .12) / .18)), 40 + int(s * .64)
            for part, yy, dx in ((im.crop((0, 0, im.width, cut)), py - g // 2, -g), (im.crop((0, cut, im.width, im.height)), py + cut + g // 2, g)):
                c.paste(part, (px + dx, yy), part)
        else:
            c.paste(im, (px, py), im)
        if big and b["effect"] == "strike" and kp > .2:
            q = smooth((kp - .2) / .25)
            wlen = font(s, wt).getlength(label) + 40
            yy = y + s * .68
            lc = ink if col == G["accent"] else BLACK
            ImageDraw.Draw(c).rectangle((x - 20, yy, x - 20 + wlen * q, yy + max(8, s * .07)), fill=lc)
    if G.get("credit"):
        ImageDraw.Draw(c).text((W / 2, H - 60), G["credit"], font=font(26, 500), anchor="mm",
                              **(dict(fill=(90, 90, 90)) if light and not b.get("speaker") else dict(fill=(225, 225, 225), stroke_width=2, stroke_fill=(20, 20, 20))))
    return c.tobytes()


def mattes(tmp, frames):
    """Détourage de l'orateur, une image sur deux, puis lissage."""
    import onnxruntime as ort
    opt = ort.SessionOptions(); opt.intra_op_num_threads = os.cpu_count()
    ses = ort.InferenceSession(os.path.join(MODELS, "u2net_human_seg.onnx"), opt, providers=["CPUExecutionProvider"])
    name, raw = ses.get_inputs()[0].name, {}
    todo = sorted({f for f in frames if f % 2 == 0 or f + 1 not in frames or f - 1 not in frames})
    for i, n in enumerate(todo):
        a = np.asarray(Image.open(f"{tmp}/f{n + 1:05d}.jpg").resize((320, 320), Image.LANCZOS), np.float32)
        a = (a / max(1, a.max()) - [.485, .456, .406]) / [.229, .224, .225]
        p = ses.run(None, {name: a.transpose(2, 0, 1)[None].astype(np.float32)})[0][0, 0]
        raw[n] = np.clip((p - p.min()) / (np.ptp(p) + 1e-6), 0, 1)
        if i % 50 == 0:
            print(f"  détourage {i}/{len(todo)}", flush=True)
    small = {n: np.asarray(Image.open(f"{tmp}/f{n + 1:05d}.jpg").convert("L").resize((32, 32)), np.float32) for n in frames}
    shots, prev = [], None  # un cadrage par plan de caméra
    for n in sorted(frames):
        if prev is None or n != prev + 1 or np.abs(small[n] - small[prev]).mean() > 18:
            shots.append([])
        shots[-1].append(n)
        prev = n
    w, h = Image.open(f"{tmp}/f00001.jpg").size
    boxes = {}
    for shot in shots:
        tops, lefts, rights, heads, area = [], [], [], [], []
        for n in shot:
            near = [raw[k] for k in (n - 1, n, n + 1) if k in raw and k in shot] or [raw[min(raw, key=lambda k: abs(k - n))]]
            m = np.mean(near, 0)
            ys, xs = np.where(m > .5)
            area.append(len(ys) / m.size)
            if len(ys):
                heads.append(np.median(xs[ys < ys.min() + .25 * np.ptp(ys) + 1]) / 320)
                tops.append(ys.min() / 320); lefts.append(np.percentile(xs, 2) / 320); rights.append(np.percentile(xs, 98) / 320)
            # reboucher les trous de la silhouette (chemise entre les doigts…) sans toucher au contour
            solid = Image.new("L", (340, 340)); solid.paste(Image.fromarray(((m > .8) * 255).astype(np.uint8)), (10, 10))
            solid = solid.filter(ImageFilter.MaxFilter(9))
            ImageDraw.floodfill(solid, (0, 0), 128)
            solid = solid.point(lambda v: 0 if v == 128 else 255).filter(ImageFilter.MinFilter(13))
            m = np.where(np.asarray(solid)[10:-10, 10:-10] > 0, 1, m)
            Image.fromarray((np.clip((m - .15) / .7, 0, 1) * 255).astype(np.uint8)).save(f"{tmp}/m{n:05d}.png")
        if not tops or np.median(area) < .03:
            raise SystemExit(f"Aucune personne détectée vers {shot[0] / FPS:.1f}s : mettre une image à la place de l'orateur.")
        box = (float(np.median(lefts) * w), float(np.percentile(tops, 5) * h), float(np.median(rights) * w), float(np.median(heads) * w))
        boxes.update(dict.fromkeys(shot, box))
    return boxes


def render(path, t0, t1):
    plan, errors, warns = load_plan(path)
    for w in warns:
        print("⚠", w)
    if errors:
        raise SystemExit("\n".join("✗ " + e for e in errors))
    out, ss = plan["output"], plan["trim"][0]
    if os.path.realpath(out) == os.path.realpath(plan["input"]):
        raise SystemExit("La sortie écraserait la vidéo d'origine.")
    t1 = min(t1 or plan["duration"], plan["duration"])
    partial = t0 > 0 or t1 < plan["duration"] - .05
    if partial:
        r, e = os.path.splitext(out); out = r + "_extrait" + e
    n0, n1 = int(t0 * FPS), int(round(t1 * FPS))
    for b in plan["beats"]:
        b["layout"] = layout_text(b)
    tmp = tempfile.mkdtemp(prefix="speech-edit-")
    try:
        g = dict(plan, tmp=tmp)
        need = {n for n in range(n0, n1) for b in [next(b for b in reversed(plan["beats"]) if b["start"] <= n / FPS + 1e-6)] if b.get("speaker")}
        if need:
            run(["ffmpeg", "-v", "error", "-ss", str(ss), "-t", str(t1 + .2), "-i", plan["input"], "-an", "-vf",
                 f"fps={FPS},scale='min(1920,iw)':-2,tpad=stop_mode=clone:stop_duration=1", "-q:v", "2", f"{tmp}/f%05d.jpg"])
            g["box"] = mattes(tmp, need)
        audio = probe(plan["input"])[1]
        sfx = [s for s in plan["sfx"] if t0 <= s["at"] < t1]
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
        if audio:
            cmd += ["-ss", str(ss + t0), "-t", str(t1 - t0), "-i", plan["input"]]
        for s in sfx:
            cmd += ["-i", s["file"]]
        tracks, flt = (["[1:a]"] if audio else []), ""
        for i, s in enumerate(sfx):
            ms = int((s["at"] - t0) * 1000)
            flt += f"[{i + 1 + audio}:a]volume={s.get('gain', .25)},adelay={ms}:all=1[s{i}];"
            tracks.append(f"[s{i}]")
        if tracks:
            flt += "".join(tracks) + f"amix=inputs={len(tracks)}:normalize=0:duration=longest,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000,apad[a]"
            cmd += ["-filter_complex", flt, "-map", "0:v", "-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-shortest"]
        cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                "-t", f"{(n1 - n0) / FPS:.4f}", out]
        enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        with Pool(os.cpu_count(), init, (g,)) as pool:
            for i, buf in enumerate(pool.imap(frame, range(n0, n1), chunksize=4)):
                enc.stdin.write(buf)
                if i % 90 == 0:
                    print(f"  rendu {i}/{n1 - n0}", flush=True)
        enc.stdin.close()
        if enc.wait():
            raise SystemExit("ffmpeg a échoué")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("OK →", out)


def sheet(src, out, every):
    n = math.ceil(probe(src)[0] / every)
    cols = min(8, n)
    run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf",
         f"fps=1/{every}:round=up:start_time=0,scale=216:-2,tile={cols}x{math.ceil(n / cols)}", "-frames:v", "1", out])
    print(f"{n} images, une toutes les {every}s →", out)


def compare(raw, edit, out, title, start):
    dur = probe(edit)[0]
    with tempfile.TemporaryDirectory() as tmp:
        im = Image.new("RGB", (W, H), (16, 16, 18)); d = ImageDraw.Draw(im)
        s = 72
        while font(s, 700).getlength(title) > W - 120 and s > 24:
            s -= 2
        d.text((W / 2, 150), title, font=font(s, 700), fill="white", anchor="mm")
        d.text((50, 268), "RAW", font=font(34, 700), fill=(170, 170, 170)); d.text((400, 268), "EDITED", font=font(34, 700), fill="white")
        im.save(f"{tmp}/bg.png")
        run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-i", f"{tmp}/bg.png", "-ss", str(start), "-i", raw, "-i", edit,
             "-filter_complex", f"[1:v]fps={FPS},scale=320:1120:force_original_aspect_ratio=decrease:force_divisible_by=2[r];[2:v]scale=630:1120[e];"
             "[0:v][r]overlay=50:330[x];[x][e]overlay=400:330", "-map", "2:a?", "-t", str(dur),
             "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", out])
    print("OK →", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("transcribe"); p.add_argument("clip"); p.add_argument("out"); p.add_argument("--start", type=float, default=0); p.add_argument("--end", type=float)
    p = sub.add_parser("check"); p.add_argument("plan")
    p = sub.add_parser("render"); p.add_argument("plan"); p.add_argument("--from", dest="t0", type=float, default=0); p.add_argument("--to", dest="t1", type=float)
    p = sub.add_parser("sheet"); p.add_argument("video"); p.add_argument("out"); p.add_argument("--every", type=float, default=.5)
    p = sub.add_parser("compare"); p.add_argument("raw"); p.add_argument("edited"); p.add_argument("out"); p.add_argument("--title", required=True); p.add_argument("--start", type=float, default=0)
    a = ap.parse_args()
    if a.cmd == "transcribe":
        transcribe(a.clip, a.out, a.start, a.end)
    elif a.cmd == "check":
        plan, errors, warns = load_plan(a.plan)
        for x in errors: print("✗", x)
        for x in warns: print("⚠", x)
        if not errors:
            for i, b in enumerate(plan["beats"]):
                print(f"{i + 1:2d} {b['start']:6.2f}-{b['end']:6.2f} {b['bg']:6} {b['motion']:4} [{b['key']}] {' '.join(w['text'] for w in b['w'])}")
        sys.exit(bool(errors))
    elif a.cmd == "render":
        render(a.plan, a.t0, a.t1)
    elif a.cmd == "sheet":
        sheet(a.video, a.out, a.every)
    else:
        compare(a.raw, a.edited, a.out, a.title, a.start)
