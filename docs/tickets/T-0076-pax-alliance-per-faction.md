---
id: T-0076
title: PAX Alliance note follows its owner's faction
status: open
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game each player's Alliance promissory note shows the Black Spectrum version written for that
player's faction (10 factions have one); every other faction keeps the official Alliance. Today all ten collapse
into the first one ("Arborec Alliance") for every colour. An official game is unchanged.

## Context

- Rules: `docs/rules/R67.md` §67.6.
- Bug facts: `assets/data/promissory_notes/black_spectrum.json:159-249` (all ten use
  `homebrewReplacesID: "<color>_an"`), official template `assets/data/promissory_notes/color.json:37-43`,
  `src/core/variants.py:278-289` (one errata per target key, first wins), `src/core/variants.py:375`
  (`setdefault`).
- Depends on T-0075 (content set `pax-1.0` exists). Read its `## Result` first.
- Effects: a BSP Alliance text may differ from the official one. This ticket resolves the text and identity only;
  the official Alliance effect must keep working for factions without a BSP version. For the ten with a BSP
  version, behave like other replaced cards until T-0077 / P5 code them, and say so in `## Result`.

## Steps

1. `src/core/variants.py` (or the promissory lookup it feeds) — resolve the Alliance errata by the note owner's
   faction, not by the colour key alone.
2. Wherever the web-data / card text for a promissory note is produced — use the owner-aware lookup.
3. `tests/test_pax_content_set.py` or a new `tests/test_pax_alliance.py`: in PAX, Letnev's and Sol's Alliance
   texts differ and match their BSP entries; a faction without a BSP version keeps the official text and effect;
   in an official game all Alliance notes are official.

## Done when

- The three test cases pass; no colour shares another faction's Alliance text.
- The official Alliance flow scenarios in `tests/factions/` stay green.

## QA

```bash
uv run pytest -q tests/test_pax_alliance.py tests/test_pax_content_set.py tests/test_variants.py
uv run pytest -q -n auto --dist worksteal tests/factions
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Coding the BSP Alliance effects (P5).
- Frontend, other promissory notes, `docs/rules/*`.
