"""Parity checks (action catalog vs HTTP) for the invasion actions the fuzzer rarely reaches.

Five kinds live in ``src.engine.legal_tactical`` but almost never show up in a random all-bot
game, so ``tests/engine/test_actions_parity.NOT_YET_COVERED`` lists them as fuzz-only:

* ``invasion_begin`` - opening the invasion step of a tactical action,
* ``invasion_defense_fire`` / ``invasion_defense_pass`` - the defender's Space Cannon Defense,
* ``invasion_defense_assign`` - the attacker covering the hits that defense produced,
* ``invasion_custodians`` - removing the Custodians token before Commit Ground Forces.

Each test builds the situation on a REAL ``BotTable`` map (one of its systems, so the grid and
the registry are the ones the server uses), asks the generator for the action
(``legal_actions(observe(state, ctx, player))``), asserts the kind is offered and then runs
``table.check``: the catalog applies it to a copy and the request goes through the real route;
any difference between the two resulting states is a failure.
"""

from __future__ import annotations

import pytest

from src.core import custodians, invasion, planet_stats
from src.core.game_state import GameState, InvasionPhase, Phase, SystemState, TacticalStep
from src.core.registry import StaticDataRegistry
from src.engine import actions_tactical as tac
from src.engine.actions import Action
from src.engine.legal import legal_actions
from src.engine.observation import observe
from tests.engine.driver import BotTable
from tests.engine.test_passive_games import FOUR

# The scenario is laid out in God-Mode style below, so the seats are fixed here. The active
# player at the start of the action phase is NOT p1 any more (the speaker is drawn from the
# game seed), which is why ``_table`` only checks the phase, not the active seat.
ATTACKER = "p1"
DEFENDER = "p2"

# The default test map: 304 is the second seat's home system (two planets, tiles in the registry).
SYSTEM = "304"
PLANET = "arcprime"

# Mecatol Rex sits in the centre of every map; the state entry appears on first use.
MECATOL = "000"


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _table(registry: StaticDataRegistry) -> BotTable:
    """A real game started through HTTP, stopped at the beginning of the action phase."""
    table = BotTable(registry, FOUR)
    table.run(
        until_round=9,
        stop=lambda s: s.phase is Phase.ACTION and s.tactical_step is None,
    )
    assert table.state.phase is Phase.ACTION, f"stalled in phase {table.state.phase}"
    return table


def _candidates(table: BotTable, player_id: str) -> list[Action]:
    ctx = table.ctx()
    return legal_actions(observe(table.state, ctx, player_id), ctx)


def _candidate(table: BotTable, player_id: str, kind: str) -> Action:
    """The offered action of ``kind``; fails loudly with the kinds that WERE offered."""
    candidates = _candidates(table, player_id)
    found = [a for a in candidates if a.kind == kind]
    assert found, f"{kind} not offered to {player_id}: {sorted({a.kind for a in candidates})}"
    return found[0]


def _invasion_setup(
    table: BotTable,
    *,
    position: str = SYSTEM,
    planet: str | None = PLANET,
    ground_forces: dict[str, int] | None = None,
    defenders: dict[str, int] | None = None,
) -> GameState:
    """Attacker's ground forces in orbit of ``position``, a defender stack on ``planet``.

    The rest of the game is the one ``table`` is already in: only the tactical action and the
    system contents are laid out (as God-Mode would), the map/grid stay the real ones.
    """
    state = table.state.clone()
    state.phase = Phase.ACTION
    state.active_player_id = ATTACKER
    state.active_system = position
    state.tactical_step = TacticalStep.INVASION
    state.invasion = None
    state.invasion_resolved = False
    state.active_combat = None
    state.exploration = None
    state.pending_window = None
    state.pending_offers = []
    system = state.systems.get(position)
    if system is None:
        # Systems are materialised lazily: the centre (Mecatol Rex) is only in the grid.
        system = SystemState(
            position=position, system_id=table.ctx().grid.system_id_at(position)
        )
        state.systems[position] = system
    system.space_units.setdefault(ATTACKER, {}).update(ground_forces or {"infantry": 3})
    if planet is not None and defenders:
        system.planet_units.setdefault(planet, {})[DEFENDER] = dict(defenders)
    return state


