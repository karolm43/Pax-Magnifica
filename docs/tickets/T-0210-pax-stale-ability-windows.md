---
id: T-0210
title: PAX cards show their own timing window, never the official one copied over
status: done
owner: builder
scope: mixed
created: 2026-12-07
---

## Goal

A PAX card (leader, technology, note, unit...) shows and uses only its own timing window. Today many Black
Spectrum entries carry the official card's `abilityWindow` copied over, while the real PAX window sits at the start
of `abilityText`, so the UI shows two windows and the engine may offer the card at the wrong moment.

## Context

- User report 2026-12-07: "I48S (L1Z1X agent) now has 'After a player's BOMBARDMENT...' but the old window still
  shows; it happens on many cards".
- Example: `assets/data/leaders/black_spectrum.json` `bsp_l1z1xagent`: `abilityWindow` = "After a player activates a
  system:" (the official `l1z1xagent` window, `assets/data/leaders/pok.json`), `abilityText` starts with "After a
  player's BOMBARDMENT roll destroys 1 or more ground forces:" - the PAX window.
- Card data lives in `assets/data/**` (the only source of card text); the PAX manifest is `assets/config/pax.json`.
  Leaders are coded in `src/core/hooks/factions/*.py` (T-0117, T-0118); offers and playability may read the window
  from data (`promissory_play.classify_window`, leader offer code) - check which readers use `abilityWindow`.

## Steps

1. Audit script (or test) over every PAX entry of `assets/config/pax.json`: flag entries whose window field equals
   the replaced official entry's window while the text begins with its own window clause. List them in the Result.
2. Fix the data: move the PAX window clause from the text into the window field (exact card wording kept), for
   every flagged entry. No hand-picked subset.
3. Engine check: for each flagged component, confirm the hook/offer fires at the PAX window, not the old one; fix any
   reader that took the stale field; an API flow for I48S at least (`tests/factions/test_flows_l1z1x.py` exists?
   otherwise the faction flow file that holds L1Z1X leaders).
4. `+tests/test_pax_windows_guard.py`: no PAX entry keeps the replaced official window when its text has its own.
5. Frontend: confirm the leader/tech/note popovers show one window (vitest on one fixed card).

## Done when

- The guard is green, I48S shows one window and is offered after a BOMBARDMENT roll destroys ground forces.

## QA

```bash
uv run pytest -q tests/test_pax_windows_guard.py tests/test_pax_leaders_a.py tests/test_pax_leaders_b.py tests/test_pax_catalogue_guard.py tests/test_tickets.py
uv run python -m src.audit
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/player
```

## Out of scope

- Rewording any card text; non-PAX fan sources.

## Result

- **Status:** done, ready for review. No commit.
- Changed:
  - `assets/data/leaders/black_spectrum.json` (17 entries, window field only; the window clause moved
    out of `abilityText` verbatim, nothing reworded)
  - `src/core/hooks/factions/xxcha.py` (`_pax_agent_available`: the PAX Ggrocuto Rinn is a
    `window_use(standing=True)` because its card window is "At any time", not `ACTION:`; without it the
    data fix would make the agent passive and unusable)
  - `tests/test_pax_windows_guard.py` (new guard)
  - `tests/factions/test_flows_l1z1x.py` (new PAX I48S API flow: no offer at activation, offer after
    the bombardment losses, the offer text carries the BOMBARDMENT window)
  - `tests/factions/test_flows_winnu.py` (PAX Mathis is now `passive`, not an ACTION refused by a
    blocker - the test asserts the new mode/reason)
  - `tests/test_pax_literal_guard.py` (`_ALLOWED` entry for the new registration)
  - `frontend/src/domains/player/components/Leader/LeaderWindow.test.tsx` (new vitest)
  - `docs/PAX_LORE_AUDIT.md` (regenerated: `uv run python scripts/gen_lore_template.py --pax --write`;
    the card texts there lost the duplicated window)
