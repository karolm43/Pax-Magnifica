---
id: T-0322
title: Rules summary - the speaker puts 1 trade good on each unchosen strategy card in Step 2 of the strategy phase
status: done
owner: scribe
scope: rules
created: 2026-12-11
---

## Goal

Our rules summary says when trade goods land on unchosen strategy cards the way the ruling does: right after the
last strategy card is chosen (Step 2 of the strategy phase, before the action phase), not at the next round change.
During the action phase players then see the real number of trade goods waiting on every unchosen card.

## Context

- Authority: `docs/rules_tirules/R_strategy_phase.md:16-17` - "Step 2: The speaker places one trade good token from
  the supply on each strategy card that was not chosen" (none in a 4- or 8-player game), "Then, players proceed to
  the action phase."
- Our summary disagrees: `docs/rules/R13.md:60-62` - "at the end of the strategy phase (when advancing to the next
  round)", citing the AsyncTI4 bot. Per AGENTS.md the R section is the bug and is fixed before code (T-0323).
- Code today (for the record only, T-0323 changes it): `src/core/phase_flow.py:67-73` `announce_next_round` calls
  `strategy_phase.close_round_cards` (`src/core/strategy_phase.py:624-635`, placement `:485-539`) at round change.
- Manipulate Investments (`docs/rules_tirules/C_action_cards.md:316-317`) places its 5 trade goods at the START of
  the strategy phase, so Step 2 lands after it - no ordering conflict once Step 2 is at the end of the phase.

## Steps

1. `docs/rules/R13.md:60-62` - Step 2 wording from `R_strategy_phase.md:16-17`: after the last card (the second
   pick in 3-4 player games) the speaker places 1 TG on each unchosen card, before the action phase; cite
   `R_strategy_phase.md:16`; drop the AsyncTI4 "round change" sentence. Keep the "picking a card takes all its TGs"
   bullet.

## Done when

- `docs/rules/R13.md` names Step 2 / end of the strategy phase, cites the ruling, and no longer says "when advancing
  to the next round".

## QA

```bash
uv run pytest -q tests/test_ruling_coverage.py tests/test_tickets.py
```

## Out of scope

- Code (T-0323), `docs/rules/R53.md`, `docs/rules/R54.md` (owned by T-0310 / T-0315 / T-0324).

## Result

Changed files:

- `docs/rules/R13.md` — "TG accumulation" bullet now states Step 2: after the last pick (the second pick in
  3–4 player games) the speaker places 1 TG from the supply on each unchosen card, before the action phase;
  notes no tokens are placed in a 4- or 8-player game. Cites `R_strategy_phase.md:16`. Removed the
  "when advancing to the next round" / AsyncTI4 round-change wording. The "picking a card takes all its TGs"
  bullet is unchanged.
- This ticket file (status `open` → `review`, this Result).

QA:

```text
$ uv run pytest -q tests/test_ruling_coverage.py tests/test_tickets.py
16 passed in 3.47s
```

Code change (T-0323) not done here, per scope.
