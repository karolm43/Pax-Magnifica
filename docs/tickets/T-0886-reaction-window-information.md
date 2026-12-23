---
id: T-0886
title: Reaction windows say what happened, what you can play and what follows if you pass
status: open
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

The player reads one window and knows enough to decide: who did what and where, which cards fit and what they say, what happens
after a pass, and what led to this moment. When the window closes, a short notice says how it ended.

## Context

- Spec: `docs/plans/reaction-windows.md` section 2. User decision 2026-12-23. After T-0885 (same files).
- The windows: the protective pause (`src/core/reaction_pause.py`) and the Sabotage hold (`src/core/card_hold.py`).
- Backend today: `_reaction_pause` (`src/api/web_game.py:306`) sends a general label ("After the combat roll") and one player. System, planet, units and hits are
  known only to `OpenWindow.ctx` and are dropped when `reaction_pause.sync` builds the `ReactionPause`. `_held_play` (`web_game.py:366`) already
  sends the name and text of the held card.
- Frontend today: `BottomHandDock/{ReactionPauseBanner,HeldPlayBanner}.tsx`. Cards you can play come as names only
  (`reactionPlayables.ts`); `ActivityPanel/RecentActivity.tsx` is folded, shows 5 entries and does not leave out passes; nothing is shown after the close.
- **Privacy.** The event facts are public ones: check each against what the same player sees on the board. The list of playable cards comes from the viewer's own hand
  and never appears in the payload of another player or a spectator. The result names a pass exactly like the Activity entry does today:
  `reaction_window.record_pause_passed:356` explains why membership and order must not come from `passed`.
- Texts are English, short, without icons (T-0876 follows). Card texts come from the catalogue, never typed by hand.
- `src/core/game_state.py`: new fields need defaults, old saves load.

## Steps

1. `src/core/game_state.py`, `src/core/reaction_pause.py`, `src/core/card_hold.py`: the window keeps public facts of its event as data, not as a sentence: actor, target
   player, system, planet, units, number of hits, card or component. One function builds them from `OpenWindow`; a point without extra facts keeps its label.
2. `src/api/web_game.py`, `src/core/visibility.py`, `frontend/src/entities/data/types.ts`: the facts in the view.
3. `+frontend/src/domains/game-shell/components/BottomHandDock/windowStory.ts` (with a test): facts to a sentence, for example "Letnev sustained damage on a
   Dreadnought in Mecatol Rex", and the line "If you pass: ..." for every window kind.
4. Both banners: the sentence, the playable cards with name and full text, the "If you pass" line, and the last 3 important events, all visible without a click.
   `RecentActivity` gets a variant for this; passes and technical entries are left out by `activityFilter.ts`.
5. A notice of about 4 s after the close, which blocks nothing: what was played, or that nobody reacted. Reuse the existing notice (`appStore.setNotice`) if it fits.
6. Tests: one per window kind that the facts are there; third player and spectator; the sentence for every kind; the notice.

## Done when

- Every kind in `reaction_pause.PAUSE_POINTS`, and Sabotage, has a sentence with who, what and where, and an "If you pass" line. A guard test lists the kinds and fails
  when a new one has no text.
- A sustain window names the ship, the system and the hits left; a combat roll names both sides and their hits.
- The payload of another player or spectator does not contain the names of the cards you can play; a test compares two states that differ only in hands.
- Nothing in the window needs a click to be read at 1920x1080, except a card text longer than the window, which scrolls.
- The notice disappears by itself and takes no clicks away from the board.

## QA

```bash
uv run pytest -q tests/test_reaction_pause.py tests/test_card_hold.py tests/test_web_data.py tests/test_visibility.py tests/test_activity.py
uv run pytest -q -n auto --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell
npx vitest --run src/domains/game-shell src/domains/offers
```

## Out of scope

- Window timing (T-0885). The look: T-0877 arranges this content together with the hand.
- Decision windows that are not reactions; the Activity panel itself.
