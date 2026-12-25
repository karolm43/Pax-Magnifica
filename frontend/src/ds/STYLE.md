# The table · charcoal, gold and player colour

## Single sources

- **One gold:** the `--ds-cta` family in `frontend/src/ds/tokens.css` (intro gold `#fca22b`):
  `--ds-cta`, `--ds-cta-hi`, `--ds-cta-edge`, `--ds-cta-deep`, `--ds-cta-rgb`, `--ds-cta-gradient`.
  Never add another gold; `--ti-gold*`, `--chronicle-gold*` and local copies are aliases.
- **One font per role:** display Slider (`--ds-font-display`) for titles; brand/heading Ambroise Firmin
  (`--ds-font-brand`: Ambroise Firmin → Slider → serif) for the menu title, wordmark and their headings;
  the gothic heading face Handel Gothic (`--ds-font-heading-gothic`, and `--ds-font-heading-gothic-brand`
  where the old stack fell back to Ambroise Firmin); the readable Georgia serif (`--ds-font-serif`:
  Georgia → Palatino Linotype → Book Antiqua) only for quotes and lore; the Lazaxian script
  (`--ds-font-glyph`, falling back to `--ds-font-serif`) only for decoded glyph lore; text IBM Plex Sans
  (`--ds-font-text`); data IBM Plex Mono (`--ds-font-data`). Georgia is only for quotes and lore, never
  body headings (user decision 2026-12-17, T-0674 and T-0675); the brand wordmark and boot studio cards
  keep their own faces.
- **One size ladder:** `frontend/src/styles/typography.css`; `--ds-fz-*` / `--ds-lh-*` and the
  component size props (`xs`–`xl`, `h1`–`h6`) resolve there.
- **No colour literal outside `ds/tokens.css`** and no literal `font-family` name outside the font
  definitions / brand exceptions. Guard: `frontend/src/styles/tokenDiscipline.test.ts`; the raw
  colour ratchet lives in `frontend/src/styles/rawColourBaseline.json`.

The map is the brightest, most colourful object in the room. Frame it like the menu artwork:
quiet dark edges, a white title, a fine rule, one solid gold action. **Read the gold from a
distance:** a line marks where you are, a wash marks what you chose, a plate advances play.
This applies from `PageFrame` through Council. Player and component colours identify objects,
not window backgrounds. Blue in the controls means keyboard focus, not selection.

## Frame and voice

- Cinematics put the quiet `Skip` plate at the top right; centre the large primary plate
  under the roster or ceremony. Menu navigation leads with the active gold verb. On a
  working page keep the submit plate in the action area of its owning column, outside
  the scroll area. In a modal keep it in the pinned footer, last after secondary actions.
- Centre inline controls and icons on the cross axis, use `--lh-xs` for control labels,
  and give compact controls equal inline padding. Keep stepper ends stretched across
  the full input height. Never move a control to compensate for a font's metrics.

- Keep `--pg-panel` over `--pg-scrim` before play. Over a moving map use opaque `--ds-rail`
  for docked furniture, `--ds-ground` for windows, `--ds-ground-2` for inset rows and cards.
  Separate groups with space and a `--ds-rule` line in `--ds-h14`, not boxes inside boxes.
  Give the outer window `--ds-h22`, `--ds-radius-overlay`, `--ds-bevel` and `--ds-shadow-lg`.
  Only a blocking window gets `--ds-backdrop`; map picks leave the board clear.
- Use `AppModal` for a dialogue, `FullscreenWindow` in scene layout for a stage. Follow
  `MenuModal`: `--ds-deck` title strip, `--ds-window-head` minimum, title left, close right,
  pinned actions below the scrolling body. Pad with `--ds-space-lg`, separate sections by
  `--ds-space-md`, rows by `--ds-space-sm`, related controls by `--ds-space-tight`.
  Centre lone cards, headings and action rows. Align columns on a baseline, stretch peers
  equally and centre incomplete rows. Size for the longest step before loading; never move
  a target on hover, tick or step change.
