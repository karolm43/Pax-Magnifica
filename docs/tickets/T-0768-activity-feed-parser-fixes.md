---
id: T-0768
title: Activity feed backend - legendary planet ACTION keeps its id, no false rider, law-token spender, boost match, Reverse Engineer on an empty deck
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

The Activity feed names the right component and the right player: a legendary planet ACTION keeps its
`planet:<id>` component id, a PAX Confusing Legal Text play shows no rider that was never played, a law token
spent by a non-active player is credited to the spender, a cooperative boost request points at the requester's
own deal, and a Reverse Engineer / The Codex take from the discard is reported even when the action deck is
empty. Each commit computes the public card diff and parses its label once.

## Context

- Source: director audit 2026-12-19 (`ponytail-audit` of `src/core/activity.py`), findings 2-7, 9, 10;
  every Must/Should finding was re-read by the director in the code.
- Guard: `tests/test_activity.py` (every visible effect reaches the feed). Frontend renderer
  `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` is T-0769's file - do not
  touch it here.
- `tactical.capture` is NOT changed here: the backend convention `subject=planet, detail=position`
  (`activity.py:421-422`, same as other entries where `subject` is the object) stays; T-0769 fixes the
  frontend reader. Add only the pinning test (Step 1).
- Findings, with the lines:
  1. `component-action:<id>` loses everything after the first colon: `arg = parts[1]` (`activity.py:414`),
     returned as subject at `:423-424`. The legendary planet modal sends `planet:<planet>`
     (`frontend/src/api/usePlanetAbility.ts:26`, `src/core/planet_abilities.py:20,44-46`;
     router `src/api/routers/tactical.py:352`). The fallback resolver at `:2478` runs only for subject
     `None | "" | "other"` and must keep working for `component-action:other`.
  2. `_rider_card` (`:1370-1378`) treats every `action_cards:*` effect with `outcome` in `data` as a rider
     (`_table_facts` loop `:1656-1672`). PAX Confusing Legal Text adds `ROLE_EFFECT =
     "action_cards:confusing_role"` (`src/core/agenda_tally.py:164`, data at `:196-199`) -> a false
     `rider` fact. Existing test `test_pax_confusing_legal_text_role_is_in_the_feed`
     (`tests/test_activity.py:2522`) only filters `role_declared`.
  3. `agenda:law-token:<player>:<law>` (`src/api/routers/agenda.py:230-232`) has no branch in
     `_parse_agenda` (`activity.py:620-662`); the fallback (`:2436-2438` -> `_unlabelled_entry`
     `:2310-2337`) credits the active player. `law_tokens.spend` writes `ability_used` for the real spender
     (`src/core/law_tokens.py:272-277,327-333`).
  4. Boost request lookup (`:377-387`) matches the pending deal on `boost` only; the deal also carries
     `requester` (`src/core/cooperative.py:892`). Two pending requests for one boost id -> the wrong deal.
  5. `_taken_from_discard` (`:2054-2060`) returns `[]` whenever `before.decks.action_card_deck` is empty,
     so a Reverse Engineer / The Codex take (`src/core/card_draw.py:254-266`) with an empty deck reports
     neither the taken card nor the played card (`public_card_facts` prefix check `:2144-2149`). The next
     check (`:2058`, "deck gained cards" = reshuffle) already covers the ambiguous case; try deleting the
     early return first (prefer deleting code) and keep it only if a test proves it is needed.
  6. Duplicate work per commit: `public_card_facts` runs at `:737` and again inside `_resource_facts`
     (`:989`) only to collect `played`; `_parse(label, before, after)` runs up to three times in
     `derive_activity` (`:2405`, `:2421`, `:2436`).
  7. Near-copies: the "newly exhausted planets" loop three times (`:788-796`, `:801-809`, `:2562-2574`); the
     discard-trace test and card-owner lookup twice (`_skimmed_facts` `:2116-2127`, `public_card_facts`
     `:2152-2166`).
- Ponytail: smallest change per finding, helpers only where they replace an existing copy; no new layers.

## Steps

1. `tests/test_activity.py` - pin `capture:101:lodor` -> `subject == "lodor"`, `detail == "101"` (contract
   for T-0769; no source change).
2. `src/core/activity.py` - `component-action` subject = `":".join(parts[1:]) or None`; keep `other` handling.
   Test: `component-action:planet:<a legendary planet id>` -> `subject == "planet:<id>"`.
3. `src/core/activity.py` - `_rider_card` (or the rider loop) skips the Confusing Legal Text role effect
   (import the constant from `agenda_tally`, do not hardcode the string twice). Extend the existing
   Confusing Legal Text test: no `rider` fact.
4. `src/core/activity.py` - `_parse_agenda` branch for `law-token`: actor = the player in the label; keep
   `kind/action` that the frontend already renders (`misc` / `update`) unless a named action is trivially
   available. Test: non-active spender -> `actor_id` is the spender.
