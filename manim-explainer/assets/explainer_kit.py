"""Shared kit for narrated Manim explainers made as one continuous shot.

Copy this file and the fonts/ folder next to scene.py, then:

    from explainer_kit import *

    class MyVideo(NarratedScene):
        def story(self):
            tile = Square(1, fill_color=INK, fill_opacity=1, stroke_width=0)
            self.until("quadratino")                      # wait for the spoken word
            self.play(GrowFromCenter(tile), run_time=0.8)
            self.play_until("cresce", tile.animate.shift(LEFT * 3))   # move until that word

The whole narration is laid on one timeline before the story starts, so animations may
run across sentence and segment boundaries. Log warnings: [CUE WARN] late cue,
[LAYOUT WARN] text cut or overlapping, [LOOK WARN] colour outside the visual identity.
timeline.json is written for scripts/check_video.py.
"""

from __future__ import annotations

import colorsys
import json
import re
from pathlib import Path

import manimpango
import numpy as np
from manim import *

ROOT = Path(__file__).resolve().parent

# Manim skips add_sound() after a cached animation, so narration goes missing on
# re-renders, and cached clips shift the clock. Rendering everything avoids both.
config.disable_caching = True


# ---------------------------------------------------------------------- appearance
THEMES = {
    # Flat primaries on plain paper, after Oliver Byrne's 1847 colour edition of Euclid:
    # the shapes carry the argument, colour replaces labels.
    "stampa": dict(PAPER="#E8EAE4", INK="#1B1B19", MUTED="#62655E",
                   RED="#C8321F", YELLOW="#EDB21A", BLUE="#0B6A8C"),
    # Chalk on a green school board. For dark rooms and glowing or night subjects.
    "lavagna": dict(PAPER="#20302A", INK="#EFEDE4", MUTED="#A9B5AB",
                    RED="#E9806E", YELLOW="#F0CE5E", BLUE="#8CC7CF"),
}


def _script() -> dict:
    path = ROOT / "script.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _load_theme() -> dict:
    chosen = _script().get("theme", "stampa")
    if isinstance(chosen, dict):  # custom colours over a base theme
        return {**THEMES[chosen.get("base", "stampa")], **{k: v for k, v in chosen.items() if k != "base"}}
    if chosen not in THEMES:
        raise ValueError(f"unknown theme {chosen!r}: use {', '.join(THEMES)} or a dictionary of colours")
    return THEMES[chosen]


THEME = _load_theme()
PAPER, INK, MUTED = THEME["PAPER"], THEME["INK"], THEME["MUTED"]
# Named after the theme so they do not replace Manim's own RED, YELLOW and BLUE.
T_RED, T_YELLOW, T_BLUE = THEME["RED"], THEME["YELLOW"], THEME["BLUE"]

for _font in sorted((ROOT / "fonts").glob("*.ttf")):
    manimpango.register_font(str(_font))
FONT = "Jost"
if FONT not in manimpango.list_fonts():
    print("[LOOK WARN] Jost not found: copy assets/fonts next to scene.py")


def label(text: str, size: float = 40, color: str = INK, weight=NORMAL, **kwargs) -> Text:
    return Text(text, font=FONT, font_size=size, color=color, weight=weight, **kwargs)


def rewrite(old: Mobject, new: Mobject, **kwargs) -> Animation:
    """Turn one text into another, keeping the glyphs they share on screen."""
    return TransformMatchingShapes(old, new, **kwargs)


def live(build, parts: int = 200) -> VGroup:
    """Object rebuilt on every frame by build(), for numbers and shapes that keep changing.

    Use it instead of always_redraw when the number of parts changes, because
    always_redraw morphs old parts into new ones and loses some of them. `parts` is the
    largest number of shapes or glyphs it will ever contain.
    """
    def refresh(mob):
        # Manim lists the parts to paint when an animation starts. Parts replaced or
        # added midway leave ghosts or land in the wrong layer, so refill fixed slots.
        mob.source = build()
        shown = mob.source.family_members_with_points()
        if len(shown) > parts:
            raise ValueError(f"live() needs {len(shown)} parts: pass parts={len(shown) * 2}")
        for slot, part in zip(mob.submobjects, shown):
            slot.set_points(part.points.copy()).match_style(part, family=False)
        for slot in mob.submobjects[len(shown):]:
            slot.clear_points()

    group = VGroup(*[VMobject() for _ in range(parts)])
    refresh(group)
    return group.add_updater(refresh)