- **Fixed entries** (window field -> new value; `None` = the PAX card has no single window of use, so
  the official leftover was removed):
  - `bsp_arboreccommander` -> "After 1 or more other players place a command token in a system that
    contains 1 or more of your units with PRODUCTION:"
  - `bsp_ghostagent` -> "After a player activates a system that contains a non-delta wormhole:" (text
    no longer repeats it)
  - `bsp_l1z1xagent` -> "After a player's BOMBARDMENT roll destroys 1 or more ground forces:"
  - `bsp_letnevagent` -> "Before a player makes combat rolls:"
  - `bsp_letnevcommander` -> "At the start of a space combat:"
  - `bsp_mentakagent` -> "After the PILLAGE faction ability is used against another player:"
  - `bsp_mentakcommander` -> "After you win a space combat:" (deduplicated)
  - `bsp_mentakhero` -> "At the start of a space combat:"
  - `bsp_sardakkagent` -> "At the end of a player's tactical action:" (deduplicated)
  - `bsp_sardakkhero` -> "After the Move Ships step of your tactical action:"
  - `bsp_solagent` -> "At the start of a ground combat round:" (deduplicated)
  - `bsp_winnucommander` -> "During combat:" (deduplicated)
  - `bsp_winnuhero` -> "After you perform the secondary ability of a strategy card:"
  - `bsp_xxchaagent` -> "At any time:"
  - `bsp_l1z1xcommander` -> `null` (the PAX card is a passive + a combat-start trigger; "At any time"
    was the official window)
  - `bsp_solcommander` -> `null` (two independent passives; the official ground-combat window does not
    exist on the PAX card)
  - `bsp_xxchacommander` -> `null` (the vote bonus is passive; "When you vote" was the official window)
  - Left unchanged on purpose: `bsp_yinhero`/`bsp_letnevhero` (`ACTION:` is the card), `bsp_muaatcommander`,
    `bsp_ghostcommander`, `bsp_argentcommander` (the field's clause is printed in the PAX text, no
    stale copy).
- **Engine readers checked** (no second parser written):
  - `components.build_timing_specs` reads `leader.ability_window`; the PAX I48S spec is now
    `TriggerKind.AFTER` with the BOMBARDMENT text (tested).
  - `faction_components.describe` (the popover/form text) prints the window once (tested).
  - `audit.timing_catalog` / `audit.hook_coverage` read the same field for reports only.
  - `leaders.usage_cost` reads window+text for exhaust/purge; unchanged behaviour.
  - The I48S offer was already an event hook (UNIT_DESTROYED/AFTER under `variant=black_spectrum`);
    the flow proves it fires after the bombardment losses, not at activation.
- **QA (all run in this session):**
  - `uv run pytest -q tests/test_pax_windows_guard.py tests/test_pax_leaders_a.py
    tests/test_pax_leaders_b.py tests/test_pax_catalogue_guard.py tests/test_tickets.py` -> **1304 passed**
  - `uv run python -m src.audit` -> **Wynik: OK** (same warnings)
  - `npx tsc --noEmit -p tsconfig.app.json` -> clean
  - `npx vitest --run src/domains/player` -> **47 passed** (9 files)
  - `uv run pytest -q -n auto --ignore=tests/engine` -> **8866 passed, 112 skipped**
  - Extra: `uv run pytest -q tests/factions/test_flows_{l1z1x,xxcha,winnu,mentak,sardakk,arborec,sol,letnev,ghost}.py`
    -> 96 passed; `ruff check` and `mypy` on the changed Python files -> clean;
    `npx eslint` on the new test -> clean.
  - Skipped: `tests/engine/` (untouched, slow simulation suite); no commit/push.

### Anti-vacuity

- **Data fix + guard + I48S flow.** Reverted `bsp_l1z1xagent` to the stale state (official window,
    PAX clause at the start of the text), then:
  - `test_no_pax_card_repeats_its_window_in_the_text` failed:
    `A PAX card repeats its timing window ... ['leaders:bsp_l1z1xagent -> "After a player's BOMBARDMENT ...']`
  - `test_a_fixed_pax_card_carries_the_window_printed_on_the_card[bsp_l1z1xagent-...]` failed:
    `assert "After a player activates a system:" == "After a player's BOMBARDMENT ..."`
  - `test_i48s_shows_one_window_and_uses_the_pax_time` failed at
    `assert leader.ability_window == I48S_WINDOW`
  - `test_pax_i48s_is_offered_after_bombardment_through_api` failed at
    `assert offer["text"].startswith("After a player's BOMBARDMENT ...")` (text was
    `"After a player activates a system: After a player's BOMBARDMENT ..."`).
  Restored: all four green again (21 passed with the `-k` filter).
- **Xxcha window use.** Removed the `window_use(..., variant=BLACK_SPECTRUM)` decorator:
    `tests/factions/test_flows_xxcha.py::test_pax_ggrocuto_readies_any_planet` and
    `::test_pax_qanoj_moves_a_unit_into_coexistence` failed with
    `AssertionError: Passive - it works on its own` at `flow.playable()["xxchaagent"]["playable"]`.
  Restored: 12 passed.
- **Frontend popover.** Put the window back at the start of the fixture's `abilityText`:
    `expected [ …(2) ] to have a length of 1 but got 2` at `LeaderWindow.test.tsx:56`.
  Restored: green.
- **Winnu flow test** is an expectation update (ACTION refused -> passive), not a new behaviour; the
  old ACTION button regression is still covered by the same test (playable is false).

### Open questions

- None blocking. Judgement calls recorded above: three cards got `abilityWindow: null` (a PAX card
  with no single window of use must not show the replaced official one), and the PAX Xxcha agent was
  moved from `ACTION:` to its printed "At any time" window along with the one `window_use` registration
  that keeps it usable.
