---
id: T-0568
title: Galactic Council and setup objectives - no dead bands, readable planet tiles in the vote tray, cues never hide text
status: open
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The Galactic Council window has a ~250 px dead band at the top at 1920, squeezes the planet tiles of the vote tray
into 35 px slivers with rotated names next to a 500 px empty area, leaves a ~900 px void in its footer, and at 1366
its bottom panel covers the hand dock. The "More below" pill hides the "Against:" line and the agenda flavour text.
The setup objectives window sits ~70 px too high. After this ticket the council fills its space evenly, vote tiles
are readable, no cue covers text, and the setup window is centred.

## Context

- Findings `docs/audit/2026-12-14/SHELL_REVIEW.md`: AG-02 (`:96`), AG-03 (`:97`, verified), AG-05 (`:99`, re-check
  first), AG-21 (`:113`), AG-22 (`:114`), AG-23 (`:115`), AG-24 (`:116`, measured dy -74), AG-25 (`:117`),
  SC-19 (`:94`, re-check after T-0520); AG-01 and AG-04 were rejected on the image - leave them.
- Files: `frontend/src/domains/agenda/AgendaOverlay.tsx` + `AgendaOverlay.module.css` (`:354` cue), `CouncilWindow.tsx`,
  `VoteStep.tsx`, `Ballot.tsx`, `AgendaCard.tsx:3,38` (`MoreBelowCue`), `CouncilStatus.tsx`, `AgendaHistory.tsx`.
- Planet tiles: same squeeze as production (pattern 5, `SHELL_REVIEW.md:135-136`); keep the tile's readable minimum
  width and let the tray wrap. Planets are picked only by clicking the map or these tiles as today (no new lists).
- Shared shell `frontend/src/ds/FullscreenWindow.tsx:19-26` is optional here; the council must respect the same
  clearance tokens and leave the hand dock (`--hand-dock-clear`) visible.
- Opus screenshot check closes the ticket (T-0542).
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. Re-shoot first (`AUDIT_ONLY=agenda npm run e2e:windows`) and mark AG-05 / SC-19 as still present or gone.
2. `CouncilWindow.tsx` / `AgendaOverlay.module.css` - vertical balance (no top dead band), footer content grouped,
   bottom panel above the hand dock at 1366.
3. `VoteStep.tsx` / `Ballot.tsx` - planet tiles at readable width, names horizontal, tray wraps into the free area.
4. `AgendaCard.tsx` - the cue sits below the last text line (reserve padding), never over "Against:" or flavour text.
5. Setup objectives overlay - centred (`centred` check ok at 1920 and 1366).
6. Tests in `frontend/src/domains/agenda/` for the tile min-width and the cue padding class; shots in `## Result`.

## Done when

- AG-02, AG-03, AG-21..AG-25 (and AG-05, SC-19 if still present) gone on the shots; `centred` ok on setup OBJECTIVES.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.
- Public agenda and objective card texts are centred; the agenda boxes in one row have the same height.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/agenda
npx vitest --run src/domains/agenda
```

## Out of scope

- Voting rules, agenda texts, the fleet-pool modal over the council (AG-12, T-0571), council hidden under production
  (SC-18, T-0569), `frontend/src/ds/**`.
- Step 5 (setup objectives overlay centring, AG-24) is dropped: `GameSetupOverlay` is rebuilt by T-0594 / T-0596
  (director 2026-12-14); do not touch `frontend/src/domains/setup/**`.
