---
id: T-0334
title: Neutral waiting surface during a reaction pause (no eligible-name list)
status: done
owner: designer
scope: frontend
created: 2026-12-11
---

## Goal

While a reaction pause is open, a waiting player sees a neutral state — the window's label, the
countdown, and their own standing (deciding / "you passed") — instead of a list of eligible
player names that reads as "still to act" long after they answered. Who passed becomes visible
afterwards in the Activity feed (T-0333); non-pause waits keep naming the actual decider.

## Context

- User decisions 2026-12-11 (recorded in `docs/tickets/QUEUE.md`): hybrid pass visibility —
  inside the window no other player's answer state is shown; no-hand-leak rule. Depends on
  T-0333 for the post-close feed record.
- Today the name list misleads: backend `src/core/actor.py:316-324` lists every eligible player
  ("may react: <label>") deliberately without `passed`; exposed as `waitReasons`
  (`src/api/web_data.py:211-221`, `:353`), grouped in `waitReasons.ts:18-34,43-47` and chipped in
  `TurnStatusChip` (`SiteHeader.tsx:21`). The battle overlay already compensates for the viewer's
  own passed state (`BattleOverlay.tsx:902-904`, `battleStatus.ts:105`).
- Banner today: `ReactionPauseBanner.tsx` countdown `:37-46`, `deciding` `:48-50`, waiting text
  `:103-107`, Pass `:113-121`, More time `:122-127`;
  `reactionWindowParts.tsx:11-16` waiting copy. Reuse these components; no new layout or dice.
- Frontend conventions (AGENTS.md): tests query by ARIA roles; reuse existing components.
- Evidence added 2026-12-11 (director investigation, Muse Ember): the passed-state copy itself
  contradicts the no-leak/no-hand-timing rule - `reactionWindowParts.tsx:13` tells a passed player
  "the engine passes for you when no card in your hand can react here", and the
  `ReactionPauseBanner.tsx:20-22` comment repeats "engine passes for players with no matching card,
  only they are asked". That claim is stale after T-0332 (quick windows, `done`) and forbidden by the
  no-hand-information-leak decision (QUEUE.md) + bluff timing (T-0338): step 1 must remove/reword it,
  never restate hand-dependent passing as the mechanism.

## Steps

1. `frontend/src/domains/game-shell/components/.../reactionWindowParts.tsx` and
   `ReactionPauseBanner.tsx` — waiting copy states only the window label + countdown (and the
   existing "Someone asked for more time." notice); the deciding player's prompt and the viewer's
   own passed state stay as today.
2. `frontend/src/domains/game-shell/.../waitReasons.ts` (+ its `TurnStatusChip` usage in
   `SiteHeader.tsx`) — while a reaction pause is the wait reason, show the neutral pause label,
   not the eligible names; keep naming deciders for ordinary turn/offer waits. Respect the
   battle overlay's existing own-passed compensation (`battleStatus.ts:105`).
3. `frontend/src/domains/game-shell/components/BottomHandDock/ReactionQuickPass.tsx` — align its
   shortcut wording with the Reactions panel's canonical label from T-0337 ("Ask me only when it
   concerns me" instead of the inverted "Auto-pass uninvolved"); keep `aria-pressed` semantics and
   the combat/component shortcuts unchanged.
4. Tests by role in the touched components' test files: waiting viewer sees no eligible names
   during a pause; deciding viewer still sees Pass/More time; own passed state visible; a
   non-pause wait still names the decider.

## Done when

- During an open reaction pause no surface lists other players as if still to act, and no pass
  state of others is shown.
- The deciding player and the player who already passed see the same controls/state clarity as
  today; ordinary waits still name who must act.