5. `src/core/activity.py` - boost deal matched on `boost` AND `requester`. Test: two pending requests for one
   boost id from different requesters.
6. `src/core/activity.py` - Reverse Engineer / Codex take with `before.decks.action_card_deck == []` is
   reported (`action_card_taken` + the played `action_card`). Test with an empty deck and no reshuffle; the
   existing reshuffle test stays green.
7. `src/core/activity.py` - compute `public_card_facts` once and pass the result to `_resource_facts`; parse
   the label once in `derive_activity`. No behaviour change.
8. `src/core/activity.py` - one helper for the three exhausted-planet loops; one helper each for the discard
   trace test and the card owner lookup, used by both callers. No behaviour change.

## Done when

- Each test of Steps 1-6 passes and fails with its production change reverted (anti-vacuity in `## Result`;
  Step 1 is a contract pin, no revert needed).
- `tests/test_activity.py` and the chronicle / history tests stay green; Steps 7-8 change no output.

## QA

```bash
uv run pytest -q tests/test_activity.py
uv run pytest -q -n auto -k "activity or chronicle or history or law_token or cooperative" tests --ignore=tests/engine
uv run ruff check src/core/activity.py tests/test_activity.py
uv run mypy src/core/activity.py tests/test_activity.py
```

## Out of scope

- `frontend/**` (T-0769), `src/api/state_service.py` (T-0773).
- `card_draw.py`, `agenda_tally.py`, `law_tokens.py`, `cooperative.py` source changes (read only).
- The `tactical.capture` field order (decided above: unchanged).

## Result

Changed files:
- `src/core/activity.py`
  - Step 1: no source change; added capture pin test.
  - Step 2: `component-action` subject keeps `":".join(parts[1:]) or None`; `component-action:other` fallback unchanged.
  - Step 3: imported `ROLE_EFFECT` from `agenda_tally`; `_rider_card` returns `None` for that key.
  - Step 4: `_parse_agenda` branch for `agenda:law-token:<player>:<law>` returns `misc/update` with actor = label player.
  - Step 5: boost deal lookup matches `boost` AND `requester`.
  - Step 6: removed the blanket empty-before-deck return; a take with an empty deck is now reported. Deleting the guard entirely broke `test_reshuffled_discard_is_not_reported_as_taken` (a one-card discard reshuffled and drawn straight back leaves empty deck + empty discard and is indistinguishable from a take), so kept a narrow guard only when before/after decks are empty AND the after discard is empty.
  - Step 7: `public_card_facts` computed once in `_facts` and passed to `_resource_facts`; `_parse` called once in `derive_activity`.
  - Step 8: extracted `_exhausted_planet_facts` for the three loops and `_discard_trace_hit` / `_card_owner` helpers for both callers.
- `tests/test_activity.py`: added contract/feature tests for Steps 1-6 and extended Confusing Legal Text test (no `rider` fact).
- `docs/tickets/T-0768-activity-feed-parser-fixes.md`: status + Result only.

QA (run in this session):
- `uv run pytest -q tests/test_activity.py` — 178 passed.
- `uv run pytest -q -n auto -k "activity or chronicle or history or law_token or cooperative" tests --ignore=tests/engine` — 341 passed.
- `uv run ruff check src/core/activity.py tests/test_activity.py` — no issues.
- `uv run mypy src/core/activity.py tests/test_activity.py` — no issues.
- Skipped: none.

### Anti-vacuity

- Step 1 (`test_tactical_capture_keeps_subject_planet_and_detail_position`): contract pin, no production change to revert.
- Step 2 (`test_component_action_keeps_the_legendary_planet_id`): with `arg = parts[1]` reverted, failed `assert ('tactical.component', 'planet') == ('tactical.component', 'planet:primor')` (tests/test_activity.py:177); restored, green.
- Step 3 (`test_pax_confusing_legal_text_role_is_in_the_feed`): with the `ROLE_EFFECT` guard removed, failed `assert not [f for f in entry.facts if f.type == "rider"]` with `value='confusing_role'` (tests/test_activity.py:2623); restored, green.
- Step 4 (`test_law_token_spend_actor_is_the_spender_not_the_active_player`): with the `law-token` branch removed, failed `('misc', 'update', 'p1') == ('misc', 'update', 'p2')` (tests/test_activity.py:2637); restored, green.
- Step 5 (`test_boost_request_points_at_the_requesters_own_deal`): with `requester` match removed, failed with wrong deal `'p2'`/`'otherleader'` instead of `'p1'`/`'saaragent'` (tests/test_activity.py:1592); restored, green.
- Step 6 (`test_card_taken_from_discard_with_empty_deck_is_public`): with old empty-deck early return restored, failed `assert entry is not None` (tests/test_activity.py:729); restored narrow guard, green. Also removed the whole guard: `test_reshuffled_discard_is_not_reported_as_taken` failed (tests/test_activity.py:745) as recorded above.
- Steps 7-8: pure refactor/no output change; full activity + chronicle/history/law_token/cooperative suites green.
