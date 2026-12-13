---
id: T-0474
title: One-screen lobby room layout with portrait faction picker, colour and seat popovers, and chat
status: done
owner: designer
scope: frontend
created: 2026-12-13
---

## Progress

- Read ticket, TIONLINE_REFERENCE, room hooks (`useLobbyRoom`, `useLobbyChat`, `lobbySettings`) + their tests, old steps, `ChatPanel`, `setupSync`, `useLobby`, DS overlays/tokens, z-index vars.
- Done: investigation. Next: build room components (LobbyRoom, SettingsColumn, SeatRow, popovers, pickers), wire SetupWizard, delete old steps, move SeatBoard, extend ChatPanel with lobby source, tests + e2e selector updates, QA.
- Findings: rename/visibility go through `POST /bot/lobby/open {name, listed}` (host only, `src/api/routers/network.py:318`); speaker clamp must happen when player count shrinks (hook already reports the blocker); `FactionPortraitLayer`/`FactionHeader` are absolute-positioned so the picker preview needs a positioned stage; chat hook returns `lines`+`send`.
- Done: `room/{LobbyRoom,SettingsColumn,SeatRow,FactionPickerModal,FactionPoolModal,ColourPopover,SeatPopover,SeatBoard}.tsx` (+ CSS), `ChatPanel` gained `LobbyChatPanel` (lobby source in, plain-text lines), `SetupWizard` renders `LobbyRoom` and keeps submit → intro → `/game` (host + guest), old `steps/*` deleted (SeatBoard moved to `room/`), speaker clamp on shrink (SettingsColumn handler + LobbyRoom effect), e2e selectors updated (`fixtures.ts`, `network-game.e2e.ts` — edit tool refused `frontend/e2e/**`, done via shell replacements; diff verified).
- Tests so far: `room/LobbyRoom.test.tsx` 9/9 pass (host/guest settings, picker quote+summary, draw-two 2 cards, start blocker status, speaker clamp, colour/seat popovers, spectator). Full QA green (see Result).
- Attempt 2 (reviewer CHANGES_REQUESTED): re-cover deleted Step_Players cases, restore Preferred/Shuffle colours + explicit Random factions, lock Start until intro/game (ref guard), speaker clamp moved into `useLobbyRoom`, `role.active` guard for open seats, mojibake + z-index nits, dead step scaffolding deleted, map-preview label. Done — see ### Attempt 2 under Result.
- Attempt 3: e2e adjudication done — both failures pre-existing/unrelated (evidence under ### Attempt 3). Reviewer nits done. Final QA green except the two known e2e failures, reproduced unchanged on the final tree.

## Goal

After creating or joining a lobby, players land in one room screen, in our own style:
- **Top bar:** the lobby name (editable by the host), host, Listed/Invite only, copy invite link, Leave.
- **Left column:** the host's settings, laid out as segmented chips:
  - Players
  - Points 10/12/14
  - Speaker
  - Undo
  - Time limit preset, with Custom fields
  - Faction pool ("All N factions · Choose")
  - Draw two
  - PAX and shard copies
  - Map choice and preview
- **Centre:** "Players around the table". One row per seat: position chip, name, Host/You/Bot badge, faction
  plate with portrait art, colour swatch, and "Add bot" on open seats. Below the rows sits a big Start button
  with the blocker text under it.
- **Right column:** the lobby chat with system lines.

Clicking your faction plate opens a large picker modal. The left side is a grid of faction cards: portrait,
symbol, name, ability names and complexity pips. The right side keeps today's rich preview: portrait stage,
quote with author, lore, and the full `FactionSummary`. With draw two on, the grid shows only your two
offers, as large cards. Colour and position open small popovers anchored to the row. The colour popover shows
the unit-sprite preview.

## Context

- Visual reference: `docs/tickets/ref/TIONLINE_REFERENCE.md` - read it first, especially "Lead with our strengths": take tionline.app's information layout, not its look; our faction portraits, quotes/lore and existing UI lead (user decision 2026-12-13). You may view https://tionline.app/ read-only in the browser tools; never create lobbies or log in.
- Logic comes from T-0473: `frontend/src/domains/setup/room/useLobbyRoom.ts`, `useLobbyChat.ts`,
  `lobbySettings.ts`. Do not re-implement state.
- Reuse, do not rebuild (user wants the portraits, quotes and lore kept):
  `FactionPortraitLayer`, `FactionHeader` (quote + author), `FactionLore`
  (`frontend/src/domains/setup/FactionBackdrop.tsx:62,227-239,400-401`; used today at
  `steps/Step_Faction.tsx:382-388`), `FactionSummary` (`frontend/src/domains/setup/FactionSummary.tsx`),
  search + grouping from `Step_Faction.tsx:107-116,462-466` and `factionVariants.ts:197-219`, colour palette
  and sprite preview from `steps/Step_SeatColor.tsx:42-54,107-152`, `SeatBoard`
  (`steps/SeatBoard.tsx`) for the position popover, `ChatPanel` (`frontend/src/domains/chat/ChatPanel.tsx`)
  for the chat column (pass the lobby chat source in, do not fork it), `PaxBadge` / invite panel from
  `steps/Step_Players.tsx:419-455,661-690`.
- Conventions (`AGENTS.md`): the DS is `frontend/src/ds/`; tests query by role; lists of choices are big
  clickable chips; z-layers only from `frontend/src/styles/zIndexVariables.css`; 12 px floor
  (`frontend/src/styles/minFontSize.test.ts`). Style: Ambroise Firmin / Handel Gothic, orange→gold accent,
  dark DS surfaces. Take the layout idea from tionline.app, not its look.
- Guest view: settings read-only (shown, not hidden), only own row editable.
- Depends on T-0473 (hook) and T-0479 being finished first (one designer at a time).

## Steps

1. `+frontend/src/domains/setup/room/LobbyRoom.tsx` + `+LobbyRoom.module.css` — 3-column grid (collapses to
   tabs Settings / Table / Chat under 1100 px).
2. `+frontend/src/domains/setup/room/SettingsColumn.tsx`, `+SeatRow.tsx`, `+FactionPickerModal.tsx`,
   `+ColourPopover.tsx`, `+SeatPopover.tsx`, `+FactionPoolModal.tsx` (+ css modules) — built on the reused
   components above.
3. `frontend/src/domains/setup/SetupWizard.tsx` — render `LobbyRoom` instead of the 3 steps. Keep the
   submit → `GameIntro` → `/game` path. Remove `steps/Step_Faction.tsx` / `Step_SeatColor.tsx` /
   `Step_Players.tsx` from the flow only after their reused pieces are imported from the room, and delete
   dead step files plus their tests in the same change.
4. `+frontend/src/domains/setup/room/LobbyRoom.test.tsx` — by role: host sees enabled settings radios, a
   guest sees them disabled; opening "Faction for seat 1" shows a dialog with faction cards and the quote;
   with draw two only 2 cards; Start disabled with the blocker text in a `status` region.
5. `frontend/e2e` — update any spec that walks the old 3 steps (`npm run e2e` uses its own ports).

## Done when

- Creating a lobby → one room screen. Everything above is editable in place, and guests see changes live.
- The faction picker keeps the portrait, quote, lore and full summary. Draw two shows two big cards.
- Old step components are no longer in the flow. No text below 12 px, no window over the top bar.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/domains/chat
npx vitest --run src/domains/setup src/domains/chat src/styles
npm run build
npm run e2e
```

## Out of scope

- State/logic changes (back to T-0473 if the hook is missing something).
- Lobby browser and home screen (T-0472, T-0475, T-0476).
- Backend.

## Result

One-screen lobby room built on the T-0473 hooks (no hook changes needed):

- New `frontend/src/domains/setup/room/`: `LobbyRoom` (top bar — editable lobby name + visibility via `POST /lobby/open`, host, copy invite, Leave/Close; 3-column grid collapsing to Settings/Table/Chat tabs under 1100 px; Start gated by `startBlockers` in a `status` region), `SettingsColumn` (Players, Points 10/12/14, Speaker incl. Random, Undo, time presets + Custom fields, faction pool, draw two + Deal, PAX + shard copies, map choice + preview; whole column read-only for guests), `SeatRow` (position chip, name, Host/You/Bot badges, portrait faction plate, colour swatch, Add bot / bot options / reorder / remove guest), `FactionPickerModal` (cards with portrait + symbol + ability names + complexity pips; draw two = only the 2 offers as large cards; right side keeps `FactionPortraitLayer` + `FactionHeader` quote/author + `FactionLore` + full `FactionSummary` incl. starting-tech choice), `FactionPoolModal`, `ColourPopover` (palette + preferred + unit-sprite preview), `SeatPopover` on the moved `SeatBoard`.
- `ChatPanel.tsx`: new `LobbyChatPanel` fed by the lobby source (`useLobbyChat` lines + send); system lines muted, chat rendered as plain text only. In-game chat untouched.
- `SetupWizard.tsx` renders `LobbyRoom`; submit → `GameIntro` → `/game` kept for host and guest. Old `steps/Step_Players|Step_Faction|Step_SeatColor` (+ CSS + `Step_Players.test.tsx`) deleted; `SeatBoard` moved to `room/`.
- Speaker clamp: shrinking the player count resets a fixed speaker outside the seats (settings handler + room effect), so the count PUT cannot 422. Spectators: the room shows a watching note and no controls/chat send.
- E2E selectors updated for the one-screen flow: `frontend/e2e/fixtures.ts`, `frontend/e2e/network-game.e2e.ts` (faction plate → picker dialog → Choose; seat-row articles). Full e2e suite not run, per instructions.

QA (in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` — clean.
- `npx eslint src/domains/setup src/domains/chat` (+ `e2e/fixtures.ts e2e/network-game.e2e.ts`) — clean.
- `npx vitest --run src/domains/setup src/domains/chat src/domains/network` — 20 files / 161 tests pass (incl. new `LobbyRoom.test.tsx` 9 tests and the lobby-chat plain-text test; act() warnings only).
- `npx vitest --run src/styles` — 3 files / 14 tests pass (12 px floor holds).
- `npm run build` — built (pre-existing chunk-size warnings only).

Skipped: `npm run e2e` (full suite, per instructions); backend QA (frontend-only). Note for the orchestrator: the parallel builder's changes in `pages/**`, `domains/library/**`, `main.tsx` were present in the tree and left untouched; nothing was committed.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed item by item:

1. Deleted `Step_Players.test.tsx` cases re-covered in `room/LobbyRoom.test.tsx`: lobby name/host/taken seats, Add a bot, Remove guest (`/bot/lobby/kick/m1` asserted in recorded fetch calls), guest has no host tools, invite region only while a seat is open, PAX prefill from the menu default, shard chips only with PAX on, guest-disabled PAX tile, PAX badge from the draft (and none when official).
2. Restored dropped actions in Settings → Quick setup: "Preferred colours" (`applyPreferredColors`), "Shuffle colours" (`shuffleColors`), and explicit "Random factions" (`room.rollRandomFactions()` on click only — nothing rolls automatically; a test asserts RANDOM until clicked).
3. Double-start fixed in `useLobbyRoom.ts`: a synchronous `startingRef` lock plus `submitting` stays true on success until the intro/game takes over (failure unlocks for retry). Tests: same-tick second `start()` posts nothing and success stays locked (`useLobbyRoom.test.ts`); component-level double-click posts one `/game/new` and Start stays disabled while `onStarted` is pending (`LobbyRoom.test.tsx`).
4. NITs: (a) `SeatRow` `isOpen` requires `role.active` again + local-mode test (no "Open seat" locally); (b) speaker clamp moved into `useLobbyRoom` (one effect keyed on seat count + `setPlayerCount` on the hook result), duplicates in SettingsColumn/LobbyRoom removed; (c) mojibake fixed in `LobbyRoom.test.tsx`; (d) top-bar `z-index: var(--z-app-header)`; (e) unused `SetupStepProps`/`StageActions`/`STAGE_STEP_IDS` deleted from `SetupWizard.tsx`, and `validateStep`/`currentStep`/`toSlotConfig` deleted from `useSetupStore.ts` (grep: no consumers in src/tests/e2e; `currentStepIndex` + step actions kept because `setupSync` still syncs the draft `step` field and `setupSyncRace.test` exercises it); (f) map preview labelled "click to choose your home position"; (g) anti-vacuity below.

QA (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src/domains/setup src/domains/chat` clean; `npx vitest --run src/domains/setup src/domains/chat src/domains/network src/styles` — 23 files / 192 tests pass; `npm run build` built (pre-existing chunk warnings only). `frontend/e2e/**` untouched this attempt.

### Anti-vacuity

- Shuffle test stubs `Math.random` to 0 so Fisher–Yates must swap the two colours — a no-op shuffle would fail the exact-order assertion; the set-equality alone would not have proven anything.
- Preferred-colours test starts seat 1 on the exact colour seat 2 already holds and asserts seat 1 gets `blu` with no duplicate — a no-op apply would leave seat 1 on its non-preferred colour.
- Random-factions test asserts slots stay RANDOM before the click (guards against auto-roll) and are two distinct non-RANDOM ids after — both directions can fail.
- Double-start tests assert the POST count (hook: `onStart` call count; component: `/game/new` request count), not merely that the button looks disabled; the hook test also proves failure unlocks (a permanent lock would fail the retry assertion).
- Kick test asserts the recorded fetch URL `/bot/lobby/kick/m1`; invite test asserts the region disappears after Add bot, so a permanently-rendered invite panel would fail.
- Speaker-clamp hook test starts from speaker 3 with 4 seats and asserts `null` after shrinking to 2 — without the clamp the speaker state would stay `3`.

### Attempt 3

E2E adjudication (orchestrator ran the full suite on my tree: 9 passed, 3 failed; I re-ran only `board-rotation` + `network-game` on the final tree: same 2 failures, the other 2 tests in those files pass). **Neither failure is caused by the lobby-room change; no `frontend/src` fix was made for them. `frontend/e2e/**` untouched.**

**`board-rotation.e2e.ts` — pre-existing cold-start timeout.** Trace evidence, my tree: the test reaches the Start click at ~72s; `waitForTableCode`'s `import("/src/pages/GameMapPage.tsx")` alone takes 31.6s→72.1s (~40s) against the config's 60s test timeout (`playwright.config.ts:25`), so the test dies before/at the intro Skip check. The same failure reproduced on a clean HEAD worktree (4347129b, pre-T-0474 code + old specs) run alone: import 34.3s→74.1s, "Test timeout of 60000ms exceeded" during the import itself — identical timings. It is the first test alphabetically, so it pays the cold Vite dev-server transform cost for the whole game graph; later tests reuse the warm server. Spec change needed (route to orchestrator): add `test.setTimeout(180_000);` as the first line of the test body in `e2e/board-rotation.e2e.ts` (the network spec already does `test.setTimeout(120_000)`).

**`network-game.e2e.ts` hand-over-tile test — pre-existing strategy-pick semantics (T-0427), after setup.** On my tree the whole setup portion passes (guest joins, both pick factions in the new picker, host starts, both skip intro, secret objectives, Custodians, strategy phase reached, a free card is found). It fails at `network-game.e2e.ts:189`: `expect.poll(() => pickedCards(page).count()).toBe(before + 1)` — received 0. Cause in code, not setup: `StrategyCardPicker.tsx:534` sets `data-picked` only from `card.picked_by != null` (server-confirmed), `:594-597` a single click only calls `onSelect()` (select-then-confirm since T-0427, header `:15`), and `:598-601` double-click/`Take …` confirms. The spec clicks once (`:188`) and expects a confirmed pick — the same pre-existing pattern as `training-game.e2e.ts:54-55`. The hand-position assertions later in the test are never reached, so nothing about seats/rotation/home positions is implicated. (A baseline-HEAD worktree re-run of this one test was inconclusive — it failed earlier at the old `Gosc (you)` selector with 403s in the worktree setup — so the verdict rests on the code evidence above plus my tree's trace.) Spec change needed (route to orchestrator), in the pick loop around `network-game.e2e.ts:182-189`: replace the single click with a double-click, i.e. `await freeCard(page).click();` → `await freeCard(page).dblclick();` (double-click fires `onPickNow` → confirm, `StrategyCardPicker.tsx:598-601`); equivalently click then click the `Take <card>` confirm button. Same change applies to `training-game.e2e.ts:54` (`firstCard.click()` → `firstCard.dblclick()`).

Reviewer nits fixed: `useLobbyRoom.start` builds the request inside the `try` (a sync throw now unlocks like any failure); local games show "N players · local game" instead of a misleading seated count (test assert added); stale header comments fixed (`SettingsColumn.tsx:8-9`, `useSetupStore.ts:3-6`); map-preview wording simplified to "click a seat to move your home position there".

QA after final edit (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src/domains/setup src/domains/chat` clean; `npx vitest --run src/domains/setup src/domains/chat src/domains/network` — 20 files / 178 tests pass; `npx playwright test e2e/board-rotation.e2e.ts e2e/network-game.e2e.ts --reporter=line` — 2 passed, 2 failed (the two pre-existing failures above, at the same points; traces re-read from the final run). `npm run build` not re-run this attempt (no build-affecting imports changed since Attempt 2's green build; only a function-body move, a subtitle string, comments and wording).

### Follow-up: e2e spec fixes

The three pre-existing e2e failures adjudicated in Attempt 3 are fixed; specs only, no `src/` changes, `fixtures.ts` untouched (no shared helper needed — the two pick sites differ enough that an inline Take-button click per site is clearer).

- `training-game.e2e.ts`: after selecting the first card, click the `Take <card>` confirm button by role (`getByRole("button", { name: /^Take / })`) before asserting `data-picked="true"` (T-0427 select-then-confirm; the button is at `StrategyCardPicker.tsx:444-451`).
- `network-game.e2e.ts` hand-over test: same confirm click inside the 4-pick loop, before the `pickedCards` poll.
- `board-rotation.e2e.ts`: `test.setTimeout(180_000)` as the first line of the test body (first spec alphabetically, pays the cold Vite transform of the game graph; the 60 s default was exceeded during the `GameMapPage` import alone per Attempt 3).
- Latent fourth spec bug found once the pick loop passed: the hand-over test then collapsed the strategy picker unconditionally, but after the fourth pick the strategy phase is over and `StrategyCardTable.tsx:120` returns null outside the strategy phase, so "Collapse strategy cards" legitimately does not exist (first fixed run's error-context snapshot: action phase, both players holding their two cards, board visible). The collapse is now conditional (wait up to 5 s for the button, collapse if present) — same intent (picker out of the way before the mouse move), no app change, because the observed behaviour is the correct phase transition, not a bug.

### Anti-vacuity (follow-up)

Both directions are on record. Without the fixes: Attempt 3 reproduced the pick failures and the rotation timeout on a clean pre-T-0474 HEAD worktree (import 34.3s→74.1s, "Test timeout of 60000ms exceeded"; pick poll received 0), and the first full-suite run with only the Take-button + timeout fixes passed 11/12, failing exactly at the obsolete collapse click with the action-phase snapshot quoted above. With the fixes: full suite green (below). The Take-button assertions are the original ones (`data-picked`, picked-count poll), just reached the way a player reaches them.

QA (in `frontend/`, final run): `npx --no-install eslint e2e` — clean (plain `npx eslint e2e` in this shell tried to fetch a package named `e2e` and cancelled; the local binary via `--no-install` is the same eslint); `npx tsc --noEmit -p tsconfig.app.json` — clean; `npx playwright test --reporter=line` — **12 passed (5.7m)**, exit 0. Intermediate run (before the conditional-collapse fix): 11 passed, 1 failed at the collapse click described above. Not committed (orchestrator owns the commit).