- Slider (`--ds-font-display`): window title `--ds-h3` in `--ds-ink-hi`, card title `--ds-h5`,
  short section heading `--text-title` in `--ds-cta`. Plex Sans (`--ds-font-text`): names
  and verbs `--text-title` / `--weight-title`, instructions and rules `--ds-fz-sm` /
  `--lh-body` in `--ds-ink`. Sentence case even while waiting. Reserve tracked capitals
  (`--text-label`, `--track-label`) for short field labels. Captions `--text-meta` in
  `--ds-ink-lo`; values `--text-data` in tabular `--ds-font-data` with reserved digit slots.
  **Rendered floor: `--text-micro` (12 px).** Scale art, never reading text. At low zoom use
  upright screen-space labels and a full-size inspector, not miniature rules on tilted cards.

## The printed board (Player page only)

- One box: `Plate.module.css` in `PlayerTab/board/` (`composes: plate`). It cuts the corners, draws the line and lays dark glass; a box sets only
  `--cut`, `--line` and `--fill` (and `--t`, the thickness of the line, when it is not 1.5 px), always all it needs, because they inherit. The corners cut an outline too: draw focus and search marks inside.
- Colours come from `PlayerBoard.module.css`: `--fa*` is the faction, `--pc*` the player, `--steel` a neutral unit box, `--void` / `--deep` the space.
  White digits stand on `--pc-deep`, a thin line uses `--pc-line`: both hold for a black and for a white player.
- `BoardScene` holds everything behind the boxes and is decoration only: nothing in it is a fact or a control.

## Icons and text

- The game reads as clean text: no icon, emoji, pictogram or arrow inside or before a label,
  heading, sentence, list row or log line. Icons stay on controls (buttons, tabs, menu items,
  the tick on a chosen option) and as game symbols that ARE the value (a number beside a trade
  good, a faction emblem, a unit sprite, a token face). Large empty-state art stays.
- A meaning carried only by an icon moves into words, also for a screen reader ("Speaker" for a
  crown, "Fleet pool full" for a triangle). Do not put a dot, bar or other mark where the icon
  was; tone may stay as text colour. An arrow between two values or places becomes a word
  ("from 3 to 2", "Jord to Mecatol Rex").
- Guard: `frontend/src/styles/noPictograms.test.ts` fails on pictogram characters in rendered
  strings, JSX text and CSS `content:`; control glyphs are listed there with a reason.

## Controls and interruptions

- `Button`: primary `--ds-btn-h-lg`, `--ds-btn-radius`, `--ds-cta-ink` on `--ds-cta`
  → `--ds-cta-hi` on hover. Secondary `--ds-btn-h-md`, `--ds-ink-hi` on `--ds-ground`,
  `--ds-h22` edge → `--ds-h35`. Back is plain text. Press darkens the edge to `--ds-socket`;
  transition colour only (`--ds-dur-fast`). Focus-visible adds `--ds-focus-ring` offset
  `--ds-focus-gap`. Disabled: `--ds-ink-lo` on `--ds-field`, no hover, visible reason.
- `ToggleChip` filters use `--ds-btn-h-sm` and `--ds-radius-md`. Player, unit and card
  choices use equal whole-row targets at least `--ds-btn-h-xl` high, with the canonical
  component inside. Hover like secondary; selected adds `--ds-select-wash`, `--ds-select`
  edge and a check; active tabs underline instead. Expose pressed/selected state by role.
- One scroll owner per pane. Reserve its gutter; show `MoreBelowCue` only while more remains,
  clear of the last row and footer. Horizontal strips get labelled paging arrows and a count.
  Wrap names first; compact summaries may ellipsize with full text on focus and hover.
- When another decision window opens, collapse Decisions to its pill, unless a timed reaction is open in it. A covered scene leaves a
  `DraggablePill` in the shared tray: secondary colours, `--ds-radius-pill`, gold marker,
  “Battle waiting”. Keep the tray in its own row clear of actions. Restoring swaps windows;
  it never resolves one.

## Notice, Decisions, Activity (T-0909)

One voice: 13-16 px Plex Sans on `--ds-ground`, a player as the name in their colour
(`--player-emblem: none` on the container), a card or other game term through `Named`
(bright, underlined under the pointer, full text on hover).

- **The notice tells.** Opaque ground, `--ds-h14` line, `--ds-shadow-md`, a small picture of the card, no button that answers. Only a refused
  action has a red edge. It fades in with at most 6 px of movement.
- **Decisions asks.** One plate; the open decision and the one-line rows of the others lie flat on it, divided by `--ds-h14` lines. No pulse,
  no coloured frame, no label plates: "Required" is a word.
