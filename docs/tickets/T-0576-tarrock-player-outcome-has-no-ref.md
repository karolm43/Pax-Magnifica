---
id: T-0576
title: Tarrock prediction offer on an Elect Player agenda no longer crashes (no option ref for a player)
status: done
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

## Result

Changed files:
- `src/core/hooks/planets_legendary.py`: `_tarrock_inputs` player outcome now passes `ref=None`; planet branch and `None` fallback unchanged.
- `tests/test_legendary_planets.py`: added `test_tarrock_player_outcome_has_no_ref` (Elect Player outcomes -> no `meta.ref`) and `test_tarrock_planet_outcome_keeps_planet_ref` (planet refs preserved).

QA (run in this session):
- `uv run pytest -q tests/test_legendary_planets.py` -> `61 passed in 1.71s`
- `uv run ruff check src/core/hooks/planets_legendary.py tests/test_legendary_planets.py` -> `No issues found`
- `uv run mypy src/core/hooks/planets_legendary.py tests/test_legendary_planets.py` -> 3 errors, all pre-existing untouched lines in the test file: L706 `bind_grid_provider(lambda: None)` arg-type/return-value, L947 `_tarrock_return_offer` missing return annotation. No errors on changed lines.
- `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_agenda_seed60.json` -> `OK  seed=60 agenda players=5 round=8 steps=1404 630.3s`, `1 games, 1404 steps, 0 failed`; no `Unknown option ref kind 'player'`. Process exit code 1 is from the replay's unrelated rejected-candidate report (`seed 60/agenda: round 1 AGENDA: action_card_play hack ... Choose two different players`), not the old crash.

### Anti-vacuity

- Temporarily reverted `src/core/hooks/planets_legendary.py` to `("player", outcome)` and ran `uv run pytest -q tests/test_legendary_planets.py -k "tarrock_player_outcome or tarrock_planet_outcome"`:
  - `test_tarrock_player_outcome_has_no_ref` FAILED at `tests\test_legendary_planets.py:1021` -> `src\core\offer_inputs.py:57: in with_ref` `ValueError: Unknown option ref kind 'player'.`
  - `test_tarrock_planet_outcome_keeps_planet_ref` passed (guards the preserved planet branch).
- Restored the fix and reran the full test file: `61 passed in 1.71s` (also both new tests green).

Backend restart: not needed for pure rule/offer-input change, but the running backend keeps old code in memory until restarted; restart is required to pick up the fix in a live game.
