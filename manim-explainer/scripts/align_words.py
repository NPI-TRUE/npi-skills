#!/usr/bin/env python3
"""Find when each word is spoken, and check that the voice said what was written.

Transcribes every clip with faster-whisper, maps the result onto the words of
script.json and stores them in audio/manifest.json. The cues in
explainer_kit then use real word times instead of an estimate.

Usage:
    python align_words.py --project-dir DIR [--model small] [--device cpu] [--force]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from difflib import SequenceMatcher
from pathlib import Path

CODES = {
    "Arabic": "ar", "Cantonese": "yue", "Chinese": "zh", "Czech": "cs", "Danish": "da",
    "Dutch": "nl", "English": "en", "Finnish": "fi", "French": "fr", "German": "de",
    "Greek": "el", "Hebrew": "he", "Hindi": "hi", "Hungarian": "hu", "Italian": "it",
    "Japanese": "ja", "Korean": "ko", "Macedonian": "mk", "Malay": "ms", "Persian": "fa",
    "Polish": "pl", "Portuguese": "pt", "Romanian": "ro", "Russian": "ru", "Spanish": "es",
    "Swahili": "sw", "Swedish": "sv", "Tagalog": "tl", "Thai": "th", "Turkish": "tr",
    "Vietnamese": "vi",
}
PAUSE_TAG = re.compile(r"\[pause\s+\d+(?:\.\d+)?s\]")


def tokens(text: str) -> list[str]:
    return re.findall(r"\w+", PAUSE_TAG.sub(" ", text).lower())


def map_to_script(script: list[str], heard: list[tuple[str, float, float]], total: float) -> list[dict]:
    """Give every written word a time; words heard differently are interpolated."""
    times: list[tuple[float, float] | None] = [None] * len(script)
    matcher = SequenceMatcher(None, script, [w for w, _, _ in heard], autojunk=False)
    for a, b, size in matcher.get_matching_blocks():
        for k in range(size):
            times[a + k] = (heard[b + k][1], heard[b + k][2])
    i = 0
    while i < len(times):
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < len(times) and times[j] is None:
            j += 1
        left = times[i - 1][1] if i else 0.0
        right = times[j][0] if j < len(times) else total
        step = max(0.0, right - left) / (j - i)
        for k in range(i, j):
            times[k] = (left + step * (k - i), left + step * (k - i + 1))
        i = j
    return [{"w": w, "start": round(t[0], 3), "end": round(t[1], 3)} for w, t in zip(script, times)]


def load_audio_16k(path: Path):
    """Decode WAV to 16 kHz mono float32 via ffmpeg (avoids PyAV version mismatches)."""
    import numpy as np

    pcm = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", "16000", "pipe:1"],
    )
    return np.frombuffer(pcm, dtype=np.float32)


def main() -> int:
    parser = argparse.ArgumentParser(description="Word timing and pronunciation check.")
    parser.add_argument("--project-dir", type=Path, required=True)
    parser.add_argument("--model", default="small", help="faster-whisper model (default: small)")
    parser.add_argument("--device", default="cpu", help="cpu (default) or cuda")
    parser.add_argument("--min-match", type=float, default=0.80)
    parser.add_argument("--force", action="store_true", help="also redo clips already aligned")
    args = parser.parse_args()

    project = args.project_dir.expanduser().resolve()
    path = project / "audio" / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    todo = [s for s in manifest["segments"] if args.force or "words" not in s]
    if not todo:
        print("[ALIGN] Every segment is already aligned")
        return 0

    from faster_whisper import WhisperModel

    model = WhisperModel(
        args.model, device=args.device,
        compute_type="int8" if args.device == "cpu" else "float16",
    )
    doubtful = 0
    for seg in todo:
        # The glossary can make the voice read something else than what is written. Match
        # the audio with the spoken words, then carry the times over to the written ones,
        # because cues are looked up in the written text.
        written, spoken = tokens(seg["text"]), tokens(seg.get("spoken", seg["text"]))
        chunks, _ = model.transcribe(
            load_audio_16k(project / seg["file"]), language=CODES[seg["language"]], word_timestamps=True,
        )
        heard = [
            (tok, float(w.start), float(w.end))
            for chunk in chunks for w in (chunk.words or []) for tok in tokens(w.word)
        ]
        match = SequenceMatcher(None, "".join(spoken), "".join(w for w, _, _ in heard), autojunk=False).ratio()
        timed = map_to_script(spoken, heard, float(seg["duration_s"]))
        if written != spoken:
            said = [(t["w"], t["start"], t["end"]) for t in timed]
            timed = map_to_script(written, said, float(seg["duration_s"]))
        seg["words"], seg["match"] = timed, round(match, 3)
        print(f"[ALIGN] {seg['id']}: {len(timed)} words, match {match:.0%}")
        if match < args.min_match:
            doubtful += 1
            print(f"[ALIGN WARN] {seg['id']}: heard \"{' '.join(w for w, _, _ in heard)}\"")
        path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    if doubtful:
        print(f"[ALIGN] {doubtful} clip(s) to listen to. Digits heard for number words are harmless")
    return 0


if __name__ == "__main__":
    sys.exit(main())
