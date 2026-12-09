---
id: T-0290
title: Rules summaries state the commodity cap decision of 2026-12-09
status: open
owner: scribe
scope: rules
created: 2026-12-09
---

## Goal

A reader of our rules summaries learns the same thing the code does: a player never holds more commodities than
their current commodity value, the excess returns to the supply whenever the value drops (also when a law is
blanked for one turn by Law's Order), and it does not come back when the value rises again.

## Context

- User decision 2026-12-09, implemented in T-0273 (`docs/tickets/T-0273-commodity-cap-on-every-change.md`
  `## Context` first bullet, `## Result` "Central place"): one capped add `economy._add_capped`, one settle
  `economy.settle_commodities(state)` run for every player at the end of `step_settle._apply_rules` after every
  committed step.
- Rulings: `docs/rules_tirules/R_commodities.md:11-12`; `docs/rules_pax/C_agendas.md:222`;
  `docs/rules_pax/C_relics.md:32,34`.
- Out-of-date places (reviewer NIT on T-0273):
  - `docs/rules/R51.md:154-156` - Economic Equality says the excess returns "when the For outcome resolves"
    via `economy.cap_commodities` only.
  - `docs/rules/R46.md:13` - (X5) commodity limit, no mention of the central settle.
  - `docs/rules/R59.md:11` - Dynamis Core loss names `economy.cap_commodities`.
  - `docs/rules/R02.md:191` - the commodity value is the maximum (check it agrees; touch only if it does not).
- English only; keep each R section's existing style; no rule invented beyond the decision above.

## Steps

1. `docs/rules/R51.md` - after the Economic Equality For text: the excess also returns whenever the pinned
   value drops later, including a Law's Order blank, and is not restored (user decision 2026-12-09, T-0273;
   `economy.settle_commodities` after every step).
2. `docs/rules/R46.md` (X5) - one sentence naming the central settle and the decision.
3. `docs/rules/R59.md` - Dynamis Core loss: the excess returns through the same central settle.
4. `docs/rules/R02.md` - only if line 191 contradicts the decision.

## Done when

- All four places agree with T-0273's behaviour and cite the 2026-12-09 decision; no code changed.

## QA

```bash
uv run pytest -q tests/test_tickets.py tests/test_ruling_coverage.py
git diff --stat
```

## Out of scope

- Code and tests. `docs/rules_tirules/**` and `docs/rules_pax/**` (authority files, not ours to edit).
