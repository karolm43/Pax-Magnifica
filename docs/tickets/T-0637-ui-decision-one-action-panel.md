---
id: T-0637
title: UI decisions record the one action panel and the fluid-flow rule (no non-decision clicks, click budget)
status: done
owner: scribe
scope: docs
created: 2026-12-16
---

## Goal

Agents and designers read one written rule for the tactical action: one action panel in a fixed place walks
through every step (movement, space cannon, invasion, production); only space and ground combat open the
fullscreen battle scene with the dice; a step where the player has nothing to decide never asks for a click; and
a click budget in an e2e test guards it.

## Context

- User decisions 2026-12-16 (director session): (1) "one panel that changes" - invasion and production move into
  the action panel, battle stays a fullscreen scene; (2) steps with nothing to decide are skipped automatically,
  the trail shows them as skipped, the feed has one line, reaction windows still open; (3) an e2e test plays one
  full tactical action, counts clicks per step and fails on extra clicks or a window that changes position between
  steps (T-0638).
- `docs/UI_DECISIONS.md` (a) today says "one small box per step" (T-0580/T-0581) - it is superseded by (1).
- `docs/UI_DECISIONS.md` (d) is unchanged (planets in the hand dock).

## Steps

1. `docs/UI_DECISIONS.md` (a) - rewrite: step trail in the top bar shows where we are (phase, current step,
   skipped steps marked); the **action panel** is one window in one fixed place for the whole tactical action and
   hosts movement, space cannon, invasion (including bombardment, landing, Space Cannon Defense, establish
   control) and production; space and ground combat open the battle scene and return to the panel. Code pointers:
   `TacticalTrail/`, `TacticalActionWindow/`, tickets T-0640, T-0641, T-0642.
2. `docs/UI_DECISIONS.md` - new (g) "Fluid flow": no click without a decision (no "Next step" / "Continue" after an
   action that already ended the step; a step with nothing to decide is skipped by the engine); one confirm per
   decision; one end button per action; the same step name shown once in the panel (the trail shows position,
   not a second title); the click budget lives in the T-0638 test and a change that raises it needs a user decision.

## Done when

- (a) and (g) read as above with the 2026-12-16 date; (b)-(f) unchanged.

## QA

```bash
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Code, AGENTS.md, other docs.

## Result

- `docs/UI_DECISIONS.md`: (a) rewritten as step trail (phase, current step, skipped marked) + one action panel in a
  fixed place for movement, space cannon, invasion and production, with combat as the fullscreen battle scene;
  added (g) "Fluid flow" (no click without a decision, one confirm per decision, one end button per action, step
  name shown once, T-0638 click budget needs a user decision to change). The STYLE.md pointer line kept; (b)-(f)
  unchanged; both decisions dated 2026-12-16.
- QA: `uv run pytest -q tests/test_tickets.py` green.

Orchestrator: reviewer (Muse Ember) APPROVE - (a) and (g) match the ticket and the Block 89 user decisions, (b)-(f) untouched.
