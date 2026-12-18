---
id: T-0717
title: RULES - an unresolved primary blocks phase change; Crisis Pact Warfare makes its owner active; R30.2/30.3 refreshed
status: done
owner: scribe
scope: rules
created: 2026-12-18
---

## Goal

`docs/rules` records two user decisions (2026-12-18) before T-0718 codes them, and drops stale Leadership text.
After this, a reader of R30 and R51 knows that no phase or round may begin while a strategy card's primary is still
being resolved. They also know how a Warfare primary elected by the PAX Galactic Crisis Pact is played during the
agenda phase.

## Context

- User decisions 2026-12-18 (director session, answers to two questions):
  1. **Phase / round change is blocked while a strategy card's primary is unresolved** (`pending_strategy`), the
     same way it is blocked while a held play waits (`docs/rules/R53.md:313`). Today R30.5 says only that End turn
     is blocked (`docs/rules/R30.md:96`).
  2. **Galactic Crisis Pact + Warfare**: while the top voter resolves the Warfare primary in the agenda phase, they
     are the **active player** for that tactical action and the redistributions. Afterwards the agenda phase
     continues with the speaker as before. "After you activate a system" cards (for example Flank Speed `fs4`) are
     playable only by that player during it. There is no ruling: `docs/rules_tirules/C_agendas.md:135-142` covers
     only payments. Mark it `✅ User decision (2026-12-18)`, not a ruling.
- Stale text (rulings 2026-12-18): `docs/rules/R30.md:64-71` (30.2/30.3: "+3 into the tactic pool by default ⚠️
  ASSUMPTION", "secondary does NOT yet buy tokens") and `:249-253` contradict `docs/rules_tirules/R_leadership.md:11-13,17-18`
  and the code (`src/core/strategy_cards/leadership.py:49-100,149-156`). Rewrite them to the current behaviour with
  the ruling ids.
- Crisis Pact text in our summary: `docs/rules/R51.md:351-357`.
- Guard: `tests/test_ruling_coverage.py` (no new ruling ids. These are user decisions; if the guard wants a status
  entry, add it to `tests/rulings_status.json` the way other user decisions are recorded).

## Steps

1. `docs/rules/R30.md` - 30.5: add the phase/round block (user decision 2026-12-18). 30.2/30.3 and `:249-253`:
   replace the stale text.
2. `docs/rules/R51.md` - Galactic Crisis Pact: add the Warfare paragraph (decision 2).
3. `docs/rules/R53.md` - 53.6: one cross-reference line to the new R30.5 sentence.

## Done when

- R30 and R51 state both decisions with the date and "User decision". No ⚠️ ASSUMPTION remains for Leadership pools.
- `uv run pytest -q tests/test_ruling_coverage.py tests/test_tickets.py` is green.

## QA

```bash
uv run pytest -q tests/test_ruling_coverage.py tests/test_tickets.py
```

## Out of scope

- Code (T-0718).
- The Fleet Regulations gain-under-cap question (open, not decided).

## Result

status: done. Docs only, no commit made.

- `docs/rules/R30.md` 30.5: added the ✅ User decision (2026-12-18) that a phase or round change is blocked
  while `pending_strategy` is unresolved, the same as during a held play (RULES.md 53.6).
- `docs/rules/R30.md` 30.2 and 30.3: replaced the stale E8-T5 skeleton text (tactic-pool default, secondary
  not buying tokens, open cards / influence model todos) with the current behaviour and the ruling ids
  `R_leadership/rules-reference/1`–`4`, `R_leadership/notes/1`–`2`.
- `docs/rules/R51.md` Galactic Crisis Pact: added the ✅ User decision (2026-12-18) — the top voter resolving
  the Warfare primary in the agenda phase is the active player for that tactical action and its
  redistributions, "After you activate a system" cards (e.g. Flank Speed `fs4`) are playable only by them,
  and the agenda phase then continues with the speaker; marked as a user decision, not a ruling.
- `docs/rules/R53.md` 53.6: one cross-reference line to the new R30.5 sentence.

QA: `uv run pytest -q tests/test_ruling_coverage.py tests/test_tickets.py` — 16 passed. No status entry was
needed in `tests/rulings_status.json` (no new ruling ids; guard green).