# -------------------------------------------------------------------------- timing
def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def _estimated_words(text: str, duration: float) -> list[dict]:
    """Word times from text length, with room for punctuation. Used until
    align_words.py has measured the real ones."""
    items, clock = [], 0.0
    for m in re.finditer(r"(\w+)([^\w]*)", text.lower()):
        start = clock
        clock += len(m[1]) + 1
        items.append((m[1], start))
        clock += 7 if re.search(r"[.!?:]", m[2]) else 4 if re.search(r"[,;]", m[2]) else 0
    total = max(clock, 1.0)
    return [{"w": w, "start": s / total * duration} for w, s in items]


TEXT_TYPES = (Text, MarkupText, SingleStringMathTex, DecimalNumber)


def _text_blocks(mob: Mobject) -> list[Mobject]:
    mob = getattr(mob, "source", mob)  # what a live() object currently shows
    if isinstance(mob, TEXT_TYPES):
        return [mob]
    return [t for sub in mob.submobjects for t in _text_blocks(sub)]


def _visible(mob: Mobject) -> bool:
    return any(
        m.get_fill_opacity() > 0.05 or (m.get_stroke_width() > 0 and m.get_stroke_opacity() > 0.05)
        for m in mob.family_members_with_points()
    )


def _name(mob: Mobject) -> str:
    raw = getattr(mob, "original_text", None) or getattr(mob, "tex_string", None) or type(mob).__name__
    return repr(str(raw).strip()[:32])


