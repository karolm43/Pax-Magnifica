---
id: T-0478
title: "Your saga" data hook - the last save turned into a short chronicle
status: done
owner: builder
scope: frontend
created: 2026-12-13
---

## Goal

One hook gives the home screen everything for the "Your saga" card: the last played save, your faction and
portrait, the standings, the round and phase, a one-line chapter title, and the 3 most dramatic key moments
so far (hero played, Mecatol taken, objective scored...). All of it comes from our own Chronicle and
KeyMoments logic.

## Context

- Data: `GET /saves/{name}/story` from T-0477. Save list: `GET /saves` (`src/api/routers/network.py:445-456`)
  used by `frontend/src/domains/network/LobbyScreens.tsx:18-88` and the menu recent games
  (`frontend/src/pages/MainMenu.tsx:104-148`).
- Reuse, do not re-derive: `buildChronicle({entries, players, currentSeq})`
  (`frontend/src/domains/chronicle/buildChronicle.ts:40-71`: chapters with `title`, `opener`, `standings`,
  `closing`) and the KeyMoments handlers (`frontend/src/domains/game-shell/components/KeyMoments/keyMoments.ts:1-4,265-284`)
  to rank moments.
- Which seat is "you": the local player name / last seat from the existing profile (`ProfileChip`,
  `MainMenu.tsx:154-175`). If unknown, show the leader's perspective.
- Guests (not host) get no saves. The hook returns `null` and the card shows the "first game" invitation.

## Steps

1. `+frontend/src/pages/home/useLastSaga.ts` — picks the most recent non-broken save, fetches its story, runs
   `buildChronicle`, returns `{saveName, round, phase, vpsToWin, you, standings, chapterTitle, opener,
   moments: KeyMoment[] (max 3), load()}` or `null`. `load()` = the existing load path.
2. `+frontend/src/pages/home/useLastSaga.test.ts` — with a mocked story: picks the newest save, ranks
   moments, falls back to the leader when "you" is unknown, returns `null` for no saves or a broken save.

## Done when

