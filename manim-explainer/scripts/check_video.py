#!/usr/bin/env python3
"""Check a rendered video against timeline.json and build contact sheets to look at.

Fails if a segment is silent, if the length does not match the timeline, or if the video
does not flow: the screen empties, the picture is replaced all at once, or nothing moves
for more than 3 seconds. Also writes labelled sheets, one frame every 2 seconds.

Usage:
    python check_video.py --project-dir DIR --video FILE.mp4 [--out DIR/qa]
Exit code: 0 = passed, 1 = something is wrong.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, STRIP = 640, 360, 30
ROWS = 4
SILENCE_DB = -45.0
FPS, FW, FH = 4, 320, 180   # sampling for the flow check
STILL_LIMIT = 3.0


def probe(video: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration:stream=codec_type,width,height,r_frame_rate", "-of", "json", str(video)],
        capture_output=True, text=True, check=True,
    ).stdout
    return json.loads(out)


def loudness(video: Path, start: float, length: float) -> float:
    err = subprocess.run(
        ["ffmpeg", "-hide_banner", "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", str(video),
         "-vn", "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True,
    ).stderr
    found = re.search(r"mean_volume: (-?[\d.]+) dB", err)
    return float(found[1]) if found else -99.0


def frame(video: Path, at: float) -> Image.Image | None:
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{max(0.0, at):.3f}", "-i", str(video), "-frames:v", "1",
         "-vf", f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True,
    ).stdout
    return Image.frombytes("RGB", (W, H), raw) if len(raw) == W * H * 3 else None


def flow(video: Path) -> list[str]:
    """Look for what makes a video feel like separate blocks."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-an", "-vf", f"fps={FPS},scale={FW}:{FH}:flags=area",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True,
    ).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, FH, FW, 3).astype(np.int16)
    corners = frames[:, [2, 2, -3, -3], [2, -3, 2, -3]]
    paper = np.median(corners, axis=1)[:, None, None, :]
    drawn = np.abs(frames - paper).max(axis=3) > 24          # pixels that are not background
    ink = drawn.mean(axis=(1, 2))
    moved = np.abs(np.diff(frames, axis=0)).max(axis=3) > 12
    change = moved.mean(axis=(1, 2))
    problems = []

    def runs(mask):
        edges = np.flatnonzero(np.diff(np.concatenate([[0], mask.astype(int), [0]])))
        return zip(edges[::2], edges[1::2])

    last = len(frames)
    for a, b in runs(ink < 0.002):
        if a > FPS and b < last - FPS:
            problems.append(f"empty screen at {a / FPS:.1f}s: carry something over instead of clearing")
    for a, b in runs(change < 0.0002):
        if (b - a) / FPS > STILL_LIMIT and b < last - FPS:
            problems.append(f"nothing moves from {a / FPS:.1f}s to {b / FPS:.1f}s")
    # A cut: a quarter of a second later almost nothing is where it was.
    for i in range(FPS, last - FPS):
        before, after = drawn[i - 1], drawn[i]
        if min(before.mean(), after.mean()) > 0.01 and (before & after).sum() < 0.03 * before.sum():
            problems.append(f"the picture is replaced all at once at {i / FPS:.1f}s: transform it instead")
            break
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description="Audio, duration and flow checks.")
    parser.add_argument("--project-dir", type=Path, required=True)
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--out", type=Path, help="default: <project-dir>/qa")
    args = parser.parse_args()

    project = args.project_dir.expanduser().resolve()
    out = args.out or project / "qa"
    out.mkdir(parents=True, exist_ok=True)
    timeline = json.loads((project / "timeline.json").read_text(encoding="utf-8"))
    segments = timeline["segments"]
    problems: list[str] = []

    info = probe(args.video)
    kinds = {s["codec_type"]: s for s in info["streams"]}
    duration = float(info["format"]["duration"])
    video = kinds["video"]
    print(f"[QA] {args.video.name}: {video['width']}x{video['height']} @ {video['r_frame_rate']}, {duration:.2f}s")
    if abs(duration - timeline["total"]) > 0.35:
        problems.append(f"video lasts {duration:.2f}s, the timeline {timeline['total']:.2f}s")
    if "audio" not in kinds:
        problems.append("no audio track")
    else:
        for seg in segments:
            level = loudness(args.video, seg["start"], seg["audio"])
            tail = loudness(args.video, seg["start"] + seg["audio"] * 0.7, seg["audio"] * 0.3)
            state = "ok" if min(level, tail) > SILENCE_DB else "SILENT"
            print(f"[QA] {seg['id']}: {level:.1f} dB {state}")
            if state != "ok":
                problems.append(f"{seg['id']}: the voice is missing or cut")

    problems += flow(args.video)

    shots = []
    for at in np.arange(1.0, duration - 0.1, 2.0):
        name = next((s["id"] for s in segments if at < s["end"]), "end")
        shots.append((name, float(at)))

    font = ImageFont.load_default(16)
    for old in out.glob("sheet_*.jpg"):
        old.unlink()
    per_sheet = 3 * ROWS
    sheets = []
    for n in range(0, len(shots), per_sheet):
        batch = shots[n:n + per_sheet]
        sheet = Image.new("RGB", (W * 3, (H + STRIP) * -(-len(batch) // 3)), "black")
        draw = ImageDraw.Draw(sheet)
        for k, (name, at) in enumerate(batch):
            x, y = (k % 3) * W, (k // 3) * (H + STRIP)
            draw.text((x + 8, y + 6), f"{at:6.2f}s  {name}", fill="white", font=font)
            img = frame(args.video, at)
            if img is None:
                problems.append(f"no frame at {at:.2f}s ({name})")
                continue
            sheet.paste(img, (x, y + STRIP))
        path = out / f"sheet_{n // per_sheet + 1:02d}.jpg"
        sheet.save(path, quality=88)
        sheets.append(path)

    for path in sheets:
        print(f"[QA] look at {path}")
    for line in problems:
        print(f"[QA FAIL] {line}")
    print(f"[QA] {'FAILED' if problems else 'PASSED'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
