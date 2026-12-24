---
id: T-0876
title: No icons in text - remove small icons, emoji and arrows from labels, sentences and log lines
status: done
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

The game reads as clean text. No ship beside "Fleet pool", no coin before "Cost: 1 command token", no triangle inside a
warning, no arrow or star in a sentence. Icons stay on buttons and as game symbols beside a number.

## Context

- User decision 77 in `docs/plans/ui-refactor.md`. The user asked for the whole game, not only the two examples.
- **The rule**
  - Remove: an icon, emoji or pictogram inside or in front of a label, heading, sentence, description, list row or log line.
  - Stays on a control: buttons, tabs, menu items, chips that are clicked, drag grips, close / fold marks, the tick on a chosen option.
  - Stays as a game symbol: resources, influence, trade goods, commodities, technology colours, planet traits, unit sprites,
    faction emblems, tokens, cards, wormhole letters - when the symbol **is** the value or the object ("3" + trade good).
  - Stays: large art of an empty state, and the glyphs of map and battle effects.
  - A meaning carried only by the icon moves into words ("Speaker" for a crown, "Warning" is not needed when the sentence warns).
    Tone may stay as text colour. Do not put a dot, bar or other mark where the icon was.
  - An arrow between two values or places becomes a word: "from 3 to 2", "Jord to Mecatol Rex".
- Read-only audit, 2026-12-23 (heuristic): about 250 icons in text, about 380 on controls, about 40 values. Start with the
  central places, which cover most of it:

| Place | What |
|---|---|
| `map/components/FleetPoolWarning.tsx:65,85,112,155,173` | ship beside "Fleet pool", triangles in warnings |
| `game-shell/components/SecondaryDecisionModal.tsx:398,415` | the coin before the cost, the triangle before the reason |
| `game-shell/components/ActivityPanel/describeActivity.tsx:91-129` | `KIND_STYLE` and `ACTION_GLYPH`, drawn in `ActivityPanel.tsx:118` and `RecentActivity.tsx:104`; arrows at `:2048,2928` |
| `HistoryPanel.tsx:27-62` | an icon with every row |
| `FactionBriefing.tsx:14-19,124` | icons in section headings |
| `AchievementCard.tsx:94-150,178` | icon beside the tag; a badge that is the medal itself stays |
| `scoreSources.tsx` | icon beside every points row |
| `EmpireDock.tsx:24-28,70`, `GameStatePanel.tsx:1005-1017`, `ChronicleBook.tsx:44,92` | row icons |
| `Construction.tsx:143`, `Diplomacy.tsx:47,174`, `Warfare.tsx:120` | icon before "Click a highlighted ..." (only the icon goes; these windows do not change otherwise) |
| `InvasionPlanetCard.tsx:168,177,182`, `BattleSummary.tsx:106,110,115` | icon beside a word; keep a symbol only where it stands alone with its number |
| `TechnologyOverlay.tsx:1148,1154`, `ThundersEdgeOverlay.tsx:51` | icon before a sentence |

- CSS pictograms in `content:`: `MoveRouteBox.module.css:177`, `ScoreTracker.module.css:127`, `SheetUnit.module.css:249`,
  `PlayerDeck.module.css:129`, `SeatRow.module.css:138`. Crowns in `room/SeatBoard.tsx:213,267` and `room/milty/PositionsTab.tsx:53`;
  `SeatBoard.test.tsx:36,102` asserts the crown and changes with it.
- Emoji: `PlayerEditorModal.tsx:81-83` (lock, tick, arrow in help text and labels), `GameMapPage.tsx:167` (page title).
  `entities/data/agendas.ts` has 19 emoji fields (`forEmoji`, `againstEmoji`) that nothing reads: delete them and their types
  (`entities/data/types.ts:1552-1553`) after checking that the file is not generated.
- Backend text with arrows: `src/core/offer_inputs.py:366`, `src/core/hooks/card_labels.py:78,95`,
  `src/core/hooks/card_previews.py:32,43,63,71,82`, `src/core/hooks/factions/ralnel.py:327`. Labels only: ids and option values stay.
- `cardLore.ts` and `paxLore.ts` belong to the user and are not touched.

## Steps

1. Central places from the table, then a pass folder by folder over `frontend/src`. Unsure cases: apply the rule, list them in
   `## Result` for the user. Fix the spacing where an icon left a gap or an empty column; no other change of look.
2. Backend labels in the four files above, with their tests (`tests/test_card_labels.py` and the flow tests that name them).
3. `+frontend/src/styles/noPictograms.test.ts` - fails on emoji and pictograms in rendered strings, JSX text and CSS `content:` in
   `frontend/src`; comments, tests and dev pages are skipped; controls that keep a glyph are a short list with a reason.
