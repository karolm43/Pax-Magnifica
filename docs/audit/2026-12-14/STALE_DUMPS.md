# Stale fuzz dumps replayed on today's code (T-0504)

Date: 2026-12-14. Replayed with `uv run python -m tests.engine.fuzz --replay-file <dump>` on `cf077dcd` (engine code
unchanged through `c253415a`; the later commits are rules docs and lore only). One game at a time, CPU alone.

Result: **7 of 14 pass** (original cause fixed, archived to `fuzz_reports/archive/stale_2026-12-09/`), **7 still fail**
- but none of them with its original cause. Every still-failing dump now gets further and dies on a newer problem:
4 on one regression from T-0448, 2 on an illegal-probe mismatch, 1 on a space-cannon continuation assert.

| Dump | Original cause (2026-12-09) | Replay on cf077dcd | Still failing? |
|---|---|---|---|
| official/agenda seed 53 | stall r4 ACTION, `COMBAT_ASSIGN_HITS` queue p4,p3 | `KeyError: 'neutral'` r8, AFB (p4 Naalu) | yes - R1 |
| official/cards seed 12 | stall r7 ACTION, `COMBAT_ASSIGN_HITS` queue p3 | `KeyError: 'neutral'` r4, AFB (p3 Saar) | yes - R1 |
| official/cards seed 40 | stall r1 ACTION, `COMBAT_ASSIGN_HITS` | finished | no (archived) |
| official/cards seed 5 | stall r8 ACTION, `COMBAT_ASSIGN_HITS` | finished | no (archived) |
| official/mixed seed 65 | stall r7 AGENDA, `REACTION` after `agenda.outcome_resolved` | illegal-probe mismatch r1 (`held_release`) | yes - R2 |
| official/random seed 15 | `active player 'p3' is not a player` | finished | no (archived) |
| official/random seed 8 | stall r5 ACTION, `COMBAT_ASSIGN_HITS` | finished | no (archived) |
| official/siege seed 13 | stall r1 ACTION, `SPACE_CANNON` | `KeyError: 'neutral'` r6, AFB (p4 Cabal) | yes - R1 |
| pax/agenda seed 32 | stall r8 AGENDA, step COUNTED | finished | no (archived) |
| pax/agenda seed 4 | stall r4 STRATEGY (bombard rejections) | finished | no (archived) |
| pax/agenda seed 60 | `p1.commodities 3 > value 2` | `KeyError: 'neutral'` r4, AFB (p5 Jol-Nar) | yes - R1 |
| pax/combat seed 45 | `p3 command tokens 14 != 16 at start` | `AssertionError` `space_cannon.py:1276` r8 | yes - R3 |
| pax/mixed seed 16 | `p5.commodities 5 > value 3` | illegal-probe mismatch r1 (`held_release`) | yes - R2 |
| pax/random seed 78 | `p1.commodities 3 > value 2` | finished | no (archived) |

Replay command for any row: `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/<set>/fuzz_<scenario>_seed<N>.json`.

## Still failing (for the director)

### R1 - `KeyError: 'neutral'` in AFB: regression from T-0448 (4 dumps, also reachable in real games)

Traceback (identical in all four):
`engine/actions.py:531 apply_action` -> `engine/actions_tactical.py:430` -> `core/battle.py:916 resolve_afb` ->
`core/hooks/factions/firmament.py:742 assail_modifier` -> `:728 assail` -> `:388 puppeted` -> `state.players['neutral']`.

- `resolve_afb` (`core/battle.py:913-917`) calls `firmament.note_assail(..., firmament.assail_modifier(state, pid,
  opponent_id, ...))` for every rolling side, including neutral units. `assail()` -> `puppeted(state, 'neutral', ASSAIL)`
  reads `state.players['neutral'].faction` and raises, because the neutral side is not a player.
- Introduced by T-0448 (`1b92ad47`, 2026-12-13: official Assail +1 in the Activity feed). Before it, Assail was only
  reached through `rules_hooks`, which asks the hooks of real players of that faction; T-0448 added this direct call
  (its reviewer flagged "`assail_modifier` bypasses `rules_hooks`" as a nit).
- Rules point (user, 2026-12-14): Assail is "+1 to your combat and unit ability rolls against the puppeted player". A
  plot's owner and its puppeted player are always real players chosen with control tokens - the neutral side can be
  neither. Assail should not be evaluated at all when either the roller or the opponent is neutral (or any id not in
  `state.players`); today the code even asks whether the neutral side is Obsidian.
- Fix direction: `assail_modifier` / `note_assail` return 0 / skip when roller or opponent is not in `state.players`, or
  route the call back through `rules_hooks`; check the other T-0448 call sites (`battle_units.py`, `space_cannon.py`,
  `invasion_bombard.py`, `combat_bombardment.py`, `action_cards_economy.py`) for the same pattern. Test: AFB (and a
  combat round) between a player and neutral units with Obsidian / Firmament in the game, neutral rolling and being
  rolled against.
- The original causes of these four dumps (assign-hits / space-cannon stalls, PAX commodity cap) no longer reproduce:
  each game now gets past that point.

### R2 - illegal-probe mismatch: a `held_release` probe changes `reaction_prefs.responded` (2 dumps)

`official/mixed seed 65` and `pax/mixed seed 16`, round 1 ACTION, 18 steps in, during the start-of-turn reaction pause
(every player "may react: At the start of the turn"):
`mismatch: held_release: fields differ ['players'] :: players.p1.private.reaction_prefs.responded: False != True`
(`illegal probes: {'rejected_422': 1, 'mutation_wrong': 1}`). The fuzzer's illegal-probe check sent a `held_release`
that should leave the state unchanged, but `p1`'s `reaction_prefs.responded` flipped. Candidates to check: the 200
`released: false` answers of T-0449 / T-0485 (stale or early releases) and the start-of-turn pause of T-0398. Not a
stall of the game itself, but a no-op route that mutates state.

### R3 - `AssertionError` in the space-cannon assign continuation (1 dump)

`pax/combat seed 45`, round 8 ACTION, p3 (Jol-Nar) deciding whether to use an ability:
`core/destruction.py:421 resume` -> `core/space_cannon.py:1222 _assign_continuation` -> `:1277 _finish_assign` ->
`assert state.pending_window is not None` (`space_cannon.py:1276`). A destruction continuation resumes the
space-cannon assignment after its window is already gone.

## Gate

`docs/audit/GATE.md` regenerated after the archive move: row D now lists only the 7 dumps above.
