---
id: T-0675
title: The main-menu title and every heading T-0670 re-faced get their pre-T-0670 font back (Ambroise Firmin, Handel Gothic) through tokens
status: done
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

The CUSTODIAN ENGINE title in the main menu is in Ambroise Firmin again, as before. Every heading that T-0670
moved to another face gets exactly the face it had before T-0670: the Ambroise Firmin headings (faction names in
the intro and faction preview, victory and podium titles, ...) and the Handel Gothic headings (game intro, faction
backdrop, victory, podium, achievement cards, lobby row, lore button, main-menu badges). Quotes and lore stay in
Georgia (T-0674); the one gold stays.

## Context

- User report and decision 2026-12-17: "zmienił się też font custodian engine w menu głównym, on był spoko";
  answer to the orchestrator's question: restore everything as before T-0670.
- Cause: T-0670 (`a385503f`) mapped `"Ambroise Firmin", var(--ds-font-display), serif` stacks to
  `var(--ds-font-serif)` and `"Handel Gothic", ...` stacks to `var(--ds-font-display)` (Slider). T-0674
  (`a8997316`) then set `--ds-font-serif` to Georgia, so the former Ambroise headings, including
  `frontend/src/pages/StartScreen.module.css` `.menuTitle`, render in Georgia now.
- Find every affected rule with `git show a385503f -U3 -- frontend/src` and the removed lines whose
  `font-family` began with `"Ambroise Firmin"` or `"Handel Gothic"` (about 15 and 30 rules). Files include
  `pages/{StartScreen,MainMenu}.module.css`, `domains/setup/{FactionBackdrop,GameIntro}.module.css`,
  `domains/setup/preview/{FactionPreview,FactionPreviewModal,VoiceStrip}.module.css`,
  `domains/victory/{AchievementCard,Podium,VictoryScreen}.module.css`, `domains/network/LobbyRow.module.css`,
  `domains/player/components/PlayerTab/board/LoreButton.module.css`. Rules whose old stack began with Georgia,
  Lazaxian or a plain token are NOT part of this ticket.
- `frontend/src/styles/tokenDiscipline.test.ts` bans literal font names in modules: add tokens in
  `frontend/src/ds/tokens.css` and use them.

## Steps

1. Tokens in `ds/tokens.css`: `--ds-font-brand: "Ambroise Firmin", var(--ds-font-display), serif;` and
   `--ds-font-heading-gothic: "Handel Gothic", var(--ds-font-display), sans-serif;` (keep the old fallback order;
   the old `"Handel Gothic", "Ambroise Firmin", ...` stacks may use one more token or the gothic token - keep the
   exact old order).
2. Each affected rule points at the token that reproduces its old stack exactly. Nothing else changes (sizes,
   weights, letter-spacing, colours).
3. `ds/STYLE.md` and the T-0674 line in `docs/UI_DECISIONS.md`: Ambroise Firmin is the brand/heading face (menu
   title, wordmark, the headings listed), Handel Gothic the gothic heading face, Georgia only for quotes and lore.
4. `## Result` lists every rule restored (file:selector, old stack, token).

## Done when

- The main-menu CUSTODIAN ENGINE title resolves to Ambroise Firmin; every rule found in step 1 resolves to its
  pre-T-0670 stack; quotes/lore still Georgia.
- `tokenDiscipline.test.ts`, DS, styles and page tests green; build passes; orchestrator shot check of the menu
  and lobby at 1366.

### Anti-vacuity

- A test asserts `.menuTitle` in `StartScreen.module.css` uses `--ds-font-brand` and that `--ds-font-brand` starts
  with `"Ambroise Firmin"`; it fails on the current `var(--ds-font-serif)`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/ds src/styles src/pages src/domains/setup src/domains/victory
