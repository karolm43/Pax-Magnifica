---
id: T-0429
title: API flow scenarios for every untested action card (official + PAX)
status: open
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every action card the release gate lists as "untested" (21 official, 24 PAX) is proven playable in a normal
game: a scenario reaches the card's timing window through the real API, shows the card playable for its holder,
plays it and checks one visible effect and its Activity entry. A card that cannot be reached or played is not
fixed here; it is recorded for the director.

## Context

- User request 2026-12-12: "every card, decision window and component works and can be played in a normal game".
- List: `uv run python -m src.audit.compliance_sweep` (set `PYTHONIOENCODING=utf-8` until T-0428 lands),
  section `## Untested` -> `### action_cards` of BOTH content sets. Official today: blackmarketdealing, blitz,
  counterstroke, crashlanding, cripple, f_prototype, fsb, insub, lieinwait, overrule, piratecontract1-4,
  piratefleet, probe, rally, salvage, scuttle, seize, unexpected (+3 PAX-only ids - take them from the PAX list).
- Pattern to copy: `tests/factions/test_flows_action_cards.py` (T-0293) - `_give`, `_row`, `_usable`
  (`flow.offers(seat)` at the usable moment so the card lab save is right), `@covers("action_cards:<id>")`
  from `tests/factions/flow_harness.py`. One scenario per card; copies of one card (piratecontract1-4) may share
  one parametrized scenario with one `@covers` per id.
- Card text and numbers: `assets/` via the registry only. Rulings: `docs/rules_tirules/C_action_cards.md`
  (official), `docs/rules_pax/C_action_cards.md` (PAX). Never assert from memory.
- Guards: `tests/factions/test_flow_coverage.py` (reads every `test_flows_*.py`), `tests/test_activity.py`.
- If a card cannot be reached, is not offered as playable, or its effect is wrong: write the scenario anyway with
  `pytest.mark.xfail(strict=True, reason="<what fails>")`, do NOT change `src/`, and list it in `## Result`.

## Steps

1. `tests/factions/test_flows_action_cards.py` - one scenario per untested card (official ids), each asserting:
   playable row at the window, successful play via player routes, one state effect, one Activity entry.
2. Same file - PAX-only ids under the PAX content set (use the harness's content-set switch; look at how
   `tests/factions/test_flows_*` PAX scenarios select it).
3. Re-run the sweep and gate (`--write`) and paste the new row-B counts into `## Result`.

## Done when

- `### action_cards` disappears from `## Untested` in both content sets, or every remaining id has a strict xfail
  with its reason listed in `## Result`.

## QA

```bash
uv run pytest -q tests/factions/test_flows_action_cards.py tests/factions/test_flow_coverage.py tests/test_activity.py
uv run python -m src.audit.compliance_sweep --write
uv run python -m src.audit.gate --write
uv run ruff check tests/factions/test_flows_action_cards.py
uv run mypy tests/factions/test_flows_action_cards.py
```

## Out of scope

- Any change under `src/` (bugs found become director follow-ups). Other categories (T-0430..T-0432).
