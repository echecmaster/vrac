"""Détourage du sujet (Robust Video Matting) -> masque vidéo. usage : detourage.py master.mov rvm.onnx masque.mkv"""
import sys, subprocess, numpy as np, onnxruntime as ort
src, model, out = sys.argv[1:4]; W, H = 640, 360
o = ort.SessionOptions(); o.intra_op_num_threads = 3; s = ort.InferenceSession(model, o, providers=["CPUExecutionProvider"])
d = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-an", "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
e = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", "25", "-i", "-", "-c:v", "ffv1", "-g", "15", out], stdin=subprocess.PIPE)
rec = [np.zeros((1, 1, 1, 1), np.float32)] * 4; r = np.array([.6], np.float32); n = 0
while len(b := d.stdout.read(W * H * 3)) == W * H * 3:
    x = np.frombuffer(b, np.uint8).reshape(1, H, W, 3).transpose(0, 3, 1, 2).astype(np.float32) / 255
    _, a, *rec = s.run(None, dict(src=x, r1i=rec[0], r2i=rec[1], r3i=rec[2], r4i=rec[3], downsample_ratio=r)); e.stdin.write((a[0, 0] * 255).astype(np.uint8).tobytes()); n += 1
e.stdin.close(); e.wait(); print(n, "images détourées")
