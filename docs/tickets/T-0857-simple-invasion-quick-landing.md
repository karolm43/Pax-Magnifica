---
id: T-0857
title: Simple tactical invasion lands in the action panel and goes straight to exploration, no fullscreen scene
status: done
owner: builder
scope: frontend
created: 2026-12-21
---

## Goal

When my tactical invasion is *simple* (no defender ground forces, no bombardment target, no Space Cannon on the
planets - nobody else is involved), the fullscreen invasion scene does not open. I pick the planet and how many
infantry/mechs land in the action panel, confirm, exploration of the newly gained planet follows at once, then the
action panel goes on to production. Any non-simple invasion keeps the fullscreen scene from T-0665 unchanged.

## Context

- User report 2026-12-21: "jak robie inwazje a nie ma innych graczy to niepotrzebne okno inwazji pelne - te zmiane juz
  mielismy, wystarczy quick, od razu explore". User decision (director session): landing happens in the action panel
  (planet + count, Confirm), then exploration, then production.
- `docs/rules/R40.md:37` already says it: a simple invasion skips steps 1, 3, 4; landing is done in the helper panel;
  the full modal opens only when someone defends. T-0665 (`ed38bb93`, "Simple invasions use the same scene",
  `docs/tickets/T-0665-tactical-invasion-in-fullscreen-scene.md:15,79`) overrode that for simple invasions - this
  ticket restores R40 for the simple case only.
- Backend flag already exists: `src/api/routers/invasion.py:277-284` computes `simple` (tactical, no groups, no log,
  no combat results, no defenders, no defense planets); `src/api/schemas_invasion.py:131`. No backend change expected.
- Fullscreen scene mount: `frontend/src/domains/invasion/InvasionOverlay.tsx:115-165` renders `InvasionScene` whenever
  `activeInvasion != null` and the seat is involved (`:154`). The existing trivial skip (`:136-164`) is
  component-only (`live.source`) - leave it.
- Pre-T-0665 reference for the action-panel landing: T-0640 rendered `InvasionPanelBody` inside the action panel
  (`git show ed38bb93~1:frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.tsx`;
  T-0665 context cites `TacticalActionPanel.tsx:281`, footer suppression `:224-234`, `:343`). Reuse
  `frontend/src/domains/invasion/InvasionPanelBody.tsx` - one body of logic, do not fork.
- Auto-continue in the body: `InvasionPanelBody.tsx:451-475` (`nothingToDecide`, `serverAdvanceOwed`), exploration gate
  `:494-502`, ESTABLISH "Finish invasion" button `:772-790`. For a simple invasion ESTABLISH should not need an extra
  click when nothing is left to decide: after the landing is confirmed the flow continues to exploration (a real
  decision window, stays manual) and then to production. Landing itself stays a manual decision ("Auto" only for
  spending/combat - AGENTS.md).
- T-0665 decision (2): while a scene is open the action panel is hidden; with no scene the action panel stays visible.
- Defenders/bystanders: a simple invasion involves nobody else, so other seats see nothing new (keep
  `InvasionDefenderPanel.test.tsx` green).
- Activity feed already covers landing/exploration/control; no new visible effect. No backend guard applies.

## Steps

1. Test first: `InvasionOverlay.test.tsx` - a tactical invasion with `simple: true` renders no fullscreen scene; with
   `simple: false` the scene still opens (T-0665 behaviour).
2. Test first: the `TacticalActionPanel` test next to the component - with a simple invasion the panel shows the
   landing body (planet + infantry/mech count, Confirm); after confirm the exploration window opens and then the
   panel reaches production without a "Finish invasion" click.
3. `InvasionOverlay.tsx` - skip the scene for tactical `simple` invasions.
4. `TacticalActionPanel.tsx` - mount `InvasionPanelBody` for the simple case (restore the T-0640 seam); auto-finish
   ESTABLISH when nothing is left to decide.
5. `docs/UI_DECISIONS.md` - one line: simple tactical invasion = action panel, otherwise the fullscreen scene.

## Done when