npx vitest --run src/ds src/styles src/pages src/domains/setup src/domains/victory src/domains/network src/domains/player
npm run build
```

## Out of scope

- Quotes/lore (Georgia, T-0674), the gold, sizes, layout; scenes (T-0671).

## Result

### Changed files

- `frontend/src/ds/tokens.css` — added `--ds-font-brand: "Ambroise Firmin", var(--ds-font-display), serif;`,
  `--ds-font-heading-gothic: "Handel Gothic", var(--ds-font-display), sans-serif;`,
  `--ds-font-heading-gothic-brand: "Handel Gothic", "Ambroise Firmin", var(--ds-font-display), sans-serif;`
  (`--ds-font-serif` stays Georgia); fixed the T-0674 comment on `--ds-font-serif`.
- 12 CSS modules (51 rules, font-family line only — see table below).
- `frontend/src/ds/STYLE.md` — type-role bullet: Ambroise Firmin is the brand/heading face, Handel Gothic
  the gothic heading face, Georgia only for quotes and lore.
- `docs/UI_DECISIONS.md` — the T-0674 line updated to the T-0675 decision.
- `frontend/src/styles/tokenDiscipline.test.ts` — two `(f)` tests: token stacks (`--ds-font-brand` starts
  with `"Ambroise Firmin"`, exact brand/gothic/gothic-brand values) and `.menuTitle` uses `--ds-font-brand`.

### Every rule restored (file:selector — old stack → token)

Legend: **AB** = `"Ambroise Firmin", var(--ds-font-display), serif` → `var(--ds-font-brand)`;
**HG** = `"Handel Gothic", var(--ds-font-display), sans-serif` → `var(--ds-font-heading-gothic)`;
**HG+AB** = `"Handel Gothic", "Ambroise Firmin", var(--ds-font-display), sans-serif` → `var(--ds-font-heading-gothic-brand)`.

- `pages/StartScreen.module.css`: `.menuTitle` — AB
- `pages/MainMenu.module.css`: `.navLabel` — HG
- `domains/network/LobbyRow.module.css`: `.rowName` — AB
- `domains/player/components/PlayerTab/board/LoreButton.module.css`: `.paywallBadge` — HG; `.unlockBtn` — HG
- `domains/setup/FactionBackdrop.module.css`: `.headName` — HG+AB; `.loreHeading` — AB; `.translateBtn` — HG+AB; `.paywallBadge` — HG; `.unlockBtn` — HG+AB
- `domains/setup/GameIntro.module.css`: `.title` — AB; `.edition` — HG+AB; `.chronicleLabel` — HG+AB; `.motto` — AB; `.outroLine` — HG+AB; `.planetName` — HG; `.spotlightKicker` — HG; `.spotlightName` — HG+AB; `.spotlightControl` — HG; `.dossierTitle` — HG; `.cardFaction` — HG+AB; `.begin` — HG+AB; `.skip` — HG+AB
- `domains/setup/preview/FactionPreview.module.css`: `.sectionHeading` — AB; `.leaderName` — AB
- `domains/setup/preview/FactionPreviewModal.module.css`: `.pickButton` — AB
- `domains/setup/preview/VoiceStrip.module.css`: `.heading` — AB
- `domains/victory/AchievementCard.module.css`: `.tag` — HG+AB; `.stat` — AB; `.title` — HG+AB; `.playerName` — HG+AB; `.boardTitle` — HG+AB; `.filter` — HG+AB
- `domains/victory/Podium.module.css`: `.rank` — AB; `.name` — HG+AB; `.numbers b` — AB
- `domains/victory/VictoryScreen.module.css`: `.kicker` — HG+AB; `.victory` — AB; `.winnerFaction` — HG+AB; `.voteTitle,.summaryTitle,.chronicleTitle` — AB; `.ballotWho b` — HG+AB; `.choice b` — HG+AB; `.voterName` — HG+AB; `.verdictTitle` — AB; `.chronicleLabel` — HG+AB; `.epilogueTitle` — AB; `.motto` — AB; `.outroLine` — HG+AB; `.skip` — HG+AB; `.table thead th` — HG+AB; `.cellName` — HG+AB

Total: 51 rules (17 brand, 8 gothic, 26 gothic+brand). No other lines in those files changed (git diff: 51 insertions / 51 deletions).

### QA

- `npx tsc --noEmit -p tsconfig.app.json` — pass (no errors).
- `npx eslint src/ds src/styles src/pages src/domains/setup src/domains/victory` — pass (no issues).
- `npx vitest --run src/ds src/styles src/pages src/domains/setup src/domains/victory src/domains/network src/domains/player` —
  89/90 files, 752/753 tests pass. One unrelated, pre-existing failure:
  `src/domains/network/LobbyScreens.test.tsx` ("identifies matching saves by file and previews standings only
  for readable rows", line 41 `expect(fetch).not.toHaveBeenCalled()`): the fetch spy sees `/bot/audio/manifest`,
  called by `playUi("open")` in `ds/overlays.tsx` when `AppModal` opens (code from T-0662). Not touched by this
  ticket and unreachable from CSS/token/doc/test edits.
- `npm run build` — pass (`✓ built in 3m 36s`, only the pre-existing >500 kB chunk warning).

Skipped: e2e (per ticket); orchestrator shot check of menu/lobby at 1366 remains for the orchestrator.

### Anti-vacuity

Temporarily changed `.menuTitle` in `frontend/src/pages/StartScreen.module.css` back to
`font-family: var(--ds-font-serif);` (edit tool) and ran `npx vitest --run src/styles/tokenDiscipline.test.ts`:

- Red: `token discipline (T-0670) > (f) the main-menu CUSTODIAN ENGINE title uses the brand token (T-0675)` failed —
  `AssertionError: expected 'var(--ds-font-serif)' to be 'var(--ds-font-brand)' // Object.is equality`
  at `src/styles/tokenDiscipline.test.ts:208:20` (1 failed | 8 passed).
- Restored `.menuTitle` to `var(--ds-font-brand)` with the edit tool and re-ran: 9/9 tests passed.

### Open questions

- None. The `LobbyScreens.test.tsx` failure is outside this ticket's scope and should be triaged separately.

- Opus shot check: OK (`fuzz_reports/shell/shots/menu__1366.png`): CUSTODIAN ENGINE title back in Ambroise Firmin, menu quote in Georgia.

