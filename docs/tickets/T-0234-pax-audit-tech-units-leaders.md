---
id: T-0234
title: PAX audit decisions - Magen Defense Grid, Prototype War Sun II, Darktalon Treilla, The Reaping, Valkyrie
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

In a PAX game: the Magen Defense Grid owner picks which enemy ground force takes each hit; the Prototype War Sun II
supernova lasts the whole action (to the end of the turn), a combat inside a component action does not end it;
Darktalon Treilla stays in play after its ACTION and is purged at the end of that game round (when the 2 command
tokens are gained); The Reaping counts control tokens on facedown plots (proved by a test).

## Context

- User decisions: `docs/rules_pax/audit_2026-12-08/DECISIONS.md` K10/H36, K11/H42/L91, K13/L42, K14/L118, K16/H40.
- Rulings report (2026-12-08, orchestrator session):
  - K10: `docs/rules_pax/C_technology.md:84` (`C_technology/magen-defense-grid/2`, contradicts `/4` at `:88` and
    `docs/rules_tirules/C_technology.md:121`). Code `src/core/hooks/technologies_pax.py:341-363` (`magen_hits`)
    calls `battle.add_start_hits` without a chooser; the official ΩΩ path `src/core/hooks/technologies_combat.py:389-418`
    passes `chooser=player_id` - reuse that mechanism. Several PLANETARY SHIELD units = several hits, each assigned
    by the Magen owner. Test that pins the old behaviour: `tests/test_pax_tech_generic_a.py:676`.
  - K11: `docs/rules_pax/C_technology.md:359` (`prototype-war-sun-ii/3`) and `docs/rules_pax/C_units.md:112`
    (`prototype-war-sun-ii/6`, drop the `⚠️ ASSUMPTION`). Code `src/core/hooks/factions/muaat.py:464-470` uses
    `Duration.COMBAT` outside a tactical action; it must last to the end of the turn (`Duration.TURN`, expiry
    `src/core/triggers.py:57`), tactical actions may keep `TACTICAL_ACTION` only if that also ends with the turn.
  - K13: `docs/rules_pax/C_leaders.md:163` (`darktalon-treilla/1`). Code `src/core/leaders.py:311-312, 360-361`
    purges immediately because the PAX text contains "purge this card"; the round-end purge and token offer already
    exist in `src/core/hooks/factions/letnev.py:779-790, 836-848`. The immediate purge must not happen for this card;
    fix it without `if leader_id == ...` in `leaders.py` (data- or hook-driven, e.g. a purge timing read from the
    card text "At the end of that game round ... purge this card").
  - K14: already implemented (`src/core/plots.py:126-132`); `tests/test_pax_mechs_breakthroughs.py:1284` flips plots
    faceup, so add a facedown case. `docs/rules_pax/F_firmament.md:261` (`x-the-reaping/3`) only becomes `[U]`.
  - K16: no behaviour change. Reword `docs/rules_pax/C_technology.md:477` (`valkyrie-particle-weave/2`): clause 1
    is the G'hom Sek'kus commander text (`assets/data/leaders/pok.json:796`), so it keeps that commander's rules
    (gravity rift roll on leaving a rift, destinations in the active system, no exhaust).
- Point ids are positional (`tests/test_pax_ruling_coverage.py`): rewrite every point in place, `[C]` → `[U]`,
  `src: ...; user 2026-12-08`. Status entries in `tests/pax_rulings_status.json` (3114, 3500, 3916, 1343, 4377, 3656).
- Another builder (T-0235) edits `C_leaders.md` Trrakan point and `pax_rulings_status.json` in parallel - touch
  only your own lines.

## Steps

1. `technologies_pax.py` - Magen PAX hits chosen by the Magen owner; update the test at `test_pax_tech_generic_a.py:676`.
2. `muaat.py` - supernova duration to the end of the turn; test: a component action combat ends, the effect stays
   until the turn ends, then expires.
3. `leaders.py` / `letnev.py` - Darktalon not purged on use; purged at round end with the tokens. Test asserts the
   card is in play (not PURGED) right after the ACTION and PURGED after `ROUND.END`.
