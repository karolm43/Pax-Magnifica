---
id: T-0505
title: Rules summaries note spectator watch, the 200 release answer and secret faction offers
status: done
owner: scribe
scope: rules
created: 2026-12-14
---

## Goal

Three behaviours that players meet are not written in our rules summaries, so later tickets have no source to cite:
watching a running game as a spectator, a reaction-window release that arrives too early or too late (answered as
"not released" instead of an error), and the draw-two faction offers that each player sees privately until the game
starts (user decision 2026-12-14). This ticket writes them down.

## Context

- Watch: T-0471 / T-0475 (`docs/tickets/T-0471-*.md`, `T-0475-*.md`) - `POST /lobby/watch`, seatless viewers get an
  empty hand/offers/transactions (`src/api/actor.py` `seatless_viewer`), `MAX_SPECTATORS` 16; follow-up "no R44 note
  for watch" (`docs/tickets/QUEUE.md` T-0471 row).
- Release probe: T-0485 - a stale or early `/action-card/held/release` or reaction-pause release answers
  `200 {released: false}`; follow-up "`R54.md:75` could say a still-open probe answers 200" (T-0449 notes in
  `docs/tickets/QUEUE.md:208-211`).
- Faction offers: house option written in the lobby rules of T-0466 (find it with
  `rg -n "draw two|Draw two" docs/rules`). User decision 2026-12-14: each player sees only their own two offered
  factions until the game starts; the others see only the picked faction; the host cannot read or rewrite them.
- Section files: `docs/rules/R44.md` (or the section that holds the lobby house options; `docs/RULES.md` index),
  `docs/rules/R54.md` near line 75.

## Steps

1. `docs/rules/R44.md` (or the lobby section found above) - a "Spectators" bullet: who may watch, what a spectator
   sees and never sees, the 16-viewer cap; a "Draw two" bullet with the 2026-12-14 secrecy decision.
2. `docs/rules/R54.md` - one bullet: a release sent while the window is still open or after it closed changes
   nothing and is answered as not released (not an error); it does not count as presence (T-0485).

## Done when

- The three bullets exist, each with its source (ticket id or "user decision 2026-12-14").

## QA

```bash
uv run pytest -q tests/test_tickets.py tests/test_ruling_coverage.py
```

## Out of scope

- Any code; `docs/rules_tirules/`; other sections.

## Result

Three bullets written, each with its source:

- `docs/rules/R44.md` (44.5b, after "Leaving") - "Spectators (T-0471/T-0475)": `POST /lobby/watch` only while a game
  is running and not ended (422 otherwise), seatless spectator token, observer projection only (no hands, secret
  objectives or held notes), empty private views via `actor.seatless_viewer`, action guards refuse spectators (403),
  `POST /lobby/leave` releases the token, no draft slot and no seat/bot count, `MAX_SPECTATORS` 16 with token
  re-send dedupe (`src/api/routers/network.py`, `src/api/actor.py`, `src/api/seats.py`).
- `docs/rules/R28.md` (the lobby house-options section itself, where "draw two, pick one" already lives) - secrecy
  bullet: the offers are secret per seat until the game starts (user decision 2026-12-14); others see only the picked
  faction and the host can neither read nor rewrite another seat's offers. Marked as the decision, with the
  implementation ticket T-0511 named (T-0511 is still open, so the bullet does not claim the code already does this).
- `docs/rules/R54.md` (54.13, after the bluff auto-pass bullet) - stale/early release bullet (T-0449, T-0485): a
  release while the window is still open or after it closed (stale key included) changes nothing and answers
  `200 {released: false}` for both the protective-pause and held-play releases; it is not player presence (no AFK
  strike clearing); a no-key release with nothing open still errors (422).

QA: `uv run pytest -q tests/test_tickets.py tests/test_ruling_coverage.py` - 16 passed. No code touched; no commits.

### Attempt 2

Reviewer CHANGES_REQUESTED fixes:

1. SHOULD_FIX (`docs/rules/R28.md`): the secret draw-two bullet now carries the explicit marker "planned, not yet
   in code (T-0511)", in the same convention as R44's "still PLAN", and states today's behaviour instead of the
   present-tense decision: the code still shares the full `factionOffers` map and the host can rewrite it via
   draft PATCH (`src/api/lobby_draft.py:256-259`).
2. NIT (`docs/rules/R44.md` §44.2 and §44.2a): both places that called the observer an unconfirmed assumption /
   "no observer role" now carry a one-line cross-reference to the seatless spectator watch in 44.5b
   (T-0471/T-0475), so the file no longer contradicts the spectator bullet.

QA: `uv run pytest -q tests/test_tickets.py tests/test_ruling_coverage.py` - 16 passed. T-0522 files untouched.
No code touched; no commits.
