"""Eksploracja, fragmenty reliktów, żetony frontier, attach i purge — rulingi
``C_exploration_cards.md``, ``R_exploration.md``, ``R_relics.md``, ``R_frontier_tokens.md``,
``R_attach.md`` i ``R_purge.md`` punkt po punkcie.

Część punktów sprawdzają istniejące testy (``tests/test_exploration.py``, ``test_relic_forge.py``,
``test_frontier_cards.py`` …) oznaczone ``@ruling``; tu są brakujące. Statusy bez testu:
``tests/rulings_status.json``.
"""

from __future__ import annotations

import pytest

from src.api.demo_map import build_demo_grid
from src.core import (
    control,
    economy,
    expeditions,
    exploration,
    fracture,
    game_setup,
    ion_storm,
    planet_stats,
    production,
    relic_forge,
    relics,
    retreat,
    rules_hooks,
    transaction,
    visibility,
)
from src.core.components import ComponentCategory, ExplorationDef
from src.core.game_state import (
    ExplorationState,
    ExploreCurrent,
    GameState,
    SystemState,
)
from src.core.hex_grid import Hex, HexGrid
from src.core.registry import StaticDataRegistry
from src.core.transaction import TransactionSide
from tests.rulings import ruling
from tests.test_exploration import _CULT, _IND, _card_id, _settled, _state, _with_card
from tests.test_exploration import registry as registry  # noqa: F401 - fixture modułu


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(registry)


@ruling("C_exploration_cards/ion-storm/5")
def test_ion_storm_in_an_entropic_scar_discards_the_token(registry: StaticDataRegistry) -> None:
    base = _state()
    base.systems["000"].system_id = "116"  # Lemox - an entropic scar
    state = _with_card(base, registry, "Ion Storm", planet="lemox")
    done = exploration.resolve(state, registry, "place", "BETA")
    assert done.systems["000"].ion_storm is None
    assert _card_id(registry, "Ion Storm") in done.decks.common_play_area


# ============================================================================ commodities


@ruling(
    "C_exploration_cards/functioning-base/1", "C_exploration_cards/local-fabricators/1"
)
@pytest.mark.parametrize("name", ["Functioning Base", "Local Fabricators"])
def test_gain_commodity_is_blocked_at_the_commodity_value(
    registry: StaticDataRegistry, name: str
) -> None:
    state = _with_card(_state(), registry, name, _IND)
    player = state.players["p1"]
    player.commodity_value, player.commodities = 2, 2
    options = {o.id: o for o in exploration.options_for(state, registry)}
    assert not options["gain"].enabled
    player.commodities = 1
    done = exploration.resolve(state, registry, "gain")
    assert done.players["p1"].commodities == 2


# ============================================================================ fragmenty


@ruling(
    "C_exploration_cards/cultural-relic-fragment/1",
    "C_exploration_cards/hazardous-relic-fragment/1",
    "C_exploration_cards/industrial-relic-fragment/1",
)
@pytest.mark.parametrize("prefix", ["crf", "hrf", "irf"])
def test_each_fragment_type_purges_with_an_empty_relic_deck(
    registry: StaticDataRegistry, prefix: str
) -> None:
    from tests.test_relic_forge import _with_fragments

    fragments = [f"{prefix}{n}" for n in (1, 2, 3)]
    state = _with_fragments(registry, fragments)
    relics.ensure_relic_deck(state, registry)
    state.decks.relic_deck, state.decks.relic_discard = [], []
    done = relic_forge.forge(state, registry, "p1", fragments)
    assert done.players["p1"].relic_fragments == [] and done.players["p1"].relics == []
    assert set(fragments) <= set(done.decks.purged)


@ruling("R_relics/rules-reference/2.1")
def test_dead_world_with_an_empty_relic_deck_has_no_effect(registry: StaticDataRegistry) -> None:
    from tests.test_frontier_cards import _state as frontier_state

    state = frontier_state(registry, "dw")
    relics.ensure_relic_deck(state, registry)
    state.decks.relic_deck, state.decks.relic_discard = [], []
    done = exploration.resolve(state, registry, "draw")
    assert done.players["p1"].relics == []
    assert "dw" in done.decks.exploration_discard["frontier"]


@ruling("R_exploration/rules-reference/9.2", "R_relics/rules-reference/1.1")
def test_relic_fragments_change_hands_in_a_transaction(registry: StaticDataRegistry) -> None:
    from tests.test_relics import _state as relic_state

    state = relic_state(registry, [])
    state.players["p1"].relic_fragments = ["crf1"]
    grid = build_demo_grid(registry)
    done = transaction.resolve_transaction(
        state, grid, "p2", TransactionSide(relic_fragments=("crf1",)), TransactionSide()
    )
    assert done.players["p2"].relic_fragments == ["crf1"]
    assert done.players["p1"].relic_fragments == []