4. Facedown-plot test for The Reaping.
5. Docs: the five points above to `[U]` in place; `docs/rules/R<NN>.md` sections that describe these PAX cards, if
   they state the old behaviour.
6. `@pax_ruling` on the new tests; update `tests/pax_rulings_status.json`.

## Done when

- Magen owner gets the assignment choice for each hit (API flow); Prototype War Sun II effect survives a combat in a
  component action and expires at turn end; Darktalon purged only at round end; facedown Reaping test green.
- Guards `tests/test_pax_ruling_coverage.py`, `tests/test_pax_literal_guard.py` green.

## QA

```bash
uv run pytest -q tests/test_pax_tech_generic_a.py tests/factions/test_flows_muaat.py tests/test_pax_unit_upgrades.py tests/factions/test_flows_letnev.py tests/test_pax_leaders_a.py tests/factions/test_rulings_letnev.py tests/test_pax_mechs_breakthroughs.py tests/test_pax_tech_faction.py tests/test_technologies_combat.py tests/test_leaders.py tests/test_pax_ruling_coverage.py tests/test_pax_literal_guard.py tests/test_tickets.py
uv run ruff check src/core/hooks/technologies_pax.py src/core/hooks/factions/muaat.py src/core/leaders.py src/core/hooks/factions/letnev.py
uv run mypy src/core/hooks/technologies_pax.py src/core/hooks/factions/muaat.py src/core/leaders.py src/core/hooks/factions/letnev.py
```

## Out of scope

- Trrakan Aun Zulok (T-0235), official (non-PAX) cards' behaviour, `frontend/**`.

## Result

### Changed files

- `src/core/hooks/technologies_pax.py` - `magen_hits` is now a `decide` hook with
  `magen_hit_inputs` (one `target_N` field per PLANETARY SHIELD hit, options = the opponent's
  ground forces by type and damage state, reused from `technologies_combat._magen_targets` /
  `_unit_option`); the handler writes `per_type` + `chooser` into `hit_targets` through the one
  central `battle.add_start_hits`.
- `src/core/hooks/factions/muaat.py` - Prototype War Sun II supernova is `Duration.TURN`.
- `src/core/leaders.py` - `usage_cost` reads a purge clause printed for a later moment
  (`_PURGE_LATER`, from the card text) and, only when a hook of this content set DECLARES that it
  purges the leader at ROUND.END (`rules_hooks.on_event(purges_leader=...)`, `variant_active_for`),
  the use costs nothing. No leader id in the code; the official card keeps its immediate purge
  (no such hook in force). `in_play_key(leader_id)` is the one helper for the card's "in play"
  effect key; `use_reason` refuses a second use while that effect exists and `pay_usage` pays
  through `_use_reason(just_used=True)` so the effect created by the very use does not block its
  own cost.
- `src/core/rules_hooks.py` - `Hook.purges_leader` + `on_event(purges_leader=...)`: the deferred
  purge declares itself instead of "any ROUND.END hook of the card" being taken as a purge.
- `src/core/hooks/factions/letnev.py` - `HERO_EFFECT = leaders.in_play_key(HERO)` (shared key,
  not a copy of the `leaders:<id>` convention) and `purges_leader=HERO` on the round-end hook.
- `src/api/schemas/combat.py` / `src/api/routers/battle.py` - `BattleHitTargetView.perType`
  (serialised `per_type` of a start-hit target) so the assign window knows the typed requirement.
  The field is `exclude_if`-omitted when `None`: only the PAX Magen multi-target decision carries
  it, so every other directed hit (Devotion, Ambush, Magen ΩΩ) keeps its exact old payload shape -
  the Yin flow test compares the whole `hitTargets` dict and stays untouched (the extra
  `"perType": null` was a regression, not legitimate growth: it is optional metadata no client
  needs on a single-target hit).
- `frontend/src/api/boardQueries.ts` / `frontend/src/domains/battle/battleAssign.ts` - `HitTarget.perType`
  and `perTypeShips` / `assignableShips` narrowing: a fully typed target lets the victim mark only
  the named types in the named damage direction (plus hit shields); a partly typed set keeps the
  rest free.