- Test: step-3 role-based cases pass; `tsc` and `eslint` on touched files stay clean.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint <changed-files>
npx vitest --run src/domains/game-shell
```

## Out of scope

- Backend `waitReasons` contract changes and the Activity pass record (T-0333).
- New components, layout redesign, animations or dice work; hand/drag behaviour.
- Quick-window timing and bluff behaviour (T-0332).

## Result

Executed by builder (Muse Ember) — designer unavailable, strict style consistency kept:
existing components/classes only, no new components, no layout/animation/dice changes, no
backend/`waitReasons` contract change (frontend presentation only), no new colors/sizes.

### Copy removed / reworded (step 1)

- `reactionWindowParts.tsx` `waitingText`: the passed viewer's line is now
  "You've passed. The window will close on its own." — the clause "the engine passes for you
  when no card in your hand can react here" is gone. The non-eligible line stays
  "Waiting for reactions..."; the existing "Someone asked for more time." notice is appended
  unchanged. The window label and countdown are the banner's own (unchanged). The stale
  Polish doc comments on `waitingText` and `MoreTimeButton` were reworded in English without
  restating hand-dependent passing as the mechanism.
- `ReactionPauseBanner.tsx` header comment: the "engine passes for players with no matching
  card, only they are asked" claim was removed and replaced with the neutral rule: passes are
  private, the banner never shows how many passed or who is still to act; a waiting viewer
  sees only the window label, countdown, and their own standing. Deciding prompt
  ("You can react: play a card from your hand now, or pass."), Pass and More-time controls
  unchanged.
- Neighbour note (not edited, outside ticket steps): `HeldPlayBanner.tsx:15-17` comment still
  carries the same stale engine-pass wording. Its user-visible copy goes through the fixed
  `waitingText`, so no user text leaks; a comment-only cleanup there is left to its owner.

### Neutral pause presentation (step 2)

- `waitReasons.ts` (`waitStatus`/`waitText`): while a reaction window (`reasonCode === "react"`)
  is the wait reason and the viewer is only waiting (`mine === false`, incl. a viewer who
  already passed), the group now carries **no player ids** and the neutral label
  `Reaction window: <pause label>` (derived from the backend summary's "may react: <label>";
  summaries without that prefix keep their text, still unnamed). `waitText` renders a nameless
  group as the label alone. The deciding viewer's own group keeps today's wording
  ("Your move - may react: …"), host test mode (`controlAll`, who plays every seat) keeps
  naming per player, and ordinary turn/offer/secondary waits keep naming the decider.
- `TurnStatusChip` needed no code change (it renders groups from `waitStatus`; an empty player
  list renders no `PlayerTag`s) and `SiteHeader.tsx` is untouched. `battleStatus.ts:105` is
  untouched: its own-passed compensation now flows through the same neutral grouping — the
  passed viewer stays `Waiting for` with the neutral label, the deciding viewer keeps
  "Your move: may react: …" (verified by `battleStatus.test.tsx`).

### Quick-pass label alignment (step 3)

- `ReactionQuickPass.tsx`: shortcut label "Auto-pass uninvolved" -> canonical T-0337 wording
  "Ask me only when it concerns me" (": on" suffix kept when the preference is on).
  `aria-pressed` semantics, the "Pass this combat" and "Pass <agent> this round" shortcuts,
  tooltip and payload unchanged. Header comment updated to the canonical label.

### Tests (step 4, by ARIA role)

- `waitReasons.test.ts`: waiting viewer during a pause sees the neutral label and no eligible
  names (groups have `playerIds: []`); a non-pause wait still names deciders; the deciding
  viewer keeps "Your move - may react: …"; a passed viewer is waiting and names nobody.
- `ReactionPauseBanner.test.tsx`: passed viewer sees no Pass, More time still enabled,
  "You've passed" visible, and neither "no card in your hand" nor "engine passes for you"
  appears; non-eligible waiting viewer sees no Pass/More-time, no "passed", no eligible
  player ids (p1/p3), label + countdown visible. Deciding-viewer cases unchanged.
- `ReactionQuickPass.test.tsx`: canonical label found by role with `aria-pressed`
  false -> true behavior and the ": on" accessible name; the old inverted label is absent;
  combat/component shortcut cases unchanged.

### Anti-vacuity

Temporarily reverted the three production hunks by editing the files (old hand-dependent
`waitingText` string restored, quick-pass label restored, neutral condition in `waitReasons`
disabled) and ran the three test files:

- Red: `Test Files 3 failed (3)`, `Tests 5 failed | 15 passed` — incl.
  `expected 'Waiting for - Hacan, Arborec: may rea…' to be 'Waiting for - Reaction window: an age…'`
  (waitReasons), the banner "Expected element not to have text content: … no card in your hand …"
  failure, and both canonical-label role lookups in ReactionQuickPass.
- Restored the hunks; the same files are green again (see QA below).

### QA

- `npx tsc --noEmit -p tsconfig.app.json` — clean ("TypeScript: No errors found").
- `npx eslint <changed frontend files>` (reactionWindowParts, ReactionPauseBanner,
  ReactionQuickPass, their two test files, waitReasons + its test) — clean
  ("ESLint: No issues found").
- `npx vitest --run src/domains/game-shell` — **81 files, 450 tests passed**.
- Extra targeted (outside the game-shell glob, consumers of `waitStatus`):
  `npx vitest --run src/domains/network/waitReasons.test.ts src/domains/battle/battleStatus.test.tsx`
  — **19 tests passed**.
- Skipped: backend QA (frontend-only ticket; backend payload unchanged). No e2e/build run —
  no imports/assets/Vite changed, no new files. Pre-existing `act(...)` warnings in
  ReactionQuickPass tests unchanged in kind.

### Changed files

- `frontend/src/domains/game-shell/components/BottomHandDock/reactionWindowParts.tsx`
- `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.tsx`
- `frontend/src/domains/game-shell/components/BottomHandDock/ReactionQuickPass.tsx`
- `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.test.tsx`
- `frontend/src/domains/game-shell/components/BottomHandDock/ReactionQuickPass.test.tsx`
- `frontend/src/domains/network/waitReasons.ts`
- `frontend/src/domains/network/waitReasons.test.ts`
- this ticket (status + Result)
