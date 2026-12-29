# Look, motion and Manim gotchas

Read this before writing `scene.py`. The code is in `assets/explainer_kit.py`. The model to
follow is `examples/somma-dispari/scene.py`: one object, one shot, no cuts.

## Contents
1. The look
2. What makes a video look generated
3. One continuous shot
4. Kit reference
5. Reading the warnings
6. Manim gotchas

## 1. The look

Flat shapes in a few strong colours on a plain background, as in Oliver Byrne's 1847
colour edition of Euclid, where coloured shapes replace the letters in the proofs. The
shapes are the explanation; everything else stays quiet.

Choose `"theme"` in `script.json`:

| Theme | Background | Accents | Good for |
|---|---|---|---|
| `stampa` (default) | light paper | red, yellow, petrol blue, black | geometry, algorithms, most topics |
| `lavagna` | green school board | chalk red, yellow, pale blue, white | night, light, space, dark rooms |

If the subject has colours of its own (blood, copper, leaves, a map), use them:
`"theme": {"base": "stampa", "RED": "#A8322A"}`. The keys are `PAPER`, `INK`, `MUTED`,
`RED`, `YELLOW` and `BLUE`. In code: `PAPER`, `INK`, `MUTED`, `T_RED`, `T_YELLOW`, `T_BLUE`.

- **Colour has a job.** One colour, one meaning, from the first second to the last. If a
  colour does not distinguish anything, use `INK`.
- **Text is `INK`.** Yellow text on paper is unreadable. Tie a number to a shape by
  placing it on or next to the shape.
- **One typeface,** Jost, shipped with the skill. Hierarchy comes from size: the result
  can be 96, a formula 42. Below 28 it cannot be read on a phone.
- **Place things off centre.** The object takes about half the frame on one side, the
  numbers hang from one left edge on the other. Leave the empty space empty.

## 2. What makes a video look generated

Avoid these. They decorate without explaining, and they are what every automatic video has:

- navy, violet or magenta, neon accents, gradients, glows and halos;
- rounded cards, pills, badges, dot grids, progress bars;
- numbered chapter labels ("01 · INTUITION") and capitals for labels;
- a title slide, three cards for the recap, a closing banner;
- text that fades in while sliding up, repeated for every element.

## 3. One continuous shot

A video feels like blocks when each sentence builds a picture and then wipes it. Here the
picture is never wiped: **every new thing comes from something already on screen.**

| Instead of | Do |
|---|---|
| fading out A, fading in B | turn A into B: `Transform`, `ReplacementTransform` |
| bringing in a new object | grow it, copy it or split it from an existing one: `TransformFromCopy` |
| replacing a formula | keep the shared terms and change the rest: `rewrite(old, new)` |
| showing n = 4, then n = 5, then n = 10 | let one number run from 4 to 10: `ValueTracker` with `live()` |
| a new picture for the detail | go closer: `self.look_at(target, width=5)` |
| waiting for the next word | stretch the current movement up to it: `self.play_until(...)` |

Movement may cross sentence boundaries, and it should: a change that starts under the last
words of one sentence and ends under the next is what hides the seams. Leave a stop of a
second or so after the key idea, so that it can sink in.

Build the picture from a few parameters where you can. In the example, from the square
onwards everything on screen is computed from the number of frames, so growing from 5 to
100 and winding back to 1 are single animations.

## 4. Kit reference

```python
from explainer_kit import *

class MyVideo(NarratedScene):
    def story(self):                     # story(), not construct()
        square = Square(2, fill_color=T_RED, fill_opacity=1, stroke_width=0)
        self.until("quadrato")
        self.play(GrowFromCenter(square), run_time=0.8)
        self.play_until("raddoppia", square.animate.shift(LEFT * 3))
        self.until("raddoppia")
        self.play(square.animate.scale(np.sqrt(2)), run_time=1.0)
```

| Call | What it does |
|---|---|
| `self.until(phrase, lead=0.15, zoom=1.0)` | holds until just before the phrase; `zoom=1.05` moves in slowly meanwhile |
| `self.play_until(phrase, *anims)` | plays the animations stretched so they end as the phrase begins |
| `self.fit(0.8, before=phrase)` | `run_time` of 0.8 s, or less if the next phrase comes sooner; use it when cues are close |
| `self.time_to(phrase)` | seconds until the phrase, for `run_time` |
| `self.look_at(target, width)` | camera move, to play with other animations |
| `label(text, size, color, weight)` | text in the video's typeface |
| `rewrite(old, new)` | one text into another, keeping common glyphs |
| `live(build, parts=200)` | object redrawn on every frame by `build()` |

Cues are searched forwards from the last one used, so write them in the order of the voice.
For a repeated word, use a longer phrase ("il lato a destra"). Use the words as written in
`text`, not as in the pronunciation glossary. `self.pause` (0.28 s) is the breath between
segments; set `"pause_after"` on one segment for a longer one.

## 5. Reading the warnings

| Log line | Fix |
|---|---|
| `[CUE WARN] ... was spoken` | shorten the animations before that cue |
| `[CUE WARN] ... after the voice` | the end drags: trim it |
| `[LAYOUT WARN]` | text cut by the frame or on other text |
| `[LOOK WARN]` | a navy, violet or magenta colour, or the font is missing |
| `[QA FAIL] empty screen` | something was cleared: carry it over |
| `[QA FAIL] ... replaced all at once` | a cut: transform instead |
| `[QA FAIL] nothing moves` | stretch a movement with `play_until`, or trim the text |

If the subject really is violet, set `allow_violet = True` on the class.

## 6. Manim gotchas

1. **Rendering cache.** Manim ignores `add_sound()` after an animation taken from its
   cache, so the voice can vanish on a re-render with no error. The kit turns the cache
   off; leave it off.
2. **`always_redraw` with a changing number of parts** loses or duplicates some. Use
   `live()`.
3. **Trackers that follow other trackers** must be added to the scene before the objects
   drawn from them, or the drawing lags one frame.
4. **`set_opacity()` on an open curve** also fills it. Use `set_stroke(opacity=...)`.
5. **Removing a group** whose parts were animated one by one leaves them on screen. Remove
   the parts: `self.remove(*group)`.
6. **`Indicate`** recolours to yellow. Pass `color=None`.
7. **Colours after rendering.** Manim writes untagged BT.601 pixels. Deliver the file made
   by `master_video.sh`, which converts them.

Manim docs: <https://docs.manim.community/en/stable/>
