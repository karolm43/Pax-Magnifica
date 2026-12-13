---
id: T-0446
title: Rules summary R46 drops the stale Entropic Field TODO
status: done
owner: scribe
scope: rules
created: 2026-12-13
---

## Goal

Our exploration summary says what the engine and the rulings already say: Entropic Field and the other
non-base PoK frontier cards are handled. A builder writing exploration tests (T-0454) reads no stale TODO.

## Context

- `docs/rules/R46.md:36` - a TODO still lists Entropic Field among unhandled "non-base PoK cards".
- Contradicted by `docs/rules/R57.md:13` (frontier handling claimed) and by the code:
  `src/core/exploration_frontier.py:102-115` (`_entropic(1, 2)`, registered `"entropic field"` `:229-234`),
  `src/core/hooks/explores.py:25-66` (`_CORE_EXPLORES` declares `ent`, `gamma`, `lc1`, `lc2`, `propulsion`, `toe`).
- Card text: `assets/data/explores/codex3.json:12-16` ("Gain 1 command token and 2 trade goods.").
- `docs/rules_tirules/C_exploration_cards.md:38` has an empty Entropic Field heading - no ruling points to add.

## Steps

1. `docs/rules/R46.md` - replace the stale TODO at `:36` with a one-line statement of what is implemented
   (Entropic Field: +1 command token to a chosen pool and +2 TG; empty reinforcements still give the TG),
   with the source `assets/data/explores/codex3.json:12-16`. Remove any other card from that TODO only if the
   code above shows it implemented; keep the rest.

## Done when

- `docs/rules/R46.md` no longer lists Entropic Field as unhandled; the line cites the asset text.

## QA

```bash
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Any code or test change; other R sections.

## Result

- `docs/rules/R46.md` (line 36): removed Entropic Field from the ⚠ TODO and stated it is implemented —
  +1 command token to a chosen pool and +2 TG, empty reinforcements still give the TG, citing
  `assets/data/explores/codex3.json:12-16`. Also removed Dead World from that TODO: the cited code shows it
  implemented (`dw` in `src/core/hooks/explores.py:25-66`, `dead world` registered in
  `src/core/exploration_frontier.py`, and listed as handled in `docs/rules/R57.md:13`). The rest of the TODO
  ("explore" as a separate effect, relics, other non-base PoK cards, trading in the window) is kept unchanged.
- QA: `uv run pytest -q tests/test_tickets.py` → 6 passed.
- No commit made.
