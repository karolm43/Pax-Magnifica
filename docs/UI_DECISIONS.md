# UI Decisions

Player-facing UI decisions the code must follow; agents read this before touching the named areas.

Visual style (designer's own, user decision 2026-12-16; direction of the 2026-12-22 refactor: `docs/plans/ui-refactor.md`): [frontend/src/ds/STYLE.md](../frontend/src/ds/STYLE.md) - surfaces, controls, type roles, HUD edge ownership and the 2560/1920/1366/1280 rules; the decisions below are hard constraints it obeys. Single sources (user decision 2026-12-17): one gold (`--ds-cta`, intro gold `#fca22b`), one font per role (Slider titles, Ambroise Firmin brand/heading face through `--ds-font-brand` for the menu title, wordmark and their headings, Handel Gothic gothic heading face, Georgia serif quotes/lore with Lazaxian glyph token, Plex Sans text, Plex Mono data), one size ladder, no colour literal outside `ds/tokens.css` - see STYLE.md "Single sources"; Ambroise Firmin is the brand/heading face, Handel Gothic the gothic heading face, and Georgia only for quotes and lore (user decisions 2026-12-17, T-0674, T-0675).

## (a) Tactical action: step trail + one action panel + fullscreen invasion scene

No wizard window with a stepper. The step trail in the top bar shows where we are: phase, current step, skipped
steps marked (Activation -> Movement [Move ships, Space cannon offense] -> Space combat -> Invasion [sub-steps] ->
Production). The **action panel** is one window in one fixed place for the whole tactical action and hosts
movement, Space Cannon Offense and production. The invasion (bombardment, landing, Space Cannon Defense, establish
control) opens a fullscreen **invasion scene** on the system's planets, one window whose content changes per
sub-step; the landing target is picked on the planet cards inside the scene (click or drag), not on the map — except a simple tactical invasion (nobody defending), which lands by clicking the glowing planets on the map: each click stages 1 unit of the armed type, the action panel shows only the armed unit chips, a one-line staged summary per planet with a remove-one control, and one `Land N units` button; no scene, no planet cards (T-0862). Ground
combat is a second fullscreen scene (the battle) that follows the invasion scene with a smooth transition and
returns to it when it ends; space combat uses the same battle scene. While a scene is open the action panel is
hidden completely (no pill) and returns in its fixed place afterwards. A simple tactical invasion (nobody defending) lands in the action panel instead; every other invasion opens the fullscreen scene (T-0857). A step where the player has nothing to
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
Hand dock always centred, all tabs always shown, no Filter (user decision 2026-12-21). T-0868 may replace the tabs with
sections visible together (user decision 2026-12-22, section (j)); every card kind stays reachable.

## (e) Window layout

See `AGENTS.md` Frontend conventions (user decision 2026-12-09); the rule is not repeated here.

- Windows open in named slots (`frontend/src/shared/layout/windowSlots.ts`).
- The slot remembers where the player dragged the window; the next window of that slot opens there.
- One reset clears all saved window and pill positions (user decision 2026-12-19, T-0738..T-0741).
- Default places are fixed columns declared once in `frontend/src/styles/windowSlots.css` (user decision
  2026-12-19, T-0740; updated T-0849, 2026-12-21): left = clock, game state, strategy cards and turn actions;
  next = action / response with the route box at its foot; centre = decision and status panel; right = Decisions
  column above chat, beside the Events rail. Every window is
  capped to its column and scrolls inside. Windows open at the same time never overlap, except that below
  2560x1440 the decision window keeps a readable minimum (~720 px) and may cover the waiting windows of
  `DECISION_MAY_COVER`. Nothing, the decision window included, covers the top bar or the banner slot.
- The slot layout is guarded by `frontend/e2e/window-slots.e2e.ts` (T-0741).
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

Every designer ticket checks this by eye at the viewports of section (i) (2560x1440 first, then 1920x1080 and
1366x768) and names what it checked in `## Result`; window re-sweeps (T-0574) report violations as findings
(user decision 2026-12-16, viewport order from 2026-12-18).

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

## (i) Screen size and UI scale (2026-12-18)

- **Primary viewport: 2560x1440.** The user plays and watches the game mainly there, so it is the viewport for
  designing and for screenshot review. 1920x1080, 1366x768 and 1280x720 stay as "nothing breaks" checks.
- **Auto scale** follows the window size in CSS px, gently above 1080p (T-0706, user decision 2026-12-18):
  with `r = min(w / 1920, h / 1080)`, `auto = r <= 1 ? max(r, 0.85) : min(1 + 0.25 * (r - 1), 2.0)`. That gives
  2560x1440 = ~1.08x, 3440x1440 = ~1.08x, 3840x2160 = 1.25x, 1920x1080 = 1.0x, and
  1366x768 / 1280x720 = 0.85x (the floor; below it 12 px text would stop being readable).
- **Effective scale = auto x user slider.** The "UI scale" slider in Settings (Display tab) runs 75-150% in 5%
  steps, defaults to 100%, is stored per browser ("this computer only") and is not part of the game state.
- The map keeps its own zoom: Ctrl + mouse wheel over the map is map zoom
  (`frontend/src/domains/map/components/hooks/useWheelZoom.ts:3-5`) and does not change the UI scale. Browser zoom
  (Ctrl + plus/minus) still works and stacks with the scale.
- The 12 px floor (`frontend/src/styles/minFontSize.test.ts`) applies to CSS px at scale 1.0. At the 0.85 floor,
  12 px text is drawn at ~10 device px; the user accepted this.
- Code: T-0703 (scale), T-0704 (sweep viewport), T-0706 (gentler auto above 1080p) (user decisions 2026-12-18).

## (j) UI refactor direction (2026-12-22)

Full text: `docs/plans/ui-refactor.md`. A blocking decision blurs and dims the table and offers a way to look at the map.
Each fact has one home on the screen. The action bar keeps its size and place in every turn; outside your turn its buttons
are muted. Battle and invasion keep their graphics and box layout; only their UI layer changes. Agenda, game setup and faction pick are redesigned; the main menu stays as it is and is the
first style reference. Gold marks your next step only. Cards look like
cards everywhere (small, with their art; full text on hover or focus). Faction portraits stand for players
(user decisions 2026-12-22).

