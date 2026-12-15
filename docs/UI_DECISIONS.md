# UI Decisions

Player-facing UI decisions the code must follow; agents read this before touching the named areas.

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