def _defense_state(table: BotTable, registry: StaticDataRegistry) -> GameState:
    """Invasion of ``SYSTEM`` already in Space Cannon Defense (defender PDS on the planet)."""
    state = _invasion_setup(table, defenders={"pds": 1, "infantry": 2})
    grid = table.ctx().grid
    state = invasion.begin_invasion(state, grid, registry)
    assert state.invasion is not None, "the invasion did not open"
    state = invasion.commit_ground_forces(state, registry, {PLANET: {"infantry": 3}})
    state = invasion.advance(state, grid, registry)
    assert state.invasion is not None
    assert state.invasion.phase is InvasionPhase.SPACE_CANNON_DEFENSE
    return state


def _pending_defense_state(table: BotTable, registry: StaticDataRegistry) -> GameState:
    """Same, but the defense has been rolled and its hits wait for the attacker (seeded search)."""
    base = _defense_state(table, registry)
    grid = table.ctx().grid
    for seed in range(1, 600):
        candidate = base.clone()
        candidate.rng_seed = seed
        try:
            fired = invasion.defense_fire(candidate, grid, registry, PLANET)
        except ValueError:
            continue
        inv = fired.invasion
        if inv is not None and inv.defense_pending.get(PLANET, 0) > 0:
            return fired
    raise AssertionError("no seed produced Space Cannon Defense hits")


def _fund_attacker(state: GameState, registry: StaticDataRegistry) -> None:
    """Hands the attacker enough ready planets to pay 6 influence (best foreign ones first)."""
    need = custodians.INFLUENCE_COST
    ready = [
        planet
        for system in state.systems.values()
        for planet, owner in system.planet_owners.items()
        if owner == ATTACKER and planet not in state.players[ATTACKER].exhausted_planets
    ]
    have = sum(planet_stats.influence_of(state, registry, p) for p in ready)
    spare = sorted(
        (
            (planet_stats.influence_of(state, registry, planet), position, planet)
            for position, system in state.systems.items()
            for planet, owner in system.planet_owners.items()
            if owner != ATTACKER
        ),
        key=lambda row: (-row[0], row[1], row[2]),
    )
    for influence, position, planet in spare:
        if have >= need:
            break
        state.systems[position].planet_owners[planet] = ATTACKER
        have += influence
    assert have >= need, f"no planets to pay the Custodians toll ({have}/{need} influence)"


# ---------------------------------------------------------------------------- invasion_begin


def test_invasion_begin_matches_http(registry: StaticDataRegistry) -> None:
    table = _table(registry)
    table.inject(_invasion_setup(table))

    action = _candidate(table, ATTACKER, "invasion_begin")

    assert table.check(action) == []
    after = table.state
    assert after.invasion is not None
    assert after.invasion.attacker == ATTACKER
    # Only infantry in orbit: nothing bombards, so the invasion starts at Commit Ground Forces.
    assert after.invasion.phase is InvasionPhase.COMMIT


# ------------------------------------------------------------------- Bombardment (coexistence)


def test_neutral_bombardment_hits_are_assigned_by_the_speaker(
    registry: StaticDataRegistry,
) -> None:
    """Neutral ground forces cannot decide: the SPEAKER assigns their bombardment hits.

    The generator offered nothing for anybody (the attacker is not the neutral's decider) and the
    game stalled (fuzz siege seed 1913). The action names the hit group (``target="neutral"``) and
    the HTTP body sends it as ``faction``, like Space Cannon (T-0028 pattern).
    """
    table = _table(registry)
    state = _invasion_setup(table, defenders=None)
    system = state.systems[SYSTEM]
    system.space_units.setdefault(ATTACKER, {})["dreadnought"] = 1
    system.planet_units[PLANET] = {"neutral": {"infantry": 2}}
    state = invasion.begin_invasion(state, table.ctx().grid, registry)
    assert state.invasion is not None
    assert state.invasion.phase is InvasionPhase.BOMBARDMENT
    table.inject(state)

    table.check(_candidate(table, ATTACKER, "invasion_bombard"))
    speaker = table.state.speaker_id
    assert speaker is not None and speaker != ATTACKER
    # The dice may have missed: give the neutral stack one pending hit (the assignment is what
    # this test checks, not the roll).
    inv = table.state.invasion
    assert inv is not None
    entry = next(e for e in reversed(inv.log) if e.get("phase") == "BOMBARDMENT")
    if not inv.bombard_pending:
        state = table.state.clone()
        state_inv = state.invasion
        assert state_inv is not None
        state_inv.bombard_pending = {str(entry.get("key", PLANET)): 1}
        table.inject(state)

    assign = _candidate(table, speaker, "invasion_bombard_assign")

    assert isinstance(assign, tac.InvasionBombardAssign)
    assert assign.target == "neutral"
    assert table.check(assign) == []
    units = table.state.systems[SYSTEM].planet_units[PLANET]["neutral"]
    assert units.get("infantry") == 1  # the one hit destroyed one infantry