4. `frontend/src/ds/STYLE.md` - the rule above in a few lines.
5. Shots at 2560x1440 of Activity, a secondary ability, the fleet pool warning, the faction briefing and the score rows.

## Done when

- No icon or emoji stands inside or before text in the places above or in any other game window, by the rule.
- Buttons, values with a game symbol and unit / faction art look as before.
- Every removed icon with a meaning of its own has its meaning in words, also for a screen reader.
- The new guard passes, and fails when an emoji is put into a label.

## QA

```bash
uv run pytest -q tests/test_card_labels.py tests/test_components.py tests/test_activity.py tests/factions/test_ralnel.py
uv run ruff check src/core
uv run mypy src/core
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src
npx vitest --run src
npm run build
```

## Out of scope

- Main menu, dev pages, `frontend/trailer/`, card texts from `assets/`, lore files.
- New icons, new layout, and the windows T-0877, T-0866 and T-0878 rebuild (only their icons in text go here).

### Orchestrator note at the start (2026-12-24)

- Files with uncommitted designer work in the `ui-refactor` worktree are NOT edited here, so that merging `main` stays clean. Their icons in text are listed in
  `## Result` and removed in T-0877 / T-0878: `domains/battle/{BattleFleet,BattleOverlay}.tsx`, `BottomHandDock/BottomHandDock.tsx`, `GameScreen/{ScreenMenu,TopBar}.tsx`,
  `TacticalActionWindow/{TacticalActionPanel,TacticalActionWindow}.tsx`, `invasion/InvasionPanelBody.tsx`, `production/{IntegratedEconomy,ProductionOverlay,ProductionPanelBody}.tsx`,
  `technology/TechnologyOverlay.tsx`, `ds/FullscreenWindow`, `pages/GameMapPage.tsx`, their CSS and `GameScreen/gameScreen.css`. If the guard hits one of them, it gets a temporary
  exception that names the ticket.
- `agendas.ts` has 33 emoji lines today, not 19 fields. The arrows of `describeActivity.tsx` moved; search for them.

## Result

Removed icons/emoji/arrows from text by area (buttons, tabs, menu items, chosen-option ticks,
game symbols that are the value, faction/unit/token art and large empty-state art kept):

- Central: `FleetPoolWarning` (ship + triangles), `SecondaryDecisionModal` (coin, triangle),
  Activity feed (`KIND_STYLE`/`ACTION_GLYPH` gone, tone colour kept, `→` → "to" in moved/route
  facts; row icon columns removed in `ActivityPanel`/`RecentActivity` + CSS), `HistoryPanel`
  (row icons gone, current row now reads "(current)"), `FactionBriefing` heading icons,
  `AchievementCard` badge glyph beside the tag, `scoreSources`/`VpToken` Tabler glyphs,
  `EmpireDock` tip icons (tone now a word: "Warning:" etc.), `GameStatePanel` label/callout/chip
  icons, `ChronicleBook` kind icons + timeline nodes, `Construction`/`Diplomacy`/`Warfare`
  "Click a highlighted…" icons, `InvasionPlanetCard` badges/notes, `BattleSummary` hit/lost/
  sustained icons, `ThundersEdgeOverlay` sentence icons.
- Folder pass (`frontend/src`): agenda (Council title, AgendaCard kicker, Senate crown —
  "Speaker" word was already there), chat (lock/message in lines and headings), exploration
  heading, EventChips/SubEventList/GameEventPanel trophy, StatusPhasePanel, SpaceCannon
  banners, PhaseNoticePanel, RemovalWindowModal verdicts, TableRollWatcher toast, movement
  (step hints, flight-plan rocket/arrow, route-box header/capacity, unit picker), battle
  (BattleCenter notes, BattleRelicTools headers), CustodiansClaim lock sentence, offers
  (MapPickStatus, HyperlaneConsent pin, DecisionFrame heading icons in AbilityPrompts/
  HandReactionPrompts/TransactionOfferPrompt, Stepper coin icons in PaymentTiles/
  DecisionFields/TradingTable), trading summary rows, TurnControls hints, GameStateAgenda
  seal, Seats/StrategyCardPicker/TableStrip crowns ("Speaker" word), LeaderChip lock
  ("· locked"), LeaderWing lock, CommandWing fleet warning ("Fleet pool full." text) and
  ★ ("Legendary N"), Neighbors (word "Neighbours"), PlanetCard unchanged (menu icons),
  PlayerEditorModal emoji (🔒/✓/⟲ → Locked/Ready/Exhausted words; help text and titles
  de-arrowed), DeckInspector labels, TopicContentPanel/PlayerDataErrorAlert alert icons,
  tutorial (hint bulb, finished check, tour offer clock/route), victory (trophy, "Voted"
  check, winner crown → "Winner" text, Podium crown), MapUnitTransitionLayer "Skip ⏭" → "Skip",
  SystemDossier contested pill, SceneHeading icon prop made optional.
