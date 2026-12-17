# UI Decisions

Player-facing UI decisions the code must follow; agents read this before touching the named areas.

Visual style (designer's own, GPT-6.3 Astra, user decision 2026-12-16): [frontend/src/ds/STYLE.md](../frontend/src/ds/STYLE.md) - surfaces, controls, type roles, HUD edge ownership and the 1280/1366/1920 rules; the decisions below are hard constraints it obeys. Single sources (user decision 2026-12-17): one gold (`--ds-cta`, intro gold `#fca22b`), one font per role (Slider titles, Ambroise Firmin brand/heading face through `--ds-font-brand` for the menu title, wordmark and their headings, Handel Gothic gothic heading face, Georgia serif quotes/lore with Lazaxian glyph token, Plex Sans text, Plex Mono data), one size ladder, no colour literal outside `ds/tokens.css` - see STYLE.md "Single sources"; Ambroise Firmin is the brand/heading face, Handel Gothic the gothic heading face, and Georgia only for quotes and lore (user decisions 2026-12-17, T-0674, T-0675).

## (a) Tactical action: step trail + one action panel + fullscreen invasion scene

No wizard window with a stepper. The step trail in the top bar shows where we are: phase, current step, skipped
steps marked (Activation -> Movement [Move ships, Space cannon offense] -> Space combat -> Invasion [sub-steps] ->
Production). The **action panel** is one window in one fixed place for the whole tactical action and hosts
movement, Space Cannon Offense and production. The invasion (bombardment, landing, Space Cannon Defense, establish
control) opens a fullscreen **invasion scene** on the system's planets, one window whose content changes per
sub-step; the landing target is picked on the planet cards inside the scene (click or drag), not on the map. Ground
combat is a second fullscreen scene (the battle) that follows the invasion scene with a smooth transition and
returns to it when it ends; space combat uses the same battle scene. While a scene is open the action panel is
hidden completely (no pill) and returns in its fixed place afterwards. A step where the player has nothing to
decide is skipped by the engine: the trail marks it, the feed gets one line, reaction windows still open.
Code: `TacticalTrail/`, `TacticalActionWindow/`, `InvasionOverlay`, tickets T-0640, T-0641, T-0642, T-0665, T-0671
(user decisions 2026-12-16, 2026-12-17; supersedes the "one small box per step" of T-0580/T-0581, and T-0640's "the
action panel hosts the invasion" for the invasion only).

## (b) Activating a system asks for confirmation

Activating a system always asks for confirmation on every path — map click, command-token drag, tile menu —
with a bubble at the hex.
Code: `map/components/ActivationConfirm.tsx`, `map/useConfirmAndActivate.ts`, T-0579 (user decision 2026-12-14).

## (c) Activity feed as the turn log

The activity feed is a chronological turn log grouped Round > Phase > Player's turn > Step: foldable, times on
headers, player names in their colour, search and export, docked as the right rail.
Tickets: T-0583..T-0587 (planned) (user decision 2026-12-14).

## (d) Planets in the hand dock

Planets are cards in the hand dock (first tab) and can be exhausted from there while a payment is open. Together
with the planet cards inside the invasion scene that pick the landing target (section (a), T-0665), this is the
only exception to "planets/systems are selected only by clicking the map".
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

## (g) Fluid flow

No click without a decision: no "Next step" / "Continue" after an action that already ended the step, and a step
with nothing to decide is skipped by the engine. One confirm per decision, one end button per action. The same
step name is shown once in the panel (the trail shows position, not a second title). The click budget lives in
the T-0638 e2e test; a change that raises it needs a user decision.
Code: `TacticalActionWindow/`, tickets T-0638, T-0639 (user decision 2026-12-16).

## (h) Fullscreen scenes: framed under the top bar, hand dock visible

Fullscreen scenes (invasion, battle and the rest of the scene family) sit under the top bar with their own framed
header and keep the hand dock visible at the bottom; the stage ends cleanly above the dock. Tickets: T-0662, T-0671
(user decision 2026-12-16).
