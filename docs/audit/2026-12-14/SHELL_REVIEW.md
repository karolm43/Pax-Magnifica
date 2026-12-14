# Shell and scene visual review (T-0524)

Date: 2026-12-14. Source runs (HEAD `45dc83ce` + in-flight T-0520 working tree, see caveats):

- `npm run e2e:shell` - 6 screens x 1366x768 / 1920x1080, 12 shots, gallery `fuzz_reports/shell/shots/index.html`.
  Automated checks: 0 findings (no overflow, no text < 12 px, no clipped button, no console errors). Every problem
  below is visual only.
- `AUDIT_ONLY=exploration,relic,production,invasion,agenda,technology npm run e2e:windows` - 117/117 tests, 222 shots,
  gallery `fuzz_reports/windows/shots/index.html`.

Method: three Muse Ember eye reviews (shell 12 shots; production / invasion / technology / status 84 shots; agenda
166 shots, first save of each key at both widths + sidecars for the rest), then Opus verification of a sample on the
images. Column **V**: `ok` = verified by Opus on the image, `x` = rejected, `?` = reviewer only (not re-checked; treat
reviewer dx/dy as rough).

Caveats:
- The sweep served the working tree while designer ticket T-0520 (HUD bottom stack) was in progress. Hand-dock
  findings (AG-19, AG-30, SC-19, part of SC-07) must be re-checked after T-0520 lands.
- No save in the corpus holds an exploration reveal or a relic reveal scene, so neither was photographed. The relic
  reveal also has no `data-fullscreen-overlay` marker (T-0523 note), so the `centred` check cannot see it.
- The `centred` check measures multi-child fullscreen scenes (production, battle, invasion, technology, council) at the
  root, so they pass vacuously. Those scenes are judged by eye here.
- Reviewer dx values for floating windows at 1366 were wrong in the one case Opus measured (AG-06: window x 404-962,
  centred). Treat every `?` dx/dy as unconfirmed.

## Pre-game screens (shell)

