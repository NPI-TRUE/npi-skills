---
name: manim-explainer
description: >-
  Generate narrated 1080p60 educational explainer videos, made as one continuous shot, using
  Manim Community and local GPU MOSS-TTS v1.5 (GGUF / openmoss) voice synthesis with
  zero-shot voice cloning. Use this skill whenever the user asks to create a Manim video, an
  animated mathematical/technical/conceptual explainer video, or a narrated animation on any
  topic, and when they ask to revise, fix or re-render a video made with it.
---

# Manim + MOSS-TTS v1.5 explainer videos

Make narrated 1080p60 explainers that feel like one shot: a single voice, and a picture that
keeps turning into the next one, landing on the words that name it. The voice is generated
first and the animation follows its real timing.

`<SKILL_DIR>` below is the folder that contains this file. `<VIDEO_DIR>` is the folder of
the video being made. `<PYTHON>` is the interpreter found in step 1.

| File | Use |
|---|---|
| `references/storytelling.md` | read before writing the script |
| `references/visual_system_and_patterns.md` | read before writing the scene |
| `examples/somma-dispari/` | a complete script and scene: the standard to match |
| `assets/explainer_kit.py`, `assets/fonts/` | copy into every video folder |
| `assets/voices/`, `runtime/` | default reference voice (`default_it.wav`) and `openmoss` CUDA binaries |
| `scripts/` | environment check, voice, word timing, video checks, mastering |

## Principles

- **One object, no chapters.** Never clear the screen to start a new part. What comes next
  grows out of what is already there. No title slides, chapter labels or recap cards.
- **Flat and sober.** The kit's themes set the colours and the typeface. No navy, violet,
  glows, gradients, cards or pills: they are what makes a video look machine-made.
- **One folder per video:** `<cwd>/<topic-slug>/` holds the script, scene, audio, renders
  and final MP4, so videos never overwrite each other. Reuse a folder only to revise that
  video.
- **Language:** follow the user's language unless they ask for another. MOSS-TTS v1.5
  supports 31 languages (including Italian, English, French, German, Spanish, Portuguese,
  Chinese, Cantonese, Japanese, Korean, Russian, Arabic, Dutch, Polish, Turkish, and more).
  Inline pauses like `[pause 0.8s]` are also supported directly in `text`.
- **Fix warnings, do not explain them away.** The scripts report silent segments, late
  cues, cut text, empty screens and still pictures because those are easy to miss in a log
  and obvious to a viewer.

## Step 1: Environment and folder

```bash
bash "<SKILL_DIR>/scripts/check_env.sh"
```

