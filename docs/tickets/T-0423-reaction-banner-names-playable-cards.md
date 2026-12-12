---
id: T-0423
title: Reaction banners name what you can play now, with a "Play <card>" button next to Pass
status: done
owner: builder
scope: frontend
created: 2026-12-12
---

## Goal

During a protective pause or a Sabotage hold, a player who holds something that fits the window sees it named
in the banner: one large button per playable action card, promissory note or faction component
("Play Upgrade", "Play Sabotage", "Use Berekar Berekon"), next to Pass. Clicking it starts exactly the same play
as dragging that card from the hand; dragging keeps working. A player with nothing playable sees the banner as
today. Other players never see which cards someone holds.

## Context

- User decision 2026-12-12: "Buttons + drag" (tionline.app shows "PLAY UPGRADE / PASS" in its reaction prompt).
  AGENTS.md "Cards are played by dragging from hand" still holds: the button is a second entry point to the same
  flow, not a new play path.
- Banners: `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.tsx` (copy `:106-112`,
  Pass `:118-126`, MoreTime `:127-132`, QuickPass `:133-140`, hand auto-expand `:65-67`) and `HeldPlayBanner.tsx`
  (copy `:86`, buttons `:94-116`). Both mounted in `BottomHandDock.tsx:42-43,514,526`.
- Same-play entry point already exists: `BottomHandDock.tsx:465-473` wires `HandCard`'s `onPlay` to
  `setPlayingCard({id, tab, frontier})` (comment "same path as dropping"); drop handler `:535-569,593-620`
  mounts `ActionCardPlayModal`. Pass the same callback to both banners.
- What is playable now (owner only): `useActionCardPlayability` + `usePromissoryPlayability` and
  `readyReactions(actions, notes)` (`frontend/src/domains/offers/HandReactionPrompts.tsx:41-50`,
  `frontend/src/domains/offers/reactionReady.ts:13-24`); muted cards filtered at `HandReactionPrompts.tsx:46-47,90`.
  Faction components usable now: `GET /bot/faction-component/available-now`, consumed in
  `frontend/src/domains/offers/AbilityPrompts.tsx:90-100,132,238-259`, opening `FactionComponentUseModal`
  (`:287-299`). Reuse these hooks; add no backend route.
- Today `HandReactionPrompts` also renders a "Play <name>" DecisionFrame per playable card
  (`HandReactionPrompts.tsx:111-124`). While a pause/hold is open for this player, show the buttons in the banner
  only and hide the duplicate DecisionFrames for the same cards (one prompt per decision).
- Queued plays (R54.17, T-0353): during a pause, playing queues privately; the banner's queued copy
  (`ReactionPauseBanner.tsx:106-112`) stays. After one queued play, hide the play buttons (max one pending play).
- Privacy: the buttons render only for the viewing player from their own playability data; never from other
  seats' data. Do not change `waitingText` (`reactionWindowParts.tsx:13-18`).
- Frontend conventions: large clickable chips/buttons from `frontend/src/ds/`; tests query by role.

## Steps

1. `+frontend/src/domains/game-shell/components/BottomHandDock/reactionPlayables.ts` - pure helper that
   merges ready action cards, ready notes and available-now components into `{key, label, kind, onPlay}` rows.
   `+frontend/src/domains/game-shell/components/BottomHandDock/reactionPlayables.test.ts`.
2. `ReactionPauseBanner.tsx`, `HeldPlayBanner.tsx` - render the rows as buttons before Pass; copy becomes
   "You can play: …" when rows exist; unchanged otherwise.
3. `BottomHandDock.tsx` - pass the existing `setPlayingCard` path and the component-use opener to both banners.
4. `frontend/src/domains/offers/HandReactionPrompts.tsx` - skip rows already shown in an open banner for this
   player.
5. Tests: banner shows "Play Upgrade" for a playable card and none for an unplayable one; click opens the same
   play modal as a drop; Sabotage hold shows "Play Sabotage"; after a queued play the buttons are gone;
   `HandReactionPrompts` does not duplicate them.