- Unicode arrows in rendered strings/titles/aria labels → "to" (ActivationConfirm,
  MoveQuantityModal, MoveUnitsModal, MoveRouteBox title, OffersModal pools, PairsField
  aria-label, RouteNumbersField, UnitMovesField, SpaceCannonParts; describeActivity above).
  Deck title tooltips now "(Settings, Testing: Look inside decks)". SystemForces ⚔ →
  "expected hits". EventBody ⇄ between trade lists → the word "for".
- CSS `content:` pictograms removed: MoveRouteBox route arrow, ScoreTracker win ★,
  SheetUnit keyword ✦, SeatRow speaker ♛ (badge already reads "Speaker"), PlayerDeck lead ▲.
  Dead CSS rules for removed icons deleted (kind/icon columns, nodes, badges, seals, pins).
- `entities/data/agendas.ts` is generated: removed `forEmoji`/`againstEmoji` from
  `types.ts` `Agenda` and regenerated with `scripts/gen_frontend_mirrors.py` (33 lines gone,
  nothing else changed; no reader of the fields exists).
- Backend labels only (values/ids untouched, `MOVE_SEP` stays in values): `offer_inputs.py`
  "X to dest", `card_labels.py` "label: effect", `card_previews.py` arrows → ":",
  `ralnel.py` "name to planet". `tests/test_card_labels.py` assertion updated to ": +2 trade goods".
- Tests updated (assert the word, not the removed icon): ActivityPanel (no svg in a line),
  SeatBoard + LobbyRoom (no ♛; Speaker in the accessible name), PlayerBoard ("Fleet pool full"
  as text), ActivationConfirm ("3 to 2"), PairsField ("Remove 306 to 101"),
  OffersModal.pools ("Tactic 2 to 2 …"), ActivityLine (no `Icon` field), SeatBoard crown test.
- New guard `frontend/src/styles/noPictograms.test.ts`; rule added to `frontend/src/ds/STYLE.md`
  ("Icons and text"). `ds/SceneHeading.tsx` icon prop optional (one in-scope caller dropped it).

### Anti-vacuity

- Guard: put `🚀` into both "Fleet pool" labels in `FleetPoolWarning.tsx` (edit tool) →
  `npx vitest --run src/styles/noPictograms.test.ts` red:
  `domains/map/components/FleetPoolWarning.tsx:64 🚀 Fleet pool` (and :152) → 1 failed.
  Restored with the edit tool → green: `Test Files 1 passed, Tests 2 passed`.
- Backend: temporarily reverted `card_labels.py` `f"{text}: {effect}"` to the arrow →
  `uv run pytest -q tests/test_card_labels.py::test_opis_planety_ze_skutkiem` red:
  `AssertionError` at tests/test_card_labels.py:60 (endswith ": +2 trade goods" false).
  Restored → green in the QA run below (268 passed).

### Shots (Step 5)

Isolated backend (`scripts/e2e_server.py --port 8716 --saves-dir <temp copy of
saves/game-20261223-161055.db>`) + Vite on :8717 with `CUSTODIAN_BACKEND`, save loaded via
`POST /bot/saves/load`, viewport 2560×1440. Viewed myself: main screen (clean),
Full log/Activity (clean text lines, faction emblems only), Objectives score breakdown
(progress tokens, secret mask art kept, no Tabler glyphs), Faction Briefing via Player tab
(clean headings). Not reachable from this save in the time-box: a pending secondary-ability
window (none pending for the viewer) and the fleet-pool warning (no movement/production
window opened); both components are covered by vitest and the guard. Own servers stopped
afterwards; the user's game on :8000/:5173 and `saves/` were not touched.
Shots kept out of the repo (temp dir): 01-main, 03-activity, 05-score, 07-briefing.

### Skipped files (orchestrator note — icons in text left for T-0877/T-0878)

- `domains/battle/BattleFleet.tsx:602,604` shield/skull badges on ships (map glyphs).
- `domains/battle/BattleOverlay.tsx:534,856` swords headings; 577/579 volume and 589
  minimize are on buttons. CSS likewise skipped by the guard exception.
