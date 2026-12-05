---
id: T-0056
title: The reaction banner and a refusal no longer cover the agenda card
status: done
owner: designer
scope: frontend
created: 2026-12-04
---

## Goal

While players may react to an agenda, the whole card, its type and the numbers in the title row stay readable, at 1366 x 768 too. A refusal of the engine is shown once.

## Context

- Left over from T-0045. Picture: `frontend/test-results/agenda/after/_reaction-status-voter-p1-1366.png` (the banner covers "Directive", the top of the card and the deck numbers; the status
  row below says the same a second time).
- Banner: `game-shell/components/BottomHandDock/ReactionPauseBanner.tsx`, `HeldPlayBanner.tsx`, `HeldPlayBanner.module.css:22-31` (moved to the top by `data-decision-zone` / `data-fullscreen-overlay`).
- Notices: `Notifications/NotificationArea.module.css:21-33`, `PhaseNoticePanel.tsx:58` ("Action not allowed"). Refusal line in the window: `CouncilWindow.tsx:165-172`.
- Decision of the orchestrator: in the agenda window the banner **takes the place of the status row** (full width, between card and ballot): one line with the name of
  the window, the faction, the explanation, the timer and the buttons. When the pause ends, the normal status row comes back without the page jumping.

## Steps

1. The banner in the status row of the agenda window, all variants: passed already, may react (with its buttons), held play (Sabotage window), long names. It stays one
   component; elsewhere (map, battle, other windows) nothing changes.
2. A refusal that the agenda window itself shows does not also come as a notice. Other notices in this window must not lie on the card or the main buttons.
3. Keep `data-reaction-banner` and the tutorial targets: `domains/tutorial` and `cleanView.ts` depend on them.
4. Tests: banner inside the status row in the agenda window, elsewhere as before; a refusal exactly once.
5. Pictures at 1366 x 768 and 1920 x 1080: passed, may react, Sabotage window, refusal, after the pause. `frontend/test-results/T-0056/`.

## Done when

- In none of the pictures is the card, the title row or a button covered.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/agenda src/domains/game-shell
npx vitest --run src/domains/agenda src/domains/game-shell
```

## Out of scope

- The rest of the agenda window, `domains/tutorial`, `domains/battle`, `domains/map`, KeyMoments, backend code.

## Result

- Banner: both banners share the frame `BottomHandDock/ReactionBannerShell.tsx`. While the Council is open it goes by portal into the status row (`CouncilStatus.tsx`) and hides the sentence. On the
  board, in other windows, and when another full-screen window opens above the Council it floats as before. `data-reaction-banner` and the tutorial target are kept.
- Height: the status row is always 52 px (was 40), so the page does not move when the pause ends (measured: same boxes before and after, both sizes). Only extreme texts let the row grow:
  a 298-character card text with two quick-pass buttons or an Instinct Training counter, up to 82 px at 1366.
- The reason under Cast is now one line, "The vote opens after the reactions."; the old three lines moved the page by 29 px (`agendaView.ts`).
- Refusal: `Notifications/inlineRefusal.ts`; `PhaseNoticePanel` drops the message that the window shows itself. The refusal line still takes its own row and pushes the room up by 40 px, as before.
- Other notices in the Council: in the column of the left-hand seats. "Objectives you can score" lay on the main button; it is now in the column of the right-hand seats. Both cover seats while open.
- Tests: new `agenda/CouncilMessages.test.tsx` (5); `agendaView.test.ts` and `AgendaOverlay.test.tsx` follow the new sentence.
- QA: `tsc` 0, eslint `agenda` + `game-shell` 0, vitest `agenda` + `game-shell` 393 passed. `src/styles` + `src/domains/navigation` also passed, before the last lint fix in the new test.
- Pictures at both sizes in `frontend/test-results/T-0056/`: passed, may-react (also long, hand open), sabotage (also long, counter), refusal, notice, objective, after-pause. An overlap check
  found no message on the card, the title row or a button. The table is a real game; the pause, the held card, the refusal and the objective are patched into the page's data.
- Not changed: when the player opens the hand at 1366 px, the dock covers part of the ballot (planets, "All ready", "No whens"; `may-react-hand-open-1366.png`), not the card, the banner, Cast or
  Abstain. In the browser runs the hand stayed folded until it was clicked.
- Skipped: `npm run build`, `npm run e2e` (forbidden here), a real pause between network clients, windows narrower than 1180 px, the card reveal banner in the left column (no picture).
