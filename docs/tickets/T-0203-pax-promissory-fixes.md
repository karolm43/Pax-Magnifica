---
id: T-0203
title: PAX promissory note fixes - Spy Net, Promise of Protection, Military Support, Gift of Prescience, Support for the Throne, Trade Convoys
status: open
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Six PAX notes follow our rulings: Spy Net counts two copies as two cards; Promise of Protection and Military Support
check reinforcements and are not playable without a target; Gift of Prescience moves the single "0" token;
Support for the Throne's extra token ignores the holder's own copies; Trade Convoys accepts a reduction of 0.

## Context

- Rulings: `docs/rules_pax/C_promissory_notes.md` (`## Spy Net`, `## Promise of Protection`, `## Military Support`,
  `## Gift of Prescience`, `## Support for the Throne`, `## Trade Convoys`).
- Gaps: `src/core/hooks/promissory_pax.py:1005`, `:1048`, `:1068` (dedupe by name); `:875`; `:635`; `:439`, `:493`;
  `:1375-1378`; `:1257-1258`.
- Lane C. Malevolency is fixed in T-0200 (lane B owns `factions/firmament.py`).

## Steps

1. Fix each clause in `promissory_pax.py` (playability through `promissory_play` gates, reinforcements via
   `board_reinforcements`), no per-card branch in core.
2. Tests: `tests/test_pax_promissory_notes.py`; API flows in `tests/factions/test_flows_pax_notes.py`; update the gap
   entries in `C_promissory_notes.md`.

## Done when

- Six gaps gone; tests green.

## QA

```bash
uv run pytest -q tests/test_pax_promissory_notes.py tests/factions/test_flows_pax_notes.py tests/test_promissory_play.py tests/test_activity.py tests/test_tickets.py
uv run ruff check src/core/hooks/promissory_pax.py
uv run mypy src/core/hooks/promissory_pax.py
```

## Out of scope

- Malevolency (T-0200), `frontend/**`.
