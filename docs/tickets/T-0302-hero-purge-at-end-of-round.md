---
id: T-0302
title: Heroes that say "at the end of that game round, purge this card" stay in play until then
status: open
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
