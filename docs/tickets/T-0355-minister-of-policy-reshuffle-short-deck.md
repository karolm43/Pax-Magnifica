---
id: T-0355
title: PAX Minister of Policy reshuffles the action discard pile when the deck is too short to deal
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

When the PAX Minister of Policy must deal players + 1 action cards and the deck is too short, the discard
pile is shuffled into the deck first and the deal happens, instead of falling back to a single draw.

## Context

- User ruling 2026-12-12 (recorded by T-0354 in `docs/rules_pax/C_agendas.md`, Minister of Policy).
  Depends on T-0354.
- Code today: `src/core/hooks/agendas_pax_2.py:464-466` (`_policy_pool_size` = players + 1), `:497-507`
  (`_policy_deal_inputs` offers a single `fallback` choice), `:560-567` (`policy_deal` notes "deck too short"
  and returns). Normal deal pinned by `tests/factions/test_flows_absol.py:1128`.
- Central point for shuffling the action discard into the deck: find the existing reshuffle in
  `src/core/card_draw.py` (the normal draw already reshuffles when the deck runs out - reuse that function,
  do not write a second one). RNG: seedable engine RNG only.
- Activity: the reshuffle must appear in the feed (reuse the existing reshuffle fact if one exists;
  `tests/test_activity.py`).

## Steps

1. `src/core/hooks/agendas_pax_2.py` - when the pool is short, reshuffle discard into deck through the
   central function, then deal players + 1; only if deck + discard together are still short, deal what
   exists (note it). Remove the `fallback` input.
2. `tests/test_pax_agendas_2.py` - `@pax_ruling` the minister-of-policy point(s) from T-0354: short deck +
   discard -> full deal after reshuffle; deck + discard still short -> deals all, note.

## Done when

- Both tests green; the old fallback branch is gone; Activity shows the reshuffle.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_2.py tests/factions/test_flows_absol.py tests/test_pax_ruling_coverage.py tests/test_activity.py
uv run ruff check src/core/hooks/agendas_pax_2.py tests/test_pax_agendas_2.py
uv run mypy src/core/hooks/agendas_pax_2.py tests/test_pax_agendas_2.py
```

## Out of scope

- Other agendas; `tests/pax_rulings_status.json` entries are removed by the orchestrator at commit.

## Result

Changed files:

- `src/core/hooks/agendas_pax_2.py` — `_policy_prepare_deck(state)`: when the deck cannot deal
  players + 1 and the discard pile is non-empty, a short non-empty deck joins the discard pile
  first so THE central `card_draw.reshuffle_action_deck_if_empty` shuffles deck + discard
  together (it only fires on an empty deck; no second shuffle implementation, seedable RNG from
  the state). Called from `_policy_deal_inputs` before the pool is shown (triggers builds the
  form on the live state at offer time, so the reshuffle lands in that commit's Activity diff as
  a `deck_reshuffled` "action card" fact via the existing `_reshuffle_facts`) and again in
  `policy_deal` (idempotent; covers the auto-answer path). The `fallback`/`take` input and its
  handler branch are removed. If deck + discard together are still short, the pairs form asks
  for `min(other players, pool)` deals with a hint, the handler validates that count, deals
  every existing card (one to each reached other player, the owner keeps the rest) and notes
  "(deck and discard pile too short for players + 1: deals what exists)".
- `tests/test_pax_agendas_2.py` — core-level tests through `triggers.fire`/`accept_offer` with
  `status_phase.ACTION_CARD_DEAL`, mirroring `_after_scoring`.
- This ticket file.

Proven ruling points (orchestrator: remove the `todo` entries from
`tests/pax_rulings_status.json` at commit — not edited by this builder):

- `C_agendas/minister-of-policy/2` -> `tests/test_pax_agendas_2.py::test_minister_policy_reshuffles_discard_into_a_short_deck`
- `C_agendas/minister-of-policy/2` -> `tests/test_pax_agendas_2.py::test_minister_policy_deals_what_exists_when_deck_and_discard_are_too_short`

QA (run in this session):

- `uv run pytest -q tests/test_pax_agendas_2.py tests/factions/test_flows_absol.py tests/test_pax_ruling_coverage.py tests/test_activity.py`
  -> 198 passed.
- `uv run ruff check src/core/hooks/agendas_pax_2.py tests/test_pax_agendas_2.py` -> no issues
  (one I001 import-sort in the test file, fixed).
- `uv run mypy src/core/hooks/agendas_pax_2.py tests/test_pax_agendas_2.py` -> success, no issues.
- Skipped: none of the ticket QA. Frontend/API not touched.

### Anti-vacuity

Temporarily disabled the production change by editing `_policy_prepare_deck` in
`src/core/hooks/agendas_pax_2.py` to return immediately, then ran the two new tests:

- `uv run pytest -q tests/test_pax_agendas_2.py -k "minister_policy_reshuffles or minister_policy_deals_what_exists"`
  -> 2 failed: `test_minister_policy_reshuffles_discard_into_a_short_deck` at
  `tests/test_pax_agendas_2.py:317` (`Right contains one more item: ('deck_reshuffled', 'action card')`)
  and `test_minister_policy_deals_what_exists_when_deck_and_discard_are_too_short` at
  `tests/test_pax_agendas_2.py:363` (`assert ['arch_expedi...', 'assassin'] == []` on the discard pile).

Restored the change (edit-tool only, no git tricks) and re-ran: 2 passed.

Open questions: none.

### Attempt 2

Follow-up to the committed T-0355 (feefe309), from the deferred full-suite run:
`tests/test_central_points.py::test_pola_stanu_zmienia_tylko_modul_wlasciciel` failed because
`_policy_prepare_deck` wrote `action_card_discard`/`action_card_deck` directly
(`src/core/hooks/agendas_pax_2.py:483-484`), outside the owner modules
(`core/card_draw.py`, `core/deck_piles.py`, `core/board_edit.py`).

Fix (same ticket file set, `src/core/hooks/agendas_pax_2.py` only): `_policy_prepare_deck`
now takes `registry` and moves each short-deck card into the discard pile through the owner
API — `deck_piles.action_piles(state)` for the read and `deck_piles.move_card(state, registry,
card, "discard")` per card, taken over in place with `state.adopt(...)` (`move_card` is pure
`state -> state`). Cards move in deck order, so the discard list handed to the central
`card_draw.reshuffle_action_deck_if_empty` is exactly as before (old discard pile followed by
the short deck) and the seeded shuffle result is unchanged. No direct pile writes remain in
the module (only the `_policy_pool` read). No test files changed.

Pure refactor with unchanged behaviour: the red→green proof is the guard itself (failing at
feefe309, passing now); behaviour is pinned by the same two `@pax_ruling` minister tests and
the Absol flow test, all green below. No separate revert run this attempt.

QA (run in this session):

- `uv run pytest -q tests/test_central_points.py tests/test_pax_agendas_2.py tests/factions/test_flows_absol.py`
  -> 112 passed, 1 xfailed.
- `uv run ruff check src/core/hooks/agendas_pax_2.py` -> no issues (one E501 on the handler
  comment line, shortened).
- `uv run mypy src/core/hooks/agendas_pax_2.py` -> success, no issues.
- Skipped: none of the follow-up QA.