The last line gives `PYTHON=<path>`. It looks at `$MANIM_EXPLAINER_PYTHON`, `./.venv` and
`~/Documents/manim/.venv`. If it is empty, create an environment:

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r "<SKILL_DIR>/requirements.txt"
```

Do not upgrade an environment that already works without asking: it can break the
user's other projects. LaTeX is needed only for `MathTex`.

```bash
mkdir -p "<VIDEO_DIR>" && cp -r "<SKILL_DIR>/assets/explainer_kit.py" "<SKILL_DIR>/assets/fonts" "<VIDEO_DIR>/"
```

## Step 2: Script and storyboard

Read `references/storytelling.md`. Find the thread first, the one object that carries the
video from start to end, then write `<VIDEO_DIR>/script.json` around it. Unless the user asks
otherwise, aim for 60 to 120 seconds in 5 to 10 segments.

```json
{
  "title": "Topic title",
  "language": "Italian",
  "theme": "stampa",
  "thread": "One object: what it is at the start, what it becomes, how it ends",
  "voice": "default_it",
  "pronunciation": { "GPU": "gi pi u" },
  "segments": [
    {
      "id": "seg_01_hook",
      "text": "What the voice says.",
      "goal": "What the viewer understands",
      "visual": "What moves on screen",
      "handoff": "What stays on screen and what it is about to become",
      "cues": ["voice"]
    }
  ]
}
```

By default, `"voice": "default_it"` (or omitting `"voice"`) clones the bundled narrator
recording in `assets/voices/default_it.wav` across every segment so the timbre never shifts
(works cross-lingually too). To use a custom recording supplied by the user, replace
`"voice"` with:

```json
"voice_clone": { "ref_audio": "/path/to/voice.wav" }
```

Check the file (no GPU needed), then show the user the thread and a short table with voice
text, visual and handoff for each segment, and wait for their approval. Changing a line now is free; after
the voice and scene exist it is not. Skip the wait if they asked you to go straight to the
video.

```bash
"<PYTHON>" "<SKILL_DIR>/scripts/generate_tts.py" --project-dir "<VIDEO_DIR>" --validate-only
```

## Step 3: Voice

```bash
"<PYTHON>" "<SKILL_DIR>/scripts/generate_tts.py" --project-dir "<VIDEO_DIR>"
"<PYTHON>" "<SKILL_DIR>/scripts/align_words.py" --project-dir "<VIDEO_DIR>"
```

The first command regenerates only what changed and resumes after an interruption. The
second measures when each word is spoken and compares what it hears with the text. It
needs `faster-whisper`, which downloads a model the first time; if it is unavailable, go
on with estimated times and tell the user that sync is approximate.

- `[TTS WARN]` or `[ALIGN WARN]`: probably a truncated, repeated or mispronounced clip.
  Fix the wording or `pronunciation`, or set another `"seed"` on that segment, then rerun
  both commands. Digits heard in place of number words are harmless.
- If you cannot listen to audio yourself, say so and ask the user to check one clip.

## Step 4: Scene

Read `references/visual_system_and_patterns.md` and look at
`examples/somma-dispari/scene.py`, then write `<VIDEO_DIR>/scene.py`:

- start with `from explainer_kit import *`, subclass `NarratedScene` and write `story()`;
- drive it with `self.until("word")` and `self.play_until("word", ...)`. The voice is already
  running underneath as one track, so movements can cross from one sentence into the next;
- split `story()` into methods for readability only: each one starts from the objects the
  previous one left on screen;
- before adding a `FadeIn` or `FadeOut` of a whole picture, look for the transformation that
  could replace it.

## Step 5: Preview and checks

```bash
cd "<VIDEO_DIR>"
"<PYTHON>" -m manim -ql scene.py <SceneClass> 2>&1 | tee render.log
grep -E "WARN|CHECK" render.log
"<PYTHON>" "<SKILL_DIR>/scripts/check_video.py" --project-dir . \
  --video "media/videos/scene/480p15/<SceneClass>.mp4"
```

Continue when the log ends with `[CHECK] 0 warning(s)` and the check says `PASSED`. Then
open every `qa/sheet_*.jpg`, one frame every two seconds, and read them in order. Each frame
should follow from the one before. Look also for what the scripts cannot see: text over
lines, unreadable sizes, a drawing that is wrong or does not match the voice. Fix and repeat.

## Step 6: Final render and mastering

```bash
"<PYTHON>" -m manim -qh scene.py <SceneClass>
bash "<SKILL_DIR>/scripts/master_video.sh" \
  "media/videos/scene/1080p60/<SceneClass>.mp4" "<topic-slug>_1080p.mp4"
"<PYTHON>" "<SKILL_DIR>/scripts/check_video.py" --project-dir . --video "<topic-slug>_1080p.mp4"
```

Mastering is required: Manim's file has untagged BT.601 colours, and the script converts
them so the palette looks the same in every player. The last check runs on the file the
user will receive.

## Step 7: Deliver

Link the final MP4, `scene.py` and `script.json`. Say the duration, resolution and
structure in one or two lines, plus anything left open, such as approximate sync or clips
nobody has listened to. Mention `vlc --avcodec-hw=none <file>` only if the user reports
playback glitches.

## Revising a video

- **Wording:** edit `text`, rerun both commands of step 3, then steps 5 and 6.
- **Visuals only:** edit `scene.py`, then steps 5 and 6. The voice is not touched.
- **Older videos:** each keeps the kit it was made with, so leave that file alone. If its
  folder has no `explainer_kit.py`, render with `--disable_caching` or the voice can vanish.
