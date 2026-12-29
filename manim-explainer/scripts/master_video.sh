#!/usr/bin/env bash
# Turn Manim's output into one clean H.264 BT.709 MP4 with AAC audio and +faststart.
#
# Manim writes BT.601 pixels without saying so. Tagging them BT.709 without converting
# shifts every colour (#34D399 plays back as #27C199), so the pixels are converted too.
#
# Usage: master_video.sh <input.mp4> <output.mp4> [crf=16]

set -euo pipefail

if [ "$#" -lt 2 ]; then
  echo "Usage: $0 <input.mp4> <output.mp4> [crf=16]" >&2
  exit 1
fi
INPUT="$1"; OUTPUT="$2"; CRF="${3:-16}"

if [ ! -f "$INPUT" ]; then
  echo "Error: input video not found: $INPUT" >&2
  exit 1
fi
if [ "$(realpath "$INPUT")" = "$(realpath -m "$OUTPUT")" ]; then
  echo "Error: input and output are the same file" >&2
  exit 1
fi

probe() { ffprobe -v error -select_streams "$1" -show_entries "stream=$2" -of csv=p=0 "$INPUT" | head -n 1; }

if [ -z "$(probe a:0 codec_name)" ]; then
  echo "Error: $INPUT has no audio track, the narration is missing" >&2
  exit 1
fi

case "$(probe v:0 color_space)" in
  bt709*) SRC_MATRIX=bt709; Z_MATRIX=709 ;;   # already BT.709: do not convert twice
  *)      SRC_MATRIX=bt601; Z_MATRIX=170m ;;
esac

# zscale gives the same colours as scale about 17 times faster. The filter, not the
# encoder, is the bottleneck here, so a GPU encoder would not help.
FILTERS="$(ffmpeg -hide_banner -filters 2>/dev/null)"
if grep -q ' zscale ' <<<"$FILTERS"; then
  CONVERT="zscale=matrixin=${Z_MATRIX}:matrix=709:rangein=limited:range=limited"
else
  echo "Note: this ffmpeg has no zscale filter, using the slower scale filter" >&2
  CONVERT="scale=in_color_matrix=${SRC_MATRIX}:out_color_matrix=bt709:in_range=tv:out_range=tv:flags=accurate_rnd+full_chroma_int+bicubic"
fi

mkdir -p "$(dirname "$OUTPUT")"
ffmpeg -v error -y -i "$INPUT" \
  -vf "${CONVERT},format=yuv420p" \
  -c:v libx264 -preset medium -crf "$CRF" -profile:v high \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
  -c:a aac -b:a 192k -ar 48000 \
  -movflags +faststart \
  "$OUTPUT"

echo "=== Mastered: $OUTPUT ==="
ffprobe -v error \
  -show_entries format=duration,size \
  -show_entries stream=codec_name,width,height,r_frame_rate,pix_fmt,color_space,sample_rate \
  -of default=noprint_wrappers=1 "$OUTPUT"
