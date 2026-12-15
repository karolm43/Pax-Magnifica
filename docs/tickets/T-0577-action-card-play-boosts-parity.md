---
id: T-0577
title: Engine and HTTP agree on combat boosts after an action-card play (fuzz parity, PAX mixed seed 16)
status: open
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

A bot's action-card play and the same play sent through the HTTP route leave the same game state. Today the PAX
replay `fuzz_reports/pax/fuzz_mixed_seed16.json` stops at step 233 with the parity error
`action_card_play: fields differ ['boosts'] :: boosts.len: 1 != 0` - one path records a combat boost the other does
not. Players could see a +1 (or a missing +1) on dice that the other path would not apply. This blocks the T-0257
night run.

## Context

- Handoff `docs/handoff/ACTIVE.md` "Do zrobienia" 2; seen in T-0557 `## Result` (the replay passes the old
  `held_release` mismatch, then fails here).
- Paths: engine `src/engine/actions.py` (action dispatch used by bots and the parity harness) vs HTTP
  `src/api/routers/action_cards.py` -> `src/core/action_cards.py`. Parity harness: `tests/engine/test_actions_parity.py`
  (T-0557 added `law_token_spend` there - copy its shape).
- `boosts` is a GameState field; grep `boosts` in `src/core/` to find every writer (combat modifiers from action cards,
  e.g. "+1 to combat rolls" cards).
- Lesson from T-0558: grep ALL callers of whatever you change (engine legal, HTTP route, actor wait reasons, API
  panels) before editing; fix the root cause in the path that skips the central function, never by special-casing the
  parity comparison.
- No rules change: the card text in `assets/` decides whether a boost exists; both paths must call the same core function.

## Steps

1. Reproduce: run the replay below; note the card id and the state at step 233 (record both in `## Result`).
2. Find which path diverges (engine vs HTTP) and fix it at the root cause: `src/engine/actions.py` if the engine
   bypasses the core play function, or `src/core/action_cards.py` / `src/api/routers/action_cards.py` if the HTTP
   path does. Touch only the file that holds the root cause.
3. `tests/engine/test_actions_parity.py` - new parity case for that card (minimal state, play via engine and via HTTP,
   `boosts` equal).

## Done when

- The new parity test is red on HEAD and green after (Anti-vacuity).
- The replay gets past step 233 (if the file is missing on this machine, say so in `## Result`).

## QA

```bash
uv run pytest -q tests/engine/test_actions_parity.py tests/test_action_cards.py
uv run ruff check src/engine/actions.py src/core/action_cards.py src/api/routers/action_cards.py tests/engine/test_actions_parity.py
uv run mypy src/engine/actions.py src/core/action_cards.py src/api/routers/action_cards.py tests/engine/test_actions_parity.py
uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_mixed_seed16.json
```

## Out of scope

- The parity comparison itself (no allowlisting `boosts`), other cards, the T-0257 run.