| ID | Screen | Width | What is wrong | dx/dy | File hint | V |
|---|---|---|---|---|---|---|
| SH-01 | menu | both | Title, pitch and nav are one right-anchored column; the middle 35-40 % of the frame is empty art. | nav centre +457 / +678 vs viewport centre | `pages/MainMenu.module.css:25-33,64-75` | ok |
| SH-02 | menu | 1366 | Stats, footer, channel prev/next are below the fold; the quote attribution ("- Ahk-Syl Siven") is cut by the bottom edge. Two nested scrollers (`.layout` + `.menuColumn`). | - | `MainMenu.module.css:12-15,64-72,499-510` | ok |
| SH-03 | menu | 1366 vs 1920 | Different furniture per width: channel buttons, voice button and the stats footer show at 1920 only. | - | `MainMenu.module.css:421-436` | ? |
| SH-04 | menu | both | Profile chip is top-left; `MainMenu.tsx:99` says top-right. | - | `MainMenu.module.css:369-373` | ok |
| SH-05 | menu | both | Disabled "Game history" and all nav captions are low-contrast grey over busy ship art. | - | `MainMenu.module.css:236-242,268-273` | ok |
| SH-06 | menu | 1920 | Voice-play button floats over the figure, detached from the quote block. | - | `MainMenu.module.css:55-75` | ? |
| SH-07 | menu | both | Large dead area centre/bottom-centre between the quote (bottom-left) and the nav (right). | - | `MainMenu.module.css:30-33` | ok |
| SH-08 | menu | both | `.nav{margin-right:-20px}` gives inconsistent right gaps (35 px at 1366, 52 px at 1920). | - | `MainMenu.module.css:73,169-177` | ? |
| SH-09 | lobby browser | both | Tabs, search and status sit straight on the artwork with no backing panel. | - | `domains/network/LobbyBrowser.module.css:7-17,82-89` | ? |
| SH-10 | lobby browser | 1920 | Search field stretches ~750 px of empty input (310 px at 1366). | - | `LobbyBrowser.module.css:82-89,327-330` | ? |
| SH-11 | lobby browser | both | Dead areas: empty sidebar bottom 40 %, ~300 px gap between the empty-state text and "Join by address". | - | `LobbyBrowser.module.css:68-80,487-495` | ? |
| SH-12 | lobby browser | 1366 vs 1920 | "Listed" card wraps differently because the sidebar jumps 341 -> 420 px. | - | `LobbyBrowser.module.css:69,170` | ? |
| SH-13 | lobby room | 1366 | Seat 1 is scrolled out of view; the list starts at Seat 2 while Start game is on screen. | - | `setup/room/LobbyRoom.module.css:220-229` | ok |
| SH-14 | lobby room | both | Three independently scrolling columns; settings cut at Undo (1366) / Faction pool (1920). | - | `LobbyRoom.module.css:193-196,220-237` | ok |
| SH-15 | lobby room | 1920 | ~225 px dead gap inside each seat row; faction pill 630 px wide (290 px at 1366). | - | `setup/room/SeatRow.module.css`, `LobbyRoom.module.css:190` | ? |
| SH-16 | lobby room | both | Seat cards are transparent over the art; "Open seat / Random faction" text sits on the lion's face. | - | `LobbyRoom.module.css:203-210` | ok |
| SH-17 | lobby room | both | Chat column ~90 % empty. | - | `LobbyRoom.module.css:231-237` | ok |
| SH-18 | faction picker (before) | both | Panel not centred in the free area and reaches above the 114 px top bar. | dx 0, dy -57 (measured) | `setup/room/FactionPickerModal.module.css:7-15` | ? |
| SH-19 | faction picker (before) | 1366 | Three nested scrollers; summary cut mid-heading; "Choose for seat 1" not visible (y 3535 in its box). | - | `FactionPickerModal.module.css:28-36,227-241` | ? |
| SH-20 | faction picker (before) | 1920 | Stage quote clipped mid-sentence (240 px stage, overflow hidden). | - | `FactionPickerModal.module.css:212-225` | ? |
| SH-21 | faction picker (before) | both | Lore slot is 12 px two-column text, last line faded, orphan heading. | - | `setup/FactionBackdrop.tsx:407-443` | ? |
| SH-22 | faction picker (before) | both | Stage mostly empty black; portrait only a left sliver. | - | `FactionPickerModal.module.css:212-225` | ? |
| SH-23 | codex | both | Top bar: back link at x16, tabs from x812 / x1366, empty middle. | - | `pages/public/codex/CodexGallery.module.css:57-64` | ok |
| SH-24 | codex | 1366 vs 1920 | Same 5-across 221 px cards at both widths; 376 px side margins at 1920. | - | `CodexGallery.module.css:59` | ? |
| SH-25 | codex | both | Card rows 2-3 cut by the fold mid-portrait. | - | `CodexGallery.module.css:13-18,57-64` | ? |
| SH-26 | codex | both | A gold focus/selection border on a random card (Arborec / Sardakk) with no reason. | - | `CodexGallery.module.css:70ff` | ? |
| SH-27 | codex Sol | both | Stage ~60 % empty gradient; portrait a left sliver; the quote box covers the figure's head. | - | `domains/setup/preview/FactionPreview.module.css:21-33` (T-0526) | ok |
| SH-28 | codex Sol | both | Voice buttons show joined ids: "Homedefense", "Homeinvasion", "Defenseoutnumbered", "Offensesuperior", "Orbitaldrop". | - | `setup/preview/VoiceStrip.tsx` | ok |
| SH-29 | codex Sol | both | Lore body and bronze sub-headings are very low contrast on black; "Lore" heading at the fold at 1366. | - | `FactionPreview.module.css:46ff` | ok |
| SH-30 | codex Sol | both | "Try it" is a small 58x32 button alone at the top right. | - | `pages/public/codex/FactionCodexPage.module.css:37-42` | ok |

### Main menu - what to change (input for the director's menu ticket)

- Centre the composition (a max-width centred group, like the codex 1168 px column) or balance the transmission block
  so title + nav + quote read as one group; no right-only column (SH-01, SH-07).
- Remove `.nav{margin-right:-20px}`; nav, logo rule and stats share one right edge inside the padding (SH-08).
- One scroll area: either the outer `.layout` or the column, and fit the column at 768 px height (SH-02, SH-03).
- `.below` gets a centred max width aligned with the hero (Learn tiles, saga card).
- Profile chip: pick one corner and fix the other file (SH-04).
- Caption / disabled contrast: darken behind the whole nav column or lighten the captions (SH-05).
- Dock quote + play + channel buttons as one bottom-left block (SH-02, SH-06).

## Scenes and decision windows