class NarratedScene(MovingCameraScene):
    """Write story() instead of construct(). The voice runs underneath it, unbroken."""

    lead_in = 0.4        # silence before the first word
    pause = 0.28         # breath between segments; "pause_after" in script.json overrides it
    tail = 1.0           # time after the last word
    allow_violet = False  # True only if the subject itself is violet

    # ----------------------------------------------------------------------- set-up
    def setup(self) -> None:
        super().setup()
        self.camera.background_color = PAPER
        manifest = json.loads((ROOT / "audio" / "manifest.json").read_text(encoding="utf-8"))
        clips = {s["id"]: s for s in manifest["segments"]}
        script = _script().get("segments") or manifest["segments"]
        stale = [s["id"] for s in script if clips.get(s["id"], {}).get("text", "").strip() != s["text"].strip()]
        if stale:
            raise RuntimeError(f"audio is missing or older than script.json for {', '.join(stale)}: run generate_tts.py")

        self._segments: list[dict] = []
        self._spoken: list[dict] = []
        clock = self.lead_in
        for seg in script:
            clip = clips[seg["id"]]
            length = float(clip["duration_s"])
            self._segments.append({
                "id": seg["id"], "file": clip["file"],
                "start": round(clock, 3), "audio": length, "end": round(clock + length, 3),
            })
            for word in clip.get("words") or _estimated_words(clip["text"], length):
                self._spoken.append({"w": word["w"], "at": clock + word["start"]})
            clock += length + float(seg.get("pause_after", self.pause))
        self._voice_end = self._segments[-1]["end"]
        self._cursor = 0
        self._issues: set[str] = set()
        self._colours: set[str] = set()

    def construct(self) -> None:
        for seg in self._segments:
            self.add_sound(str(ROOT / seg["file"]), time_offset=seg["start"])
        self.story()
        left = self._voice_end + self.tail - self.now
        if left < self.tail - 4:
            self._warn("CUE", f"the story ends {self.tail - left:.1f}s after the voice")
        if left >= 1 / config.frame_rate:
            self.wait(left)
        (ROOT / "timeline.json").write_text(
            json.dumps({"total": round(self.now, 3), "segments": self._segments}, indent=2), encoding="utf-8",
        )
        print(f"[CHECK] {len(self._issues)} warning(s)")

    def story(self) -> None:
        raise NotImplementedError("write the video in story()")

    # ------------------------------------------------------------------------ voice
    @property
    def now(self) -> float:
        return self.renderer.time

    def _find(self, phrase: str) -> int:
        """Next time the phrase is spoken after the last cue used."""
        target, spoken = _words(phrase), [w["w"] for w in self._spoken]
        hits = [i for i in range(len(spoken) - len(target) + 1) if target and spoken[i:i + len(target)] == target]
        ahead = [i for i in hits if i >= self._cursor]
        if not ahead:
            why = "was already spoken: use cues in the order of the voice" if hits else "is not in the script"
            raise ValueError(f"cue {phrase!r} {why}")
        return ahead[0]

    def time_to(self, phrase: str) -> float:
        """Seconds from now until the phrase is spoken. Does not use up the cue."""
        return self._spoken[self._find(phrase)]["at"] - self.now

    def fit(self, seconds: float, before: str, shortest: float = 0.25) -> float:
        """run_time of `seconds`, or less if the phrase comes sooner."""
        return max(shortest, min(seconds, self.time_to(before) - 0.1))

    def until(self, phrase: str, lead: float = 0.15, zoom: float = 1.0) -> None:
        """Hold until just before the phrase. zoom=1.04 moves the camera in meanwhile."""
        index = self._find(phrase)
        gap = self._spoken[index]["at"] - lead - self.now
        self._cursor = index + 1
        if gap < -0.35:
            self._warn("CUE", f"{phrase!r} was spoken {-gap:.2f}s ago, shorten what comes before")
        elif gap >= 1 / config.frame_rate:
            if zoom != 1.0 and gap > 0.4:
                self.play(self.camera.frame.animate.scale(1 / zoom), run_time=gap, rate_func=linear)
            else:
                self.wait(gap)

    def play_until(self, phrase: str, *animations, lead: float = 0.15, shortest: float = 0.5, **kwargs) -> None:
        """Play the animations stretched so they end as the phrase begins."""
        self.play(*animations, run_time=max(shortest, self.time_to(phrase) - lead), **kwargs)

    def look_at(self, target, width: float | None = None):
        """Camera move to an object or point, to play together with other animations."""
        point = target.get_center() if isinstance(target, Mobject) else np.array(target, dtype=float)
        move = self.camera.frame.animate.move_to(point)
        return move.set(width=width) if width else move

    # ----------------------------------------------------------------------- checks
    def play(self, *args, **kwargs) -> None:
        super().play(*args, **kwargs)
        for _ in range(2):  # let live objects and linked trackers reach the final values
            self.update_mobjects(0)
        self.check_look()

    def _warn(self, kind: str, message: str) -> None:
        if message not in self._issues:  # the same problem is reported once
            self._issues.add(message)
            print(f"[{kind} WARN] {self.now:.1f}s: {message}")

    def check_look(self) -> None:
        """Runs after every animation: text cut or overlapping, colours off identity."""
        frame = self.camera.frame
        x0, x1 = frame.get_left()[0], frame.get_right()[0]
        y0, y1 = frame.get_bottom()[1], frame.get_top()[1]
        m = 0.035 * (x1 - x0)
        boxes = []
        for t in [t for mob in self.mobjects for t in _text_blocks(mob) if _visible(t)]:
            a0, a1, b0, b1 = t.get_left()[0], t.get_right()[0], t.get_bottom()[1], t.get_top()[1]
            if a1 <= x0 or a0 >= x1 or b1 <= y0 or b0 >= y1:
                continue  # left behind by the camera
            if a0 < x0 + m or a1 > x1 - m or b0 < y0 + m or b1 > y1 - m:
                self._warn("LAYOUT", f"{_name(t)} is cut or too close to the edge")
            boxes.append((t, a0, a1, b0, b1))
        for i, (t, a0, a1, b0, b1) in enumerate(boxes):
            for u, c0, c1, d0, d1 in boxes[i + 1:]:
                w, h = min(a1, c1) - max(a0, c0), min(b1, d1) - max(b0, d0)
                if w > 0 and h > 0 and w * h > 0.08 * min((a1 - a0) * (b1 - b0), (c1 - c0) * (d1 - d0)):
                    self._warn("LAYOUT", f"{_name(t)} overlaps {_name(u)}")
        if self.allow_violet:
            return
        seen = {PAPER.upper()} | {
            c.to_hex().upper() for mob in self.mobjects for p in mob.family_members_with_points()
            if isinstance(p, VMobject)
            for c in (p.get_fill_color(), p.get_stroke_color()) if c is not None
        }
        for code in seen - self._colours:
            self._colours.add(code)
            hue, sat, val = colorsys.rgb_to_hsv(*(int(code[i:i + 2], 16) / 255 for i in (1, 3, 5)))
            if 215 <= hue * 360 <= 330 and sat > 0.2 and val > 0.1:
                self._warn("LOOK", f"{code} is navy, violet or magenta: use the theme colours")
