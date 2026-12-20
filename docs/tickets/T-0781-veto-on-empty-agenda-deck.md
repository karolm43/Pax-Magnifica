---
id: T-0781
title: Veto, Quash and Political Favor stay playable when the agenda deck is empty
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

Late in the game, when the agenda deck has run out, a player can still play Veto (or Xxcha Quash / Political
Favor): the agenda is discarded first, the discard pile is shuffled into a new deck and the top card is
revealed. If the discarded agenda was the only card, the same agenda comes back (user decision 2026-12-19).

## Context

- Source: director audit 2026-12-19 (`agenda_phase.py` finding 4), `rulings` check: CODE BUG.
  - Deck rule: `docs/rules_tirules/R_component_limitations.md:20` ("When a deck is depleted, players shuffle
    the deck's discard pile ... to create a new deck"; purged cards excluded `:29`).
  - Card order: Veto "Discard that agenda and reveal 1 agenda from the top of the deck"
    (`assets/data/action_cards/action_cards.json:1036`, `docs/rules_tirules/C_action_cards.md:581-584`);
    Quash / Political Favor the same (`docs/rules_tirules/F_xxcha.md:14-26`).
  - User decision 2026-12-19 (Polish session): literal reading - discard first, then reshuffle; the vetoed card
    may come back when it is the only one. No ruling covers it explicitly; the decision is final.
- Rules docs to fix first: `docs/rules/R53.md:196` "⚠ Unplayable when the agenda deck is empty" (no source,
  contradicts R51) -> replace with the reshuffle rule + the user decision; `docs/rules/R51.md:30` cites
  `R_agenda_phase` for the reshuffle rule - the source is `R_component_limitations.md:20`.
- Code: `src/core/agenda_phase.py:1994-1996` (`veto_agenda` raises "The agenda deck is empty." before the
  discard at `:1997-2008`); the same guard in `src/core/hooks/reactions_agenda.py:893-897` (Veto
  playability) and `src/core/hooks/factions/xxcha.py:247-248, 283-284` (Quash, Political Favor).
  `src/core/card_draw.py:518-525` `draw_agenda` already reshuffles; `_open_top_agenda`
  (`agenda_phase.py:~1490`) draws through it.
- Tests to extend: `tests/rulings_general/test_rulings_ac_agenda_riders.py:455-514` (Veto),
  `tests/factions/test_rulings_xxcha.py:148-230`, `tests/test_reactions_agenda.py:303-306` (currently
  "empty deck and empty discard" - re-read it: after the change Veto is playable there too, because the vetoed
  card itself goes to the discard first).
- Guard: `tests/test_ruling_coverage.py` (`@ruling` marker on the new tests).

## Steps

1. `docs/rules/R53.md:196`, `docs/rules/R51.md:30` - rules text and citation as in Context.
2. `src/core/agenda_phase.py` - remove the empty-deck guard in `veto_agenda`; the discard-then-draw order does
   the rest.
3. `src/core/hooks/reactions_agenda.py`, `src/core/hooks/factions/xxcha.py` - remove the same guards (one
   shared condition if any guard is still needed; do not keep three copies).
4. Tests: Veto with an empty deck and a non-empty discard reveals a card from the reshuffled discard; Veto with
   an empty deck and an empty discard reveals the vetoed agenda again; Quash and Political Favor offered with an
   empty deck.

## Done when

- The new tests fail with Steps 2-3 reverted and pass with them (anti-vacuity in `## Result`).
- Veto / Xxcha / agenda tests stay green (the old "unplayable on empty deck" expectation is updated, named in
  `## Result`).

## QA

```bash
uv run pytest -q tests/rulings_general/test_rulings_ac_agenda_riders.py tests/factions/test_rulings_xxcha.py tests/factions/test_xxcha.py tests/test_reactions_agenda.py
uv run pytest -q -n auto -k "veto or quash or political_favor or agenda" tests --ignore=tests/engine
uv run pytest -q tests/test_ruling_coverage.py
uv run ruff check src/core/agenda_phase.py src/core/hooks/reactions_agenda.py src/core/hooks/factions/xxcha.py
uv run mypy src/core/agenda_phase.py src/core/hooks/reactions_agenda.py src/core/hooks/factions/xxcha.py
```

## Out of scope

- `card_draw.py` (already correct), riders (T-0780), Predictive Intelligence (T-0782), frontend.
