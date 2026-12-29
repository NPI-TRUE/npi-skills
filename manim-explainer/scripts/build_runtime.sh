#!/usr/bin/env bash
# Build the openmoss C++/GGML runtime (moss-tts-cli + moss-tts-server) locally
# and install the binaries + shared libraries into <skill_dir>/runtime/.
#
# Usage:
#   bash scripts/build_runtime.sh              # auto-detect CUDA (or CPU fallback)
#   bash scripts/build_runtime.sh --cpu        # force CPU-only build
#   bash scripts/build_runtime.sh --vulkan     # Vulkan GPU build
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNTIME_DIR="$SKILL_DIR/runtime"
BACKEND="auto"

for arg in "$@"; do
  case "$arg" in
    --cpu) BACKEND="cpu" ;;
    --cuda) BACKEND="cuda" ;;
    --vulkan) BACKEND="vulkan" ;;
    -h|--help)
      sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *) echo "Unknown flag: $arg" >&2; exit 1 ;;
  esac
done

CMAKE_ARGS=(-DGGML_NATIVE=ON)
if [ "$BACKEND" = "auto" ]; then
  if command -v nvcc >/dev/null && command -v nvidia-smi >/dev/null; then
    BACKEND="cuda"
  else
    BACKEND="cpu"
  fi
fi

if [ "$BACKEND" = "cuda" ]; then
  CMAKE_ARGS+=(-DGGML_CUDA=ON)
  CC="$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader 2>/dev/null | head -n 1 | tr -d '.[:space:]')"
  if [ -n "$CC" ]; then
    CMAKE_ARGS+=(-DCMAKE_CUDA_ARCHITECTURES="$CC")
  fi
elif [ "$BACKEND" = "vulkan" ]; then
  CMAKE_ARGS+=(-DGGML_VULKAN=ON)
fi

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

echo "[openmoss] Cloning pwilkin/openmoss..."
git clone --depth 1 --recurse-submodules --shallow-submodules \
  https://github.com/pwilkin/openmoss.git "$TMP_DIR/openmoss"

echo "[openmoss] Building ($BACKEND): cmake -B build ${CMAKE_ARGS[*]}"
cmake -S "$TMP_DIR/openmoss" -B "$TMP_DIR/openmoss/build" "${CMAKE_ARGS[@]}"
JOBS="$(nproc 2>/dev/null || echo 4)"
cmake --build "$TMP_DIR/openmoss/build" --target moss-tts-cli moss-tts-server -j "$JOBS"

mkdir -p "$RUNTIME_DIR"
cp -a \
  "$TMP_DIR/openmoss/build/moss-tts-cli" \
  "$TMP_DIR/openmoss/build/moss-tts-server" \
  "$TMP_DIR/openmoss/build/bin/"lib*.so* \
  "$RUNTIME_DIR/"

echo "[openmoss] Installed into $RUNTIME_DIR"
ls -lh "$RUNTIME_DIR"