| ID | Screen / key | Width | What is wrong | dx/dy | File hint | V |
|---|---|---|---|---|---|---|
| SC-01 | reaction pause over Technology research | both | Reaction banner text column collapses to ~64 px: one word per line, "The Uni..."; the banner covers the Technology header counters and the top of the tree. Sidecar `no-clipped-text` fail. | - | `game-shell/components/BottomHandDock/ReactionBannerShell.tsx`, `technology/TechnologyOverlay.module.css` | ok |
| SC-02 | Technology research | both | Tree cut at the panel bottom: tier-3 tiles and unit upgrades sliced, no scroll cue. `no-clipped-button` 12 (1366) / 3 (1920). | - | `technology/TechnologyOverlay.module.css` (after T-0499) | ok |
| SC-03 | Technology research under a reaction banner | both | Same as SC-02, worse: 16 / 9 buttons cut. | - | same | ? |
| SC-04 | Technology research | both | Right detail pane (~40 % width) empty except the hint while the tree is cut. | - | same | ok |
| SC-05 | reaction pause at invasion start | both | Banner covers the invasion header step chip and the instruction strip. | - | `invasion/InvasionOverlay.module.css`, `ReactionBannerShell.tsx` | ? |
| SC-06 | invasion planet card | 1366 / 1920 | Card left of centre at 1366; at 1920 hangs high with ~200 px empty top and tall empty Defenders/Landed boxes. | ~-100 px (eye) | `invasion/InvasionOverlay.module.css` | ? |
| SC-07 | Status REDISTRIBUTE | 1366 | Window short (434 px, top-anchored), cards cut at its bottom with only the More-below pill as cue, while free space remains below. | dy -128 | `StatusPhasePanel/StatusPhasePanel.module.css:148` | ok |
| SC-08 | Status REDISTRIBUTE | 1920 | Window bottom-anchored; dead empty grid cell bottom-right in 3-player games. | dy +30 | same | ? |
| SC-09 | Status SCORE_OBJECTIVES | 1366 | Same fixed short rect; an objective card cut mid-card; secret objectives below the fold. | dy -128 | same | ? |
| SC-10 | Status SCORE_OBJECTIVES | 1920 | Window in the lower half of the free area; bottom edge over the hand dock / strategy cards. | dy +174 | same | ? |
| SC-11 | Fleet pool exceeded (production) | both | Modal top-anchored at y122 (top third at 1920); chamfered bottom corners; at 1366 covers the production total-cost box. | dy -204 / -48 | `shared/ui/AppModal.tsx`, `production/ProductionOverlay.module.css` | ? |
| SC-12 | production units grid | 1366 | Next-row unit cards sliced at the panel bottom, no scroll cue; second warning line cut. | - | `production/ProductionOverlay.module.css` | ? |
| SC-13 | production capacity column | 1366 | "Place ground forces on" buttons cut at the column bottom. | - | same | ? |
| SC-14 | production funds column | 1366 | Second planet row cut, trade goods row below the fold, no cue. | - | same | ? |
| SC-15 | production (all) | 1920 | Capacity and Funds columns ~45-50 % empty (fixed three-column shell). | - | same | ? |
| SC-16 | production subtitle | both | Grey instruction subtitle low contrast over the starfield. | - | same | ? |
| SC-17 | combat window under a production grant | both | The space-combat window is completely hidden behind the fullscreen production scene; nothing says combat is pending. Sidecar `stacked` passes by design. | - | `battle/BattleOverlay.module.css`, `production/ProductionOverlay.module.css`, `styles/zIndexVariables.css` | ? |
| SC-18 | agenda window under a production grant | both | Same hidden-underneath pattern with the Galactic Council. | - | `agenda/AgendaOverlay.module.css` | ? |
| SC-19 | Galactic Council with offers | 1366 | Council bottom panel covers the hand dock (30 px sliver visible). Re-check after T-0520. | - | `agenda/AgendaOverlay.module.css` | ? |
| AG-01 | Council scenes | 1366 | Reported top-heavy dead band above the status strip. | - | `agenda/CouncilWindow.tsx` | x (gap ~35 px at 1366) |
| AG-02 | Council scenes | 1920 | Same, ~250 px dead band. | dy ~-170 | same | ? |
| AG-03 | Council vote tray | both | Planet tiles squeezed to ~35 px vertical slivers with rotated names (Jord), next to a ~500 px empty tray area. | - | `agenda/VoteStep.tsx`, `agenda/Ballot.tsx` | ok |
| AG-04 | Council seat cards | both | Reported "empty squares" under "to spend". | - | `agenda/Senate.tsx` | x (planet pips, not missing glyphs) |
| AG-05 | Council bottom tray | both | Reported clipped by the viewport bottom. | - | `agenda/AgendaOverlay.module.css` | ? (not seen in the VOTE shot) |
| AG-06 | Politics agenda order | 1366 | "To bottom" / "Place the cards" below the window fold (More-below cue present). The window itself is centred. | dx 0 (Opus) | `strategy/cards/Politics.tsx`, `AppModal.tsx` | ok |
| AG-07 | Politics drawn action cards | both | Card labels clipped ("Courageou...", "AFTE..."); right half "Bottom of the deck" mostly empty. Sidecar `no-clipped-text` fail. | - | `strategy/cards/Politics.tsx` | ok |
| AG-08 | Technology research (agenda saves) | 1366 | = SC-02. | - | - | ok |
| AG-10 | Capacity exceeded modal | 1366 | Reported left of centre, covers the units panel. | dx ~-141 | `map/components/RemovalWindowModal.tsx` | ? |
| AG-11 | Capacity modal + sustain pause | 1366 | Bottom row (Reset / Remove) under the hand dock; More-below pill over the warning line. | - | same, `shared/ui/MoreBelow` | ? |
| AG-12 | Fleet pool modal over the Council | 1366 | Covers the agenda card and outcome boxes; bottom edge over the status strip. | - | same | ? |
| AG-14 | commodities pause window | 1366 | Bottom-right corner over the hand dock. | - | `AppModal.tsx` | ? |
| AG-15 | held play over a strategy secondary | 1366 | "Don't follow" cut; More-below pill over the cost line. | - | `AppModal.tsx`, `MoreBelow` | ? |
| AG-16 | held play + reaction pause | both | Two stacked banners ("You play" + "Reaction window") with duplicate timers, ~110 px of the top slot. | - | `BottomHandDock/{ReactionPauseBanner,HeldPlayBanner}.tsx` | ? |
| AG-17 | held play over combat | both | Banner covers the combat header title. | - | same, `battle/BattleFleet.tsx` | ? |
| AG-18 | combat round 2 | both | Battle summary below the fold; "Fleet withdrew" caption unreadable over planet art. | - | `battle/BattleFleet.tsx:730,1023` | ? |
| AG-19 | hand dock during held plays | both | Dock a large mostly-empty panel over the left sidebar; card labels cut by the viewport. Re-check after T-0520. | - | `BottomHandDock/BottomHandDock.tsx` | ? |
| AG-20 | Sabotage window | both | No visible heading (sidecar `visible-title` fail, 10 shots). | - | `BottomHandDock/HeldPlayBanner.tsx:87` | ? |
| AG-21 | votes-cast pause, long agenda | 1366 | More-below pill hides the "Against:" text. | - | `agenda/AgendaCard.tsx`, `AgendaOverlay.module.css:354` | ? |
| AG-22 | research offer over agenda | 1366 | More-below pill over the agenda flavour text. | - | `agenda/AgendaCard.tsx` | ? |
| AG-23 | Council footer | both | Footer mostly empty: resolved list left, hint far right, ~900 px void. | - | `agenda/CouncilStatus.tsx`, `AgendaHistory.tsx` | ? |
| AG-24 | setup OBJECTIVES | 1920 | Sidecar `centred` fail. | dy -74 (measured) | `agenda/AgendaOverlay.module.css` (setup overlay) | ? |
| AG-25 | setup OBJECTIVES | 1366 | Same upward shift by eye (sidecar passes). | dy ~-71 | same | ? |
| AG-26 | tactical PRODUCTION | 1366 | Units second row half-cut, planet tiles ~35 px slivers. | - | `production/**` | ? |
| AG-27 | combat assign hits | 1366 | Defender roll rows cut at the card bottom (cue present); "Assign hits" wraps. | - | `battle/BattleOverlay.module.css` | ? |
| AG-28 | invasion BOMBARDMENT | both | "Attacker" label under ship art; ship marker detached at 1920; oversized empty boxes. | - | `invasion/**` | ? |
| AG-29 | Thunders Edge ingress | 1366 | "Click a highlighted system" but the highlighted systems sit behind the hand dock. | - | `map/**` | ? |
| AG-30 | Thunders Edge placement | 1366 | Hand dock covers the sidebar text; card labels cut. Re-check after T-0520. | - | `BottomHandDock/BottomHandDock.tsx` | ? |