- `BottomHandDock/BottomHandDock.tsx:154,191,735` tab icons; 331/697 fold chevrons;
  710/893/895 trash/play on buttons.
- `GameScreen/ScreenMenu.tsx:81` menu button, `:102` hash before link labels, `:107` volume
  before "Sound" (menu items/summary — on controls by the rule, listed for the rework).
- `GameScreen/TopBar.tsx:174` cards icon-only button (control).
- `TacticalActionWindow/*`: `TacticalActionWindow.tsx:114,154` crosshair icon prop (heading),
  `:152` grip, `:191` maximize on a button; `TacticalActionPanel.tsx:260` target heading,
  `:374` lock before callout text, `:397` arrow, `:440,442,446` rocket/swords/arrow,
  350/408 on buttons. (`SpaceCannonResponseWindow.tsx` bolt/target heading icons were
  removed in attempt 2 — that file is in scope for those two; the rest stays skipped.)
- `invasion/InvasionPanelBody.tsx:167,722` rocket on buttons, `:836,874` flag before
  "Finish invasion" text, stepper minus/plus.
- `production/IntegratedEconomy.tsx:212` arrow before a system name in a text row, `:275`
  pin before "Click a highlighted…", `:307` target on a button.
- `production/ProductionOverlay.tsx:97` factory icon prop, `:139` factory heading.
- `production/ProductionPanelBody.tsx:890-892` alert/check/info before cost text, `:956`
  arrow, `:1031-1039` large factory/cards/planet art; 918 trash on the Clear button.
- `technology/TechnologyOverlay.tsx:173,175,177,1149,1155` check/lock/sparkles before
  sentences, `:433` check beside the researched row, `:361,389,595,1045` cpu headings;
  bolt/eye/back/decline on buttons.
- `pages/GameMapPage.tsx` emoji in the page title (ticket audit).
- `ds/FullscreenWindow*`, `GameScreen/gameScreen.css`: not edited (designer-owned); the
  guard exception for them was removed in attempt 3 — they are scanned like every file
  and carry no pictogram characters in text. No text-context Tabler icons found there
  in the inventory scan.
- `BottomHandDock/BottomHandDock.module.css:872` `.cardLockReason svg` (designer file,
  not edited — attempt 3, point 3).

### Unsure cases kept (possible user calls)

- `VpToken` faces: Tabler glyphs removed; tokens now show progress text only (secret-token
  mask image kept as game art). Source meaning is in the tooltip/aria-label. Shot 05 shows
  the sparser track.
- `AchievementCard`: badge glyph removed though the ticket notes "a badge that is the medal
  itself stays" — the tag word remains; flagging in case the medal badge should stay.
- Kept on controls despite audit lines: `GameStatePanel` ACTION_KINDS tab icons (tabs),
  `Seats` crown ("in the lead", aria-labelled, inside the seat button) and played tick,
  `Outcomes` thumb/tick icons inside selectable outcome buttons.
- Kept as value/object symbols: LoadTransportModal package before "loaded/capacity",
  TradingTable exchange arrow between the two trade columns, FactionSummary generic card
  icon in component tiles, DeckInspector flame/stack pile art, UpdateNeededScreen 64px
  alert (empty-state art), expedition slice icons (inside buttons with label+cost words).
- Guard line exemptions (control glyphs, listed with reasons in the test): chosen-option
  ticks, select/fold marks, back/prev/next arrows on buttons and links, Milty done-chip tick.

### QA

- `uv run pytest -q tests/test_card_labels.py tests/test_components.py tests/test_activity.py tests/factions/test_ralnel.py` → 268 passed.
- `uv run ruff check src/core` → All checks passed. `uv run mypy src/core` → Success, 287 files.
- `npx tsc --noEmit -p tsconfig.app.json` → clean. `npx eslint src` → clean.
- `npx vitest --run src` → first run 8 failed/4394 passed (the icon/arrow assertions above,
  updated to the new words); after the fix run: **536 files, 4402 tests passed**.
- `npm run build` → built (chunk-size warning only).
- No Playwright run and no full pytest, per instructions. `tests/test_tickets.py` not run
  (ticket edited only for status/Result; format follows the template).

### Attempt 2 — review rework (both reviews: CHANGES_REQUESTED)

A. Restored what was not "an icon beside text":
- `scoreSources`/`VpToken`: token-face glyphs (Custodians shield, Crown, Latvinia book,
  Shard diamond, Styx planet, Agenda gavel, Relic flame) restored with `.icon` CSS.
- `AchievementCard`: round medal badge + `.badge` CSS restored (tag text unchanged).