- The hook returns a ready-to-render saga for the newest save, or `null`, and its tests are green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages/home
npx vitest --run src/pages/home src/domains/chronicle
```

## Out of scope

- Any visual (T-0479). Backend (T-0477). Changing `buildChronicle` behaviour (import only).

## Result

- `frontend/src/pages/home/useLastSaga.ts` (new): `useLastSaga({ enabled }: { enabled?: boolean })`
  returns `LastSaga | null`. It lists saves via the existing `useSaves` (`GET /saves`), picks the
  newest non-broken candidate (sorted by `modified` desc; broken files skipped), then fetches
  `GET /saves/{name}/story` (T-0477) newest-first, skipping candidates whose story reports
  `broken`, has no players, or fails to load. From that story: standings (VP desc), `you` (local
  profile name from `usePlayerName`, matched case-insensitively to player display names, non-bots
  first; else the leader), `chapterTitle`/`opener` (last chapter of `buildChronicle`, import only;
  system names resolve from the position alone via `resolveSystemName` since no board is loaded),
  and `moments` (max 3 `KeyMoment`s from `momentsForEntry` with the real `getLeaderById` hero test,
  ranked hero > custodians/Mecatol > fracture > converter > breakthrough > …, newest first within
  a kind; entries past `current_seq` ignored). `load()` fires the existing `useLoadSave` path.
  Never throws: saves disabled, no/only-broken saves, guest (`enabled: false`, or a HostOnly 403)
  all yield `null`. Note for T-0479: the hook must be called under a Router (`useLoadSave`
  navigates), like `RecentGames` in `MainMenu`.
- `frontend/src/pages/home/useLastSaga.test.ts` (new, 9 tests): newest non-broken pick from an
  unsorted list with a broken newest file; moment ranking (incl. the newest-but-low-drama wormhole
  dropping out and the undone seq-9 hero ignored); leader fallback; `load()` posts
  `/saves/load` with the save name; null for no saves / saves disabled / only-broken save /
  broken-story fallthrough to an older save / guest without any fetch / 403 on `/saves`.

### QA (frontend/)

- `npx tsc --noEmit -p tsconfig.app.json` — exit 0.
- `npx eslint src/pages/home` — exit 0.
- `npx vitest --run src/pages/home src/domains/chronicle` — 3 files, 27 tests passed.
- Skipped: none of the ticket QA. Backend QA not applicable (frontend-only, no backend change).

### Anti-vacuity

Temporarily edited only `useLastSaga.ts`: removed the broken-filter/newest-sort in candidate
selection and replaced the moment ranking sort with a plain chronological `slice(0, 3)`.
`npx vitest --run src/pages/home/useLastSaga.test.ts` then failed 2 tests:

- "picks the newest non-broken save..." — `AssertionError: expected 'game-old.db' to be
  'game-new.db'` at `expect(saga.saveName).toBe("game-new.db")`.
- "ranks the key moments by drama..." — `AssertionError` at
  `expect(moments.map((m) => m.kind)).toEqual(["hero", "custodians", "breakthrough"])` (line 214).

Restored both hunks exactly; the full QA above ran green again (27/27). No git stash/checkout used.

### Attempt 2

Reviewer changes requested; same two files only. New result shape for T-0479 (breaking change
from attempt 1 — no consumer exists yet): `useLastSaga` now returns `UseLastSagaResult`
`{ status, saga, loading, loadError, load }`:

- `status: "loading" | "empty" | "ready"` — distinguishes saga-fetch loading from a settled
  empty, so the card never flashes the "first game" invitation. `saga` is non-null exactly
  when `"ready"`; `"empty"` covers saves disabled, no playable save, all-broken, and guests.
- `loading: string | null` and `loadError: string | null` — straight from `useLoadSave`
  (T-0479's Continue button disables itself / shows progress while `loading` is set and
  reports `loadError` after a failed `POST /saves/load`). `load()` (also mirrored as
  `saga.load`) ignores calls while a load is in flight — a synchronous in-flight ref plus the
  `loading` state — so a double-click cannot double-load; the guard resets when the load
  settles, success or failure (retry after an error works).

Nits: (a) saves with no players or `round_number` 0 are now skipped from the `GET /saves` data
before any story fetch (the story loop still re-checks `broken`/players), the candidate key
includes `modified`, and the story query carries `staleTime` 5 min so window focus does not
re-run the loop; (b) the `status` tri-state above; (c) stories are fetched with `fetchJson`
(`@/api/fetchJson`) instead of raw `fetch`; (d) memoisation: story→fields (Chronicle, moments)
is memoised on the story alone so a profile-name change only re-picks `you`, `load` is a stable
`useCallback` (latest `useLoadSave` load kept in a ref), and the returned object is memoised —
covered by a referential-stability test. Left as noted, unchanged: `MOMENT_RANK` lives in this
file, and "you" is still matched by profile name to the save's display names.

Tests (14 in `useLastSaga.test.ts`): attempt-1 coverage adapted to the new shape, plus status
loading→ready/empty transitions, pre-filter skip without story fetches, double-load guard with a
gated POST (exactly 1 POST, `loading` = save name while in flight), `loadError` surfacing from a
500 POST plus retry, and memoisation identity.

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` — exit 0; `npx eslint src/pages/home` —
exit 0; `npx vitest --run src/pages/home src/domains/chronicle` — 3 files, 32 tests passed.
Skipped: none of the ticket QA. The story `staleTime` is declarative config (no behaviour test);
its loop logic is covered by the fetch-count assertions.

Anti-vacuity (attempt 2): temporarily edited only `useLastSaga.ts` — disabled the pre-filter,
the double-load guard, and hardcoded `loading: null, loadError: null` in the result. The suite
failed 3 tests: pre-filter (`expected 'game-fresh.db' to be 'game-old.db'`), passthrough
(`expected null to be 'game-new.db'` on `loading`), and `loadError` (null vs "boom" string).
With the passthrough restored and only the guard disabled, the double-click test failed crisply
with `expected 2 to be 1` (POST count). All hunks restored exactly (no TEMP markers remain);
full QA green again (32/32). No git stash/checkout used.