@ruling("R_relics/rules-reference/4")
def test_relics_cannot_be_traded(registry: StaticDataRegistry) -> None:
    from tests.test_relics import _state as relic_state

    state = relic_state(registry, ["codex"])
    grid = build_demo_grid(registry)
    with pytest.raises(ValueError, match="Black Market Dealings"):
        transaction.resolve_transaction(
            state, grid, "p2", TransactionSide(relics=("codex",)), TransactionSide()
        )


# ============================================================================ karty planet


@ruling("R_capacity/rules-reference/3")
def test_dmz_ground_forces_without_capacity_open_the_capacity_check(
    registry: StaticDataRegistry,
) -> None:
    state = _with_card(_state(planets={_CULT: {"infantry": 2}}), registry, "Demilitarized Zone")
    done = exploration.resolve(state, registry, "attach")
    # Zero pojemności = jedyne legalne usunięcie: piechota wraca do rezerwy od razu (39.6 C5).
    assert "p1" not in done.systems["000"].space_units
    assert done.pending_window is None


@ruling("C_exploration_cards/freelancers/1")
def test_freelancers_cannot_place_on_a_planet_still_waiting_for_exploration(
    registry: StaticDataRegistry,
) -> None:
    state = _with_card(_state(planets={_CULT: {"infantry": 1}}), registry, "Freelancers")
    system = state.systems["000"]
    system.planet_owners = {_CULT: "p1", _IND: "p1"}
    state.players["p1"].controlled_planets = [_CULT, _IND]
    assert state.exploration is not None
    state.exploration.queue = [_IND]  # druga planeta jeszcze niezdobyta (eksploracja po kolei)
    opened = exploration.resolve(state, registry, "produce")
    zones = production.allowed_ground_zones(opened, registry, "p1", "000")
    assert _CULT in zones and _IND not in zones


@ruling("C_exploration_cards/freelancers/2", "C_exploration_cards/local-fabricators/2")
def test_empty_reinforcements_take_a_unit_from_the_board_undamaged(
    registry: StaticDataRegistry,
) -> None:
    from src.core import damage

    state = _with_card(_state(), registry, "Local Fabricators", _IND)
    state.players["p1"].commodities = 1
    far = SystemState(position="101", system_id="19")
    far.space_units = {}
    far.planet_units = {"wellon": {"p1": {"mech": 4}}}
    state.systems["101"] = far
    damage.set_damaged(far, "wellon", "p1", "mech", 4)
    options = {o.id: o for o in exploration.options_for(state, registry)}
    sources = [value for value, _label in options["mech_commodity"].params]
    assert sources == ["101|wellon"]
    done = exploration.resolve(state, registry, "mech_commodity", sources[0])
    assert done.systems["000"].planet_units[_IND]["p1"]["mech"] == 1
    assert damage.damaged_count(done.systems["000"], _IND, "p1", "mech") == 0  # nieuszkodzony
    assert done.systems["101"].planet_units["wellon"]["p1"]["mech"] == 3
    # Z systemu z własnym żetonem dowodzenia zdjąć nie wolno.
    state.systems["101"].command_tokens = ["p1"]
    options = {o.id: o for o in exploration.options_for(state, registry)}
    assert not options["mech_commodity"].enabled


# ============================================================================ frontier


@ruling("C_exploration_cards/derelict-vessel/1")
def test_derelict_vessel_with_three_scored_secrets_draws_and_shuffles_back(
    registry: StaticDataRegistry,
) -> None:
    from src.core import secret_objectives
    from tests.test_frontier_cards import _state as frontier_state

    state = frontier_state(registry, "dv1")
    state.decks.secret_objective_deck = ["a", "b"]
    state.players["p1"].scored_secrets = ["s1", "s2", "s3"]
    assert secret_objectives.secret_count(state, "p1") == 3
    option = exploration.options_for(state, registry)[0]
    assert option.enabled
    assert secret_objectives.DRAWN in {value for value, _label in option.params}
    done = exploration.resolve(state, registry, "draw", secret_objectives.DRAWN)
    assert done.players["p1"].private.secret_objectives == []
    assert sorted(done.decks.secret_objective_deck) == ["a", "b"]


# ============================================================================ Ion Storm


def _storm_grid(
    registry: StaticDataRegistry, native: bool = False
) -> tuple[GameState, HexGrid]:
    """System "a" z Ion Storm (strona ALPHA) i niesąsiadujący "b" z wormholem alpha.

    ``native=True``: kafelek "a" ma też WŁASNY wormhole alpha (wybór wormholu, ruling 3)."""
    alpha = [s.id for s in registry.systems.values() if "ALPHA" in [w.upper() for w in s.wormholes]]
    storm_tile = alpha[0] if native else "19"  # Wellon: bez wormholi
    grid = HexGrid()
    grid.place_system("a", alpha[0], wormholes=["ALPHA"], hex_override=Hex(0, 0, 0))
    grid.place_system("b", alpha[1], wormholes=["ALPHA"], hex_override=Hex(3, -3, 0))
    grid.build_edges()
    state = _state()
    state.systems = {
        "a": SystemState(position="a", system_id=storm_tile, ion_storm="ALPHA"),
        "b": SystemState(position="b", system_id=alpha[1], space_units={"p1": {"cruiser": 2}}),
    }
    return state, grid