- Simple tactical invasion: no fullscreen scene; land in action panel -> exploration -> production.
- Non-simple tactical invasion and component invasions behave exactly as before.
- Tests above fail on HEAD and pass after; tsc, eslint, vitest green; e2e invasion specs green if any touch the scene.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/invasion src/domains/game-shell/components/TacticalActionWindow
npx vitest --run src/domains/invasion src/domains/game-shell/components/TacticalActionWindow
```

## Out of scope

- Backend `simple` definition, look of the fullscreen scene (T-0666), component invasions, bots.

## Result

Simple tactical invasions (backend `simple: true`, which already implies `source` empty) no
longer open the fullscreen scene: the attacker lands in the action panel, exploration follows
as its own manual window, and the invasion then finishes by itself so the tactical action goes
straight to production. Non-simple tactical and component invasions are unchanged (the
component trivial auto-skip in the overlay is untouched).

Changed files:

- `frontend/src/domains/invasion/InvasionOverlay.tsx` — return null (no scene) when
  `live.simple && !live.source`.
- `frontend/src/domains/invasion/InvasionPanelBody.tsx` — nothing-to-decide now includes
  ESTABLISH when `view.simple` (the existing auto-continue still waits for exploration via
  `activeExploration == null`); the manual "Finish invasion" button is hidden for simple
  invasions (the auto-failure fallback button remains, now labelled "Finish invasion" at
  ESTABLISH); non-simple ESTABLISH keeps its explicit confirm.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.tsx` —
  reads the invasion view and, for a simple invasion, stays visible and mounts
  `InvasionPanelBody` in the panel body (the T-0640 seam); the footer "Next step" stays
  suppressed while the body owns the step (existing `invasionOwns`).
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.tsx`
  (immediate neighbour, not in the ticket's file list): the wrapper frame hid the panel for
  *any* `activeInvasion`, so the panel change alone could never show. It now hides only for
  non-simple invasions (or combat).
- `frontend/src/domains/production/ProductionSeats.test.tsx` (neighbour test): one-line
  `useQuery` stub in its react-query mock, needed because the wrapper now calls
  `useInvasion`; without it that suite crashed on the new hook.
- Tests: `InvasionOverlay.test.tsx` (simple → no scene; existing non-simple COMMIT test still
  opens the scene), `InvasionPanelBody.test.tsx` (simple ESTABLISH waits for exploration, then
  auto-finishes with no Finish click), `TacticalActionWindow.test.tsx` (panel frame + landing
  body visible for a simple invasion, then production step; existing non-simple hide test
  unchanged). Note: there is no `TacticalActionPanel.test.tsx`; the panel is covered by
  `TacticalActionWindow.test.tsx`, which already mocked `InvasionPanelBody`.
- `docs/UI_DECISIONS.md` — one line in section (a).

QA (inside `frontend/`, run this session):

- `npx vitest --run src/domains/invasion src/domains/game-shell/components/TacticalActionWindow`
  → 12 files, 100 tests passed.
- `npx tsc --noEmit -p tsconfig.app.json` → no errors.
- `npx eslint src/domains/invasion src/domains/game-shell/components/TacticalActionWindow`
  → no issues.
- Neighbour checks: `ProductionSeats.test.tsx` (3 passed, after the mock stub above),
  `GameStatePanel.test.tsx` + `GameStatePanel.eventChip.test.tsx` (9 passed),
  eslint on `ProductionSeats.test.tsx` clean.
- Skipped: e2e (`frontend/e2e/tactical-flow.e2e.ts` invasion has bombardment, i.e.
  non-simple, so its scene flow is unchanged; e2e was not run — it starts its own
  backend/frontend and is not in this ticket's QA list).

### Anti-vacuity

Tests were written first and run against HEAD production code (only test files edited):

- `InvasionOverlay.test.tsx` "skips the fullscreen scene for a simple tactical invasion" —
  failed (scene dialog rendered; assertion `expect(screen.queryByRole("dialog", …)).toBeNull()`
  at `InvasionOverlay.test.tsx:224`).
- `InvasionPanelBody.test.tsx` "auto-finishes a simple ESTABLISH once exploration resolves…" —
  failed at `InvasionPanelBody.test.tsx:694`:
  `expect(screen.queryByRole("button", { name: /Finish invasion/ })).toBeNull()` received the
  Finish invasion button, and `actions.next` was never auto-called after exploration cleared.
- `TacticalActionWindow.test.tsx` "keeps the action panel with the landing body for a simple
  invasion…" — failed at `TacticalActionWindow.test.tsx:291`:
  `expect(win).toBeInTheDocument()` received `null` (wrapper hid the panel).

After the production change the same three files are green (38 tests), and the full QA scope
above is green (100 tests). One mid-implementation adjustment: the PanelBody test first
asserted no fallback button right after the auto `next`; with the mock never closing the
invasion, `useAutoContinue` correctly reports "failed" and shows its manual fallback — the
test now models the real server closure (invasion resolved) before asserting the flow
continues click-free.

Open questions: none. Unrelated working-tree changes (`TurnControls/**`, `docs/tickets/QUEUE.md`,
T-0858..T-0861 tickets) belong to the parallel designer/orchestrator and were not touched.

### Attempt 2

Rework after both reviews (CHANGES_REQUESTED). All six findings fixed:

1. **False "No landing." notice** — `announceResults()` in `InvasionPanelBody.tsx` now returns
   early when the fetched view is already closed (`!after.active`): the landing outcome was
   announced at the commit, and the closed view's empty results must not overwrite it.
   Test: simple ESTABLISH auto-finish with `fetchJson` returning `{active:false, results:[]}`
   → `setNotice` never called (and never with "No landing.").
2. **Resolved-simple dead-end** — `StepContext.invasionSimple` added
   (`tacticalSteps.ts`); `autoContinue` returns true for INVASION when
   `invasionResolved && invasionSimple` (non-simple unchanged: manual Next step). The panel
   latches "was simple" while the invasion is active (the view is gone after close; a known
   non-simple invasion or leaving the INVASION step clears the latch) and feeds it into the
   context. The window test now drives the closed/resolved state and asserts
   `tacticalNextStep` fires once by itself before the production step appears.
3. **One helper** — `isSimpleTacticalInvasion(activeInvasion, view)` in `useInvasion.ts`
   (`activeInvasion != null && view?.simple === true && !view.source`), used by
   `InvasionOverlay`, `TacticalActionWindow` and `TacticalActionPanel`. The stale-cache case
   is tested: cached simple view + no active invasion → no landing body mounted (no duplicate
   "Start invasion" / "Invasion resolved" texts). Test-file mocks of `useInvasion` gained the
   same helper (`InvasionOverlay.test.tsx`, `InvasionDefenderPanel.test.tsx`,
   `InvasionStart.test.tsx`, `TacticalActionWindow.test.tsx`).
4. The existing "hides the action panel completely…" test now sets
   `invasionView = {simple:false, source:""}`, so it really covers the non-simple hide.
5. **Failure fallback test** — simple ESTABLISH with `actions.next` rejecting once: the
   "Finish invasion" fallback button appears after one auto attempt, clicking it calls
   `next` a second time.
6. **Establish prompt** — `stepPrompt` INVASION now has an `invasionEstablish` branch
   ("Control is settled. Resolve the exploration cards to continue.", matching the body
   wording) instead of falling through to "Nothing to land here…". Unit-tested.

Anti-vacuity (Attempt 2): new/changed tests were run against the Attempt-1 production code
first — 5 failures: the "No landing." notice assertion, the window resolved-state auto-advance
(`tacticalNextStep` called 0 times), the stale-cache body mount, `autoContinue` simple-resolved,
and the Establish prompt. The fallback test (5) already passed on Attempt-1 code (it guards
existing behaviour) and the non-simple hide test (4) is a strengthened existing test. After
the fix: all green below.

QA (inside `frontend/`):

- `npx vitest --run src/domains/invasion src/domains/game-shell/components/TacticalActionWindow src/domains/production`
  → 20 files, 199 tests passed.
- `npx tsc --noEmit -p tsconfig.app.json` → no errors.
- `npx eslint src/domains/invasion src/domains/game-shell/components/TacticalActionWindow`
  → no issues.
- Skipped: e2e (not in QA list; its invasion is non-simple). `BottomHandDock/**` not touched.

Follow-up (out of scope here): the backend `simple` definition flips to non-simple if a
planet has only a PDS/Space Cannon structure but no defenders — such an invasion still opens
the fullscreen scene. Whether that definition should change is a backend/rules decision for
a separate ticket.

### Attempt 3

Ponytail-review follow-ups (reviewer had APPROVED):

1. **Real helper under test** — the four `useInvasion` test mocks
   (`InvasionOverlay.test.tsx`, `InvasionDefenderPanel.test.tsx`, `InvasionStart.test.tsx`,
   `TacticalActionWindow.test.tsx`) no longer re-declare the predicate; they spread
   `importOriginal()` and override only `useInvasion`/`useInvasionActions`, so the real
   `isSimpleTacticalInvasion` runs everywhere. New direct unit test
   `useInvasion.test.ts`: active+simple+no source → true; no active invasion (null/undefined)
   + stale simple view → false; source set → false; `simple:false` → false; null view → false.
   The helper's first parameter is also tightened from `unknown` to
   `GameState["activeInvasion"]`.
2. **Simple COMMIT prompt** — `stepPrompt` INVASION with `invasionOpen && invasionSimple`
   now says "Choose a planet and how many ground forces to land." (non-simple keeps the
   bombardment wording).
3. **Resolved-simple wording** — `stepPrompt` resolved branch and the panel's `invasionNote`
   say just "Invasion resolved." when the resolved invasion was simple (no "go on to the
   next step" — it continues by itself); non-simple wording unchanged.

Anti-vacuity (Attempt 3): the two new prompt tests failed on the Attempt-2 code first
(2 failures in `tacticalSteps.test.ts`). For the helper gate: temporarily removing
`activeInvasion != null &&` from `isSimpleTacticalInvasion` made 3 tests fail — the direct
unit test ("expected true to be false" for the stale-view case) and both window tests that
depend on the gate (stale-cache body mount, resolved-state flow) — then the gate was restored
and all green again. This also proves the `importOriginal` mock switch really exercises the
real helper (with the old inline copies, breaking the real helper would have failed nothing).

QA (inside `frontend/`):

- `npx vitest --run src/domains/invasion src/domains/game-shell/components/TacticalActionWindow src/domains/production`
  → 21 files, 204 tests passed.
- `npx tsc --noEmit -p tsconfig.app.json` → no errors.
- `npx eslint src/domains/invasion src/domains/game-shell/components/TacticalActionWindow`
  → no issues.
- Skipped: e2e (not in QA list). `BottomHandDock/**` not touched.

Review: attempt 3 - reviewer APPROVE, ponytail-reviewer APPROVE. Follow-up (not done): backend simple flips to false after landing on a PDS-only defended planet.
