---
id: T-0302
title: Heroes that say "at the end of that game round, purge this card" stay in play until then
status: done
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

Ahk-Syl Siven (Nomad) and Darktalon Treilla (Letnev) lie near the board, in play, for the rest of the game round
and are purged at its end, as the card says - not the moment they are used. The player panel shows them in play
meanwhile and they cannot be used twice.

## Context

- Rules: `docs/rules/R62.md:30` and `:316` (after T-0300). User decision 2026-12-09: card text wins.
- Card texts: `assets/data/leaders/pok.json:1100` (Darktalon Treilla), `:1222` (Ahk-Syl Siven).
- Rulings: `docs/rules_tirules/F_nomad.md:79-82` (the card is active during the round),
  `docs/rules_tirules/F_letnev.md:60`, generic `docs/rules_tirules/R_leaders.md` (the card text overrides the
  generic "purged after resolving").
- Central point: `src/core/leaders.py:324-356` - `_purges_at_round_end` / `_deferred_purge` look for a
  `ROUND/END` hook declaring `purges_leader=<leader id>`; `usage_cost` `:359-369` then returns `None` instead of
  `"purge"`; `pay_usage` `:437-441`; in-play gate `:419-422` reads `leaders.in_play_key(<hero>)`.
- The one correct implementation to copy: PAX Darktalon `src/core/hooks/factions/letnev.py:779-791`
  (`darktalon_treilla_pax_end`, `on_event(GameEvent.ROUND, Moment.END, HookSource(SOURCE_LEADER, HERO), ...,
  purges_leader=HERO)` -> `leaders.purge`), in-play marker `letnev.py:76`; proven by
  `tests/test_pax_leaders_a.py:635-647`.
- Wrong today:
  - Nomad `src/core/hooks/factions/nomad.py:508-535` (`time_warp`, `time_warp_move`), docstring `:516`
    `⚠️ ASSUMPTION (RULES.md 62.21)`; its effect key `TIME_WARP` (`:86`) is not the in-play key.
  - Official Darktalon `src/core/hooks/factions/letnev.py:732-739` (purged on use; `HERO_EFFECT` is already the
    in-play key, `letnev.py:76`).
- Tests that encode the old behaviour: `tests/factions/test_flows_nomad.py:135` (`== "purged"`),
  `tests/test_activity.py:1389`, `tests/factions/test_nomad.py:629`, `tests/factions/test_letnev.py:136`.
