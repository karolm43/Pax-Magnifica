---
id: T-0191
title: PAX Covert Legislation - official hidden draw plus the Emergency Session clause
status: done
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

## Result

Status: review. Decisions 1-5 implemented as written; no question was needed.

### What changed

- `assets/config/pax.json` - `inherit_official.agendas = ["absol_covert"]`. `pax_plan` maps the entry to the
  official key `agendas:covert`, so `covert_legislation_active()` is true in a PAX game and the official hidden
  draw runs.
- `src/core/agenda_phase.py`
  - `_draw_hidden_agenda`: the hidden draw is a loop, so an Emergency Session drawn hidden is played as normal
    (placed by `_emergency_session_drawn`, or discarded under an Executive Order - decision 3) and the speaker
    draws again, still hidden (decisions 1-2). `bottom` is the side the Covert card itself came from and stays
    for the hidden draw and for every replacement (decision 4).
  - `_emergency_session_drawn`: one branch shared by the visible and the hidden draw.
  - `_grant_emergency_session` + `_end_emergency_sessions(keep_skipped=...)`: a copy gets `data["granted"]`
    when its additional agenda resolves (`continue_agenda`, agenda number > 2). At the end of the phase the
    spent copies are discarded with their cards; a copy whose agenda the Pax Magnifica "Against" skipped stays
    in the common play area as a `while in play` effect, grants its agenda in the next phase and is discarded
    after it. `skip_agenda` (God-Mode) still drops every copy.
  - `agendas_this_phase` counts the copies kept from the previous phase.
  - Veto needed no change: it discards the pair and a session already placed stays (decision 5, tested).
- `src/core/active_effects.py` - new `amend(state, effect_id, *, scope, data)`: the ONE place another module
  updates an existing effect (`tests/test_central_points.py`); the session bookkeeping uses it.
- `src/core/hooks/agendas_pax_4.py` - the PAX delta is a core rule: `declare_core_rule(covers("covert"),
  variant=absol)`. Required by `tests/test_pax_errata_inherit.py` (every `inherit_official` card needs a delta);
  the coverage report now marks the card `coded`.
- `docs/rules/R51.md` - §51.6 Covert line (bottom draw, PAX delta pointer), §51.11 (Covert Legislation
  paragraph; "discarded with the agenda it granted"; the Absol FAQ "stay" rule; `totalAgendas` = 1 for an
  Executive Order agenda).
- `docs/rules/R67.md` - §67.14: the "not coded yet" bullet replaced by the `inherit_official`/delta and the FAQ
  carry-over; the official-game note names the bottom-draw fix; `totalAgendas` names the Executive Order case.
- `docs/rules_pax/C_agendas.md` - no change in this diff: the Covert Legislation points (hidden Emergency
  Session, the repeated clause, the Executive Order case, the Veto case, the bottom draw) are already committed
  at 66e2c416 by the rulings pass, and the two implementation-gap bullets this ticket fixes are not in it.
- `docs/PAX_COVERAGE.md` - regenerated: `absol_covert` `text-only` -> `coded` (coded 216 -> 217, text-only
  4 -> 3).
- `tests/engine/fuzz_seeds.json` - seeds 11/mixed and 14/combat with `"content": "pax"`.

### Tests

- `tests/test_pax_agendas_4.py` - 9 new cases: hidden Emergency Session placed and the next card hidden; chain
  of two; the phase finishes with the hidden card resolved (no stall); Executive Order hidden session discarded;
  Executive Order bottom draw hides the bottom card (and its replacement); Veto keeps the placed session; Pax
  Magnifica "Against" keeps the session through the phase end; a kept session grants its agenda next phase and
  is discarded; an Executive Order agenda reports `totalAgendas` 1 with a carried-over copy in play (review fix).
- `tests/test_flows_agenda.py` - 2 API flows: the table votes on the hidden card's outcomes and it resolves (the
  phase moves on); the hidden Emergency Session is placed (`totalAgendas` 3) and the replacement stays hidden.
