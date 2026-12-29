#!/usr/bin/env python3
"""Generate narration clips for a Manim explainer project with MOSS-TTS v1.5 (GGUF).

Uses the openmoss C++/GGML runtime (`moss-tts-server` with automatic fallback to
`moss-tts-cli`) and `smcleod/MOSS-TTS-v1.5-GGUF`.

Voice modes, chosen by <project_dir>/script.json:
  * default (omit "voice", or `"voice": "default_it"`): clones the skill's bundled
    reference voice (`<skill_dir>/assets/voices/<name>.wav`).
  * `"voice_clone": {"ref_audio": "/path/to/voice.wav"}`: clones a user-supplied
    recording directly (`ref_text` is optional for MOSS-TTS v1.5).

Usage:
    python generate_tts.py --project-dir DIR                   # only what changed
    python generate_tts.py --project-dir DIR --validate-only   # no GPU, no models
    python generate_tts.py --project-dir DIR --force           # redo all segments

To get another take of one segment, set or change its "seed" in script.json and rerun.
audio/manifest.json is saved after every clip, so an interrupted run resumes where it
stopped.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
VOICES_DIR = SKILL_DIR / "assets" / "voices"
DEFAULT_VOICE = "default_it"

MODEL_REPO = "smcleod/MOSS-TTS-v1.5-GGUF"
MODEL_FILE = "moss-tts-v1.5-q8_0.gguf"
EXTRAS_FILE = "moss-tts-v1.5-q8_0.extras.gguf"

LANGUAGES = {
    "Arabic", "Cantonese", "Chinese", "Czech", "Danish", "Dutch", "English",
    "Finnish", "French", "German", "Greek", "Hebrew", "Hindi", "Hungarian",
    "Italian", "Japanese", "Korean", "Macedonian", "Malay", "Persian", "Polish",
    "Portuguese", "Romanian", "Russian", "Spanish", "Swahili", "Swedish",
    "Tagalog", "Thai", "Turkish", "Vietnamese",
}
CJK = {"Cantonese", "Chinese", "Japanese", "Korean", "Thai"}
PAUSE_TAG = re.compile(r"\[pause\s+\d+(?:\.\d+)?s\]")
UNSPOKEN = re.compile(r"[=<>≤≥≠≈±×÷√∑∏∫∂∇∞→←↔^_\\{}|°²³⁰¹⁴-⁹₀-₉\u0370-\u03ff]")
LONG_SEGMENT_WORDS = 60


# --------------------------------------------------------------------------- helpers

def digest(value: str | bytes) -> str:
    data = value.encode("utf-8") if isinstance(value, str) else value
    return hashlib.sha256(data).hexdigest()[:16]


def write_json(path: Path, data: dict) -> None:
    """Write through a temp file so a crash cannot leave a half-written JSON."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def segment_seed(seg: dict, cfg: dict) -> int:
    """Seed from the segment ID, not from its place in the queue: same text, same take."""
    if seg.get("seed") is not None:
        return int(seg["seed"])
    return int(digest(f"{cfg.get('seed', 42)}|{seg['id']}")[:8], 16) % (2**31)


def spoken_text(text: str, pronunciation: dict) -> str:
    """Apply the glossary to what the voice reads. The written text stays untouched."""
    for word in sorted(pronunciation, key=len, reverse=True):
        text = re.sub(
            rf"(?<!\w){re.escape(word)}(?!\w)",
            lambda _m, w=word: pronunciation[w],
            text,
        )
    return text


def normalize_words(text: str) -> list[str]:
    return re.findall(r"\w+", PAUSE_TAG.sub(" ", text).lower())


def contains_phrase(text: str, phrase: str) -> bool:
    words, target = normalize_words(text), normalize_words(phrase)
    n = len(target)
    return n > 0 and any(words[i:i + n] == target for i in range(len(words) - n + 1))


