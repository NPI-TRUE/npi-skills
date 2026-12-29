# Planning the explanation

Read this before writing `script.json`.

## Start from the thread, not from the chapters

Before any sentence, find **one object that can carry the whole video** and write it in
`"thread"`: what it is at the start, what it becomes, how it ends. If the plan is a list of
topics ("introduction, formula, example, recap"), the video will come out as separate
blocks whatever the animation does.

| Topic | Object | What happens to it |
|---|---|---|
| Sum of odd numbers | one tile | rows → folded square → 100 × 100 → back to one tile |
| Derivative | two points on a curve | one slides towards the other, the line between them settles into the tangent |
| Binary search | a row of 16 bars | half of it leaves at each question, the camera closes in on what is left |
| Entropy | a box of particles | order loosens, the count of arrangements grows beside it |
| TCP | one packet | travels, gets lost, is sent again; then there are hundreds |

Good threads end where they began, or with the first picture seen in a new way.

## Hand over at every segment

For each segment write a `handoff`: **what stays on screen and what it is about to become.**
"Everything disappears" is not a handoff. If you cannot write one, change the order or the
picture. Some rules help:

- **One new idea per segment**, 15 to 45 words.
- **Example before definition**: show 1 + 3 = 4 before the general sum.
- **Do not write what the voice says.** On screen go numbers, a formula, a few words.
- **Keep what is known in place.** If the formula grows, its old part does not move.
- **Recap by showing**, for example by winding the process back, not with a list.

## Write one speech, not separate clips

The segments are technical units: the listener should not hear them. Read the texts one
after the other as a single speech.

- Start from what was just seen: "E il prossimo?", "Così il quadrato può crescere".
- Avoid announcements: "in this video", "let us move on to", "in conclusion".
- Open with the thing itself or a question, in the first five words.
- Vary the length. A two-word sentence after a long one gives a breath.
- Write symbols as words ("effe di x", "enne al quadrato").
- If the voice gets an acronym or a foreign word wrong, leave the normal spelling in `text`
  and add its sound to `pronunciation`.

## script.json fields

| Field | Needed | Meaning |
|---|---|---|
| `title`, `language` | yes | language is one of the 31 supported by MOSS-TTS v1.5 (e.g. `Italian`, `English`) |
| `theme` | no | `stampa` (default), `lavagna`, or a dictionary of colours |
| `thread` | yes, for planning | the object that carries the video, start to end |
| `voice` or `voice_clone` | no | defaults to bundled `default_it`; see SKILL.md, step 2 |
| `pronunciation` | no | `{"GPU": "gi pi u"}`, whole words, case-sensitive |
| `segments[].id` | yes | unique; letters, digits, `_` and `-` |
| `segments[].text` | yes | what is said |
| `segments[].goal` | yes, for planning | what the viewer understands after it |
| `segments[].visual` | yes, for planning | what moves |
| `segments[].handoff` | yes, for planning | what stays and what it becomes |
| `segments[].cues` | no | words that trigger a movement; checked against `text` |
| `segments[].pause_after` | no | seconds of silence after it (default 0.28) |
| `segments[].seed` | no | change it to get another take of this clip |