## Done when

- A player holding a matching card sees a named button in the banner; clicking it plays the card through the
  same modal as dragging. No duplicate prompt elsewhere. Players without a match see no change.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock src/domains/offers
npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/offers
```

## Out of scope

- Backend, playability rules, the pause timer, Activity copy, `DecisionFrame.tsx` (T-0424 owns it).

## Result

Implemented: reaction/held-play banners now name what the viewing player can play now as
large buttons before Pass ("Play <card>", "Use <component>"), with copy "You can play: …"
only when rows exist. Clicking a card row runs the dock's existing `setPlayingCard` path
(the same opener as a hand drop, mounting the same `ActionCardPlayModal`); clicking a
component row opens the same `FactionComponentUseModal` DecisionCenter uses. Dragging from
the hand is untouched. Rows are built in the dock from the desk player's own playability
(`readyReactions` + muted-card filter) and the shared available-now query, filtered to the
viewer; no other seat's data is read, and `waitingText` is unchanged. After a queued play
the pause banner hides the buttons. `HandReactionPrompts` hides its DecisionFrames for a
player while a banner is deciding for that player (pause with no queued play, or a
Sabotage hold), so no card is prompted twice.

Changed files:

- `frontend/src/domains/game-shell/components/BottomHandDock/reactionPlayables.ts` (new) -
  pure merge of ready cards/notes and available-now components into `{key, label, kind, id,
  tab/component, onPlay}` rows, own-seat/muted filtering, copy dedupe; plus
  `reactionBannerDeciding(state, playerId)` mirroring the banners' gate.
- `frontend/src/domains/game-shell/components/BottomHandDock/reactionPlayables.test.ts`
  (new) - 15 tests: helper merge/exclusions/routing, banner render cases (Play Upgrade,
  unplayable shows nothing, queued hides buttons, other seat sees nothing, Play Sabotage,
  no-Sabotage keeps drag copy) and the HandReactionPrompts no-duplicate case.
- `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.tsx` -
  optional `playables` prop; buttons before Pass gated by `deciding && !hasQueued`, copy
  becomes "You can play: …" when rows exist, otherwise unchanged.
- `frontend/src/domains/game-shell/components/BottomHandDock/HeldPlayBanner.tsx` - same
  optional `playables` prop and buttons/copy when deciding.
- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.tsx` - shared
  `factionComponentAvailableNow` query, `bannerPlayables` memo wiring card rows to
  `setPlayingCard` (with the drop sound) and component rows to a new
  `FactionComponentUseModal` state; passes rows to both banners.
- `frontend/src/domains/offers/HandReactionPrompts.tsx` - hides rows while
  `reactionBannerDeciding` holds for that player.

