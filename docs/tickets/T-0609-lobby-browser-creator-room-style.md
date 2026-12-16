---
id: T-0609
title: Lobby browser, lobby creator and lobby room / Milty on the shared pre-game style
status: open
owner: designer
scope: frontend
created: 2026-12-15
---

## Goal

The lobby browser (Play), the lobby creator (Random and Milty, slice settings, host preview) and the lobby room
(draft table, Milty before start and mid-draft) follow the pre-game style spec, and every finding the review assigns
to T-0609 is fixed. The user called the creator out by name (2026-12-15).

## Context

- User request 2026-12-15; designer on Opus Medium (user decision).
- User report 2026-12-15: the Milty preview and draft windows look unprofessional - review addendum PG-33..PG-40 (slice cards, stat row, feature chips, value, reroll/accept, factions pane, take/taken, Factions and Positions tabs).
- Spec and findings: `docs/audit/2026-12-15/PREGAME_REVIEW.md` (T-0606), rows owned by `T-0609`.
- Files: `frontend/src/domains/network/{LobbyBrowser.tsx,LobbyBrowser.module.css}`,
  `frontend/src/domains/setup/creator/**`, `frontend/src/domains/setup/room/**` (CSS + presentation-only markup),
  `frontend/e2e/audit/shell.audit.ts`.
- Earlier look work to keep: draft table layout (T-0527, T-0528), creator fits one screen at 1366 with pinned actions
  (T-0537), Milty order strip / tabs (T-0536). Old lobby-browser findings SH-09..SH-12
  (`docs/audit/2026-12-14/SHELL_REVIEW.md:38-41`) are mapped by the review.
- T-0595 (builder) edits `setup/room/LobbyRoom.tsx`, `useLobbyRoom.ts`, `setup/preview/**` (removes the starting-tech
  chooser) - this ticket runs after it so the shots show the final lobby.
- Tests query by ARIA roles; the e2e (`frontend/e2e/{network-game,milty-draft}.e2e.ts`) and `e2e:shell` selectors
  must keep working.
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. Apply the style spec (and `PageFrame` from T-0607 where the spec says so) to the lobby browser, creator and room.
2. Fix every `T-0609` finding.
3. Add the `milty-lobby-factions` and `milty-lobby-positions` shots to `frontend/e2e/audit/shell.audit.ts`
   (this ticket owns them, PG-40). Re-shoot with `npm run e2e:shell` (lobby-browser, lobby-creator,
   creator-milty, slice-settings, milty-preview, lobby-room, milty-lobby, milty-lobby-draft,
   milty-lobby-factions, milty-lobby-positions); finding id -> shot path in `## Result`.

## Done when

- Every `T-0609` finding fixed on the shots at 1280, 1366, 1920; `e2e:shell` 0 automated findings; `npm run e2e`
  green; vitest green. Opus screenshot check closes the ticket.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/network src/domains/setup
npx vitest --run src/domains/network src/domains/setup src/styles
npm run e2e:shell
npm run e2e
```

## Out of scope

- Lobby / Milty logic and API; faction preview content; the in-game setup window (T-0594, T-0596).