- **A reaction reads downwards:** what happened, the cards as buttons in a fixed order, the open card, "If you pass", then Pass / Skip / Play.
  Skip moves only the mark. With several cards the text keeps room for four lines and the main button fills its row, so
  the buttons stay in place. More time changes only words that have their room from the start.
- **Gold only where the game waits.** A trade offer and what one may also use have a plain button. While an answer is awaited, the next
  step of the battle (roll, Confirm losses, the only retreat) is plain too.
- **Activity:** emblem in the margin (who), the sentence (what), the result on its own smaller line. Steps without a result are small and
  grey, without an emblem. A line divides the turns.

## Before the game

- `PageFrame` with `scene` is the frame of every step into a game (Play, lobby creator, Milty preview, online tables): full-width bar,
  sentence-case title, brighter artwork. Without it, it stays the reading page (rules, codex, news).
- Panels there: `--ds-deck` at 88%, `--ds-h14` line, `--ds-radius-lg`, no blur; the room's columns run to the edge and have no
  radius. The large step forward is 52 px high. Section titles are Slider in `--ds-cta`.
- A chosen option is a gold wash with `--ds-cta-hi` text; the solid gold plate stays for the one step forward.

## Edge ownership

Use measured tracks separated by `--ds-hud-gap`. Layers come only from `zIndexVariables.css`.

| Zone | Contract |
|---|---|
| Top | One bar (`GameScreen/TopBar`): own stores left and units right, mirrored about the command tokens. On the map the tokens hang 38 px below it on their tray and windows start under the tray; over a full view they stand in the bar (`--low`, the one switch for token size and `--map-viewport-top`). Pages and the menu at the right end; utilities live in the menu, not in the bar. Nothing covers the bar. The notice comes by under it and reserves no room. |
| Left | Players: phase and round, whose move and why, one row per seat with the score, then guidance. Below them the own strategy card, and the chat beside it. Map tools stand in a narrow rail at the column's inner side. Folds out to the left, to a tab. |
| Right | Activity from full strength at the top down to the bare board, background included; the full log (Round → Phase → player turn → step, search, export) opens over the column. A running tactical action takes this place on an opaque plate and Activity folds out to the right, to a tab. Under it the wheel: fixed size and place in every turn; muted actions keep their place and say why. On a low screen it folds to one row while the action needs the height. |
| Bottom centre | One hand between the columns, counts on tabs, planets first; Undo, Hold, Boosts and the queued secondary at its right end. Keep payment exhaustion reachable; retract for map picks. No second hand summary. The same hand - one width (`--dock-w`/`--hand-w`), same place and content - lies over the map and over every scene; scenes reach the lower edge behind it and hold what must be read or clicked `--scene-foot` above the edge. No wider hand over a scene. |
| Centre | Fit all systems in the remainder. Confirm every activation at its hex. The strategy pick is a fan over the dimmed board with the card window in its hollow. Choose planets and systems on-map, technologies only in `TechnologyOverlay`. Keep shared VP badges in a row beside their mark; put objectives, laws and effects in readable panels, not map scenery. |

**2560 × 1440 is the primary viewport** (auto UI scale ~1.08×): design and judge every surface there first,
then check 1920 × 1080 and 1366 × 768. Baseline and verification shots of designer tickets include
2560 × 1440. The scale model is in `docs/UI_DECISIONS.md` section (i). Auto scale grows gently above
1080p: with `r = min(w / 1920, h / 1080)`,
`auto = r <= 1 ? max(r, 0.85) : min(1 + 0.25 * (r - 1), 2.0)` (2560 × 1440 = ~1.08×,
3440 × 1440 = ~1.08×, 3840 × 2160 = 1.25×, 1920 × 1080 = 1.0×,
1366 × 768 / 1280 × 720 = 0.85×), times the Settings "UI scale" slider (75-150%; in a small window it ends
where the layout viewport would fall under 1280 x 720: 125% at 1366 x 768). So 1280 x 720 layout px is the smallest
desktop layout to design for; do not add rules for less.

**1280 × 720:** page the hand, turn page names and hand tabs into labelled icons and fold the wheel
to one row during a tactical action. **1366 × 768:** the same; spend extra width on names and labelled
counts first. **1920 × 1080 and up:** written names; give remaining space to the map, not wider prose.
At every size, honour an explicitly opened rail, scroll crowded tracks independently and
keep every action reachable. Never shrink type or silently drop a resource.
