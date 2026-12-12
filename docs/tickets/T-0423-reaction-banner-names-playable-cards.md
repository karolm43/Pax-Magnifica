---
id: T-0423
title: Reaction banners name what you can play now, with a "Play <card>" button next to Pass
status: open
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
