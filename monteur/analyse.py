"""Ingest + derush : normalise la source, repère plans, silences, visages, transcrit."""
import json, subprocess, sys, os
from concurrent.futures import ProcessPoolExecutor
import numpy as np, cv2

def run(*a): subprocess.run(a, check=True)

def ingest(src, out, fps=25, w=1920, h=1080):
    run("ffmpeg", "-y", "-v", "error", "-i", src, "-vf",
        f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,cas=0.45,fps={fps}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-g", "15", "-pix_fmt", "yuv420p",
        "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", out)

def pcm(path, sr=16000, ch=1, af=None):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", *(["-af", af] if af else []), "-ac", str(ch), "-ar", str(sr), "-f", "f32le", "-"],
                       capture_output=True, check=True).stdout
    a = np.frombuffer(r, np.float32)
    return a.reshape(-1, ch) if ch > 1 else a

def shots(path, thr=0.42):
    """Coupes (histogrammes HSV), mouvement et visage par échantillon de 0,2 s."""
    cap = cv2.VideoCapture(path); fps = cap.get(5)
    face = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    prev = pg = None; cuts = [0.0]; samples = []; i = 0
    while True:
        ok, f = cap.read()
        if not ok: break
        s = cv2.resize(f, (320, 180)); hs = cv2.cvtColor(s, cv2.COLOR_BGR2HSV)
        h = cv2.calcHist([hs], [0, 1, 2], None, [12, 6, 6], [0, 180, 0, 256, 0, 256]); h = cv2.normalize(h, h).flatten()
        if prev is not None and cv2.compareHist(prev, h, cv2.HISTCMP_BHATTACHARYYA) > thr and i / fps - cuts[-1] > .25:
            cuts.append(i / fps)
        prev = h
        if i % 5 == 0:
            g = cv2.cvtColor(s, cv2.COLOR_BGR2GRAY)
            mv = 0. if pg is None else float(cv2.absdiff(g, pg).mean()); pg = g
            fs = face.detectMultiScale(cv2.resize(g, (640, 360)), 1.15, 6, minSize=(36, 36))
            b = max(fs, key=lambda r: r[2]) if len(fs) else None
            samples.append(dict(t=round(i / fps, 2), motion=round(mv, 2),
                face=None if b is None else [round((b[0] + b[2] / 2) / 640, 3), round((b[1] + b[3] / 2) / 360, 3), round(b[2] / 640, 3)]))
        i += 1
    return cuts, samples, i / fps

def silences(a, sr=16000, win=.03, minlen=.35):
    n = int(sr * win); e = np.sqrt((a[:len(a) // n * n].reshape(-1, n) ** 2).mean(1) + 1e-12); db = 20 * np.log10(e)
    thr = max(np.percentile(db, 95) - 28, -50); q = db < thr; out = []; s = None
    for k, v in enumerate(np.append(q, False)):
        if v and s is None: s = k
        elif not v and s is not None:
            if (k - s) * win >= minlen: out.append([round(s * win, 2), round(k * win, 2)])
            s = None
    return out, float(thr)

def transcribe(a, model, sr=16000, chunk=24):
    """Mots horodatés. Découpe aux creux d'énergie pour ne pas couper un mot."""
    import sherpa_onnx
    p = lambda n: os.path.join(model, n)
    rec = sherpa_onnx.OfflineRecognizer.from_transducer(p("encoder.int8.onnx"), p("decoder.int8.onnx"), p("joiner.int8.onnx"),
        p("tokens.txt"), num_threads=4, model_type="nemo_transducer")
    words = []; pos = 0
    while pos < len(a):
        end = min(len(a), pos + chunk * sr)
        if end < len(a):
            z = a[end - 5 * sr:end]; e = np.convolve(z ** 2, np.ones(3200) / 3200, "valid"); end = end - 5 * sr + int(e.argmin()) + 1600
        st = rec.create_stream(); st.accept_waveform(sr, a[pos:end]); rec.decode_stream(st); r = st.result
        for tok, t in zip(r.tokens, r.timestamps):
            t += pos / sr
            if tok.startswith((" ", "▁")) or not words: words.append(dict(w=tok.strip(" ▁"), s=t, e=t + .12))
            else: words[-1]["w"] += tok; words[-1]["e"] = t + .12
        pos = end
    words = [w for w in words if w["w"]]
    for x, y in zip(words, words[1:]): x["e"] = round(min(max(x["e"], x["s"] + .1) + .15, y["s"]), 3); x["s"] = round(x["s"], 3)
    return words

if __name__ == "__main__":
    src, wd, model = sys.argv[1:4]; os.makedirs(wd, exist_ok=True); m = os.path.join(wd, "master.mov")
    if not os.path.exists(m): ingest(src, m)
    a = pcm(m); si, th = silences(a)
    with ProcessPoolExecutor(1) as ex:  # plans et transcription en parallèle
        f = ex.submit(shots, m); w = transcribe(a, model); c, s, d = f.result()
    json.dump(dict(duration=d, cuts=c, samples=s, silences=si, words=w), open(os.path.join(wd, "analyse.json"), "w"), ensure_ascii=False)
    print(f"{d:.1f}s, {len(c)} plans, {len(si)} silences (seuil {th:.0f} dB), {len(w)} mots")
