---
id: T-0078
title: PAX coverage report and per-card coded status
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

The user and the agents can see at a glance which PAX cards already work and which do not, and the game can
mark a PAX card that is not coded yet so nobody plays it believing it is automated.

## Context

- Rules: `docs/rules/R67.md` §67.8 (definition of a finished card).
- Existing report pattern: `src/audit/hook_coverage.py --write` and `src/audit/timing_catalog.py --write`
  (regenerated files, never edited by hand).
- Depends on T-0075 (`assets/config/pax.json`) and T-0077 (`inherit_official` flag). Read both `## Result`.
- Change classes from the plan (`docs/plans/pax-dodatek-plan.md` chapter 1 table): numbers only / official text
  plus a condition or effect / partly changed / mostly new / no official counterpart. Compute them from the text
  diff of `assets/data` official vs PAX entry; the split is approximate, say so in the report header.

## Steps

1. `src/audit/pax_coverage.py` (new) — for every card in `pax.json`: category, chosen source, change class,
   status: `coded` (a PAX hook/effect exists), `inherits-official` (flag set, no delta yet), `text-only`
   (nothing coded), `official` (choice O). `--write` writes `docs/PAX_COVERAGE.md`, sorted by stage P3-P7.
2. Per-card status into the web-data document (one field per PAX component, e.g. `pax_status`), so the
   frontend (T-0080) can show a "not automated yet" marker. Only in PAX games.
3. `tests/test_pax_coverage.py` — report generation is deterministic; a card with a fake PAX hook counts as
   `coded`; the 12 numbers-only cards are listed as such; an official game has no `pax_status` field.

## Done when

- `uv run python -m src.audit.pax_coverage --write` produces `docs/PAX_COVERAGE.md` with all ~224 items plus relics.
- The report names the numbers-only cards (input for the next ticket).
- Tests pass.

## QA

```bash
uv run python -m src.audit.pax_coverage --write
uv run pytest -q tests/test_pax_coverage.py tests/test_pax_content_set.py
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Coding cards, frontend rendering of the marker (T-0080), `docs/rules/*`.

## Result

**Status: review.** `docs/PAX_COVERAGE.md` is generated from `assets/config/pax.json` and the raw
`assets/data` entries: 251 unique cards (224 + 27 relics), sorted P3-P7, each with category,
source, official counterpart, change class and status. `/variant-data` now adds `pax_status` to
every variant entry in a PAX game and none in an official game.

Changed files:
- `src/audit/pax_coverage.py` (new): text-diff change classes (digits masked), stage/category
  grouping, status per card, `--write`, deterministic (no date).
- `docs/PAX_COVERAGE.md` (generated).
- `src/core/variants.py`: `pax_component_status` + the four status constants (one implementation
  for the report and the API); a `faction_notes` own-id card is keyed by its own id.
- `src/api/pax_status.py` (new): `annotate_variant_payload` adds `pax_status` to every variant
  entry; official registries are returned unchanged.
- `src/api/routers/game.py`: `/variant-data` uses the annotated payload.
- `tests/test_pax_coverage.py` (new): determinism, all manifest ids present, 224 + 27 rows, the
  12 numbers-only cards, Political Secret in P7, fake PAX hook -> `coded`, inherit-without-delta
  -> `inherits-official`, the 7 official relics, payload statuses in PAX and none in official.

Numbers-only cards (12; plan chapter 1): the 11 public objectives `bsp_amass_wealth`,
`bsp_ancient_monuments`, `bsp_centralize_trade`, `bsp_galvanize`, `bsp_golden_age`, `bsp_lead`,
`bsp_manipulate_law`, `bsp_monument`, `bsp_sway_council`, `bsp_trade_routes`,
`bsp_vast_reserves`, plus the 12th - **`bsp_ers` (E-Res Siphons, technology: "gain 3 trade goods"
vs "gain 4")**. No unit qualifies: no unit's card text is identical after masking. The report
header records this.

Report summary today: status `coded` 0, `inherits-official` 0, `text-only` 244, `official` 7;
non-relic change classes 12 numbers / 74 official+addition / 84 partly changed / 47 mostly new /
7 no counterpart (plan's approximate 12 / 74 / 77 / 54 / 7); 1 Absol relic is an identical
reprint (`absol_obsidian`).

QA (all run in this session):
- `uv run python -m src.audit.pax_coverage --write` - wrote the report.
- `uv run pytest -q tests/test_pax_coverage.py tests/test_pax_content_set.py` - **28 passed**.
- `uv run pytest -q tests/test_variants.py tests/test_relic_forge.py tests/test_pax_alliance.py
  tests/test_pax_errata_inherit.py` - **54 passed** (extra, `pax_status` in the payload).
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` - **6446 passed,
  112 skipped** in 73.9 s.
- `uv run ruff check src tests` - clean; `uv run mypy src tests` - clean.

Skipped: `tests/engine` (not touched); frontend QA (no frontend change; T-0080 already reads
the optional field); reviewer (orchestrator runs it).

Open questions: none. `inherits-official` is 0 by design - T-0077's guard forbids a flagged card
without a delta; the status exists for the report and for a future gap.