@ruling("C_exploration_cards/ion-storm/2")
def test_ion_storm_flips_once_after_the_whole_move(registry: StaticDataRegistry) -> None:
    state, grid = _storm_grid(registry)
    ion_storm.note_move(state, grid, registry, "b", "a")
    ion_storm.note_move(state, grid, registry, "b", "a")  # dwa statki - ruch jednoczesny
    assert state.systems["a"].ion_storm == "ALPHA"  # w trakcie kroku żeton się nie obraca
    assert ion_storm.flip_used(state) == ["a"]
    assert state.systems["a"].ion_storm == "BETA"


@ruling("C_exploration_cards/ion-storm/3")
def test_player_chooses_ion_storm_or_the_systems_own_wormhole(
    registry: StaticDataRegistry,
) -> None:
    state, grid = _storm_grid(registry)
    assert ion_storm.choice_needed(state, grid, registry, "b", "a") is None  # tylko żeton
    state, grid = _storm_grid(registry, native=True)
    assert ion_storm.choice_needed(state, grid, registry, "b", "a") == "a"
    with pytest.raises(ValueError, match="choose which wormhole"):
        ion_storm.note_move(state, grid, registry, "b", "a")  # silnik nie wybiera za gracza
    ion_storm.note_move(state, grid, registry, "b", "a", use_token=False)
    assert ion_storm.flip_used(state) == [] and state.systems["a"].ion_storm == "ALPHA"
    ion_storm.note_move(state, grid, registry, "b", "a", use_token=True)
    assert ion_storm.flip_used(state) == ["a"] and state.systems["a"].ion_storm == "BETA"


@ruling("R_adjacency/rules-reference/2.1")
def test_a_system_is_never_adjacent_to_itself(registry: StaticDataRegistry) -> None:
    state, grid = _storm_grid(registry)
    assert not grid.are_adjacent("a", "a")
    assert ion_storm.uses_ion_storm(state, grid, registry, "a", "a") is None


@ruling("C_exploration_cards/ion-storm/4")
def test_moving_outside_move_or_retreat_does_not_flip_the_storm(
    registry: StaticDataRegistry,
) -> None:
    """Skilled Retreat przenosi statki ``retreat_in_place`` - bez notowania Ion Storm."""
    state, grid = _storm_grid(registry)
    state.systems["a"].space_units = {"p1": {"cruiser": 1}}
    state.systems["b"].space_units = {}
    retreat.retreat_in_place(
        state, grid, registry, "a", "p1", "b", destinations=["b"], token_pools=False
    )
    assert state.ion_storm_used == [] and state.systems["a"].ion_storm == "ALPHA"


# ============================================================================ R_exploration


@ruling("R_exploration/rules-reference/3")
def test_a_planet_can_be_explored_again_by_an_ability(registry: StaticDataRegistry) -> None:
    state = _state()
    state.systems["000"].planet_owners[_CULT] = "p1"
    state.players["p1"].controlled_planets = [_CULT]
    first = exploration.begin_exploration(state, registry, "p1", "000", [_CULT])
    if first.exploration is not None and first.exploration.current is not None:
        option = next(o for o in exploration.options_for(first, registry) if o.enabled)
        resolved = exploration.resolve(first, registry, option.id, None)
        first = resolved if resolved.exploration is None else exploration.finish(resolved)
    outcomes_before = len(first.exploration_outcomes)
    again = exploration.begin_exploration(first, registry, "p1", "000", [_CULT])
    # T-0906: the second exploration draws again - revealed, or already self-resolved.
    revealed = again.exploration is not None and again.exploration.current is not None
    assert revealed or len(again.exploration_outcomes) == outcomes_before + 1


@ruling("C_exploration_cards/mirage/1")
def test_mirage_card_holder_gains_control_and_explores_it_as_cultural(
    registry: StaticDataRegistry,
) -> None:
    state = _with_card(_state(), registry, "Mirage")
    # Keep the chained cultural card revealed (T-0906 self-resolves no-choice cards).
    state.decks.exploration_deck["cultural"] = ["mo1"]
    done = _settled(exploration.resolve(state, registry, "place"), registry)
    assert done.systems["000"].planet_owners["mirage"] == "p1"  # nikt jej nie kontrolował
    assert "mirage" in done.players["p1"].controlled_planets
    assert exploration.planet_traits(registry, "mirage") == ["cultural"]
    ex = done.exploration
    assert ex is not None and ex.current is not None  # eksploracja rusza od razu
    assert ex.current.planet == "mirage" and ex.current.deck == "cultural"
    assert _card_id(registry, "Mirage") in done.decks.purged


