---
id: T-0672
title: Surface pass - front of house - boot, intro, menu, lobby and the objective reveal as one product, on aligned DS primitives (absorbs T-0669)
status: done
owner: designer
scope: frontend
created: 2026-12-17
---

## Goal

From the boot opening through the main menu, its modals, the lobby browser, lobby room / Milty draft and the game
intro, the app looks like one product: the same gold, the same fonts, the same button family, and the primary
action of each screen in the same, predictable place. Every button, chip, tab, notice and header in the design
system is aligned and evenly inset, so text and icons sit on one line everywhere - in these screens and, through
the shared primitives, in the game too. The designer owns the look and composition of this whole surface.

## Context

- User 2026-12-17: "przyciski i czcionki w intrze oraz w menu maja inny zloty, czcionki moga sie nie zgadzac,
  przyciski sa w roznych miejscach"; user decision 2026-12-17: one large designer ticket per surface; this one
  absorbs T-0669 (DS alignment pass - its problem list and systemic causes in
  `docs/tickets/T-0669-ds-alignment-pass.md` still apply).
- Before this ticket: T-0670 made the colour and type sources single (gold `#fca22b` via `--ds-cta`, titles Slider,
  quotes Ambroise Firmin, one size ladder) and added `frontend/src/styles/tokenDiscipline.test.ts`; T-0668 added
  alignment / inset / band-width findings to the screenshot audits - use them as the to-do list and the after-check.
- Screens and where they live: boot `frontend/src/pages/home/BootOpening.*` and `frontend/src/pages/StartScreen.*`;
  menu `frontend/src/pages/MainMenu.*`, `frontend/src/pages/home/**` (Transmission, SagaCard);
  menu modals `frontend/src/domains/settings/components/SettingsModal*`, `frontend/src/domains/tutorial/HowToPlayModal*`,
  load game; lobby `frontend/src/domains/network/**`, `frontend/src/domains/setup/{creator,room,preview}/**`;
  intro `frontend/src/domains/setup/{GameIntro,FactionBackdrop,FactionSummary}.*`, `GameSetupOverlay.*`;
  shared frame `frontend/src/ds/PageFrame.*`, `MenuModal.*`; primitives `frontend/src/ds/ds.module.css`,
  `forms.tsx`, `typography.tsx`, `styleProps.ts`, `frontend/src/shared/ui/primitives/**`.
- Earlier passes that produced the current look (read their `## Result` for intent, do not undo deliberate user
  decisions): T-0607 (PageFrame), T-0608 (menu), T-0609 (lobby), T-0611 (Transmission arrows + quote fade - keep),
  T-0643 (boot opening - keep its studio cards and once-per-session), T-0645 (Milty slice card content - keep).
- Public objective reveal (user 2026-12-17: "panel odslaniania public objectivow wyglada okropnie, jak 2 karty o
  rozciagnietym rewersie sie odwracaja"): the end-of-setup ceremony in `frontend/src/domains/setup/GameSetupOverlay.tsx`
  (`:452` Custodians token, then the two Stage I cards flip; `:559` the open card is `ObjectiveDetailsCard` flipping
  from its back) and `GameSetupOverlay.module.css:343-540` (`--back-w` `:346`, stack `:441-444`, `.revealSlot` `:474`,
  `.revealFront` `:513-536` - the back is drawn as `background: var(--back) center / cover` on `::before`, so the
  reverse is stretched to the face's box instead of keeping the card's proportions). Problem to solve: the back and the
  face must be the same card at the card's real aspect ratio, the flip must read as one card turning over (not a
  stretched image swapped for a text panel), the two cards sit balanced in the ceremony and the face is readable at
  12 px+. Check also whether a later reveal (status phase, speaker) shows a card; if it does, it uses the same card
  and flip. Keep the reveal order and timing logic; `prefers-reduced-motion` = no flip, face shown.
- Brand exception: the wordmark `frontend/src/shared/ui/Logo.*` and the boot studio cards keep their faces.
- Hard constraints: `frontend/src/ds/STYLE.md` (update it where this pass sets a rule, e.g. where the primary action
  sits on a page and in a modal); no colour or font literal (`tokenDiscipline.test.ts`); `docs/UI_DECISIONS.md` (f)
  at 1366x768 and 1920x1080, also 1280x720; 12 px floor; no hand-tuned 1 px nudges; tests by ARIA role.

## Steps

1. Baseline: `npm run e2e:shell` and `npm run e2e:windows` (with the T-0668 checks) at 1280, 1366, 1920; record
   offender counts and a shot of each screen listed above.