## Patterns for the director

1. **Fullscreen scenes are not a shared shell.** Exploration, relic (T-0529), production, invasion, battle, technology
   and council each lay out alone: content cut at the bottom without a cue (SC-02, SC-12..14, AG-26/27), dead empty
   columns (SC-04, SC-15, AG-23), banner covering the scene header (SC-01, SC-05, AG-17). The T-0529 shell should own
   banner clearance, centring and the scroll cue; the remaining scenes then migrate onto it.
2. **Reaction banner narrow-column bug (SC-01)**: the banner's text column collapses to ~64 px over Technology. Own
   ticket, independent of the shell.
3. **Status window is a short top/bottom-anchored rect** (SC-07..10) that cuts content while free space remains.
4. **Stacked fullscreen scenes hide pending windows** (SC-17, SC-18): nothing tells the player combat or the council
   waits under production.
5. **Squeezed planet tiles** in the Council vote tray and tactical production (AG-03, AG-26): the same planet-tile
   component at a too-small width.
6. **Lobby room**: three scrollers, transparent seat cards, Seat 1 scrolled away (SH-13..17) - covered by T-0527/T-0528.
7. **Codex / preview**: stage mostly empty, quote over the face, joined voice labels, low-contrast lore (SH-27..29) -
   T-0526 (layout) plus a small label fix for SH-28.