def resolve_voice_path(cfg: dict) -> tuple[Path | None, str | None]:
    """Return (reference_wav_path, error_message) for the script's voice setting."""
    if cfg.get("voice_clone"):
        ref = cfg["voice_clone"].get("ref_audio")
        if not ref:
            return None, "voice_clone.ref_audio is missing"
        path = Path(ref).expanduser().resolve()
        if not path.is_file():
            return None, f"voice_clone.ref_audio not found: {ref}"
        return path, None

    voice = cfg.get("voice")
    if isinstance(voice, dict):
        ref = voice.get("ref_audio")
        if not ref:
            return None, "voice.ref_audio is missing"
        path = Path(ref).expanduser().resolve()
        if not path.is_file():
            return None, f"voice.ref_audio not found: {ref}"
        return path, None

    preset = voice if isinstance(voice, str) and voice.strip() else DEFAULT_VOICE
    direct = Path(preset).expanduser()
    if direct.is_file():
        return direct.resolve(), None
    bundled = VOICES_DIR / f"{preset}.wav"
    if bundled.is_file():
        return bundled.resolve(), None
    available = sorted(p.stem for p in VOICES_DIR.glob("*.wav")) if VOICES_DIR.is_dir() else []
    hint = f" (available: {', '.join(available)})" if available else ""
    return None, f"voice preset not found: {preset!r}{hint}"


# ------------------------------------------------------------------------ validation

def validate(cfg: dict) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    language = cfg.get("language", "Italian")
    glossary = cfg.get("pronunciation") or {}

    if cfg.get("voice_design") and not cfg.get("voice_clone") and not cfg.get("voice"):
        warnings.append(
            f"voice_design is not used by MOSS-TTS v1.5; falling back to preset {DEFAULT_VOICE!r}"
        )

    _ref_path, voice_err = resolve_voice_path(cfg)
    if voice_err:
        errors.append(voice_err)

    segments = cfg.get("segments") or []
    if not segments:
        errors.append("segments is empty")
    seen: set[str] = set()
    for pos, seg in enumerate(segments, start=1):
        sid = str(seg.get("id", ""))
        name = sid or f"segment #{pos}"
        if not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
            errors.append(f"{name}: id must use only letters, digits, _ and -")
        elif sid in seen:
            errors.append(f"{name}: duplicate id (its audio would overwrite the other clip)")
        elif sid == "voice_ref":
            errors.append("voice_ref is a reserved id")
        seen.add(sid)

        lang = seg.get("language", language)
        if lang not in LANGUAGES:
            errors.append(f"{name}: unsupported language {lang!r}")
        text = (seg.get("text") or "").strip()
        if not text:
            errors.append(f"{name}: text is empty")
            continue
        clean = PAUSE_TAG.sub(" ", spoken_text(text, glossary))
        odd = sorted(set(UNSPOKEN.findall(clean)))
        if odd:
            warnings.append(f"{name}: write these symbols as words: {' '.join(odd)}")
        if lang not in CJK and len(clean.split()) > LONG_SEGMENT_WORDS:
            warnings.append(f"{name}: {len(clean.split())} words, consider splitting it")
        for cue in seg.get("cues", []):
            if not contains_phrase(text, cue):
                errors.append(f"{name}: cue {cue!r} is not in the text")
    return errors, warnings


# ----------------------------------------------------------- runtime & model lookup

def hub_cache_dir() -> Path:
    if os.environ.get("HF_HUB_CACHE"):
        return Path(os.environ["HF_HUB_CACHE"]).expanduser()
    home = os.environ.get("HF_HOME") or str(Path.home() / ".cache" / "huggingface")
    return Path(home).expanduser() / "hub"


def cached_model_path() -> Path | None:
    """Return the local GGUF backbone path when both backbone and extras exist."""
    repo = hub_cache_dir() / f"models--{MODEL_REPO.replace('/', '--')}"
    snapshots = repo / "snapshots"
    if not snapshots.is_dir():
        return None
    candidates = sorted(
        (d for d in snapshots.iterdir() if d.is_dir()),
        key=lambda d: d.stat().st_mtime, reverse=True,
    )
    ref = repo / "refs" / "main"
    if ref.is_file():
        main = snapshots / ref.read_text().strip()
        candidates.sort(key=lambda d: d != main)
    for snap in candidates:
        gguf = snap / MODEL_FILE
        extras = snap / EXTRAS_FILE
        if gguf.exists() and extras.exists():
            return gguf
    return None


