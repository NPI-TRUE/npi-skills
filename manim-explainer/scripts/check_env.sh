#!/usr/bin/env bash
# Find a Python and MOSS-TTS v1.5 runtime for this skill and report what is missing.
# Looks at $MANIM_EXPLAINER_PYTHON, ./.venv, then ~/Documents/manim/.venv.
# The last line is "PYTHON=<path>", empty if none was found.
set -uo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FOUND=""
for py in "${MANIM_EXPLAINER_PYTHON:-}" "$PWD/.venv/bin/python" "$HOME/Documents/manim/.venv/bin/python"; do
  if [ -n "$py" ] && [ -x "$py" ] && "$py" -c "import importlib.util as u, sys; sys.exit(not all(map(u.find_spec, ('manim', 'soundfile'))))" 2>/dev/null; then
    FOUND="$py"; break
  fi
done

if [ -n "$FOUND" ]; then
  "$FOUND" -W ignore - <<'PY'
import importlib.metadata as m
for name, note in (
    ("manim", ""),
    ("soundfile", ""),
    ("huggingface-hub", " (optional: auto-download GGUF)"),
    ("faster-whisper", " (optional: exact word timing)"),
):
    try:
        print(f"ok       {name} {m.version(name)}")
    except m.PackageNotFoundError:
        print(f"missing  {name}{note}")
PY
else
  echo "missing  Python environment with manim and soundfile"
fi

# openmoss runtime (moss-tts-server / moss-tts-cli)
RUNTIME_DIR="${MOSS_TTS_RUNTIME_DIR:-$SKILL_DIR/runtime}"
if [ -x "$RUNTIME_DIR/moss-tts-cli" ] || [ -x "$RUNTIME_DIR/moss-tts-server" ]; then
  echo "ok       openmoss runtime ($RUNTIME_DIR)"
elif command -v moss-tts-cli >/dev/null || command -v moss-tts-server >/dev/null; then
  echo "ok       openmoss runtime (PATH)"
else
  echo "missing  openmoss runtime (moss-tts-cli / moss-tts-server)"
fi

# MOSS-TTS v1.5 GGUF weights
HF_HUB="${HF_HUB_CACHE:-${HF_HOME:-$HOME/.cache/huggingface}/hub}"
if [ -n "${MOSS_TTS_MODEL:-}" ] && [ -f "$MOSS_TTS_MODEL" ]; then
  echo "ok       MOSS-TTS-v1.5 GGUF ($MOSS_TTS_MODEL)"
elif compgen -G "$HF_HUB/models--smcleod--MOSS-TTS-v1.5-GGUF/snapshots/*/moss-tts-v1.5-q8_0.gguf" >/dev/null; then
  echo "ok       MOSS-TTS-v1.5 GGUF (HF cache)"
else
  echo "missing  MOSS-TTS-v1.5 GGUF (will download smcleod/MOSS-TTS-v1.5-GGUF on first run)"
fi

# Default bundled voice
if [ -f "$SKILL_DIR/assets/voices/default_it.wav" ]; then
  echo "ok       default voice ($SKILL_DIR/assets/voices/default_it.wav)"
else
  echo "missing  default voice ($SKILL_DIR/assets/voices/default_it.wav)"
fi

# GPU check
if command -v nvidia-smi >/dev/null; then
  GPU_NAME="$(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -n 1)"
  [ -n "$GPU_NAME" ] && echo "ok       CUDA $GPU_NAME" || echo "missing  CUDA GPU"
else
  echo "missing  nvidia-smi (voice generation will run on CPU)"
fi

for tool in ffmpeg ffprobe; do command -v "$tool" >/dev/null && echo "ok       $tool" || echo "missing  $tool"; done
for tool in latex dvisvgm; do command -v "$tool" >/dev/null && echo "ok       $tool" || echo "missing  $tool (needed only for MathTex)"; done
echo "PYTHON=$FOUND"