B. Broken, fixed:
- `frontend/e2e/milty-draft.e2e.ts`: crown assertion line dropped, comment fixed
  (the "Position 1 (Speaker)" check above it stays). Grepped `frontend/e2e` for every
  changed text/icon — no other hits (remaining arrows are in comments/test titles).
- `SeatBoard`: two-column crown grid removed from `.seatSpeaker` (seat centred again);
  both views now show a visible "SPEAKER" word inside the hex (`aria-hidden`, scaled to
  fit the clip-path; the button's accessible name already says Speaker, so SR hears it once).
- `CommandWing` fleet pool: visible text is now "Full 4/4" (no wrap); the full sentence
  is in the `title`. Shot below.
- `EventChips`: `.brk`/`.abl`/`.law` left padding now equals right padding.

C. Missed, fixed:
- Die arrows `{"\u2192"}` in `invasionUi.tsx` and `SpaceCannonParts.tsx` → " to ".
  Space Cannon results log now reads "Sol fired at Hacan" (was arrow → my "to").
- Icons in text removed: `PairsField` chip arrow → "to", `StatusPhasePanel` fleet-pool
  triangle, `BattleCenter` volley dice / retreat run / withdrew-back arrows, `HandCard`
  clock+lock before footer sentences, `UnitDetailsSections` upgrade arrow, `ForceRow`
  target, `AgendaMapPick` pin, `TurnControls` slot bolt + tactical crosshair,
  `SpaceCannonResponseWindow` bolt + target (that file is in scope; its guard exception
  is gone too). Also `ObjectiveDetailsCard` scored check → the word "Scored".
- Second icon inventory outside the skipped files: everything left sits on a control
  (button/tab/menu item/leftSection/icon-only button), is a step/done tick with an
  aria word, a drag grip, a unit/token badge, card/tile/pile art, or a value symbol
  beside its number — each kept with that reason in code context. `TechnologyOverlay.tsx:433`
  (check with aria-label "Researched this action") is added to the skipped list below.
- Backend ` -> ` labels → " to " (values/ids untouched): `agendas_pax_1.py:1137`,
  `agendas_pax_3.py:1279`, `technologies_pax.py:1820`, `arborec.py:243,394`,
  `hacan.py:519`, `sardakk.py:672`, `yin.py:632`. No code or test parses these labels
  (only type annotations/comments contain `->` elsewhere).

D. Guard and tests:
- `noPictograms.test.ts` now also catches escapes: `\u2192`, `\u{2192}`, `&rarr;`,
  `&#8594;`, `&#x2192;` and CSS `"\2192"` in `content:`. Whole-file ticket exceptions
  reduced to `pages/GameMapPage.tsx` only (the other 17 covered no pictograms — guard
  stays green without them). The two `FILE_EXCEPTIONS` stay: `dsCodex.ts` is asset card
  text, `uiSounds.ts` is a never-rendered detector regex.
- Anti-vacuity (escape): put `{"\u2192"}` into both Fleet Pool labels → guard red
  (`FleetPoolWarning.tsx:64/:152 …{"\u2192"}`), restored with the edit tool → green.
- `SeatBoard.test`: exactly one visible "Speaker" in the speaker test (both views of the
  board), zero when the speaker is random. `DecisionFields.test`: fixture label is now
  "jord to mr" and the assertion checks the rendered stepper label "Jord to Mecatol Rex"
  after the clicks (the old `/→/` group query could never fail). `UnitMovesField.test`
  fixture label → "Cruiser to …".

E. Wording and leftovers:
- `EmpireDock` tip rows: tone prefix ("Tip:"/"Warning:") removed — the sentences carry
  the tone, the left border keeps the colour. `card_previews.py:33`: "gain 3 trade goods"
  (plus dropped; test updated). `StrategyCardPicker` SpeakerRow: "Speaker" once (row
  label); the chosen chip now reads "Current" so it is recognisable without colour alone
  (aria-pressed already carried it for SR).
- Deleted as unused (grep-verified): `.icon` in `TableRoll.module.css`, `.trophy` and
  `.combat svg` in `GameEventPanel.module.css`, `.icon` selectors in
  `AbilityPrompts.module.css` (337/382, `.kind` kept), `.nbrs svg` in `RailParts.module.css`,
  `.moveHint svg` in `GameStatePanel.module.css`, `.hint svg`/`.hintPassed svg` plus
  `.slotEmpty svg`/`.tacticalLive svg` in `TurnControls.module.css`, `.finished svg` in
  `Callout.module.css`. (`.warn svg` does not exist in StatusPhasePanel CSS; nothing to delete.)
- `NowCallout` `icon` prop deleted (no caller passed it). VpToken's unreachable
  `return null` is gone with the restored glyph union.
- One-field wrappers flattened: `HistoryPanel.describe` returns a plain string,
  `KIND_STYLE` → `KIND_TONE: Record<ActivityKind, string>`. Stray blank lines removed in
  AbilityPrompts/HandReactionPrompts/ThundersEdgeOverlay, TurnControls hint indentation
  fixed, and the bracketed docstring tail in `card_labels.py:75` rewritten.

#### QA (attempt 2)

- `uv run pytest -q tests/test_card_labels.py tests/test_components.py tests/test_activity.py tests/factions/test_ralnel.py tests/factions/test_arborec.py tests/factions/test_hacan.py tests/factions/test_sardakk.py tests/factions/test_yin.py tests/test_pax_agendas_1.py tests/test_pax_agendas_3.py` → **517 passed**.
- `uv run pytest -q tests/factions/test_flows_arborec.py tests/factions/test_flows_hacan.py tests/factions/test_flows_sardakk.py tests/factions/test_flows_yin.py tests/factions/test_flows_ralnel.py tests/test_technologies_smoke.py` → **146 passed**.
- `uv run ruff check src/core` clean; `uv run mypy src/core` clean (287 files).
- `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src` clean.
- `npx vitest --run src` → 536 files, 4401 passed, 1 failed (`minFontSize` on the new
  seat word at 10px); word raised to the 12px floor, targeted rerun green
  (`minFontSize`, `SeatBoard`, `noPictograms`: 12 passed). No other failure in the full run.
- `npm run build` green. No Playwright this round (orchestrator runs milty-draft), no full pytest.

### Attempt 3 — small rework (both reviews confirm attempt 2 list resolved except this)

1. SeatBoard word: the scaled/uppercase "SPEAKER" inside the hex is gone. The word now
   sits **beside the hex** (below its lower vertex, sibling of the button with the same
   `hexBox`), title case "Speaker", no transform, `font-size: max(12px, 3cqw)`.
   Measured with `getBoundingClientRect` on the word's text range: largest board
   (2560×1440, board 479 px wide) — text height **19 px**, width 56.9 px, font 13.26 px;
   smallest board (1366×768, board 326 px) — text height **13 px**, width 40.5 px,
   font 12 px. Both at a real 12 px+. New lobby shot: `r3-largest2.png` /
   `r3-smallest2.png` in the shots folder below.
2. `TutorialTour`: `IconPlayerPause` before the paused text removed, its import removed,
   `.offerIcon` in `TutorialTour.module.css` deleted.
3. Dead/double CSS deleted: duplicate `.icon svg` copy in `VpToken.module.css` (one copy
   kept; the `.icon` grid rule itself was restored in the closing list — see below),
   `.warn svg` in `FleetPoolWarning.module.css`, `.hint svg` in `HowToPlayModal.module.css`.
   `.cardLockReason svg` in `BottomHandDock.module.css:872` is a designer file — not edited,
   added to the skipped list above for T-0877.
4. Modified dice: the gap before "to" is CSS now — `.dieMod` has `margin-left: 4px` in both
   `SpaceCannonStepPanel.module.css` and `InvasionOverlay.module.css` (neither is a skipped
   designer file), and the strings are `to {result}` without a leading space. No more "7to 6".
5. Guard (`noPictograms.test.ts`): one `RANGES` definition drives both the character regex
   and the escape decoder (`isPictogramCodePoint`); exempt control glyphs are **removed
   from the line** before checking, so an emoji sharing the line is still caught;
   surrogate pairs (`\ud83d\ude80`) decode in `findEscape`; a table test covers JS,
   HTML-entity and CSS escape samples plus negatives.
6. Tests: new `SpaceCannonLog.test.tsx` asserts the cannon log row reads
   "Sol fired at Hacan" (the panel test file mocks `SpaceCannonParts`, so the log test
   lives in its own file). Indentation fixed in `TurnControls.tsx` (tactical-live span,
   turn-hint span) and `UnitDetailsSections.tsx` (upgrade name).
7. Corrections to the Attempt 1 record above (so T-0877/T-0878 inherit a true list):
   token faces were restored in attempt 2 (the "scoreSources glyphs removed" line stands
   corrected by attempt 2-A); the AchievementCard medal badge was restored (attempt 2-A);
   `EmpireDock` tip tone words were removed again in attempt 2-E (tone is colour/sort only);
   `SpaceCannonResponseWindow` bolt/target were removed in attempt 2-C (in scope — the
   skipped-list bullet above is corrected); the `FullscreenWindow` guard exception was
   removed in attempt 3 (file scanned, still unedited — bullet above corrected).

#### QA (attempt 3)

- `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint <changed frontend files>` clean.
- `npx vitest --run src/domains/setup src/domains/tutorial src/domains/game-shell src/domains/invasion src/domains/map src/domains/objectives src/styles`
  → first run 2 failed / 1908 passed (SeatBoard speaker assertion — word is now beside the
  button, updated to the aria-label + one visible "Speaker"; the new cannon-log test, moved
  to `SpaceCannonLog.test.tsx` because the panel test mocks that module). Targeted reruns
  green; no other failure in the folder run. Backend unchanged: no pytest.

#### Shots (attempt 3)

`C:\Users\Karol\AppData\Local\Temp\opencode\t876shots\r3-largest2.png` (2560×1440) and
`r3-smallest2.png` (1366×768) — lobby seat board with the gold "Speaker" word under the P1
hex at both sizes, viewed myself. Shot servers stopped.

#### Shots (attempt 2, 2560×1440, own ports 8716/8717, copied saves)

Viewed myself, in `C:\Users\Karol\AppData\Local\Temp\opencode\t876shots\`:
- `r2-19-scored-track.png` — score track with scored (filled I/II) tokens and shield glyphs.
- `r2-16-epilogue-scroll.png` — Hall of Honors achievement cards with medal badges.
- `r2-23-lobby-speaker.png` — lobby seat board, P1 hex shows SPEAKER inside the hex.
- `r2-07-fleetfull.png` — command sheet, fleet triangle reads "Full 3/3" on one line.
Bonus: `r2-14-scored-track.png` shows the clean secondary-ability modal ("Cost: 1 command
token…", no coin/triangle). Shot servers stopped; user game and `saves/` untouched.

### Closing list — after Attempt 3 (orchestrator finish)

Speaker position finished first: the word stands wholly outside the hex under its flat
bottom edge (top seat and side seats) or above the flat top edge (bottom seat 4, where
below would touch the "Map preview" caption). No transform, no uppercase. Measured with
`getBoundingClientRect` (word text range against the speaker hex button): gap below the
hex **+3.41 px** at the largest board (479 px) and **+2.67 px** at the smallest (326 px);
gap above the bottom hex **+3.83 px** largest, **+2.17 px** smallest; no overlap with any
other seat's button in any case (P5 bottom-left: caption gap 105 px at largest). The CSS
comment now says the hexes are flat at the bottom (no "bottom vertex"). Shots
`r4-p1-top.png`, `r4-p2-side.png`, `r4-p5-bottomleft.png`, `r4-p4-bottom.png`,
`r4-p1-small.png`, `r4-p4-small.png` in the shots folder, viewed myself. Note on 8
players: `SeatBoard` has fixed six corners (`SEAT_CORNERS`) and the lobby creator caps
at 6 players, so there is no 8-seat board in this component to place the word on; the
geometry measured above is per-hex and identical at any board size.

1. `VpToken.module.css` restored: the `.icon { display: grid; place-items: center; }`
   rule is back (used by `VpToken.tsx:18`); `git diff HEAD` on the file is empty.
2. Modified dice now carry a real space in the DOM: `{value}{" "}` outside the `<small>`
   in `SpaceCannonParts.tsx` and `invasionUi.tsx`, so a modified die's text content is
   "7 to 6". Die margins are back to HEAD values (2 px / none) — the space itself makes
   the visual gap. New test in `SpaceCannonLog.test.tsx` asserts the die text.
3. `SeatBoard.tsx`: the Speaker word is one `SpeakerWord` component used by both branches;
   `z-index: 3` dropped (the word follows its button in the DOM and measured overlaps
   stay empty). Crown wording removed from `SeatBoard.tsx` speakerIndex comment and the
   `SeatBoard.test.tsx` header.
4. Dead CSS deleted after grepping the importing tsx files: `.banner svg` in
   `SpaceCannonStepPanel.module.css` (`.banner` used in `SpaceCannonStepPanel.tsx`, no svg
   inside it now) and `.mini .square[data-win]::after` in `ScoreTracker.module.css`
   (`mini`/`square` used in `ScoreTracker.tsx`; the rule only suppressed the already-deleted
   star). The arrow comment at `SpaceCannonStepPanel.module.css:444` now reads "6 to 5".
5. `SpaceCannonStepPanel.test.tsx`: lone trailing blank line reverted. Guard comment now
   states what is really skipped (dev-only pages `pages/Dev*` and main-menu pages
   `pages/home/*`); helper renamed `isOutOfScopePage`.
6. Ticket lines corrected: the VpToken CSS line (Attempt 3, point 3) and the test file
   name (`SpaceCannonLog.test.tsx`, Attempt 3 QA).

#### Deleted-CSS audit (whole ticket, `git diff HEAD -- "*.css"`)

Every selector deleted or reduced by this ticket, checked against the tsx files that
import its module (`styles.<class>` / `classes.<class>`):

| File | Deleted selector | Still used? |
|---|---|---|
| ChronicleBook.module.css | `.node`; `.timeline::before` + timeline left padding | `.entry`/`.timeline` used — base rules kept |
| TableRoll.module.css | `.icon` | unused |
| ActivityPanel.module.css | `.kind` | unused |
| RecentActivity.module.css | `.icon` | unused |
| EventChips.module.css | `.core`, `.well`, `.seal` | unused |
| GameEventPanel.module.css | `.trophy`; `.combat svg` | `.trophy` unused; `.combat` used (EventBody, SubEventList) — base kept |
| GameStatePanel.module.css | `.trophy`, `.seal`; `.moveHint svg` | `.moveHint` used (MovementStepPanel) — base kept |
| HistoryPanel.module.css | `.dot`, `.icon` | unused |
| PhaseNoticePanel.module.css | `.icon` | unused |
| SpaceCannonStepPanel.module.css | `.banner svg` | `.banner` used (SpaceCannonStepPanel) — base kept |
| TurnControls.module.css | `.hint svg`, `.hintPassed svg`, `.slotEmpty svg`, `.tacticalLive svg` | all four classes used (TurnControls) — bases kept |
| FleetPoolWarning.module.css | `.warn svg` | `.warn` used — base kept |
| MoveRouteBox.module.css | `.path li + li::before` (content arrow) | `.path` used — base kept |
| ScoreTracker.module.css | `.square[data-win]::after` (★), `.mini …::after` override | `.square`/`.mini` used (ScoreTracker) — bases kept |
| AbilityPrompts.module.css | `.icon`; `.chip[data-tone] .icon` selectors | `.chip` used — base kept, `.icon` descendant unused |
| HyperlaneConsent.module.css | `.pin` | unused |
| Leader.module.css | `.lock` | unused |
| PlayerTab.module.css | `.tipIcon` | unused |
| SheetUnit.module.css | `.keywords li::before` | `.keywords` used — base kept |
| RailParts.module.css | `.nbrs svg` | `.nbrs` used (Neighbors) — base kept |
| PlayerDeck.module.css | `.lhLead::before` | `.lhLead` used — base kept |
| SeatBoard.module.css | `.speakerMark`; `.seatSpeaker` grid props; `.seatSpeaker .seatName` | `.seatSpeaker`/`.seatName` used — bases kept |
| SeatRow.module.css | `.badgeSpeaker::before` | `.badgeSpeaker` used ("Speaker" badge text) — base kept |
| MiltyDraft.module.css | `.speakerCrown` | unused |
| StrategyPrompt.module.css | `.lawNoticeIcon` | unused |
| Callout.module.css | `.finished svg` | `.finished` used (MilestoneTips) — base kept |
| HowToPlayModal.module.css | `.hint svg` | `.hint` used — base kept |
| TutorialTour.module.css | `.offerIcon` | unused |
| StrategyCardPicker.module.css | `.speakerCrown` | unused |
| VpToken.module.css | duplicate `.icon svg` copy only | `.icon` + `.icon svg` used (`VpToken.tsx:18`) — file identical to HEAD |

#### QA (closing list)

- `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint <changed files>` clean.
- `npx vitest --run src/domains/setup src/domains/objectives src/domains/game-shell src/domains/invasion src/styles`
  → **177 files, 1449 tests passed** (first run green; targeted runs of `SeatBoard`,
  `SpaceCannonLog`, `SpaceCannonStepPanel`, `noPictograms` during the work also green).
- Shots: `r4-*.png` in the shots folder (see above), viewed myself. Servers stopped.

### Orchestrator (2026-12-24)

- Closing list read by the orchestrator, no further review round. Shot check: OK (`r2-19-scored-track`, `r2-16-epilogue-scroll`, `r2-07-fleetfull`, `r4-p1-top`, `r4-p2-side`, `r4-p4-bottom`).
- QA: pytest 358 passed (ticket list, arborec, hacan, sardakk, yin); ruff and mypy on `src/core` clean; tsc and eslint clean; Vitest 4417 passed; build green; Playwright `milty-draft` 3 passed.
- The backend needs a restart (labels).