def resolve_model(explicit: Path | None) -> Path:
    if explicit:
        path = explicit.expanduser().resolve()
        extras = path.with_suffix(".extras.gguf")
        if not path.is_file() or not extras.is_file():
            raise RuntimeError(f"missing GGUF pair: {path} and {extras}")
        return path
    if os.environ.get("MOSS_TTS_MODEL"):
        return resolve_model(Path(os.environ["MOSS_TTS_MODEL"]))
    snap = cached_model_path()
    if snap:
        return snap
    print(f"[TTS] Downloading {MODEL_REPO} (~13.4 GB)...", flush=True)
    from huggingface_hub import snapshot_download

    folder = Path(snapshot_download(MODEL_REPO))
    gguf = folder / MODEL_FILE
    if not gguf.exists():
        raise RuntimeError(f"downloaded {MODEL_REPO} but {MODEL_FILE} is missing")
    return gguf


def find_runtime_bin(name: str) -> Path | None:
    candidates: list[Path] = []
    if os.environ.get("MOSS_TTS_RUNTIME_DIR"):
        candidates.append(Path(os.environ["MOSS_TTS_RUNTIME_DIR"]).expanduser() / name)
    candidates.append(SKILL_DIR / "runtime" / name)
    for cand in candidates:
        if cand.is_file() and os.access(cand, os.X_OK):
            return cand.resolve()
    which = shutil.which(name)
    return Path(which).resolve() if which else None


def free_vram_mib() -> int | None:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
            text=True, stderr=subprocess.DEVNULL, timeout=5,
        )
        values = [int(line.strip()) for line in out.splitlines() if line.strip().isdigit()]
        return max(values) if values else None
    except Exception:
        return None


def pick_free_port() -> int | None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            return int(s.getsockname()[1])
    except OSError:
        return None


# ----------------------------------------------------------------------------- audio

def save_clip(raw_wav: Path, out_wav: Path) -> float:
    """Trim silence, normalize to -16 LUFS, write 48 kHz mono PCM16. Return seconds."""
    import numpy as np
    import soundfile as sf

    data, sr = sf.read(str(raw_wav), dtype="float32", always_2d=False)
    if data.ndim > 1:
        data = data.mean(axis=int(np.argmin(data.shape)))
    peak = float(np.max(np.abs(data))) if data.size else 0.0
    if not np.isfinite(peak) or peak < 1e-4:
        raise RuntimeError(f"{out_wav.stem}: the model returned silence, try another seed")
    above = np.where(np.abs(data) > max(peak * 0.015, 0.003))[0]
    if above.size:
        data = data[max(0, above[0] - int(0.06 * sr)): above[-1] + int(0.10 * sr)]

    trimmed, tmp = out_wav.with_suffix(".trim.wav"), out_wav.with_suffix(".new.wav")
    try:
        sf.write(trimmed, data, sr, subtype="PCM_16")
        run = subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(trimmed),
             "-af", "highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=11",
             "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(tmp)],
            capture_output=True, text=True,
        )
        if run.returncode:
            raise RuntimeError(f"ffmpeg failed on {out_wav.stem}: {run.stderr.strip()}")
        tmp.replace(out_wav)
    finally:
        trimmed.unlink(missing_ok=True)
        tmp.unlink(missing_ok=True)
    return round(float(sf.info(str(out_wav)).duration), 4)


def pace_warning(sid: str, text: str, lang: str, seconds: float) -> str | None:
    """A clip far too short or long for its text is usually truncated or looping."""
    clean = PAUSE_TAG.sub(" ", text).strip()
    if lang in CJK or len(clean) < 25:
        return None
    rate = len(clean) / seconds
    if 7 <= rate <= 25:
        return None
    guess = "truncated" if rate > 25 else "looping or with long pauses"
    return f"{sid}: {rate:.0f} characters/s, the clip may be {guess}. Listen, then change its seed"


# ------------------------------------------------------------------------- backends