2. Primitives first: one type ladder and line-height in use, buttons / chips / tabs / alerts / inputs / steppers /
   modal headers centred and evenly inset (the T-0669 list).
3. Front-of-house screens on the shared frame: same button family and the same primary-action place per screen
   type, same heading and quote treatment, same gold; the Stage I objective reveal ceremony redone (card back and
   face at the card's proportions, one-card flip).
4. `frontend/src/ds/STYLE.md` updated with the rules this pass set; DS and page tests and e2e selectors updated.
5. After runs and shots; `## Result` lists offender counts before/after, the per-screen check for (f), and any
   remaining offender with its owning component.

## Done when

- Boot, menu, menu modals, lobby browser, lobby room / Milty and game intro at 1280/1366/1920 read as one product:
  same gold, Slider titles, Ambroise quotes, one button family, the primary action in the same place per screen type.
- Stage I reveal at 1280/1366/1920: back and face are one card at its real proportions, nothing stretched, the flip
  reads as the card turning over, both cards balanced and readable; reduced motion shows the face without a flip.
- T-0668 row-misalignment and side-inset findings are zero for DS primitives and for these screens.
- Lobby room seat map preview (top right, `fuzz_reports/shell/shots/lobby-room__1366.png`; user report 2026-12-17):
  the seat markers fit the map hexes (today the P1..P6 hexes are larger than the map tiles and overlap them), the
  map is large enough to read the layout, and the caption is readable (not small grey text).
- No text under 12 px; `tokenDiscipline.test.ts`, DS, styles and page tests green; Opus shot check on the after-shots.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/ds src/shared/ui src/pages src/domains/network src/domains/setup src/domains/settings src/domains/tutorial
npx vitest --run src/ds src/shared/ui src/styles src/pages src/domains/network src/domains/setup src/domains/settings src/domains/tutorial
npm run e2e:shell
npm run e2e:windows
```

## Out of scope

- Behaviour of lobby, draft, settings, save loading; menu content (quotes, portraits).
- In-game HUD (T-0673) and scenes (T-0671) beyond what they inherit from the primitives.

## Progress

- Baseline from existing T-0668 sidecars: shell 24 row / 21 inset (numberGroup, tutorial hint, Tech, PromissoryNote); windows tree 6715 / 5431 including HUD. SeatBoard.tsx:77 scales markers 1.9x. Both public back assets are square WebP with visible art 92x128; StatusPhasePanel.tsx:402 also renders a reveal. Next: primitives, shell and shared reveal.
- Aligned primitives (ds.module.css:37,339), hint and chips. Shared Skip/Begin plates at BootOpening.tsx:137 and GameIntro.tsx:316, menu gold and SeatBoard.tsx:77 cell geometry + regression test ready. Starting shell sweep; next shared reveal and real opening shots.
- ObjectiveDetailsCard.tsx:135 now owns the paired faces and StepTip uses it; setup retains 1s/1.45s starts. Removed local CTA overrides and documented control geometry. Added opening.e2e.ts:4 for aspect ratio, motion and photos. Next: tsc, lint, Vitest, opening gallery, build and window sample.
- tsc and scoped ESLint clean. BootOpening.module.css:69 now uses the same gradient even for studio credit text. Next: production build; targeted windows status-COMPLETE baseline 12 sidecars, 46 row / 36 inset (full windows tree is 1074 sidecars).
- Opening capture timed out on cold GameMapPage import at fixtures.ts:104; retry with explicit Playwright CLI timeout. The Milty Slices label vanished after nested audit baseline probes (shell.audit.ts:383 restores outer probes before inner ones); centre the tab list while stretching each tab in ds.module.css:237. Refresh affected gallery shots.
- Shell 22 passed, 66 sidecars 0 row / 0 inset, windows status-COMPLETE 6 passed (46/12, remaining HUD). Corrected probe cleanup order only at shell.audit.ts:383 / windows.audit.ts:905 to restore labels before shots. Vitest 1096 passed; isolated modal audio in LobbyScreens.test.tsx:8 after its unrelated manifest request tripped the save spy. Next rerun failed test, refresh gallery with final chrome and inspect.
- Vitest save test + audit 60 passed; additional lint and build clean (chunk warning). Opening photos showed variable roster title baselines and crests over faces, now a shared grid at GameIntro.module.css:874. Opening.e2e.ts:39 now releases the back capture before checking motion preference (WAAPI pause froze the reverse). Next: retry gallery.
- Final room photo at 1366 shows a ~320px wide galaxy, ~53px equal-width cells, a 14px balanced caption and controls outside the scroll list. New spec lint clean. Awaiting opening and final shell/windows capture.
- Opening E2E passed, including both motion settings. Photo review caught a portrait regression: nested subgrid did not propagate the stage minimum to the shared tracks. GameIntro.module.css:884 now reserves the portrait track on the roster itself, crest inside cardArt. Next: recapture and verify intro.
- Recapture passed; verified portraits, title/quote rows and bottom action at 1280/1366/1920. Milty Slices tab restored. Final combined window sample pending.

## Result

- `frontend/src/ds/{ds.module.css,STYLE.md}`, `shared/ui/primitives/Chip.module.css`, player `Tech`/`PromissoryNote`, tutorial `HowToPlayModal`: centred labels/icons, stepper faces, switches, notice and even chip insets. The existing font-size helpers already share the ladder.
- `pages/{StartScreen,MainMenu,home/BootOpening}`, `domains/network/{LobbyBrowser,LobbyRow,LobbyScreens.test}`, `domains/setup/{creator/LobbyCreator,preview/FactionPreviewModal,room/**,GameIntro,GameSetupOverlay}`: gold and type roles, primary/skip controls, seat geometry and caption, aligned roster. `domains/cards/components/ObjectiveDetailsCard` and `game-shell/components/StatusPhasePanel` share the 92:128 turn, including variant text. No game flow, API or layer changes.
- QA files: `SeatBoard.test.tsx`, `GameSetupOverlay.test.tsx`, `e2e/{fixtures.ts,opening.e2e.ts,audit/{shell,windows}.audit.ts}`. The only ancillary fixes are restoring nested audit probes in reverse order (no checks changed), and isolating modal audio from the load-preview fetch spy. No unrelated visual changes.
- `fuzz_reports/shell/shots/<name>__{1280,1366,1920}.png`: `boot`, `boot-partner`, `menu`, `menu-pax`, `settings`, `how-to-play`, `load-game`, `lobby-browser`, `lobby-creator`, `lobby-room`, `faction-picker`, `creator-milty`, `slice-settings`, `milty-preview`, `milty-lobby`, `milty-lobby-draft`, `milty-lobby-factions`, `milty-lobby-positions`, `game-intro`, `objective-backs`, `objective-reveal`. `OPENING_SHOTS=1` enables the extra captures with `npx playwright test opening.e2e.ts`.
- (f) at 1280/1366/1920: centred studio credits and fixed Skip; stable menu navigation and flanking Transmission controls; settings tabs and aligned stepper ends, guide footer, repeated save rows; browser and creator panels with separate action slots; fixed seat/map and scrollable board, uniform slices and position tiles, centred picker action. Opening E2E verified two equal objective boxes at the printed ratio, actual animations in motion mode, no transform under reduce, and the footer fully visible at every size. The square 128px back files include transparent gutters and remain low-resolution when enlarged.
- QA: `tsc --noEmit -p tsconfig.app.json`, scoped ESLint and `npm run build` passed (large chunk warning). Scoped Vitest 1096 passed + the isolated save-preview test passed on rerun; 59 audit tests passed. `npm run e2e:shell`: 22 passed, 66 shots; 24/21 row/inset to 0/0. Used existing baseline rather than rerunning the pre-change suites. Backend, full 1074-sidecar windows corpus and unrelated e2e skipped. Opus visual approval remains with the orchestrator.
- Final `opening.e2e.ts` passed on 8135/5335 (3.2m); GameIntro lint and 10 tests passed after portrait adjustment. Combined review crops: `fuzz_reports/shell/T0672-review.png`.

- Opus shot check: OK (`fuzz_reports/shell/shots/{lobby-room,game-intro,lobby-browser,milty-lobby-draft}__1366.png`, `{menu,objective-reveal}__1920.png`): seat-map hexes now tile-sized, map larger, caption readable; menu/intro/lobby consistent. Polish left for the next designer pass (Astra hit its usage limit; not Done-when failures): objective-reveal cards have a tall empty band between header and requirement and the autofocused Begin the Strategy Phase reads yellower than the other primary CTAs; lobby browser left column has a large gap between Your name and Create a lobby at 1366. Reviewer APPROVE (nits: duplicate .seatSpeaker block, -webkit-line-clamp only, empty Requirement section when a variant has no text, partial uiSounds mock). Orchestrator ran the designer QA via reviewer: tsc 0, vitest 1051 passed.