@ruling("R_exploration/notes/1")
def test_exploration_comes_before_after_you_gain_control_abilities(
    registry: StaticDataRegistry,
) -> None:
    """Integrated Economy (po zdobyciu planety) nie może być użyte, dopóki planeta czeka na
    eksplorację; po rozstrzygnięciu karty oferta działa."""
    from src.core import triggers
    from src.core.game_events import GameEvent, Moment

    planet = next(
        p for p in (_CULT, _IND) if (registry.planets[p].resources or 0) > 0
    )
    state = _state()
    state.players["p1"].technologies = ["ie"]
    state.systems["000"].planet_owners[planet] = "p1"
    state.players["p1"].controlled_planets = [planet]
    ctx = {"player": "p1", "planet": planet, "position": "000", "previous": None}
    triggers.fire(state, GameEvent.PLANET_CONTROL_GAINED, Moment.AFTER, subject="p1", ctx=ctx)
    offer = next(o for o in triggers.offers_for(state, "p1") if "Integrated Economy" in o.label)
    # Keep the drawn card revealed (T-0906): the ruling asserts the offer waits WHILE the
    # exploration is genuinely pending, so pin a choice card on the planet's deck top.
    from tests.test_exploration import _choice_card_id

    trait = exploration.planet_traits(registry, planet)[0]
    state.decks.exploration_deck[trait] = [_choice_card_id(registry, trait)]
    exploring = exploration.begin_exploration(state, registry, "p1", "000", [planet])
    assert exploring.exploration is not None  # the planet is waiting for / being explored
    with pytest.raises(ValueError, match="Finish exploring"):
        triggers.accept_offer(exploring, "p1", offer.id, {})
    option = next(o for o in exploration.options_for(exploring, registry) if o.enabled)
    resolved = exploration.resolve(exploring, registry, option.id, None)
    # T-0906: the last card finished the exploration itself; finish only if still open.
    explored = resolved if resolved.exploration is None else exploration.finish(resolved)
    assert explored.exploration is None
    after = triggers.accept_offer(explored, "p1", offer.id, {})
    assert after.production_grant is not None


@ruling("R_exploration/notes/3")
def test_transactions_are_allowed_while_a_card_is_revealed(registry: StaticDataRegistry) -> None:
    from tests.test_relics import _state as relic_state

    state = relic_state(registry, [])
    state.exploration = ExplorationState(
        player_id="p1", position="102",
        current=ExploreCurrent(planet="industrex", deck="industrial", card_id="ds"),
    )
    state.players["p1"].trade_goods = 2
    done = transaction.resolve_transaction(
        state, build_demo_grid(registry), "p2", TransactionSide(trade_goods=1), TransactionSide()
    )
    assert done.players["p2"].trade_goods == 1 and done.exploration is not None


@ruling("R_exploration/notes/2")
def test_revealed_exploration_card_is_public(registry: StaticDataRegistry) -> None:
    state = _with_card(_state(), registry, "Dyson Sphere")
    seen = visibility.project_strict(state, "p2")
    assert seen.exploration is not None and seen.exploration.current is not None
    assert seen.exploration.current.card_id == _card_id(registry, "Dyson Sphere")


# ============================================================================ R_frontier_tokens


@ruling("R_frontier_tokens/rules-reference/1.2", "R_frontier_tokens/rules-reference/1.3")
def test_frontier_tokens_in_planetless_anomalies_and_at_most_one(
    registry: StaticDataRegistry,
) -> None:
    anomaly = next(
        s.id for s in sorted(registry.systems.values(), key=lambda s: s.id)
        if not s.planets and s.anomalies
    )
    grid = HexGrid()
    grid.place_system("101", anomaly, anomalies=set(registry.systems[anomaly].anomalies))
    grid.build_edges()
    state = game_setup.place_frontier_tokens(_state(), grid, registry)
    assert state.systems["101"].frontier_token is True
    again = game_setup.place_frontier_tokens(state, grid, registry)
    assert again.systems["101"].frontier_token is True  # bool - nie da się położyć drugiego


# ============================================================================ R_attach