class MossBackend:
    """Keep moss-tts-server loaded across segments; fall back to moss-tts-cli if needed."""

    _local_http = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def __init__(self, model_path: Path, aux_cpu: bool, n_gpu_layers: int | None, n_ctx: int):
        self.model_path = model_path
        self.aux_cpu = aux_cpu
        self.n_gpu_layers = n_gpu_layers
        self.n_ctx = n_ctx
        self.server_bin = find_runtime_bin("moss-tts-server")
        self.cli_bin = find_runtime_bin("moss-tts-cli")
        if not self.server_bin and not self.cli_bin:
            raise RuntimeError(
                "openmoss binaries (moss-tts-server / moss-tts-cli) not found in "
                f"{SKILL_DIR / 'runtime'} or PATH"
            )
        self.proc: subprocess.Popen | None = None
        self.port: int | None = None

    def _common_flags(self) -> list[str]:
        flags = ["--model", str(self.model_path), "--n-ctx", str(self.n_ctx)]
        if self.aux_cpu:
            flags.append("--aux-cpu")
        if self.n_gpu_layers is not None:
            flags += ["--n-gpu-layers", str(self.n_gpu_layers)]
        return flags

    def __enter__(self) -> "MossBackend":
        port = pick_free_port() if self.server_bin else None
        if self.server_bin and port:
            cmd = [
                str(self.server_bin), *self._common_flags(),
                "--host", "127.0.0.1", "--port", str(port), "--no-webui",
            ]
            print(f"[TTS] Starting moss-tts-server ({self.model_path.name}, aux={'cpu' if self.aux_cpu else 'gpu'})...", flush=True)
            proc = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            )
            t0 = time.time()
            while time.time() - t0 < 60:
                if proc.poll() is not None:
                    break
                try:
                    with self._local_http.open(f"http://127.0.0.1:{port}/health", timeout=1) as r:
                        if r.status == 200:
                            self.proc = proc
                            self.port = port
                            print(f"[TTS] Server ready in {time.time() - t0:.1f}s", flush=True)
                            return self
                except Exception:
                    time.sleep(0.4)
            self._stop_proc(proc)
            if not self.cli_bin:
                raise RuntimeError("moss-tts-server failed to start and moss-tts-cli is unavailable")
            print("[TTS] Falling back to moss-tts-cli", flush=True)
        return self

    def _stop_proc(self, proc: subprocess.Popen) -> None:
        proc.terminate()
        try:
            proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()

    def __exit__(self, *_exc) -> None:
        if self.proc is not None:
            self._stop_proc(self.proc)
            self.proc = None
            self.port = None

    def synthesize(
        self,
        text: str,
        language: str,
        ref_wav: Path,
        seed: int,
        out_raw: Path,
        max_new_tokens: int = 1800,
    ) -> None:
        if self.proc is not None and self.port is not None:
            payload = {
                "text": text,
                "language": language,
                "max_new_tokens": max_new_tokens,
                "reference_wav_b64": base64.b64encode(ref_wav.read_bytes()).decode("ascii"),
                "sampling": {"seed": seed},
            }
            req = urllib.request.Request(
                f"http://127.0.0.1:{self.port}/tts",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self._local_http.open(req, timeout=300) as r:
                out_raw.write_bytes(r.read())
            return

        assert self.cli_bin is not None
        cmd = [
            str(self.cli_bin), *self._common_flags(),
            "--reference", str(ref_wav),
            "--language", language,
            "--seed", str(seed),
            "--max-new-tokens", str(max_new_tokens),
            "--text", text,
            "--output", str(out_raw),
        ]
        run = subprocess.run(cmd, capture_output=True, text=True)
        if run.returncode != 0:
            tail = "\n".join((run.stderr or run.stdout).splitlines()[-20:])
            raise RuntimeError(f"moss-tts-cli failed (exit {run.returncode}):\n{tail}")


# -------------------------------------------------------------------------- pipeline

def generate(
    cfg: dict,
    project_dir: Path,
    model_path: Path,
    aux_cpu: bool,
    n_gpu_layers: int | None,
    n_ctx: int,
    force: bool,
) -> dict:
    audio_dir = project_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = audio_dir / "manifest.json"
    language = cfg.get("language", "Italian")
    glossary = cfg.get("pronunciation") or {}

    ref_wav, err = resolve_voice_path(cfg)
    if err or ref_wav is None:
        raise RuntimeError(err or "no reference voice resolved")
    print(f"[TTS] Reference voice: {ref_wav}", flush=True)
    ref_sig = digest(ref_wav.read_bytes())

    done: dict[str, dict] = {}
    if manifest_path.exists() and not force:
        old = json.loads(manifest_path.read_text(encoding="utf-8"))
        done = {item["id"]: item for item in old.get("segments", [])}

    def save() -> dict:
        ready = [done[s["id"]] for s in cfg["segments"] if s["id"] in done]
        manifest = {
            "title": cfg.get("title", project_dir.name),
            "language": language,
            "engine": "moss-tts-v1.5",
            "complete": len(ready) == len(cfg["segments"]),
            "total_audio_duration_s": round(sum(s["duration_s"] for s in ready), 3),
            "segments": ready,
        }
        write_json(manifest_path, manifest)
        return manifest

    todo = []
    for seg in cfg["segments"]:
        sid, lang, seed = seg["id"], seg.get("language", language), segment_seed(seg, cfg)
        spoken = spoken_text(seg["text"].strip(), glossary)
        sig = digest(f"moss-v1.5|{model_path.name}|{ref_sig}|{lang}|{seed}|{spoken}")
        wav, prev = audio_dir / f"{sid}.wav", done.get(sid)
        if prev and prev.get("sig") == sig and wav.exists():
            if prev["text"] != seg["text"].strip():
                prev["text"] = seg["text"].strip()
                prev.pop("words", None)
            continue
        done.pop(sid, None)
        todo.append((sid, seg["text"].strip(), spoken, lang, seed, sig, wav))
    manifest = save()

    notes = []
    if todo:
        with MossBackend(model_path, aux_cpu=aux_cpu, n_gpu_layers=n_gpu_layers, n_ctx=n_ctx) as backend:
            for idx, (sid, text, spoken, lang, seed, sig, wav) in enumerate(todo, start=1):
                print(f"[TTS] ({idx}/{len(todo)}) {sid} ({lang}, seed {seed})", flush=True)
                raw = wav.with_suffix(".raw.wav")
                try:
                    backend.synthesize(spoken, lang, ref_wav, seed, raw)
                    seconds = save_clip(raw, wav)
                finally:
                    raw.unlink(missing_ok=True)
                done[sid] = {
                    "id": sid, "file": f"audio/{wav.name}", "text": text, "spoken": spoken,
                    "language": lang, "seed": seed, "duration_s": seconds, "sig": sig,
                }
                manifest = save()
                note = pace_warning(sid, spoken, lang, seconds)
                if note:
                    notes.append(note)
    else:
        print("[TTS] Every segment is already up to date")

    keep = {f"{s['id']}.wav" for s in cfg["segments"]} | {"voice_ref.wav"}
    unused = sorted(p.name for p in audio_dir.glob("*.wav") if p.name not in keep)
    if unused:
        print(f"[TTS] No longer in script.json (safe to delete): {', '.join(unused)}")
    for note in notes:
        print(f"[TTS WARN] {note}")
    print(f"[TTS] {len(manifest['segments'])} segments, {manifest['total_audio_duration_s']:.2f}s -> {manifest_path}")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate MOSS-TTS v1.5 narration for a Manim video.")
    parser.add_argument("--project-dir", type=Path, required=True, help="folder with script.json")
    parser.add_argument("--model", type=Path, help="override GGUF backbone path")
    parser.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    parser.add_argument("--aux-cpu", dest="aux_cpu", action="store_true", default=None,
                        help="run audio embeds + codec on CPU (auto-enabled when free VRAM < 14.5 GB)")
    parser.add_argument("--no-aux-cpu", dest="aux_cpu", action="store_false",
                        help="keep audio embeds + codec on GPU (needs >= 16 GB VRAM)")
    parser.add_argument("--n-ctx", type=int, default=4096, help="libllama context size (default: 4096)")
    parser.add_argument("--force", action="store_true", help="redo all segments")
    parser.add_argument("--validate-only", action="store_true", help="check script.json and stop")
    args = parser.parse_args()

    project_dir = args.project_dir.expanduser().resolve()
    script = project_dir / "script.json"
    if not script.is_file():
        print(f"[SCRIPT ERROR] missing {script}", file=sys.stderr)
        return 1
    try:
        cfg = json.loads(script.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"[SCRIPT ERROR] script.json is not valid JSON: {exc}", file=sys.stderr)
        return 1

    errors, warnings = validate(cfg)
    for line in warnings:
        print(f"[SCRIPT WARN] {line}")
    for line in errors:
        print(f"[SCRIPT ERROR] {line}", file=sys.stderr)
    if errors:
        return 1
    if args.validate_only:
        print(f"[SCRIPT] OK: {len(cfg['segments'])} segments")
        return 0

    model_path = resolve_model(args.model)
    n_gpu_layers: int | None = 0 if args.device == "cpu" else None
    if args.device == "cpu":
        aux_cpu = True
    elif args.aux_cpu is not None:
        aux_cpu = args.aux_cpu
    else:
        vram = free_vram_mib()
        aux_cpu = vram is None or vram < 14500

    generate(cfg, project_dir, model_path, aux_cpu, n_gpu_layers, args.n_ctx, args.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())