def test_invasion_bombard_target_matches_http(registry: StaticDataRegistry) -> None:
    """Several defenders on one planet: every assignment names whose units it hits
    (R_coexistence 11), and the request carries that player."""
    table = _table(registry)
    state = _invasion_setup(table, defenders={"infantry": 1})
    system = state.systems[SYSTEM]
    system.space_units.setdefault(ATTACKER, {})["dreadnought"] = 1
    system.planet_units.setdefault(PLANET, {})["p3"] = {"infantry": 1}
    state = invasion.begin_invasion(state, table.ctx().grid, registry)
    assert state.invasion is not None
    assert state.invasion.phase is InvasionPhase.BOMBARDMENT
    table.inject(state)

    action = _candidate(table, ATTACKER, "invasion_bombard")

    assert isinstance(action, tac.InvasionBombard)
    assert action.assignments[0][1] == PLANET
    assert action.assignments[0][3] in {DEFENDER, "p3"}
    assert table.check(action) == []
    after = table.state
    assert after.invasion is not None
    bombarded = [entry for entry in after.invasion.log if entry.get("phase") == "BOMBARDMENT"]
    assert bombarded and bombarded[0]["defender"] == action.assignments[0][3]


# ------------------------------------------------------------------- Space Cannon Defense


def test_invasion_defense_fire_matches_http(registry: StaticDataRegistry) -> None:
    table = _table(registry)
    table.inject(_defense_state(table, registry))

    action = _candidate(table, DEFENDER, "invasion_defense_fire")

    assert table.check(action) == []
    after = table.state
    assert after.invasion is not None
    assert any(entry["phase"] == "DEFENSE" for entry in after.invasion.log)


def test_invasion_defense_pass_matches_http(registry: StaticDataRegistry) -> None:
    table = _table(registry)
    table.inject(_defense_state(table, registry))

    action = _candidate(table, DEFENDER, "invasion_defense_pass")

    assert table.check(action) == []
    after = table.state
    assert after.invasion is not None
    assert PLANET in after.invasion.defense_resolved


def test_invasion_defense_assign_matches_http(registry: StaticDataRegistry) -> None:
    table = _table(registry)
    table.inject(_pending_defense_state(table, registry))

    action = _candidate(table, ATTACKER, "invasion_defense_assign")

    assert table.check(action) == []
    after = table.state
    assert after.invasion is not None
    assert PLANET not in after.invasion.defense_pending
    fired = [e for e in after.invasion.log if e["phase"] == "DEFENSE" and e["planet"] == PLANET]
    assert fired and fired[-1]["losses"], "the defense hits killed nothing"


# ------------------------------------------------------------------------ Custodians token


def test_invasion_custodians_matches_http(registry: StaticDataRegistry) -> None:
    """Mecatol Rex in orbit: 6 influence buys the token before the commit (RULES.md 52)."""
    table = _table(registry)
    state = _invasion_setup(table, position=MECATOL, planet=None, ground_forces={"infantry": 2})
    _fund_attacker(state, registry)
    grid = table.ctx().grid
    state = invasion.begin_invasion(state, grid, registry)
    assert state.invasion is not None
    assert state.invasion.phase is InvasionPhase.COMMIT
    assert invasion.custodians_block_reason(state, registry) is None
    table.inject(state)

    action = _candidate(table, ATTACKER, "invasion_custodians")

    assert table.check(action) == []
    after = table.state
    assert after.custodians_removed
    assert after.invasion is not None
    assert after.invasion.custodians_claimed
