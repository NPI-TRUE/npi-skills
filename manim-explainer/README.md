<p align="center">
  <img src="assets/logo.png" alt="video-lesson-skill — One-Shot Narrated Explainers" width="760">
</p>

# video-lesson-skill (`manim-explainer`)

Agent skill for generating narrated **1080p60 educational explainer videos** as a single continuous shot, powered by **Manim Community** and local GPU **MOSS-TTS v1.5 (GGUF / openmoss)** with zero-shot voice cloning and `faster-whisper` word-level timing.

See [SKILL.md](SKILL.md) for the complete workflow used by the agent.

## Repository layout

```text
.
├── SKILL.md                          # Agent instructions & end-to-end workflow
├── requirements.txt                  # Python dependencies (manim, soundfile, faster-whisper, ...)
├── assets/
│   ├── explainer_kit.py              # NarratedScene, themes, word-cue synchronization
│   ├── fonts/                        # Bundled Jost font family
│   └── voices/default_it.wav         # Default Italian narrator reference voice
├── examples/somma-dispari/           # Complete reference script.json and scene.py
├── references/
│   ├── storytelling.md               # Scripting guidelines & script.json schema
│   └── visual_system_and_patterns.md # Visual grammar, themes, motion patterns
└── scripts/
    ├── build_runtime.sh              # Builds openmoss (moss-tts-server / moss-tts-cli) into runtime/
    ├── check_env.sh                  # Verifies Python, runtime, GGUF weights, GPU, ffmpeg, LaTeX
    ├── generate_tts.py               # MOSS-TTS v1.5 narration generator (incremental, -16 LUFS)
    ├── align_words.py                # Word-level timing & pronunciation check (faster-whisper)
    ├── check_video.py                # Audio/video QA & contact sheet generator
    └── master_video.sh               # BT.709 color mastering & H.264/AAC final encode
```

## Setup

### 1. Install as a skill

Clone `npi-skills` and symlink or copy `manim-explainer/` into your agent's skills directory (for example `~/.gemini/config/skills/manim-explainer` or `~/.agents/skills/manim-explainer`):

```bash
git clone git@github.com:NPI-TRUE/npi-skills.git
ln -s "$(pwd)/npi-skills/manim-explainer" ~/.gemini/config/skills/manim-explainer
```

### 2. Python environment

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
```

System tools required: `ffmpeg`, `ffprobe` (and LaTeX + `dvisvgm` if using `MathTex`).

### 3. Build the `openmoss` runtime (not tracked in git)

Compiled binaries are excluded from git (`runtime/`). Build `moss-tts-cli` and `moss-tts-server` natively for your CPU/GPU:

```bash
bash scripts/build_runtime.sh
```

Or pass `--cpu` / `--vulkan` if you don't have CUDA.

### 4. Weights & verification

The first run of `scripts/generate_tts.py` automatically downloads [`smcleod/MOSS-TTS-v1.5-GGUF`](https://huggingface.co/smcleod/MOSS-TTS-v1.5-GGUF) (~13.4 GB: Q8_0 backbone + `.extras.gguf` sidecar) into the standard Hugging Face cache. On 12 GB GPUs (e.g. RTX 5070), `--aux-cpu` is enabled automatically so all 36 backbone layers stay in VRAM.

Check that everything is ready:

```bash
bash scripts/check_env.sh
```

## Voices

- **Default:** `"voice": "default_it"` (or omitting `"voice"`) clones `assets/voices/default_it.wav` across every segment.
- **More presets:** drop any clean `.wav` into `assets/voices/<name>.wav` and set `"voice": "<name>"`.
- **Custom recording:** set `"voice_clone": { "ref_audio": "/path/to/voice.wav" }` in `script.json`.
