# quick-choices

Agent skill that formats multi-section proposals with alternative sub-options into a compact coordinate grid (`1a*`, `1b`, `2a*`, ...) and parses ultra-short replies (`ok`, `1b, 3: use Redis, 4-, 5?`).

See [SKILL.md](SKILL.md) for the complete specification and parsing rules.

## Installation

Copy or symlink this folder into your agent's skills directory (for example `~/.gemini/config/skills/quick-choices` or `~/.claude/skills/quick-choices`):

```bash
ln -s "$(pwd)/npi-skills/quick-choices" ~/.gemini/config/skills/quick-choices
```

## Add to `GEMINI.md` / `CLAUDE.md` (recommended)

Because skills are loaded on demand, agents may occasionally forget to apply the coordinate format when proposing options. Add a short rule to your global instructions (`~/.gemini/GEMINI.md` or `~/.claude/CLAUDE.md`) — or to a project-level `GEMINI.md` / `CLAUDE.md` — so it is always triggered consistently:

```markdown
## Quick Choices

Whenever you propose 2 or more sections/decisions with alternatives (or receive a shorthand reply like `ok`, `1b`, `2a+c`, `3-`, `4: custom`, `5?`, `| only`), load and follow the `quick-choices` skill.
```

That's enough to keep the always-loaded context minimal while making sure the full rules in `SKILL.md` are used whenever needed.
