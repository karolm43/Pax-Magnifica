---
id: T-0576
title: Tarrock prediction offer on an Elect Player agenda no longer crashes (no option ref for a player)
status: open
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

In a PAX game, when an agenda whose outcomes are players (e.g. "Elect Player") is revealed and someone controls
Tarrock, the Tarrock prediction offer opens normally and lists the players. Today the agenda round stops with
`ValueError: Unknown option ref kind 'player'`, which also blocks the T-0257 night run (fuzz replay
`fuzz_reports/pax/fuzz_agenda_seed60.json`).

## Context

- Found by the block 82 replays (handoff `docs/handoff/ACTIVE.md`, "Do zrobienia" 1); introduced by T-0552 (`2d23a8e5`).
- `src/core/hooks/planets_legendary.py:1290-1310` `_tarrock_inputs`: option `ref=("player", outcome)` when the outcome
  is a player id (`:1302`).
- `src/core/offer_inputs.py:44-59`: `REF_KINDS` has no `"player"`; `with_ref` raises `ValueError` for unknown kinds.
  The UI ref resolver (named `optionRefs.ts` in that comment; grep `ref.kind` under `frontend/src/domains/offers/`) only
  knows card/component kinds; a player is not a component
  with card text, and the option label (`_tarrock_outcome_label`) already names the player.
- Decision (director): do NOT add `"player"` to `REF_KINDS`; player outcomes carry no ref. Planet outcomes keep
  `("planet", id)`.
- No rules change: Tarrock's text and timing stay as in `docs/rules/R67.md` / T-0552.

## Steps

1. `src/core/hooks/planets_legendary.py:1301-1305` - player outcome -> `ref=None`; keep the planet branch and the
   `None` fallback.
2. `tests/test_legendary_planets.py` - new test: PAX state with an Elect Player agenda in `state.agenda` (outcomes =
   player ids) and a Tarrock holder; `_tarrock_inputs(...)` builds without error, every player option has no
   `meta.ref`; a second case with planet outcomes still has `meta.ref == {"kind": "planet", "id": <planet>}`.

## Done when

- The new test is red on HEAD (`ValueError`) and green after (Anti-vacuity in `## Result`).
- `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_agenda_seed60.json` gets past the old
  crash (if the file is missing on this machine, say so in `## Result`).

## QA

```bash
uv run pytest -q tests/test_legendary_planets.py
uv run ruff check src/core/hooks/planets_legendary.py tests/test_legendary_planets.py
uv run mypy src/core/hooks/planets_legendary.py tests/test_legendary_planets.py
uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_agenda_seed60.json
```

## Out of scope

- `REF_KINDS`, the frontend ref resolver, any other legendary planet, the T-0257 run itself.