- Other leaders in `assets/data/leaders/` with the same clause (grep "end of that game round, purge|end of this
  game round, purge|end of the round, purge"): `memephilosopher.json:34`, `admins.json:32`, `ds.json:960,1068,1080`,
  `keleresplus.json:332,428,440,452`, `blue_reverie.json:234`, `gamma_leaders.json:66`. They are not in
  `assets/enabled_sources.json`; fix one only if it is reachable (an active source or mapped in
  `assets/config/pax.json`) AND has a hook in `src/core/hooks/`; list each with its verdict in `## Result`.
- Guards: `tests/test_activity.py` (the end-of-round purge must reach the feed, as the PAX Darktalon does).

## Steps

1. `src/core/hooks/factions/nomad.py` - `time_warp` also adds the in-play marker (`leaders.in_play_key(HERO)`,
   `Duration.ROUND`); add a `ROUND/END` hook with `purges_leader=HERO` that purges the card (copy
   `letnev.py:779-791`); drop the `⚠️ ASSUMPTION` line.
2. `src/core/hooks/factions/letnev.py` - same `ROUND/END` purge hook for the official Darktalon Treilla.
3. Any reachable leader from the list in `## Context` that has a hook - same pattern.
4. Tests: `tests/factions/test_nomad.py` and `tests/factions/test_letnev.py` - after use the card is in play (not
   purged), cannot be used again, purged at `ROUND/END` (after the agenda phase, or after the status phase while the
   custodians token is on Mecatol Rex); update `tests/factions/test_flows_nomad.py:135`,
   `tests/factions/test_letnev.py:136`, `tests/test_activity.py:1389`.

## Done when

- Using either hero leaves the card in play until the end of the round; it is purged then; a second use in the
  same round is refused (`ValueError` -> 422).
- `tests/test_activity.py` shows the purge at round end; `tests/test_pax_leaders_a.py` still green.

## QA

```bash
uv run pytest -q tests/factions/test_nomad.py tests/factions/test_flows_nomad.py tests/factions/test_letnev.py tests/factions/test_flows_letnev.py tests/factions/test_rulings_letnev.py tests/test_pax_leaders_a.py tests/test_activity.py tests/test_leaders.py
uv run ruff check src/core/hooks/factions/nomad.py src/core/hooks/factions/letnev.py
uv run mypy src/core/hooks/factions/nomad.py src/core/hooks/factions/letnev.py
uv run python -m src.audit
```

## Out of scope

- `src/core/leaders.py` (the central mechanism already works); `docs/rules/**` (T-0300).

## Result

Changed files:

- `src/core/hooks/factions/nomad.py` — `TIME_WARP` is now `leaders.in_play_key(HERO)` (the card's own
  effect is its in-play marker, as PAX Darktalon); `time_warp` docstring drops the assumption; new
  `time_warp_end` on `ROUND/END` declares `purges_leader=HERO` and purges the card.
- `src/core/hooks/factions/letnev.py` — new official `darktalon_treilla_end` on `ROUND/END` declares
  `purges_leader=HERO` and purges the card (the PAX hook is unchanged).
- `tests/factions/test_nomad.py` — after use the card is unlocked/in play, a second use raises
  `ValueError`, `ROUND/END` purges it.
- `tests/factions/test_flows_nomad.py` — use leaves `nomadhero` unlocked with effect
  `leaders:nomadhero` in play; a second use is not playable; the effect reaches the feed.
- `tests/factions/test_letnev.py` — same three checks for Darktalon Treilla.
- `tests/test_activity.py` — appended `test_heroes_are_purged_at_the_end_of_the_round_in_the_feed`
  (both heroes unlocked after their ACTIONs, `ROUND/END` produces `leader`/`purged` facts).
- `docs/rules/R62.md` — removed the two now-false "⚠ Status: for the official card the purge is
  still paid as the cost of the ACTION …" sentences (lines 30 and 316).
- **Scope extension approved by orchestrator 2026-12-10** (test-only): `tests/test_pax_leaders_a.py`
  (`test_darktalon_shares…` now requires a ROUND/END purge hook active in BOTH content sets, and
  asserts the official registry defers the purge too) and `tests/test_pax_literal_guard.py` (one
  allowlist row for the new official `letnevhero` hook).

Step 3 of `## Steps` (other leaders with the same clause): none reachable. `memephilosopher.json`,
`admins.json`, `ds.json`, `keleresplus.json`, `blue_reverie.json`, `gamma_leaders.json` are not in
`assets/enabled_sources.json` and none of their ids is selected by `assets/config/pax.json`; no hook
exists for them under `src/core/hooks/`.

### QA

```text
uv run pytest -q tests/factions/test_nomad.py tests/factions/test_flows_nomad.py tests/factions/test_letnev.py tests/factions/test_flows_letnev.py tests/factions/test_rulings_letnev.py tests/test_pax_leaders_a.py tests/test_activity.py tests/test_leaders.py
=> 285 passed in 23.42s

uv run ruff check src/core/hooks/factions/nomad.py src/core/hooks/factions/letnev.py
=> All checks passed!

uv run mypy src/core/hooks/factions/nomad.py src/core/hooks/factions/letnev.py
=> Success: no issues found in 2 source files

uv run python -m src.audit
=> Wynik: OK (same warnings or clean)
```

Extra (approved scope extension): `uv run pytest -q tests/test_pax_leaders_a.py
tests/test_pax_literal_guard.py` => 44 passed in 9.68s; `uv run pytest -q tests/test_tickets.py`
=> 6 passed.

### Anti-vacuity

Disabled the production change by setting `purges_leader=None` on both new hooks (which restores the
old purge-on-use through `leaders.usage_cost`):

```text
tests/factions/test_nomad.py::test_time_warp_flagowiec_wychodzi_z_zetonem
  tests/factions/test_nomad.py:642: AssertionError: assert 'purged' == 'unlocked'
tests/factions/test_letnev.py::test_hero_bez_limitu_floty_do_konca_rundy
  tests/factions/test_letnev.py:137: AssertionError: assert 'purged' == 'unlocked'
tests/test_activity.py::test_heroes_are_purged_at_the_end_of_the_round_in_the_feed
  tests/test_activity.py:2719: AssertionError: assert 'purged' == 'unlocked'
```

Restored `purges_leader=HERO`; the same three tests pass (`2 passed` and `1 passed`).

### Attempt 2 — reviewer CHANGES_REQUESTED

- **SHOULD_FIX 1 (activity).** `src/core/activity.py` `_hero_area_facts` now treats a new
  `effect` fact whose key is a hero leader key (`leaders:<hero>`) as the use, next to the existing
  `leader … purged` / `attached` triggers. Nomad's Time Warp areas are emitted on the ACTION entry
  again (the effect is its in-play marker); the round-end purge entry carries no areas. Heroes that
  purge/attach on use behave exactly as before.
- **SHOULD_FIX 2 (test).** `tests/test_activity.py::test_nomad_time_warp_obszar_i_trade_goods_na_agencie`
  now runs the real ACTION (`faction_components.play`, real registry and state: flagship system 101
  + a command-token system 102) and asserts the use entry carries
  `("p1","101","time_warp")` and `("p1","102","time_warp_token")`; the synthetic
  `leader_states=purged` / `leaders:nomadhero:time_warp` fake is gone.
- **NIT 1.** `letnev.py`: `_pax_hero_ready` removed; both the official and PAX round-end hooks use
  the single `_hero_in_play` helper.
- **NIT 2 — follow-up (not small).** With the effect fact at use and `leader … purged` at round end,
  `keyMoments.ts` (`playerMoments`) emits a second hero KeyMoment for Nomad/Letnev at the round end.
  `momentsForEntry` sees one entry at a time and the stage queue (`KeyMomentStage.tsx:777-786`) has no
  per-hero memory, so suppressing the duplicate needs cross-entry state + a vitest — left as a
  follow-up ticket. Frontend untouched.
- **R62.md** is recorded as an approved scope deviation (removing the two status sentences above).

QA / anti-vacuity, attempt 2:

```text
uv run pytest -q tests/factions/test_nomad.py tests/factions/test_flows_nomad.py tests/factions/test_letnev.py tests/factions/test_flows_letnev.py tests/factions/test_rulings_letnev.py tests/test_pax_leaders_a.py tests/test_activity.py tests/test_leaders.py
=> 285 passed in 25.74s

uv run pytest -q tests/test_activity.py tests/test_pax_leaders_a.py tests/test_pax_literal_guard.py
=> 170 passed in 15.02s

uv run ruff check src/core/activity.py src/core/hooks/factions/nomad.py src/core/hooks/factions/letnev.py tests/test_activity.py tests/factions/test_nomad.py tests/factions/test_flows_nomad.py tests/factions/test_letnev.py tests/test_pax_leaders_a.py tests/test_pax_literal_guard.py
=> All checks passed!

uv run mypy src/core/activity.py src/core/hooks/factions/nomad.py src/core/hooks/factions/letnev.py
=> Success: no issues found in 3 source files

uv run python -m src.audit
=> Wynik: OK (same warnings or clean)
```

Frontend QA skipped: no frontend file changed (NIT 2 is the follow-up above).

Anti-vacuity: disabled the new `_hero_area_facts` clause (`f.type == "effect"` -> `"never"`) and
`test_nomad_time_warp_obszar_i_trade_goods_na_agencie` failed at
`tests/test_activity.py:1421: AssertionError: assert set() == {('p1','101','time_warp'), …}`;
restored, it passes.

### Follow-up — rulings guard + bounty investigation

- `tests/rulings_general/test_rulings_leaders.py` guard fixed (test-only, approved): a hero with
  `usage_cost(...) is None` and an ACTION is accepted only when `leaders._deferred_purge(registry,
  id)` holds — i.e. the card text defers the purge to the end of the round AND the round-end hook
  declares `purges_leader`. `ATTACH THIS CARD` (Titans) is unchanged; every other hero still must
  have no ACTION. `nomadhero` did not trip it only because the loop failed on `letnevhero` first
  (registry order) — both report `cost=None, deferred=True`; the same condition covers both.

```text
uv run pytest -q tests/rulings_general/test_rulings_leaders.py tests/factions/test_letnev.py tests/factions/test_nomad.py
=> 95 passed in 4.37s

uv run ruff check tests/rulings_general/test_rulings_leaders.py
=> All checks passed!

uv run mypy tests/rulings_general/test_rulings_leaders.py
=> Success: no issues found in 1 source file
```

- **`test_set_player_hand_endpoint_populates_hand` / "Unknown action card: bounty" — cause: the
  uncommitted T-0307 change.** `bounty` exists only as an `alias` in `assets/data/action_cards/acd2.json`
  (source `action_deck_2`, not in `enabled_sources.json`), so `action_cards.playability` rejects it;
  `git log -S bounty` shows only the original hand-endpoint test commit (0b104e9d) and asset syncs,
  and `05355a21..HEAD` touched no settle/playability file. T-0307 adds `PHASE/START` to
  `reaction_pause.PAUSE_POINTS`, so the hand-set settle now opens the strategy-phase pause and
  `auto_passers` validates the new hand; a runtime probe with those two T-0307 entries removed
  returns 200, confirming the cause. (Test also predates the card leaving the enabled catalogue.)
