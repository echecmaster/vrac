#!/usr/bin/env bash
# Installe ce qu'il faut pour speech_edit.py (relançable sans risque). ~660 Mo de modèles.
set -euo pipefail
ROOT="${SPEECH_EDIT_HOME:-$HOME/.speech-edit}"
ASR=sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8
command -v ffmpeg >/dev/null || { echo "ffmpeg manquant : installe-le d'abord" >&2; exit 1; }
mkdir -p "$ROOT/models"
[ -x "$ROOT/venv/bin/python" ] || python3 -m venv "$ROOT/venv"
"$ROOT/venv/bin/pip" install -q --disable-pip-version-check sherpa-onnx onnxruntime numpy pillow
cd "$ROOT/models"
pids=()
if [ ! -f "$ASR/tokens.txt" ]; then
  ( curl -fsSL --retry 3 -o asr.tar.bz2 "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/$ASR.tar.bz2"
    rm -rf asr.tmp; mkdir asr.tmp; tar xjf asr.tar.bz2 -C asr.tmp; mv "asr.tmp/$ASR" .; rm -rf asr.tmp asr.tar.bz2 ) & pids+=($!)
fi
if [ ! -f u2net_human_seg.onnx ]; then
  ( curl -fsSL --retry 3 -o seg.tmp https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2net_human_seg.onnx
    mv seg.tmp u2net_human_seg.onnx ) & pids+=($!)
fi
if [ ! -f Inter.ttf ]; then
  ( curl -fsSL --retry 3 -o font.tmp "https://raw.githubusercontent.com/google/fonts/main/ofl/inter/Inter%5Bopsz,wght%5D.ttf"
    mv font.tmp Inter.ttf ) & pids+=($!)
fi
for p in "${pids[@]}"; do wait "$p"; done
echo "Prêt : $ROOT/venv/bin/python"
