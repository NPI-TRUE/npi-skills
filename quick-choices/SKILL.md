---
name: quick-choices
description: >-
  Formats multi-section proposals with alternative sub-options into a compact
  coordinate grid (e.g., 1a*, 1b, 2a*, 2b) and parses ultra-short user replies
  to pick defaults, overrides, skips, custom values, or clarifications in a
  single line (e.g., "ok", "1b, 3: use Redis, 4-, 5?"). Use this skill whenever
  presenting 2 or more sections/decisions with alternatives to choose from
  before implementing or proceeding, and whenever the user replies using this
  coordinate shorthand. Do not use it for purely informational lists,
  summaries, or single yes/no questions.
---

# Quick Choices

Cuts friction in multi-section decisions using compact coordinate IDs, a single
explicit default per section, and an immediate-execution contract.

## 1. When to Activate

- **Outbound (proposal)**: whenever you are about to propose **2 or more
  sections/decisions** that require the user to choose among alternatives
  (architecture, stack, implementation plan, configuration, trade-offs with
  sub-options).
- **Inbound (reply)**: whenever the user replies with `ok`, coordinate tokens
  such as `1b`, `2a+c`, `3-`, `4: text`, `5?`, `all-`, or `| only`, or a mix of
  tokens and natural language.
- **When NOT to use**: purely descriptive lists with no decision required,
  theoretical explanations, or a single yes/no question.

---

## 2. Proposal Format

1. Number sections sequentially (`1`, `2`, `3`, ...).
2. Identify each sub-option with `<number><lowercase letter>` (`1a`, `1b`,
   `1c`, ...).
3. Mark **exactly one** default per section by appending `*` immediately after
   its ID (`1a*`).
4. If a section allows multiple selections, add `(multi)` to the section title.
5. Keep alternatives compact:
   - If short, put **one line per section** with options separated by `|`.
   - If brief trade-offs are helpful, use one-line nested bullets.
6. Always end the proposal with this single-line legend:

```markdown
*(Quick reply: `ok` = all `*` | omitted = `*` | `-` skip | `:` custom | `?` explain | `+` multi | `| only` listed only)*
```

### Example (compact format)

```markdown
- **1. Auth**: `1a*` Stateless JWT | `1b` Session cookie | `1c` OAuth2
- **2. Database**: `2a*` Postgres | `2b` SQLite | `2c` DuckDB
- **3. Extras (multi)**: `3a*` Rate limiting | `3b` Audit log | `3c` Metrics
- **4. Tests**: `4a*` Unit + integration | `4b` Unit only
- **5. Docs**: `5a*` Update README | `5b` OpenAPI spec

*(Quick reply: `ok` = all `*` | omitted = `*` | `-` skip | `:` custom | `?` explain | `+` multi | `| only` listed only)*
```

---

## 3. Reply Parsing Rules

Parse tokens separated by `,` or `;` (case-insensitive for IDs; for `:` custom
overrides, read text up to the next valid section-ID token or end of line):

| Syntax | Meaning |
| :--- | :--- |
| `ok` / `go` / `all` / `*` | Accept all `*` defaults across every section. |
| `1b` / `1B` | Select option `b` for section `1`. |
| `1a+c` or `1a+1c` | Select multiple options (valid for `(multi)` sections). |
| `1-` or `1x` | Skip / exclude section `1`. |
| `3: <text>` | Use custom specification `<text>` instead of section `3`'s preset options. |
| `4?` | Explain section `4` in more detail (pros/cons, impact) **before** executing dependent work. |
| Leading `all-` or trailing `| only` | Invert the default rule for this reply: skip every section not explicitly listed. |
| Omitted section | Automatically use its `*` default (unless `all-` or `| only` is present). |

Valid examples:
- `ok` -> all `*` defaults
- `1b, 3a+c, 5-` -> override `1`, multi-select `3`, skip `5`, defaults for `2` and `4`
- `2: SQLite with WAL, 4b, rest ok` -> custom `2`, `4b`, defaults for the rest
- `1b, 3b | only` -> only `1b` and `3b`, skip `2`, `4`, `5`
- `2b, 4?` -> lock `2b` and defaults for the others, but clarify `4` before acting

---

## 4. Resolution, Echo, and Execution

1. **One-line echo (always)**: before starting work, output a compact summary
   covering every resolved section:
   `Choices: 1b, 2a*, 3: Redis, 4-skip, 5a*`
2. **Immediate execution**: if every token resolves cleanly with no `?`,
   ambiguity, or conflict, **proceed immediately** without asking for a second
   confirmation.
3. **Exception handling (never reprint the full menu)**:
   - **`?` present**: keep all resolved choices locked, answer **only** the
     questioned section (preserving its **original section number**), and ask
     only for that decision.
   - **Invalid ID** (e.g., `2d` when only `2a..2c` exist): flag only section `2`
     and ask which option to use, keeping all other selections locked.
   - **Ambiguous custom text or option conflict** (e.g., `1b` incompatible with
     `2a*`): state the issue in 1-2 lines and ask **only** about the affected
     section(s).
4. **Numbering stability**: across follow-up turns for the same plan, never
   renumber previously proposed sections.

---

## 5. Pre-Send Checks

- **Before sending a proposal**: verify every section has unique IDs, exactly
  one `*` default, and the single-line legend at the end.
- **After parsing a reply**: verify every section from the latest proposal
  appears in the `Choices: ...` echo line (selected, `*`, custom, or `-skip`).
