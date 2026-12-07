---
id: T-0189
title: Absol agenda rules - exhausted strategy cards in the pool, all-abstain and missing-voter outcomes
status: open
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

In a PAX game, a strategy card exhausted by an agenda behaves as the Absol rules say: its trade goods go back to the
supply, it can still be picked for its initiative (no strategic action while exhausted), an exhausted unchosen card
gets no trade good, and every exhausted pool card readies in the status phase. When everyone abstains the speaker
counts as the top voter, and an action owed by voters of an outcome nobody voted for is done by the speaker.

## Context

- Rulings (in force): `docs/rules_pax/R_absol_rules.md` — 8.23, 81.6a, 84.1d, 84.2b, 8.14c, 8.18b (all `[A]`,
  source `docs/rules_pax/SOURCE_absol_faq.md`).
- Gaps found in T-0185 "### Absol FAQ pass":
  - 8.23 — `src/core/exhaust.py:79-103` never returns the card's trade goods (`strategy_card_tg` only in
    `src/core/strategy_phase.py:354-355`, `:450-468`).
  - 81.6a — per-player exhaustion only `src/core/exhaust.py:79-116`; status readies own cards
    `src/core/status_phase.py:457-463`.
  - 84.1d — a pool card has no exhausted state `src/core/exhaust.py:94-103`; check `src/core/strategic_action.py:397`.
  - 84.2b — `src/core/strategy_phase.py:446-452` adds a trade good to every unchosen card.
  - 8.14c — speaker decides but is not recorded as the top voter; `deemed_top_voter` is card-only
    `src/core/agenda_phase.py:1577-1596`.
  - 8.18b — hooks skip when nobody voted for the other outcome `src/core/hooks/agendas_pax.py:184-186`, `:200-202`.
- These are Absol rules: active only in a PAX game (content set), official games unchanged (test both).
- **Precondition:** the five pending PAX tickets are committed (agenda files carry their hunks).

## Steps

1. Exhausted state for pool strategy cards in one central place (`exhaust.py`), trade goods returned on exhaust,
   picking allowed, strategic action refused while exhausted, no trade good placed, readied in status step 6.
2. 8.14c: all abstain ⇒ the speaker is the recorded top voter of the resolved outcome (central, not per card).
3. 8.18b: central fallback — when an outcome needs an action from voters of the other outcome and there are none,
   the speaker performs it; remove the per-card skips.
4. Tests: `tests/test_pax_agendas_*.py` / `tests/test_strategy_phase.py` for each rule, PAX and official; Activity
   feed lines; web-data shows an exhausted pool card.

## Done when

- Each rule above has a PAX test and the official behaviour is unchanged (test).

## QA

```bash
uv run pytest -q tests/test_strategy_phase.py tests/test_status_phase.py tests/test_pax_agendas_0.py tests/test_activity.py
uv run ruff check src/core
uv run mypy src/core/exhaust.py src/core/strategy_phase.py src/core/status_phase.py src/core/agenda_phase.py src/core/strategic_action.py
```

## Out of scope

- Frontend look of an exhausted pool card (later, session A), `docs/rules_pax/**`.
