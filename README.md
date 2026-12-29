# npi-skills

Collection of reusable AI agent skills.

## Included Skills

| Skill | Folder | Description |
| :--- | :--- | :--- |
| **`quick-choices`** | [`quick-choices/`](quick-choices/SKILL.md) | Formats multi-section proposals into a compact coordinate grid (`1a*`, `1b`, `2a*`, ...) and parses ultra-short replies (`ok`, `1b, 3: Redis, 4-, 5?`). |
| **`manim-explainer`** | [`manim-explainer/`](manim-explainer/SKILL.md) | Generates narrated 1080p60 educational explainer videos as one continuous shot using Manim Community and local GPU MOSS-TTS v1.5 (GGUF / `openmoss`) with zero-shot voice cloning. |

## Repository Structure

```text
.
├── quick-choices/
│   ├── README.md
│   └── SKILL.md
└── manim-explainer/
    ├── SKILL.md
    ├── README.md
    ├── requirements.txt
    ├── assets/
    ├── examples/
    ├── references/
    └── scripts/
```

## Installation

Clone the repository and copy or symlink the skills you want into your agent's skills directory (for example `~/.gemini/config/skills/` or `~/.agents/skills/`):

```bash
git clone git@github.com:NPI-TRUE/npi-skills.git
ln -s "$(pwd)/npi-skills/quick-choices" ~/.gemini/config/skills/quick-choices
ln -s "$(pwd)/npi-skills/manim-explainer" ~/.gemini/config/skills/manim-explainer
```

For `quick-choices`, see [`quick-choices/README.md`](quick-choices/README.md) for the recommended snippet to add to `GEMINI.md` or `CLAUDE.md`.

For `manim-explainer`, see [`manim-explainer/README.md`](manim-explainer/README.md) for Python environment setup and building the local `openmoss` runtime (`runtime/` binaries are excluded from git).
