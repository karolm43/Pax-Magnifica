# UI Decisions

Player-facing UI decisions the code must follow; agents read this before touching the named areas.

Visual style (designer's own, GPT-6.3 Astra, user decision 2026-12-16): [frontend/src/ds/STYLE.md](../frontend/src/ds/STYLE.md) - surfaces, controls, type roles, HUD edge ownership and the 1280/1366/1920 rules; the decisions below are hard constraints it obeys.

## (a) Tactical action: step trail

No wizard window with a stepper. A step trail in the top bar (Activation -> Movement [Move ships, Space cannon
offense] -> Space combat -> Invasion [sub-steps] -> Production) plus one small box per step.
Code: `TacticalTrail/`, `TacticalActionWindow/`, T-0580/T-0581 (user decision 2026-12-14).

## (b) Activating a system asks for confirmation

Activating a system always asks for confirmation on every path — map click, command-token drag, tile menu —
with a bubble at the hex.
Code: `map/components/ActivationConfirm.tsx`, `map/useConfirmAndActivate.ts`, T-0579 (user decision 2026-12-14).

## (c) Activity feed as the turn log

The activity feed is a chronological turn log grouped Round > Phase > Player's turn > Step: foldable, times on
headers, player names in their colour, search and export, docked as the right rail.
Tickets: T-0583..T-0587 (planned) (user decision 2026-12-14).

## (d) Planets in the hand dock

Planets are cards in the hand dock (first tab) and can be exhausted from there while a payment is open. This is
the only exception to "planets/systems are selected only by clicking the map".
Tickets: T-0588..T-0590 (planned) (user decision 2026-12-14).

## (e) Window layout

See `AGENTS.md` Frontend conventions (user decision 2026-12-09); the rule is not repeated here.

## (f) Balanced layout, no jumping

Windows stay good-looking, and are balanced where balance makes sense. This is **not** "mirror everything":
- Boxes that sit side by side in one row have the same height, and columns in one window share a baseline;
  a long bar on the left next to a short one on the right is a defect.
- Single centred content is centred: a public agenda / objective card text, a lone heading, a lone button row,
  a ceremony card.
- Repeated items of the same kind (cards, chips, player rows) have one size; a grid does not end in a ragged
  half-row when a centred row reads better.
- Nothing jumps: a window does not resize, reflow or shift when content loads, a step changes, a timer ticks
  or a hover appears; reserve the space (fixed slots, `min-height`, tabular numbers) instead.
- Asymmetry stays where it carries meaning (a main column next to a side panel, attacker vs defender sides).

Every designer ticket checks this by eye at 1366x768 and 1920x1080 and names what it checked in `## Result`;
window re-sweeps (T-0574) report violations as findings (user decision 2026-12-16).
