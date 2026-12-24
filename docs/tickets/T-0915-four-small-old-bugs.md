---
id: T-0915
title: Four small old bugs - predictions without names, votes shown too low, hidden parameters, a lost promissory note
status: open
owner: builder
scope: mixed
created: 2026-12-24
---

## Goal

The list of predictions names the strategy card instead of a number. The seats in the agenda phase show all votes a player can cast. No client receives the private parameters of a card that waits for Sabotage. In PAX nobody
is left out when one player has to give promissory notes to several others.

## Context

- Predictions: `src/api/web_agenda.py` `_outcome_info` still makes its own label; the central one is `src/core/hooks/card_labels.py` `outcome_name` (T-0910).
- Votes: `frontend/src/domains/agenda/agendaView.ts` adds planets and extra votes but not the votes from trade goods (Executive Order), which the backend sends as `tradeGoodsVotes` (`src/core/agenda_phase.py`). Report of T-0912, S-2.
- Parameters: `HeldPlay.params` in `src/core/visibility.py` is not redacted in the projected state. T-0901 decided which choices are public; the window uses `facts`, not `params`.
- Notes: `src/core/agenda_tally.py` `queue_notes` reserves the first giveable note for each receiver before any answer (report row D-1). PAX agendas Seed of an Empire and Committee Formation; `docs/rules_tirules/F_mahact.md:18-20`.

## Steps

1. Write the risk cases into `## Result` first.
2. `src/api/web_agenda.py`: use `outcome_name` for everything that is not a player, planet or law.
3. `frontend/src/domains/agenda/agendaView.ts`: count the trade good votes; the number equals the backend's maximum.
4. `src/core/visibility.py`: `HeldPlay.params` is empty for everyone but the player of the card. Check first who reads it in `src/api/`, `src/engine/` and `frontend/src/`.
5. `src/core/agenda_tally.py`: who still gets a note is decided when it is their turn, with the hand as it is then. A receiver is skipped only when no note can be given. The giver never has to answer without a choice.
6. Tests: `tests/test_visibility.py`, `tests/test_agenda_effects.py`, `tests/test_web_data.py`, a vitest for the agenda seats; the `xfail` test D-1 in `tests/test_hidden_bugs_found.py` becomes a normal test.

## Done when

- A prediction on a strategy card, a law, a planet and a player each shows a name for every viewer.
- With Executive Order the seat shows the votes from trade goods; without it nothing changes.
- The projected state of another player, an observer and a bot holds no parameter of the held card; its player and the resolution still have them, also after a save and load.
- Three receivers, a giver with fewer notes, a Mahact receiver, a note that leaves the hand in between: everybody who can get one gets one, in the order of the card.
- `## Result` has `### Anti-vacuity` for each of the four.

## QA

```bash
uv run pytest -q -n 4 tests/test_visibility.py tests/test_agenda_effects.py tests/test_card_hold.py tests/test_hidden_bugs_found.py tests/test_hidden_information_walk.py tests/test_tickets.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/agenda
npx vitest --run src/domains/agenda
```

## Out of scope

- The look of the agenda phase.
- The "units committed" window, which never names the units.
