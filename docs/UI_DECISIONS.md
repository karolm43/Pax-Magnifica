# UI Decisions

Player-facing UI decisions the code must follow; agents read this before touching the named areas.

**Desktop only** (user decision 2026-12-23): no phone version is planned. What this file says about phones describes code that exists; it is not
developed, tested or reviewed until the user asks for it.

Visual style (designer's own, user decision 2026-12-16; direction of the 2026-12-22 refactor: `docs/plans/ui-refactor.md`): [frontend/src/ds/STYLE.md](../frontend/src/ds/STYLE.md) - surfaces, controls, type roles, HUD edge ownership and the 2560/1920/1366/1280 rules; the decisions below are hard constraints it obeys. Single sources (user decision 2026-12-17): one gold (`--ds-cta`, intro gold `#fca22b`), one font per role (Slider titles, Ambroise Firmin brand/heading face through `--ds-font-brand` for the menu title, wordmark and their headings, Handel Gothic gothic heading face, Georgia serif quotes/lore with Lazaxian glyph token, Plex Sans text, Plex Mono data), one size ladder, no colour literal outside `ds/tokens.css` - see STYLE.md "Single sources"; Ambroise Firmin is the brand/heading face, Handel Gothic the gothic heading face, and Georgia only for quotes and lore (user decisions 2026-12-17, T-0674, T-0675).

## (a) Tactical action: step trail + one action panel + fullscreen invasion scene

The step row of the tactical action (right column, section (j)) shows where we are: Move, Cannon, Battle, Invade, Build, with
skipped steps marked; the heading of the invasion scene names its sub-step. On a phone the trail in the top bar does this. The
**action panel** is one window in one fixed place for the whole tactical action and hosts
movement and Space Cannon Offense; production (the tactical step and a production granted by a card or ability alike) is
one large scene of the scene family (section (h)), the same body both ways, keeping the hand to pay with - in the panel,
the production step only waits for the producing player (T-0877). The invasion (bombardment, landing, Space Cannon Defense, establish
control) opens a fullscreen **invasion scene** on the system's planets, one window whose content changes per
sub-step; the landing target is picked on the planet cards inside the scene (click or drag), not on the map — except a simple tactical invasion (nobody defending), which lands by clicking the glowing planets on the map: each click stages 1 unit of the armed type, the action panel shows the unit buttons and one line per planet from the start (count and sprite on a remove-one button), and one `Land N units` button; no scene, no planet cards (T-0862, T-0877). Ground
combat is a second fullscreen scene (the battle) that follows the invasion scene with a smooth transition and
returns to it when it ends; space combat uses the same battle scene. While a scene is open the action panel is
hidden completely (no pill) and returns in its fixed place afterwards. A simple tactical invasion (nobody defending) lands in the action panel instead; every other invasion opens the fullscreen scene (T-0857). A step where the player has nothing to
decide is skipped by the engine: the trail marks it, the feed gets one line, reaction windows still open.
**Move Ships** (user decisions 86-87, 2026-12-23, T-0879): units dropped on the active system go straight into the flight plan,
from one system or several, and one **Fly** sends exactly the units it names. A picked unit never disappears by itself: a leg that needs the
player (Ion Storm wormhole, capacity, a boost that is off, no route) stays open and holds Fly with its reason. Only a click on the empty board,
Escape or the close button drops an unfinished pick; the tactical panel, the hand and windows do not. The button that skips movement is
quiet while a ship can reach the system, and it says what it does: "End action without moving" or "Continue without moving".
Code: `TacticalTrail/`, `TacticalActionWindow/`, `InvasionOverlay`, tickets T-0640, T-0641, T-0642, T-0665, T-0671
(user decisions 2026-12-16, 2026-12-17; supersedes the "one small box per step" of T-0580/T-0581, and T-0640's "the
action panel hosts the invasion" for the invasion only).

## (b) Activating a system asks for confirmation

Activating a system always asks for confirmation on every path — map click, command-token drag, the
**Activate system** button and Warfare — with a small menu at the system in the look of the context menu: **Activate system** and **System details**;
a click on **Activate system** activates at once, and a click outside or Escape cancels. The system stays
highlighted while the question is open. Where the system cannot be activated now (another player's turn, the
action is used, your own token is there, a window is open), the menu holds only **System details**. It changes
nothing in the right column (user decision 53, `docs/plans/ui-refactor.md`).
Code: `map/components/ActivationConfirm.tsx`, `map/useConfirmAndActivate.ts`, T-0579 (user decision 2026-12-14);
T-0927 (user decision 2026-12-25).

## (c) Activity feed as the turn log

The activity feed is a chronological turn log grouped Round > Phase > Player's turn > Step: foldable, times on
headers, player names in their colour, search and export: the **full log**, opened with the expand button of Activity or `L`.
The game screen shows the short **Activity**: newest on top, fading down the column together with its background. A pause that
the whole table passed is one line, "Everyone passed", which unfolds to the names. While a tactical action runs, Activity folds
to a tab at the right edge and the steps take its place; the player can open it beside them.
Each line reads in one look: the emblem in the margin says who, the sentence what, the smaller line under it the result. The emblem is
the player the line is about, also in somebody else's turn. "Everyone passed", declined secondaries and "finished the tactical action"
are small, grey and without an emblem, unless they bring news; a player's pass for the round is a normal line. A line divides the turns
(T-0909, accepted by the user 2026-12-25).
Tickets: T-0583..T-0587, T-0867, T-0909 (user decisions 2026-12-14; 41, 49, 54, 67).

## (d) Planets in the hand dock

Planets are cards in the hand dock (first tab) and can be exhausted from there while a payment is open. Together
with the planet cards inside the invasion scene that pick the landing target (section (a), T-0665), this is the
only exception to "planets/systems are selected only by clicking the map".
Tickets: T-0588..T-0590 (planned) (user decision 2026-12-14).
Hand dock always centred, all tabs always shown, no Filter (user decision 2026-12-21). The tabs stay,
with written names (user decision 2026-12-22, `docs/plans/ui-refactor.md` 14, 18 and 40). In a small layout the tabs become
icons, their names stay as labels. Undo, Hold and Boosts stand at the right end of the dock, the queued secondary as a chip there.

## (e) Window layout

See `AGENTS.md` Frontend conventions (user decision 2026-12-09); the rule is not repeated here.

- Windows open in named slots (`frontend/src/shared/layout/windowSlots.ts`).
- The slot remembers where the player dragged the window; the next window of that slot opens there.
- One reset clears all saved window and pill positions (user decision 2026-12-19, T-0738..T-0741).
- Default places are fixed columns declared once in `frontend/src/styles/windowSlots.css` (user decision
  2026-12-19, T-0740; updated T-0849, 2026-12-21). On the desktop game screen (T-0867, `gameScreen.css`) they lie between its
  two columns: action / response with the route box at its foot, then decision and status panel, then Decisions; the chat opens at
  the lower left without covering the own strategy card. On a phone the old columns stay. Every window is
  capped to its column and scrolls inside. Windows open at the same time never overlap, except that below
  2560x1440 the decision window keeps a readable minimum (~720 px) and may cover the waiting windows of
  `DECISION_MAY_COVER`. Nothing, the decision window included, covers the top bar.
- The slot layout is guarded by `frontend/e2e/window-slots.e2e.ts` (T-0741).
- **One notice, every question in the Decisions panel** (user decisions Q1-Q8, 2026-12-24, `docs/plans/notices-and-decisions.md`,
  T-0908; replaces the reaction banner at the top and its reserved slot):
  - The **notice** (top centre, under the top bar, above every scene) tells in one sentence what has just happened. It reserves
    no room, leaves by itself after about 5 s and never asks anything. One play is one notice; it waits for the dice and for a
    relic or key moment scene. A refused action and a private message use the same place, at once.
  - The **Decisions panel** asks. One decision is open, the others are one-line rows: Sabotage, other timed reactions, mandatory
    decisions, trade offers, optional ones. An open timed reaction never folds and nothing covers it: not a scene, a phase window or
    a modal. In a battle the panel stands in the centre column, so the battle keeps its place and size.
  - **Look** (T-0909, accepted by the user 2026-12-25; details in STYLE.md "Notice, Decisions, Activity"): the notice is a quiet,
    opaque line; in the strategy pick it stands under the heading. The panel is one plate without pulsing or a coloured frame. A
    reaction shows what happened, all cards in a fixed order, the open card and what a pass means; Skip moves no button. Gold is only
    on a decision the game waits for: not on a trade offer, not on an optional card, and not on the next step of the battle (roll,
    Confirm losses, the only retreat) while an answer is awaited.
- The Decisions panel can be dragged and remembers its place; the panels of the game screen stay put (user decision 64).

## (f) Balanced layout, no jumping

Windows stay good-looking, and are balanced where balance makes sense. This is **not** "mirror everything":
- Boxes that sit side by side in one row have the same height, and columns in one window share a baseline;
  a long bar on the left next to a short one on the right is a defect. Rows under each other share their vertical edges too
  (user, 2026-12-25: boxes that differ this much are wanted nowhere, T-0925).
  How to build it: one grid with equal columns and one gap holds all rows (`PublicObjectives.module.css`), never a grid per row; no `align-items: start`; spare height goes into
  the rows of a table, not under it; a place that fills later (a face-down objective) has its full height from the start. `frontend/e2e/under-the-map.e2e.ts` compares the edges.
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

**Exploration window of the explorer** (user decision 2026-12-25, T-0929; replaces the T-0906 step 7
"only when there is something to choose"): after a landing a person at the table always sees the
exploration window - a Draw button for each planet (deck names when there are several), the drawn card
stays open as a card with one line of what became of it, the cards already resolved stay visible as
cards, then Draw for the next planet, then one **Done**. A card without a choice still resolves with
the draw click. A bot seat and a person's seat covered by a bot draw, resolve and close as before,
without a click. Nothing is drawn in the action panel between the landing and that window while the
panel has nothing to say.

## (h) Fullscreen scenes: under the top bar, down to the lower edge, the same hand everywhere

Fullscreen scenes (invasion, battle, production and the rest of the scene family) sit under the top bar with their own framed
header and reach the lower edge of the screen; the hand dock lies on them exactly as on the map - same size, place and
content, no wider scene variant (T-0877, replaces "the stage ends cleanly above the dock"). What must be read or clicked
ends `--scene-foot` above the edge (or stands beside the hand) and follows the hand as it folds; the one exception is the
battle unit tables in the bottom corners, which an open hand may cover. In a battle the hand starts folded to its header;
opening it there is temporary and never changes the stored choice. The command tokens hang on their tray below the bar
only on the map (windows start under the tray); over a full view they stand in the bar (`--low`, one switch for size and
for where windows start), so nothing ever covers them. Tickets: T-0662, T-0671 (user decision 2026-12-16), T-0877.

## (i) Screen size and UI scale (2026-12-18)

- **Primary viewport: 2560x1440.** The user plays and watches the game mainly there, so it is the viewport for
  designing and for screenshot review. 1920x1080, 1366x768 and 1280x720 stay as "nothing breaks" checks.
- **Auto scale** follows the window size in CSS px, gently above 1080p (T-0706, user decision 2026-12-18):
  with `r = min(w / 1920, h / 1080)`, `auto = r <= 1 ? max(r, 0.85) : min(1 + 0.25 * (r - 1), 2.0)`. That gives
  2560x1440 = ~1.08x, 3440x1440 = ~1.08x, 3840x2160 = 1.25x, 1920x1080 = 1.0x, and
  1366x768 / 1280x720 = 0.85x (the floor; below it 12 px text would stop being readable).
- **Effective scale = auto x user slider.** The "UI scale" slider in Settings (Display tab) runs 75-150% in 5%
  steps, defaults to 100%, is stored per browser ("this computer only") and is not part of the game state.
- **No large scale in a small window** (user decision 2026-12-23, plan decision 69). The slider ends at the highest 5% step
  at which the layout viewport (window / effective scale) is still at least 1280x720, never below 100%: 115% at 1280x720,
  125% at 1366x768, 150% from 1920x1080 up. The stored choice is kept and comes back in a bigger window; Settings shows the
  value in force and says why it ends there. The phone layout keeps the whole range. Code: `uiScaleFor` in
  `frontend/src/state/uiScale.ts`.
- The map keeps its own zoom: Ctrl + mouse wheel over the map is map zoom
  (`frontend/src/domains/map/components/hooks/useWheelZoom.ts:3-5`) and does not change the UI scale. Browser zoom
  (Ctrl + plus/minus) still works and stacks with the scale.
- The 12 px floor (`frontend/src/styles/minFontSize.test.ts`) applies to CSS px at scale 1.0. At the 0.85 floor,
  12 px text is drawn at ~10 device px; the user accepted this.
- Code: T-0703 (scale), T-0704 (sweep viewport), T-0706 (gentler auto above 1080p) (user decisions 2026-12-18).

## (j) UI refactor direction (2026-12-22)

Full text: `docs/plans/ui-refactor.md`. A blocking decision dims the board and offers a way to look at the map; the rest of the UI stays normal.
Each fact has one home on the screen. The action bar keeps its size and place in every turn; outside your turn its buttons
are muted. Battle and invasion keep their graphics and box layout; only their UI layer changes. Agenda, game setup and faction pick are redesigned; the main menu stays as it is and is the
first style reference. Gold marks your next step only. Cards look like
cards everywhere (small, with their art; full text on hover or focus). Faction portraits stand for players
(user decisions 2026-12-22).

The game screen on the desktop (T-0867, `game-shell/components/GameScreen/`; accepted by the user 2026-12-23). A phone keeps the
old layout.

- **Top bar:** own stores left, own units right, mirrored about the own command tokens, which hang below the bar; the tactic token
  is dragged from there onto a system. Game pages and one **menu** at the right end hold everything else (settings, chat, rules,
  sound, theme, bug report, host tools).
- **Left:** the players, with whose move it is and why the table waits, then the guide. Under them the own strategy card: a click
  shows its text with a Play button.
- **Right:** Activity, or the steps of a running tactical action; under it the wheel, six actions round Pass / End turn. The wheel
  never moves; what cannot be done now is muted and says why. End turn pulses softly when nothing else is left.
- **Folding:** the player list slides out to the left, Activity to the right, each to a tab at its edge (user decisions 55, 68).
- **Strategy pick:** the cards stand in a fan high over the dimmed board and lift a little under the pointer. A click opens the
  game's own card window under the fan, and only **Confirm choice** there takes the card. "See the map" puts the cards aside,
  "Your pick" on the wheel brings them back (user decisions 59, 65, 66).

Pages of the game (T-0880, user decision 90; the pages accepted by the user 2026-12-24). The top bar has four: Map, Objectives, Player, Players.

- **Objectives** holds everything about the points and the shared table: the race, laws, strategy cards nobody holds, decks with their
  discard piles, and one ledger of where every point comes from. There is no General page.
- **Player** looks like the printed faction board (T-0918, user decision 2026-12-25; it replaces the brown plates for this page only, the top bar and
  the row of players keep them). The figure stands in open space in front of its home planets. Two colours, never mixed up: the faction's own for the
  light, the abilities, the leaders and the commodities; the player's for the edge of the board, the ships, the stats, the tokens and an upgraded unit.
  Boxes have cut corners and a thin bright line. A unit without rules text gives the room to its ship. The advisor below stays a plain sheet of notes.
- **Order of players** on Objectives, Player, Players and in Technologies is by initiative, as in the left column of the map. A seat keeps its row
  and its column. The public objectives and the victory track under the map keep the seat order.
- The ledger always adds up to the score. Points that no card explains get their own line, "Score changed by hand". Of other players'
  secret objectives it says only how many are scored.
- **Technologies** are one screen with one tree: a technology has the same place while researching and while reading. "Whole table"
  shows every technology of the game with the emblems of its owners; an exhausted copy is grey and struck through. It is for reading
  only. It opens from the top bar on every page, from Objectives and from the search; during a research it is the second view of the
  research window, and the pick waits.

## (k) Interface sounds (2026-12-23)

Quiet and plain, like a well-made app: no sci-fi, no melodies, no random objects (user decision; packs and earlier sets were
rejected).

- Two families, rendered by our own code: a dry **tick** for light gestures (hover, click, tab, cancel) and a soft **drop** for
  what changes something (switch, confirm, game events). A switch goes up when turned on and down when turned off.
- One action gives one sound. A window opening or closing adds none; when a click causes a game event with a sound, only the
  event is heard.
- Hover sounds only on main (gold) buttons.
- A new sound is judged by the user on a small audition page before it goes into the game.
- Battle sounds, faction voices and music are separate and unchanged.

## (l) From the login to the first round (T-0882, 2026-12-25; the user has not judged it yet)

- One look: the main menu's artwork behind dark panels, white Slider title in the bar, gold section titles, one large gold button per
  screen: the step forward. A second gold button only where the next step really lies elsewhere: my own game in the list of Play, and "Start
  draft" and the slices I can take in the Milty draft. The room has its own artwork (`assets/extra/lobby.jpeg`, named only in `LobbyRoom.module.css`).
- Lobby creator: what shapes the game (lobby type, players, points, map or Milty draft, undo, time) stands large on the left, the rest
  narrow on the right.
- Room: six seat banners always fit without scrolling. A banner shows the player and the faction; name, bot style, order and "Remove"
  are edited in one place, under the seats, for the selected seat. The selection stays with the player, not with the number of the seat.
  Keyboard: Enter on a seat's name goes to its editor, Escape comes back. Names are kept on Enter or on leaving the field. Settings are one line under the title. Map, chat and Start are always on
  screen, and a blocked Start says why. A map that is known before the start is drawn.
- Faction tiles never cut their text. The faction preview prints the rules text beside each ability, technology, breakthrough and note;
  every chip still opens its card.
- Setup window: the player's own faction stands beside it on a wide screen.
- Login and invite use only the main menu's artwork. An error stands at the field it is about, or over the button
  when it is about the invite link or too many attempts. An empty field gets the focus.
