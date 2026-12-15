---
id: T-0573
title: Pre-game screens - main menu, lobby browser and Codex gallery residual layout fixes after a fresh shell shot
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The shell review of 2026-12-14 found layout problems on the main menu, the lobby browser and the Codex gallery
(dead areas, panels straight on the artwork, content cut by the fold, different furniture per width). Part of the
menu list was already handled by T-0538 / T-0539. After this ticket a fresh shell shot shows none of the remaining
findings at 1366 and 1920.

## Context

- Findings `docs/audit/2026-12-14/SHELL_REVIEW.md`: menu SH-01..SH-08 (`:30-37`, director notes `:61-70`), lobby browser
  SH-09..SH-12 (`:38-41`), Codex gallery SH-23..SH-26 (`:52-55`), Codex faction page SH-30 (`:59`).
- Already closed elsewhere - do not reopen: lobby room SH-13..SH-17 (T-0527/T-0528, look T-0537), old faction picker
  SH-18..SH-22 (picker removed by T-0527), faction preview SH-27..SH-29 (T-0526/T-0540, voice labels T-0519).
- Main menu user decisions (T-0538, T-0539): no stats row, no pause/arrows, factions always rotate, per-faction portrait
  framing, quote and caption centred under the character - keep all of them.
- Files: `frontend/src/pages/MainMenu.tsx` + `MainMenu.module.css`, `frontend/src/domains/network/LobbyBrowser.tsx` +
  `LobbyBrowser.module.css`, `frontend/src/pages/public/codex/CodexGallery.tsx` + `.module.css`,
  `FactionCodexPage.tsx` + `.module.css`.
- Shell audit: `npm run e2e:shell` (6 screens x 2 widths, gallery `fuzz_reports/shell/shots/index.html`).
- Opus screenshot check closes the ticket (T-0542).

## Steps

1. `npm run e2e:shell`; list in `## Result` which of SH-01..SH-12, SH-23..SH-26, SH-30 are still present.
2. Main menu (only what is still present): one scroll area that fits 768 px height, consistent right edge (no negative
   margin), profile chip corner matches the code comment, captions readable over the art.
3. Lobby browser: backing panel under tabs/search/status, search width capped, sidebar width stable between widths,
   no dead gap above "Join by address".
4. Codex gallery: top bar grouped, card columns follow the width (more columns at 1920), no unexplained gold border on a
   card that is not focused, first row fully visible; Codex faction page "Try it" sits with the page actions.
5. Tests next to each changed component for any markup change; shots in `## Result`.

## Done when

- Fresh `e2e:shell` shots show none of the listed findings; the run reports 0 automated findings.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/network
npx vitest --run src/pages src/domains/network
```

## Out of scope

- Lobby room, creator and Milty screens (T-0536, T-0537), faction preview, main-menu portrait framing data.

## Result

Not executed. Superseded by the pre-game style pass (user decision 2026-12-15): the review T-0606 maps SH-01..SH-12,
SH-23..SH-26 and SH-30 to `PG-<nn>` findings, fixed by T-0607 (Codex), T-0608 (main menu) and T-0609 (lobby browser).
No code changed.
