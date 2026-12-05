---
id: T-0088
title: Review the editorial notes inside card texts, card by card
status: done
owner: builder
scope: docs
created: 2026-12-05
---

## Goal

Card popups show rules text, not data-set chatter. Before anything is removed, the user sees one list of every
`[Note …]`-style remark and every broken card name in the card texts players can meet, and decides per card.

## Context

- Audit 2026-12-05: ~13 `[Note: …]` remarks render in card popups, from AsyncTI4 data — e.g.
  `frontend/src/entities/data/units.ts:1016` ("not currently implemented by the bot"), `tech.ts:4997`
  ("Cost changed from 3 influence to 1 CC … with Dane's assent", unclosed bracket), `units.ts:9951`,
  `publicObjectives.ts:179` ("seperate", "HS"), `tech.ts:1595,1954,2072`, `units.ts:3631,3910,5110`,
  `breakthroughs.ts:110`, `publicObjectives.ts:123,795`, `secretObjectives.ts:67,75`; names
  `tech.ts:3319,3331` render as `???\_ERROR\_ERROR\_???`.
- Some notes are chatter; some describe a real rules change in AsyncTI4 (e.g. a changed cost). Removing those could
  hide a rule. User decision 2026-12-05: review card by card, user decides, cleanup after.
- Find where these texts come from: `frontend/src/entities/data/*.ts` vs `assets/data/**` and
  `scripts/sync_card_texts.py`. A fix must go to the source of truth, not a generated copy.
- Never state a TI4 rule from memory.

## Steps

1. For every occurrence (grep `\[Note` and `???` in `assets/data` and `frontend/src/entities/data`): card id, name,
   source (`base`/`pok`/`codex*`/`thunders_edge`/homebrew…), whether that source is enabled
   (`assets/enabled_sources.json`), whether the card is in PAX (`assets/config/pax.json`), the note text, and a
   class: `chatter` / `rules-change` / `clarification` / `typo-or-format`.
2. Write the table to `docs/plans/card-text-notes.md` (English) with a proposed action per row (drop / keep as rules
   text / move to a ruling / fix spelling). Note where the frontend copy is generated from.
3. Set `status: blocked` with the question "Approve the per-card actions in docs/plans/card-text-notes.md" —
   the cleanup itself is a follow-up ticket after the user's answer.

## Done when

- `docs/plans/card-text-notes.md` lists every occurrence with source, enabled flag, class and proposal.
- No card text changed yet.

## QA

```bash
uv run pytest -q tests/test_tickets.py
git status --short
```

## Out of scope

- Editing any card text, `assets/`, `src/`, `frontend/`.

## Result

Changed files:

- `docs/plans/card-text-notes.md` (new) — the per-card list: 120 occurrences (117 `[Note …]` + 3 broken
  names), 101 clarification / 9 chatter / 6 rules-change / 4 typo-or-format; 48 on enabled sources, 4 on
  PAX-only sources, 68 on disabled sources; 3 notes on cards selected into PAX. Every row has id, name,
  source, enabled flag, PAX flag, note text, class and proposed action.
- this ticket — `status` set to `blocked`.

QA:

- `uv run pytest -q tests/test_tickets.py` → `3 passed in 0.28s`.
- `git status --short` → from me only `?? docs/plans/card-text-notes.md` and `?? docs/tickets/T-0088-card-text-notes-review.md`.
  The other dirty paths belong to the parallel T-0076/T-0086 sessions and were not touched.

Skipped: none. No card text, asset, src, frontend or script file was changed.

Notable findings (details in the plan):

- The notes exist only in the frontend TS copies; `assets/data/**` has zero `[Note` hits.
- The two `???` tech names are broken in `assets/data/technologies/pok.json` too (placeholder `shortName` and
  image URLs), and a third broken name (`nekroagent` `tfTitle`) was not in the audit list.
- `tf-tcs` and `tf-yssarilinfantry` notes describe changes that are already in the asset text.
- 12 frontend card texts diverge from their assets beyond punctuation, independently of the notes.
- PAX is not note-free: `absol_spending`, `absol_emelpar`, `absol_luxarchtreatise` (selected) and `absol_sar`
  (PAX-only source) carry notes.

**Blocked question:** Approve the per-card actions in `docs/plans/card-text-notes.md`.

User answer 2026-12-05: popups take text from assets (extended sync + guard), notes dropped, list kept in docs; Nekro ERROR names are intentional codex 4 names. Follow-up: T-0089.