QA (in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0, no errors.
- `npx eslint src/domains/game-shell/components/BottomHandDock src/domains/offers` -
  exit 0 (after removing a stray eslint-disable comment for a rule this config does not load).
- `npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/offers` -
  29 files, 144 tests, all passed (includes the pre-existing ReactionPauseBanner tests).
- Skipped: backend QA and `npm run build` (no backend or import-graph changes beyond the
  files above; type-check and eslint cover the new imports), e2e (not run).

### Anti-vacuity

Temporarily disabled the production logic by editing only `reactionPlayables.ts`
(`return []` at the top of `reactionPlayables`, `return false` at the top of
`reactionBannerDeciding`), then ran
`npx vitest --run src/domains/game-shell/components/BottomHandDock/reactionPlayables.test.ts`:
8 of 15 tests failed, e.g. "merges a ready card…" - `expected [] to deeply equal
[ [ 'actions:upgrade1', … ] ]`; "pause banner names the playable card…" - banner missing
"You can play: Upgrade"; "HandReactionPrompts does not duplicate…" - `expected <button> to
be null` (frame still shown). Restored both edits and re-ran: 15/15 passed, plus tsc and
eslint exit 0.

Open questions: none. Note for review: the dock's "same modal as a drop" is covered at the
opener level (banner click -> `onPlayCard` -> `setPlayingCard` in BottomHandDock, the exact
callback the HandCard drop/`onPlay` path ends in); the modal itself is pre-existing code.

### Attempt 2

Reviewer CHANGES_REQUESTED fixes:

1. No more duplicate component prompts: `AbilityPrompts.tsx` now filters its visible rows
   through a new pure `visibleAvailableNow(rows, {dismissed, mySeat, hidesFor})`, and
   DecisionCenter passes `hidesFor` backed by `bannerCoversPlayer(gameState, deskPlayerId,
   id)`. While a banner decides for the desk player, their "Available now" frame and
   "Ready" chip are hidden (the banner's "Use <component>" button is the one prompt);
   other owners' rows still show, and the "+N" pill count follows the filtered rows.
2. Desk-only hiding for hand frames: `HandReactionPrompts` now gates on
   `bannerCoversPlayer(gameState, useDeskPlayer()?.discordId, playerId)` instead of
   `reactionBannerDeciding(gameState, playerId)` alone. The banner exists only for the
   desk player and `passed` is redacted per viewer, so other hand owners keep their
   DecisionFrames. Same gate in `AbilityPrompts` (above).
3. Counter copy kept: `HeldPlayBanner` no longer replaces the counter explanation when
   playables exist — copy is now "Use Instinct Training to cancel the Sabotage, or pass.
   You can play: …" (plays appended).
4. Shared "Not now" dismissal: the dismissal set moved from `HandReactionRows` local state
   into a small store in `reactionPlayables.ts` (`dismissReactionKey`,
   `pruneDismissedReactionKeys`, `useDismissedReactionKeys`, keyed per player by the hand
   rows' `${tab}:${name}`). `HandReactionPrompts` writes/prunes it (same rows+gone liveness
   as before); `BottomHandDock` reads it reactively and passes `dismissedKeys` into
   `reactionPlayables`, which excludes dismissed cards from banner buttons too.
5. One shared component type (optional nit, done): `AvailableNow` in `AbilityPrompts.tsx`
   is now `ReactionComponent` from `reactionPlayables.ts` (gained the backend's `text`
   field); the duplicate local type is gone.

Changed files (attempt 2 delta): `reactionPlayables.ts` (type, `dismissedKeys` input,
`bannerCoversPlayer`, dismissal store + hook), `BottomHandDock.tsx` (feeds shared
dismissals into banner rows), `HeldPlayBanner.tsx` (counter copy), `HandReactionPrompts.tsx`
(desk gate + shared store), `AbilityPrompts.tsx` (`visibleAvailableNow`, desk gate, shared
type), tests in `reactionPlayables.test.ts` (desk gate, other-owner frame kept, shared
"Not now", counter copy) and `AbilityPrompts.test.ts` (`visibleAvailableNow` incl. the
desk-gate case).

QA (attempt 2, in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint src/domains/game-shell/components/BottomHandDock src/domains/offers` - exit 0.
- `npx vitest --run src/domains/offers src/domains/game-shell/components/BottomHandDock` -
  30 files, 157 tests, all passed.

Anti-vacuity (attempt 2): temporarily disabled the new logic by editing only my own files
(`bannerCoversPlayer` -> `return false`, dropped the `dismissed` clause in
`reactionPlayables`, reverted the HeldPlay counter-append), then ran the two test files:
6 failed, e.g. "the desk gate: a banner deciding for p1+p2 hides only the desk player's
rows" - `expected [ 'berekar', 'carth', 'theirs' ] to deeply equal [ 'theirs' ]`;
"HandReactionPrompts does not duplicate…" - frame button still present; "counter
Sabotage…" - explanation missing; "“Not now” dismissal is shared…" - banner row reappeared.
Restored all three edits and re-ran: 157/157 passed, tsc and eslint exit 0.
