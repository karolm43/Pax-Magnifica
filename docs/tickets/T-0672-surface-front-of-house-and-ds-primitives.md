---
id: T-0672
title: Surface pass - front of house - boot, intro, menu, lobby and the objective reveal as one product, on aligned DS primitives (absorbs T-0669)
status: open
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
