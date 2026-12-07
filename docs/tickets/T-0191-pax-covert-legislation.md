---
id: T-0191
title: PAX Covert Legislation - official hidden draw plus the Emergency Session clause
status: open
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

In a PAX game Covert Legislation works like the official card: the speaker draws a hidden agenda and the table
votes on its outcomes. If the hidden card is an Emergency Session, it goes to the common play area as usual and
the speaker draws the next card, still hidden. No agenda phase can stall on Covert Legislation any more, and
Emergency Sessions skipped by Pax Magnifica "Against" stay in the common play area for the next agenda phase.

## Context

- Rulings report 2026-12-07 (in this ticket's history; summary here). The PAX card `absol_covert`
  (`assets/data/agendas/absol.json:121-127`) is the official `covert` (`assets/data/agendas/pok.json:45-53`) plus
  one sentence: "If it is Emergency Session, it is played as normal and the speaker draws the next card."
  `assets/config/pax.json:393` has `"inherit_official": {}`, so `covert_legislation_active` is false under PAX
  (`src/core/agenda_phase.py:125-127`, `:1231`), the card is classified `manual` with no outcomes, everyone
  abstains and the speaker's tiebreak has no legal move (fuzz seeds mixed 11, combat 14, mixed 33/35).
- Official rulings that carry over unchanged (`[A]`): `docs/rules_tirules/C_agendas.md:89-93`,
  `C_action_cards.md:47,54,98,273`, `F_naalu.md:85`, `F_xxcha.md:68`. They come with the `covert` id once
  `inherit_official` lists the card (`src/core/variants.py:16-18`, `:179-211`).
- Emergency Session engine: `agenda_phase.py` `emergency_session`, `_place_emergency_session` (`:195-209`),
  `_open_top_agenda` (`:1197-1245`), Executive Order discard (`:1220-1226`, R51 §51.11, T-0126).
- Orchestrator decisions (`[C]`, the card text and existing engine rules decide; no user question needed):
  1. The replacement card is hidden too (the card's first sentence is the standing rule of the draw).
  2. Another Emergency Session as the replacement repeats the clause (loop), like the main reveal loop.
  3. Under an Executive Order session an Emergency Session found by the hidden draw is discarded, the same rule
     as any Emergency Session Executive Order draws (T-0126); then the speaker draws again.
  4. Bottom draw: `pok.json:51` says that when Covert is drawn from the bottom (Keleres Executive Order) the
     hidden agenda is also from the bottom; the code ignores it today (`agenda_phase.py:1232`). Apply `bottom`
     to the hidden draw and to every replacement draw. This is an official-game fix as well.
  5. Veto after a hidden Emergency Session was placed: the Emergency Session is already played and stays.
- Absol FAQ `[A]`: `docs/rules_pax/SOURCE_absol_faq.md:170-173` - Emergency Sessions skipped by Pax Magnifica
  "Against" remain in the common play area and are resolved in the next agenda phase. Today
  `_discard_emergency_sessions` runs from `_complete_agenda_phase` and the marker is `Duration.PHASE`, so they are
  lost. Fix in the same file.
- Tests that pin the old inert state and must be inverted: `tests/test_pax_gate_notes_relics_agendas.py:260-276`,
  `tests/test_pax_catalogue_guard.py:376-381`.

## Steps

1. `assets/config/pax.json`: `inherit_official.agendas = ["absol_covert"]`.
2. `src/core/agenda_phase.py`: in the hidden-draw branch, an Emergency Session drawn as the hidden card is placed
   (or discarded under Executive Order) and the speaker draws again, hidden, in a loop; honour `bottom` for the
   hidden draw and every replacement. The delta is read from the data (the card's PAX text / variant source),
   never `if card == "absol_covert"` beyond the existing `COVERT_LEGISLATION` id check.
3. Pax Magnifica "Against" skip: skipped Emergency Sessions stay in the common play area into the next agenda
   phase and grant their agenda there; the marker survives the phase end; discard only after its agenda resolved.
4. Docs: `docs/rules/R51.md` (§51.1 Covert line: bottom draw; §51.11: PAX Covert delta and the "stay" rule),
   `docs/rules/R67.md:613-615` (Covert leaves the interim state), `docs/rules_pax/R_absol_rules.md` (a Covert
   Legislation entry with classes and `src` lines, README format; remove the "none open" claim if wrong).
5. Tests: official bottom-draw hidden agenda; PAX Covert vote on the hidden card's outcomes through the API
   (`tests/test_flows_agenda.py` or `tests/factions/test_flows_absol.py`); hidden Emergency Session placed and
   the next card hidden; chain of two; Executive Order case; Veto keeps the placed session; Pax Magnifica skip
   keeps the session for the next phase. Invert the two pinned tests. Activity feed for the placed session.
6. Replay `uv run python -m tests.engine.fuzz --content pax --replay <seed> --scenario <s>` for mixed 11, 33, 35
   and combat 14 - all OK; add 11 and 14 to `tests/engine/fuzz_seeds.json` with `"content": "pax"`.

## Done when

- The four seeds replay OK; new and inverted tests green; official games unchanged except the bottom-draw fix.

## QA

```bash
uv run pytest -q tests/test_pax_gate_notes_relics_agendas.py tests/test_pax_catalogue_guard.py tests/test_flows_agenda.py tests/factions/test_flows_absol.py tests/rulings_general/test_rulings_agendas_voting.py tests/test_pax_agendas_4.py tests/test_activity.py tests/engine/test_fuzz_games.py
uv run ruff check src/core/agenda_phase.py
uv run mypy src/core/agenda_phase.py
uv run python -m src.audit.pax_coverage --write
```

## Out of scope

- Other "nothing manual" cards, `frontend/**` (the Emergency Session row in `AgendaHistory.tsx` is phase 5).