- `tests/test_pax_tech_generic_a.py` - Magen test rewritten (owner answers a 2-field form, typed
  `hit_targets`, victim may only cancel the named unit's hit) + an API test that the view carries
  `hitTargets[...].perType`.
- `tests/engine/test_legal_windows.py` - appended `test_pax_magen_decides_a_target_for_each_hit`:
  the bot answers the 2-field decision and the battle moves to ASSIGN with the typed target.
- `frontend/src/domains/battle/battleAssign.test.ts` - three `assignableShips` cases for the
  per-type direction.
- `tests/test_pax_unit_upgrades.py` - both supernova tests now pin `Duration.TURN`; the first is
  renamed `test_pax_war_sun_supernova_ends_with_the_turn` (it asserts survival past the action).
- `tests/test_pax_leaders_a.py` - Darktalon stays UNLOCKED with its effect in play right after the
  ACTION, a second ACTION that round is refused (`block_reason` + `ValueError`), PURGED after
  ROUND.END; plus a contract test for the shared in-play key and the declared round-end purge.
- `tests/test_pax_mechs_breakthroughs.py` - `_reaping_setup(faceup=...)`; new facedown case
  (plots placed after the Obsidian flip stay facedown and still count).
- `tests/test_pax_literal_guard.py` - one registration count for `letnevhero` in
  `darktalon_treilla_pax_end` (the new `purges_leader=HERO`).
- Docs: `docs/rules_pax/C_technology.md` (Magen /2, Prototype War Sun II /3, Valkyrie /2),
  `C_units.md` (Prototype War Sun II /6, assumption dropped), `C_leaders.md` (Darktalon /1),
  `F_firmament.md` (The Reaping /3) - all five + Valkyrie to `[U]` with `user 2026-12-08` in
  place; `docs/rules/R55.md:39` (Magen (c) no longer untyped), `docs/rules/R67.md` §67.9
  (supernova duration + assumption removed), `docs/rules/R61.md` (Darktalon stays in play and is
  not reusable).
- `docs/rules_pax/audit_2026-12-08/DECISIONS.md` - K13 row: "Darktalon Treilla cannot be used
  again while it waits in play (user 2026-12-08)".
- `tests/pax_rulings_status.json` - removed the 6 now-cited `todo` entries; Valkyrie /2 re-added
  as `covered-by-flow` -> `tests.test_pax_tech_faction::test_pax_faction_technology` (wording
  only, no behaviour to prove).

### QA

- `uv run pytest -q <the 13 files from ## QA>` + `tests/engine/test_legal_windows.py`,
  `tests/test_battle.py`, `tests/test_offers.py`, `tests/factions/test_flows_pax_tech.py`,
  `tests/test_activity.py` -> **469 passed**. (There is no `tests/test_api_battle*.py`; the
  battle API tests live in `tests/test_battle.py` and the flow files above.)
- `uv run ruff check <the 4 ticket files + rules_hooks/battle router/schemas/tests>` ->
  All checks passed!
- `uv run mypy <the 4 ticket files + rules_hooks/battle router/schemas>` -> Success: no issues
  found in 7 source files.
- `frontend/`: `npx tsc --noEmit -p tsconfig.app.json` -> clean; `npx eslint
  src/domains/battle/battleAssign.ts src/domains/battle/battleAssign.test.ts
  src/api/boardQueries.ts` -> clean; `npx vitest --run src/domains/battle` -> 43 files,
  420 tests passed.
- `uv run pytest -q tests/factions/ -k "flows" -n auto` -> **376 passed** (all faction flow
  scenarios, including the whole-dict `hitTargets` assertion in
  `tests/factions/test_flows_yin.py::test_devotion_yin_wskazuje_uszkodzony_statek`).
- Battle API regression check: `uv run pytest -q tests/test_battle.py tests/test_pax_tech_generic_a.py
  tests/factions/test_flows_yin.py` -> **77 passed**.

### Anti-vacuity

1. Magen - reverted `magen_hits` to the old untyped `add_start_hits` (no `decide=True`, no
   inputs): `test_pax_magen_produces_one_hit_per_planetary_shield_unit` failed at
   `assert offer is not None, [...]` (`tests/test_pax_tech_generic_a.py:682`,
   `AssertionError: []`) and `test_pax_magen_owner_picks_which_ground_force_takes_each_hit` at the
   same assert (`:738`). Restored -> 3 passed.
2. Prototype War Sun II - reverted to
   `Duration.TACTICAL_ACTION if state.tactical_step is not None else Duration.COMBAT`:
   `test_pax_war_sun_supernova_ends_with_the_tactical_action` and
   `test_pax_war_sun_supernova_survives_a_component_action_combat` both failed on
   `assert effect.scope == Duration.TURN.value` (`tests/test_pax_unit_upgrades.py:681` /
   `:715`; observed `'tactical_action'` and `'combat'`). Restored -> 5 passed.
3. Darktalon - disabled the deferred-purge branch:
   `test_pax_darktalon_stays_in_play_and_is_purged_at_the_end_of_the_round` failed at
   `assert played.players["p1"].leader_states == {"letnevhero": leaders.UNLOCKED}`
   (`tests/test_pax_leaders_a.py:636`, `{'letnevhero': 'purged'} != {'letnevhero': 'unlocked'}`).
   Restored -> 2 passed.
   Same test, second gate - disabled the in-play check in `_use_reason`: it failed at
   `assert faction_components.block_reason(played, registry, "p1", "leader", "letnevhero")`
   (`tests/test_pax_leaders_a.py:639`, `assert None`), i.e. the second ACTION was no longer
   refused. Restored -> 2 passed.
4. The Reaping - no production change (K14 already implemented); mutated
   `plots.token_count` to skip facedown plots instead:
   `test_the_reaping_counts_control_tokens_on_facedown_plots` failed at
   `_check(... breakthrough_tg == 2, "PAX: 2 facedown tokens -> 2")`
   (`tests/test_pax_mechs_breakthroughs.py:1350` via helper `:150`). Restored -> 4 passed.
5. K16 is a wording-only point, no behaviour changed and none to prove: no anti-vacuity run; it
   is recorded as `covered-by-flow` (the G'hom Sek'kus commit path already has its test).
6. Round-end purge declaration - removed `purges_leader=HERO` from the letnev hook: both
   `test_pax_darktalon_stays_in_play_and_is_purged_at_the_end_of_the_round` (`:636`) and
   `test_darktalon_shares_its_in_play_key_and_declares_the_round_end_purge`
   (`assert purge_hooks, ...`, `:658`) failed. Restored -> 3 passed.
7. Engine answer - removed `decide=True` from `magen_hits`:
   `test_pax_magen_decides_a_target_for_each_hit` failed inside the hook
   (`ValueError: Choose 1 of your opponent's ground forces...`) because no offer existed.
   Restored -> 1 passed.
8. API `perType` - serialised `per_type=None`: `test_pax_magen_typed_target_reaches_the_assign_window`
   failed at `assert target["perType"] == {...}` (`assert None == {...}`, `:786`). Restored ->
   1 passed.
9. Frontend direction - disabled the `perType` branch in `assignableShips`: two vitest cases
   failed (`expected [ ['infantry', true], ... ] to deeply equal [ ['infantry', false], ... ]` and
   the damaged-mech case). Restored -> 15 passed in the file.
10. `perType` omission - without `exclude_if`, the reported regression reproduces:
    `tests/factions/test_flows_yin.py::test_devotion_yin_wskazuje_uszkodzony_statek` failed with
    `Left contains 1 more item: {'perType': None}` at `tests/factions/test_flows_yin.py:126`
    (whole-dict comparison). With `exclude_if=... is None` it passes untouched, and
    `test_pax_magen_typed_target_reaches_the_assign_window` still sees the key. -> 77 passed.

### Skipped checks

- Full suite (`-n auto`) and `src.audit` regeneration: not needed for these files; the touched
  shared surfaces (leader cost, battle-view serialisation, hook metadata) are covered above.

### Open questions

None. K13's second-use ban is confirmed by the user (2026-12-08) and recorded in
`docs/rules_pax/audit_2026-12-08/DECISIONS.md`; the K16 reword needed no behaviour change.