- `tests/test_activity.py` - the placed session reaches the Activity feed (`ability_used
  agendas:absol_emergency1`).
- `tests/factions/test_keleres.py` - official fix: a bottom-drawn Covert hides the bottom card.
- `tests/test_pax_gate_notes_relics_agendas.py` - the pinned "PAX branch is inert" case inverted.
- `tests/test_pax_errata_inherit.py` - the real manifest now lists `absol_covert`.
- `tests/test_pax_gate_leaders.py` - the gate guard expects `official_active` = False except for
  `inherit_official` keys.
- `tests/test_pax_literal_guard.py` - the new `covers("covert")` read classified as `registration`.
- `tests/test_pax_catalogue_guard.py` needed no edit: its leak check skips every key in
  `variant_plan.inherit_official`, so `_covert_serves` is no longer consulted for `agendas:covert`; the file is
  green.
- `docs/rules_pax/R_absol_rules.md` needed no entry: the Covert and Emergency Session rulings live in
  `docs/rules_pax/C_agendas.md` (one `##` heading per card, README format) and its "None open" claim is still
  true.

### QA (run in this session)

- ticket block + `tests/factions/test_keleres.py tests/test_pax_errata_inherit.py`: 1518 passed
- `uv run ruff check` on every changed Python file: all checks passed
- `uv run mypy src/core/agenda_phase.py src/core/active_effects.py src/core/hooks/agendas_pax_4.py`: success
- `uv run python -m src.audit.pax_coverage --write`: written
- `uv run pytest -q tests/test_tickets.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py`:
  19 passed
- `uv run pytest -q -n auto --ignore=tests/engine`: 8836 passed, 112 skipped
- `uv run pytest -q tests/engine/test_fuzz_games.py`: 14 passed
- fuzz seeds (`--content pax`, 4 rounds, re-run on the final code): 11/mixed OK 712 steps; 33/mixed OK 656;
  35/mixed OK 556; 14/combat OK 483

### Review fixes

1. `docs/rules/R51.md` §51.11 and the `_draw_hidden_agenda` docstring now credit the `agendas_pok` note only
   with the hidden-agenda bottom draw; the "each replacement stays on the bottom" part is cited to our `[C]`
   point in `docs/rules_pax/C_agendas.md` (Covert Legislation, orchestrator decision 4).
2. `agenda_phase.agendas_this_phase` answers 1 for an Executive Order agenda: it is one card outside the
   agenda phase, so copies waiting in the common play area no longer inflate `agendaPhase.totalAgendas`
   (`src/api/web_agenda.py:231` needed no change). Covered by
   `test_executive_order_total_agendas_is_one`; R51 §51.11 and R67 §67.14 say so.
3. `active_effects.amend` no longer claims to be the only way to update an effect; `scope=None` keeps the
   scope, `data=None` keeps the flags, and an empty mapping is a data change that writes nothing (documented,
   `data is not None` in the code).
4. `tests/test_activity.py`: the `_pax_agenda_state` docstring is back and the new test has two blank lines
   before it.
5. This Result corrected: `docs/rules_pax/C_agendas.md` was already committed at 66e2c416 (no doc work in this
   change) and `tests/test_pax_agendas_4.py` has 9 new test functions.

### Follow-up (not fixed here)

- `card_draw._forget_drawn_agenda` (`src/core/card_draw.py:444-457`, called from `:507`) does not know the
  draw came from the bottom: a bottom draw (Keleres Executive Order, and now the hidden draw of a bottom-drawn
  Covert) empties a player's `agenda_peek` when the drawn card is not the known top, and only removes the card
  from `agenda_peek_bottom` instead of shifting it. Pre-existing, outside this ticket's scope; it costs known
  top-of-deck information, never a rule.

### Skipped

- none

### Open questions

- none