@ruling("R_attach/rules-reference/2")
def test_attachment_stays_with_the_planet_when_control_changes(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    state.systems["000"].planet_owners[_CULT] = "p1"
    state.players["p1"].controlled_planets = [_CULT]
    exploration.attach_to_planet(state, _CULT, "ds")
    control.set_planet_control(state, "000", _CULT, "p2", registry)
    assert state.planet_attachments[_CULT] == ["ds"]
    assert state.systems["000"].planet_owners[_CULT] == "p2"


@ruling("R_attach/rules-reference/2.2")
def test_purged_planet_purges_its_attachments(registry: StaticDataRegistry) -> None:
    state = _state()
    state.planet_attachments = {_CULT: ["ds", "mw"]}
    assert exploration.purge_planet_attachments(state, _CULT) == ["ds", "mw"]
    assert _CULT not in state.planet_attachments
    assert {"ds", "mw"} <= set(state.decks.purged)


@ruling("R_attach/notes/1")
def test_a_planet_has_no_attachment_limit(registry: StaticDataRegistry) -> None:
    state = _state()
    for card in ("ds", "mw", "rw", "lc"):
        exploration.attach_to_planet(state, _CULT, card)
    assert state.planet_attachments[_CULT] == ["ds", "mw", "rw", "lc"]


@ruling("R_attach/notes/2")
def test_custodians_token_is_not_an_attachment(registry: StaticDataRegistry) -> None:
    """Żeton Custodians to flaga gry (``custodians_removed``), nie karta przy planecie Mecatol."""
    from src.core import custodians

    state = _state()
    state.systems["000"] = SystemState(position="000", system_id="18")
    assert custodians.on_board(state) and custodians.is_mecatol_position(state, "000")
    assert state.planet_attachments == {}


# ============================================================================ R_purge


@ruling("R_purge/rules-reference/3")
def test_component_is_purged_even_if_partially_resolved(registry: StaticDataRegistry) -> None:
    """The Codex purge'uje się także, gdy gracz nie bierze żadnej karty (zero z „up to 3”)."""
    from tests.test_relics import _state as relic_state

    state = relic_state(registry, ["codex"])
    state.decks.action_card_deck = ["x"]
    from src.core.hooks import relics_actions

    relics_actions.codex(state, registry, "p1", {"cards": []})
    assert "codex" in state.decks.purged
    assert economy is not None


@ruling("C_exploration_cards/demilitarized-zone/1")
def test_peace_accords_may_take_a_planet_with_demilitarized_zone(
    registry: StaticDataRegistry,
) -> None:
    from src.core.hooks.factions import xxcha
    from tests.factions.test_xxcha import _planet
    from tests.factions.test_xxcha import _state as xxcha_state

    state = xxcha_state(registry)
    free = _planet(registry, "21")
    state.planet_attachments[free] = ["dmz"]
    assert ("102", free) in xxcha.peace_targets(state, "p1")
    xxcha.peace_accords(state, "p1", {"params": {"planet": f"102|{free}"}})
    assert state.systems["102"].planet_owners[free] == "p1"


# ============================================================================ R_frontier_tokens


@ruling("R_frontier_tokens/notes/3")
def test_fracture_entering_play_places_no_frontier_tokens(registry: StaticDataRegistry) -> None:
    """Żetony frontier kładzie się tylko w setupie - nie w systemach The Fracture bez planet.
    (Drugie zdanie ruling - Multiverse Shift Empyrean - wymaga frakcji Empyrean: poza testem.)"""
    from tests.test_thunders_edge import _grid as te_grid
    from tests.test_thunders_edge import _state as te_state

    grid = te_grid(registry)
    state = fracture.enter_play(te_state(registry, grid), registry, grid, "p1")
    planetless = [
        p for p in fracture.FRACTURE_POSITIONS
        if not registry.systems[state.systems[p].system_id].planets
    ]
    assert planetless, "the Fracture should contain a system without a planet"
    assert not any(state.systems[p].frontier_token for p in fracture.FRACTURE_POSITIONS)


@ruling("R_frontier_tokens/notes/4")
def test_thunders_edge_placed_in_a_frontier_system_keeps_the_token(
    registry: StaticDataRegistry,
) -> None:
    from tests.test_thunders_edge import _after_action, _claim_five, _pay
    from tests.test_thunders_edge import _grid as te_grid
    from tests.test_thunders_edge import _state as te_state

    grid = te_grid(registry)
    state = game_setup.place_frontier_tokens(te_state(registry, grid), grid, registry)
    state = _claim_five(_after_action(state), grid, registry)
    state = expeditions.perform_expedition(state, registry, grid, "p1", "tradeGoods", _pay())
    target = next(
        p for p in expeditions.thunders_edge_targets(state, registry, grid)
        if state.systems[p].frontier_token
    )
    placed = expeditions.place_thunders_edge(state, registry, grid, "p1", target)
    assert placed.systems[target].added_planets == ["thundersedge"]
    assert placed.systems[target].frontier_token is True


@ruling("R_exploration/notes/4")
def test_multiple_captured_planets_are_gained_one_at_a_time(
    registry: StaticDataRegistry,
) -> None:
    """Invasion of two uncontrolled planets: each is gained right before it is explored, in the
    order the player picks - the second one is not controlled while the first is explored."""
    from src.core import invasion as invasion_mod
    from src.core import rules_hooks
    from src.core.game_state import InvasionPhase, InvasionState

    rules_hooks.bind_registry(registry)
    state = _state(planets={_CULT: {"infantry": 1}, _IND: {"infantry": 1}})
    state.invasion = InvasionState(
        position="000", attacker="p1", phase=InvasionPhase.ESTABLISH,
        committed={_CULT: {"infantry": 1}, _IND: {"infantry": 1}},
    )
    invasion_mod._establish_control(state, registry)
    ex = state.exploration
    assert ex is not None and set(ex.pending_gain) == {_CULT, _IND}
    assert not state.systems["000"].planet_owners  # nothing gained yet
    state = exploration.draw(state, registry, _IND)  # the player starts with the 2nd planet
    owners = state.systems["000"].planet_owners
    assert owners.get(_IND) == "p1" and _CULT not in owners
    assert _IND in state.players["p1"].exhausted_planets
    option = next(o for o in exploration.options_for(state, registry) if o.enabled)
    param = option.params[0][0] if option.params else None
    state = exploration.resolve(state, registry, option.id, param)
    # The step that ends the first exploration gains and explores the second planet.
    assert _settled(state, registry).systems["000"].planet_owners.get(_CULT) == "p1"


# ================================================================ sweep attribution (T-0358)


def test_exploration_sections_map_to_explore_components(registry: StaticDataRegistry) -> None:
    """The sweep sees ``C_exploration_cards`` tests as naming ``explores:`` components."""
    from src.audit.compliance_sweep import _named_by, _ruling_prefixes
    from tests.rulings import section_components

    sections = section_components(registry, "C_exploration_cards")
    assert "explores:aw1" in sections["abandoned-warehouses"]
    prefixes = _ruling_prefixes(registry)
    assert "C_exploration_cards/abandoned-warehouses" in prefixes["explores:aw1"]
    assert _named_by(
        prefixes["explores:aw1"],
        frozenset({"C_exploration_cards/abandoned-warehouses/1"}),
    )
    # Codex variants are different cards (Ω vs ΩΩ texts differ; Ω is superseded by ΩΩ):
    # a variant's marks never credit the other variant, in either direction (T-0358 attempt 2).
    assert _named_by(
        frozenset({"C_technology/magen-defense-grid-omega-omega"}),
        frozenset({"C_technology/magen-defense-grid-omega-omega/6.1"}),
    )
    assert not _named_by(
        frozenset({"C_technology/magen-defense-grid-omega"}),
        frozenset({"C_technology/magen-defense-grid-omega-omega/6.1"}),
    )
    assert not _named_by(
        frozenset({"C_technology/magen-defense-grid-omega-omega"}),
        frozenset({"C_technology/magen-defense-grid-omega/6.1"}),
    )


# ================================================================ archetype card texts (T-0359)
#
# The tirules sections of these archetypes (``C_exploration_cards.md``: Core Mine, Keleres
# Ship, Lazax Survivors, Major/Minor Entropic Field, Mercenary Outfit, Merchant Station and
# the Dyson Sphere / Mining World / Rich World / Paradise World attachments) are empty
# headings: no ruling point ID exists to cite, and the coverage guard rejects invented IDs.
# So these tests carry no ``@ruling`` mark; each asserts every clause of the card's asset
# text (``assets/data/explores/*.json``) for every catalog copy of the archetype.
#
# Sweep attribution (T-0428): the empty tirules sections give the compliance sweep no
# ruling ID to credit, so each archetype test names the explore ids it proves here -
# an explicit mapping, never a fuzzy name match. One test of an archetype covers every
# catalog copy of the card. ``test_dead_world_with_an_empty_relic_deck_has_no_effect``
# above is listed too: it resolves the Dead World itself (empty relic deck branch).
ARCHETYPE_COVERS: dict[str, tuple[str, ...]] = {
    "test_core_mine_gains_a_trade_good_for_a_mech_or_a_removed_infantry": (
        "explores:cm1",
        "explores:cm2",
        "explores:cm3",
    ),
    "test_mercenary_outfit_may_place_one_infantry_from_reinforcements": (
        "explores:mo1",
        "explores:mo2",
        "explores:mo3",
    ),
    "test_keleres_ship_gains_two_command_tokens_in_the_chosen_pool": (
        "explores:kel1",
        "explores:kel2",
    ),
    "test_major_and_minor_entropic_field_gain_a_token_and_trade_goods": (
        "explores:majent",
        "explores:minent",
    ),
    "test_merchant_station_replenishes_or_converts_commodities": (
        "explores:ms1",
        "explores:ms2",
    ),
    "test_world_attachments_raise_the_planet_values_by_their_text": (
        "explores:ds",
        "explores:mw",
        "explores:rw",
        "explores:pw",
    ),
    "test_lazax_survivors_attachment_raises_resources_and_influence": ("explores:ls",),
    "test_dead_world_with_an_empty_relic_deck_has_no_effect": ("explores:dw",),
}


def _revealed(
    state: GameState, registry: StaticDataRegistry, card_id: str, planet: str = _CULT
) -> GameState:
    """State with catalog copy ``card_id`` already revealed (deck seeded, card drawn)."""
    card = registry.catalog.get(ComponentCategory.EXPLORATION, card_id)
    assert isinstance(card, ExplorationDef)
    deck = (card.type or "").lower()
    out = state.clone()
    exploration.seed_deck(out, registry, deck)
    out.decks.exploration_deck[deck].remove(card_id)
    out.exploration = ExplorationState(
        player_id="p1",
        position="000",
        current=ExploreCurrent(planet=planet, deck=deck, card_id=card_id),
    )
    return out


@pytest.mark.parametrize("card_id", ["cm1", "cm2", "cm3"])
def test_core_mine_gains_a_trade_good_for_a_mech_or_a_removed_infantry(
    registry: StaticDataRegistry, card_id: str
) -> None:
    """Core Mine: "If you have at least 1 mech on this planet, or if you remove 1 infantry
    from this planet, gain 1 trade good." (every copy)"""
    armed = _revealed(_state(planets={_CULT: {"mech": 1}}), registry, card_id)
    options = {o.id: o for o in exploration.options_for(armed, registry)}
    assert options["mech"].enabled and not options["infantry"].enabled  # no infantry to remove
    done = exploration.resolve(armed, registry, "mech")
    assert done.players["p1"].trade_goods == 1
    assert done.systems["000"].planet_units[_CULT]["p1"]["mech"] == 1  # the mech stays
    assert done.exploration_outcomes[-1]["fate"] == "discarded"  # T-0906: self-finished
    assert card_id in done.decks.exploration_discard["hazardous"]

    grunts = _revealed(_state(planets={_CULT: {"infantry": 2}}), registry, card_id)
    options = {o.id: o for o in exploration.options_for(grunts, registry)}
    assert options["infantry"].enabled and not options["mech"].enabled
    paid = exploration.resolve(grunts, registry, "infantry")
    assert paid.players["p1"].trade_goods == 1
    assert paid.systems["000"].planet_units[_CULT]["p1"]["infantry"] == 1  # one was removed

    bare = _revealed(_state(), registry, card_id)  # neither clause's precondition holds
    options = {o.id: o for o in exploration.options_for(bare, registry)}
    assert not options["mech"].enabled and not options["infantry"].enabled
    declined = exploration.resolve(bare, registry, "skip")
    assert declined.players["p1"].trade_goods == 0
    assert card_id in declined.decks.exploration_discard["hazardous"]


@pytest.mark.parametrize("card_id", ["mo1", "mo2", "mo3"])
def test_mercenary_outfit_may_place_one_infantry_from_reinforcements(
    registry: StaticDataRegistry, card_id: str
) -> None:
    """Mercenary Outfit: "You may place 1 infantry from your reinforcements on this planet."
    (every copy; "may" - declining places nothing)"""
    state = _revealed(_state(planets={_CULT: {"infantry": 1}}), registry, card_id)
    option_ids = [o.id for o in exploration.options_for(state, registry)]
    assert option_ids == ["place_infantry", "skip"]
    done = exploration.resolve(state, registry, "place_infantry")
    assert done.systems["000"].planet_units[_CULT]["p1"]["infantry"] == 2
    assert done.exploration_outcomes[-1]["fate"] == "discarded"  # T-0906: self-finished
    assert card_id in done.decks.exploration_discard["cultural"]

    declined = exploration.resolve(state, registry, "skip")
    assert declined.systems["000"].planet_units[_CULT]["p1"]["infantry"] == 1
    assert card_id in declined.decks.exploration_discard["cultural"]


@pytest.mark.parametrize("card_id", ["kel1", "kel2"])
def test_keleres_ship_gains_two_command_tokens_in_the_chosen_pool(
    registry: StaticDataRegistry, card_id: str
) -> None:
    """Keleres Ship: "Gain 2 command tokens." (every copy; the pool is the player's choice,
    limited by reinforcements)"""
    state = _revealed(_state(), registry, card_id, planet="")
    state.players["p1"].cc_reinf = 8
    options = {o.id: o for o in exploration.options_for(state, registry)}
    assert [value for value, _label in options["take"].params] == [
        "tactical",
        "fleet",
        "strategic",
    ]
    with pytest.raises(ValueError, match="Choose a value"):
        exploration.resolve(state, registry, "take")
    done = exploration.resolve(state, registry, "take", "fleet")
    player = done.players["p1"]
    assert (player.fleet_cc, player.cc_reinf, player.trade_goods) == (5, 6, 0)
    assert done.exploration_outcomes[-1]["fate"] == "discarded"  # T-0906: self-finished
    assert card_id in done.decks.exploration_discard["frontier"]

    short = _revealed(_state(), registry, card_id, planet="")
    short.players["p1"].cc_reinf = 1  # only one token left to gain
    done = exploration.resolve(short, registry, "take", "strategic")
    player = done.players["p1"]
    assert (player.strategic_cc, player.cc_reinf) == (3, 0)


@pytest.mark.parametrize(("card_id", "trade_goods"), [("majent", 3), ("minent", 1)])
def test_major_and_minor_entropic_field_gain_a_token_and_trade_goods(
    registry: StaticDataRegistry, card_id: str, trade_goods: int
) -> None:
    """Major Entropic Field: "Gain 1 command token and 3 trade goods." Minor Entropic
    Field: "Gain 1 command token and 1 trade good." A token with no reinforcement behind
    it is skipped, but the trade goods are still gained."""
    state = _revealed(_state(), registry, card_id, planet="")
    state.players["p1"].cc_reinf = 8
    with pytest.raises(ValueError, match="Choose a value"):
        exploration.resolve(state, registry, "take")
    done = exploration.resolve(state, registry, "take", "strategic")
    player = done.players["p1"]
    assert (player.strategic_cc, player.cc_reinf) == (3, 7)
    assert player.trade_goods == trade_goods
    assert card_id in done.decks.exploration_discard["frontier"]

    empty = _revealed(_state(), registry, card_id, planet="")
    empty.players["p1"].cc_reinf = 0
    player = empty.players["p1"]
    pools = (player.tactical_cc, player.fleet_cc, player.strategic_cc)
    options = {o.id: o for o in exploration.options_for(empty, registry)}
    assert options["take"].enabled  # the card still resolves, not a dead end
    done = exploration.resolve(empty, registry, "take")
    after = done.players["p1"]
    assert (after.tactical_cc, after.fleet_cc, after.strategic_cc) == pools
    assert after.trade_goods == trade_goods


@pytest.mark.parametrize("card_id", ["ms1", "ms2"])
def test_merchant_station_replenishes_or_converts_commodities(
    registry: StaticDataRegistry, card_id: str
) -> None:
    """Merchant Station: "You may replenish your commodities, or you may convert your
    commodities to trade goods." (every copy; each choice only when it does something)"""
    state = _revealed(_state(), registry, card_id, planet="")
    state.players["p1"].commodity_value, state.players["p1"].commodities = 3, 1
    state.players["p1"].trade_goods = 1
    options = {o.id: o for o in exploration.options_for(state, registry)}
    assert options["replenish"].enabled and options["convert"].enabled

    replenished = exploration.resolve(state, registry, "replenish")
    assert replenished.players["p1"].commodities == 3  # filled to the commodity value
    assert replenished.players["p1"].trade_goods == 1

    converted = exploration.resolve(state, registry, "convert")
    assert converted.players["p1"].commodities == 0  # all commodities converted
    assert converted.players["p1"].trade_goods == 2
    assert converted.exploration_outcomes[-1]["fate"] == "discarded"
    assert card_id in converted.decks.exploration_discard["frontier"]

    full = _revealed(_state(), registry, card_id, planet="")
    full.players["p1"].commodity_value, full.players["p1"].commodities = 3, 3
    options = {o.id: o for o in exploration.options_for(full, registry)}
    assert not options["replenish"].enabled  # nothing to replenish

    empty = _revealed(_state(), registry, card_id, planet="")
    empty.players["p1"].commodity_value, empty.players["p1"].commodities = 3, 0
    options = {o.id: o for o in exploration.options_for(empty, registry)}
    assert not options["convert"].enabled  # nothing to convert

    declined = exploration.resolve(state, registry, "skip")
    assert declined.players["p1"].commodities == 1 and declined.players["p1"].trade_goods == 1


@pytest.mark.parametrize(
    ("card_id", "d_resources", "d_influence"),
    [("ds", 2, 1), ("mw", 2, 0), ("rw", 1, 0), ("pw", 0, 2)],
)
def test_world_attachments_raise_the_planet_values_by_their_text(
    registry: StaticDataRegistry, card_id: str, d_resources: int, d_influence: int
) -> None:
    """Dyson Sphere "+2 resources, +1 influence"; Mining World "+2 resources"; Rich World
    "+1 resource"; Paradise World "+2 influence" - attached, the card stays with the planet
    (not discarded) and changes its printed values by exactly those amounts."""
    base = registry.planets[_CULT]
    state = _revealed(_state(), registry, card_id)
    done = exploration.resolve(state, registry, "attach")
    assert done.planet_attachments == {_CULT: [card_id]}
    stats = planet_stats.planet_stats(done, registry, _CULT)
    assert stats is not None
    assert (stats.resources, stats.influence) == (
        (base.resources or 0) + d_resources,
        (base.influence or 0) + d_influence,
    )
    card = registry.catalog.get(ComponentCategory.EXPLORATION, card_id)
    assert isinstance(card, ExplorationDef)
    deck = (card.type or "").lower()
    assert card_id not in done.decks.exploration_discard.get(deck, [])


def test_lazax_survivors_attachment_raises_resources_and_influence(
    registry: StaticDataRegistry,
) -> None:
    """Lazax Survivors: +1 resource value and +2 influence value for this planet."""
    base = registry.planets[_CULT]
    state = _revealed(_state(), registry, "ls")
    done = exploration.resolve(state, registry, "attach")
    assert done.planet_attachments == {_CULT: ["ls"]}
    stats = planet_stats.planet_stats(done, registry, _CULT)
    assert stats is not None
    assert (stats.resources, stats.influence) == (
        (base.resources or 0) + 1,
        (base.influence or 0) + 2,
    )
    assert "ls" not in done.decks.exploration_discard.get("hazardous", [])
