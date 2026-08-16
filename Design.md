# Design — Color, Theme, Typography

This covers the two surfaces that need visual design: the **human review interface**
(a minimal FastAPI-served page/API consumer for approving/flagging sections) and the
**rendered report document** itself. Both should read as clinical, regulatory, and
trustworthy — not like a consumer product. No decoration that isn't load-bearing.

## 1. Design principles

- **Legibility over personality.** A safety reviewer scanning generated text for
  correctness needs clean, high-contrast, unambiguous typography — not
  distinctiveness.
- **Status must be readable at a glance.** Serious vs. non-serious, approved vs.
  flagged vs. pending — these states are the whole point of the review UI and get
  the only real color in the system.
- **The report document mimics regulatory-document conventions** — closer to the
  sample PADER's plain, table-heavy, formal structure than to a marketing document.

## 2. Color palette

Base neutral palette (review UI chrome, backgrounds, body text):

| Token | Hex | Use |
|---|---|---|
| `--bg` | `#F7F7F5` | Page background |
| `--surface` | `#FFFFFF` | Cards, panels |
| `--border` | `#D8D6CE` | Hairlines, table borders |
| `--text-primary` | `#1F1F1D` | Body text, headings |
| `--text-secondary` | `#5C5B54` | Metadata, captions |
| `--text-muted` | `#8A897F` | Disabled/placeholder |

Semantic/status colors (used only where they carry meaning — never decoratively):

| Token | Hex | Meaning |
|---|---|---|
| `--status-approved` | `#0F6E56` (teal 600) | Section approved |
| `--status-flagged` | `#993C1D` (coral 600) | Section flagged / grounding failed |
| `--status-pending` | `#854F0B` (amber 700) | Awaiting human review |
| `--status-serious` | `#A32D2D` (red 600) | Serious case indicator in tables |
| `--status-nonserious` | `#5F5E5A` (gray 600) | Non-serious case indicator |
| `--accent` | `#185FA5` (blue 600) | Links, active states, primary actions |

Rules:
- Never use a semantic color decoratively — if it's teal, it means "approved."
- Every colored badge/pill pairs its background with text from the same family's
  800–900 stop for contrast, never plain black.
- Dark mode is optional for v0 (internal review tool); if added later, use the same
  hue relationships at inverted lightness — don't introduce new colors for it.

## 3. Typography

| Role | Font stack | Size | Weight |
|---|---|---|---|
| UI body | `-apple-system, "Segoe UI", "Inter", sans-serif` | 15px | 400 |
| UI headings | same stack | 20px / 16px (h1/h2) | 500 |
| Report document body | `"Georgia", "Times New Roman", serif` | 11pt | 400 |
| Report document headings | `-apple-system, "Segoe UI", sans-serif` | 14–18pt | 500/700 |
| Data/monospace (case IDs, field names) | `"SF Mono", "Consolas", monospace` | 13px | 400 |

Rationale: the **review UI** uses a plain system sans-serif — it's a working tool,
speed and clarity matter more than character. The **rendered report** uses a serif
body font because regulatory submission documents conventionally do (matches the
tone of the sample PADER output), with sans-serif reserved for headings and table
labels to keep those scannable.

- Two weights only in the UI: 400 regular, 500 medium. Never bold (700) in the
  review tool — it reads as urgency/error when it isn't.
- Line height 1.6 for body text, 1.3 for headings.
- Sentence case throughout — no ALL CAPS headers, no Title Case navigation labels.
- Tables (the bulk of both surfaces) use 13px, tabular-figures where available, so
  numeric columns align.

## 4. Layout & components (review UI)

- **Report run dashboard:** list of runs, each showing report type, status, section
  approval progress (`3/8 approved`), created date.
- **Section review card:** section title, generated text, a collapsible "evidence
  used" panel (raw `AnalysisResult` values, monospace), three actions: Approve /
  Flag (with required note field) / Regenerate.
- **Status badges:** small pill, 4px radius, colored per the semantic table above,
  label text in sentence case ("Pending review", not "PENDING").
- Spacing scale: 4 / 8 / 12 / 16 / 24 / 32px — no arbitrary values.
- Card corner radius: 8px. Buttons: 6px. No large rounding, no shadows beyond a
  single 1px border — this is a working tool, not a marketing surface.

## 5. Report document formatting

- Follows the section order and general shape of the sample PADER
  (`PADER-FDA-Y0AHP...md`): title page, TOC, numbered sections, tables for
  tabulated data, plain paragraph prose for narrative sections.
- Tables: header row bold, 0.5pt borders, right-aligned numeric columns.
- No color in the rendered report itself (it's a document meant to print/submit) —
  seriousness and status are conveyed via labeled columns, not cell shading.
- Every section that references "no data supplied" (e.g. History of Actions) states
  this plainly as body text, not as a colored warning box — the document is meant to
  be printed and doesn't rely on color to carry information.
