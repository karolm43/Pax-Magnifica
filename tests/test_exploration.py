"""Testy eksploracji planet po Establish Control (RULES.md 46)."""

from __future__ import annotations

import pytest

from src.core import exploration, invasion, production, rules_hooks, tactical, variants
from src.core.components import ComponentCategory, ExplorationDef
from src.core.game_state import (
    ExplorationState,
    ExploreCurrent,
    GameState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.planet_stats import (
    PlanetStats,
    attachment_defs,
    planet_stats,
    resources_of,
)
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling

# Sweep attribution (T-0428): exploration cards whose tirules section is empty (or whose
# test cites a generic R_* ruling, not the card's own section) get no ruling-ID credit
# from the compliance sweep. Each specific per-card test below names the explore ids it
# proves - an explicit mapping the sweep reads, never a fuzzy name match. One test of an
# archetype covers every catalog copy (the tests look the card up by name, which returns
# one copy; the copies share the text). Each listed test proves both branches of its
# card text where the text has two: the research-facility tests cover "gains the
# specialty" (cybernetic/warfare as the first facility) and "+1/+1 instead of a second
# specialty", and the Expedition / Volatile Fuel Source tests cover both the mech and
# the remove-infantry precondition. The generic resolvability loop
# (``test_every_planet_card_can_be_resolved``) is deliberately not listed: closing a card
# under a rich state does not prove its clauses.
ARCHETYPE_COVERS: dict[str, tuple[str, ...]] = {
    "test_volatile_fuel_source_gives_command_token_to_chosen_pool": (
        "explores:vfs1",
        "explores:vfs2",
        "explores:vfs3",
    ),
    "test_expedition_readies_the_planet": (
        "explores:exp1",
        "explores:exp2",
        "explores:exp3",
    ),
    "test_research_facility_gives_specialty_then_bonus_instead": (
        "explores:biotic",
        "explores:cybernetic",
    ),
    "test_research_facility_on_planet_with_specialty_uses_stat_token": ("explores:warfare",),
    "test_token_card_is_purged": ("explores:gw",),
}

# Kafelek 107: tiamat (cultural) i hercalor (industrial). Planeta dwucechowa: lazulrex.
_TILE = "107"
_CULT = "tiamat"
_IND = "hercalor"
_DUAL = "lazulrex"
_PLAIN = "abaddon"  # planeta z cechą, bez specjalności technologicznej


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


def _grid() -> HexGrid:
    grid = HexGrid()
    grid.place_system("000", _TILE, anomalies=set())
    grid.build_edges()
    return grid


def _state(
    space: dict[str, int] | None = None,
    planets: dict[str, dict[str, int]] | None = None,
    *,
    seed: int = 7,
) -> GameState:
    """Aktywny p1 w INVASION; ``planets`` = jednostki p1 na planetach."""
    system = SystemState(position="000", system_id=_TILE)
    if space:
        system.space_units["p1"] = dict(space)
    for planet, units in (planets or {}).items():
        system.planet_units[planet] = {"p1": dict(units)}
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.INVASION,
        seating_order=["p1", "p2"],
        players={pid: PlayerState(player_id=pid, color=pid) for pid in ("p1", "p2")},
        systems={"000": system},
        rng_seed=seed,
    )


def _cards(registry: StaticDataRegistry) -> dict[str, ExplorationDef]:
    cards = registry.catalog.all(ComponentCategory.EXPLORATION)
    return {cid: c for cid, c in cards.items() if isinstance(c, ExplorationDef)}


def _card_id(registry: StaticDataRegistry, name: str) -> str:
    return next(cid for cid, c in _cards(registry).items() if c.name == name)


def _with_card(
    state: GameState, registry: StaticDataRegistry, name: str, planet: str = _CULT
) -> GameState:
    """Stan z ujawnioną kartą ``name`` (kolejka pusta) — do testów pojedynczych skutków."""
    deck = next(
        (c.type or "").lower() for c in _cards(registry).values() if c.name == name
    )
    new_state = state.clone()
    card_id = _card_id(registry, name)
    # Jak po prawdziwym dobraniu: talia zasiana, a ujawniona karta już z niej zeszła.
    exploration.seed_deck(new_state, registry, deck)
    new_state.decks.exploration_deck[deck].remove(card_id)
    new_state.exploration = ExplorationState(
        player_id="p1",
        position="000",
        current=ExploreCurrent(planet=planet, deck=deck, card_id=card_id),
    )
    return new_state


# ----------------------------------------------------------------------------- cechy planet


@ruling("R_exploration/rules-reference/2.2")
def test_planet_traits_and_explorable(registry: StaticDataRegistry) -> None:
    assert exploration.planet_traits(registry, _CULT) == ["cultural"]
    assert exploration.planet_traits(registry, _DUAL) == ["industrial", "cultural"]
    # Mecatol Rex i planety domowe nie mają cech → nie podlegają eksploracji.
    assert not exploration.explorable(registry, "mr")
    assert not exploration.explorable(registry, "maaluuk")


# ------------------------------------------------------------------------------- przepływ


@ruling("R_exploration/rules-reference/2", "R_exploration/rules-reference/2.1")
def test_single_planet_draws_card_automatically(registry: StaticDataRegistry) -> None:
    state = exploration.begin_exploration(_state(), registry, "p1", "000", [_CULT])
    ex = state.exploration
    assert ex is not None
    assert ex.queue == [] and ex.current is not None
    assert ex.current.planet == _CULT and ex.current.deck == "cultural"
    card = exploration.card_def(registry, ex.current.card_id)
    assert card.type == "Cultural"
    # Talia jest zasiana leniwie i ubyła jej jedna karta.
    assert len(state.decks.exploration_deck["cultural"]) == 19


@ruling("R_exploration/rules-reference/2.2")
def test_planets_without_traits_are_not_explored(registry: StaticDataRegistry) -> None:
    state = exploration.begin_exploration(_state(), registry, "p1", "000", ["mr", "maaluuk"])
    assert state.exploration is None


@ruling("R_exploration/rules-reference/2.4", "R_exploration/notes/4")
def test_multiple_planets_player_chooses_order(registry: StaticDataRegistry) -> None:
    state = exploration.begin_exploration(_state(), registry, "p1", "000", [_CULT, _IND])
    ex = state.exploration
    assert ex is not None and ex.current is None
    assert ex.queue == [_CULT, _IND]
    with pytest.raises(ValueError, match="not waiting"):
        exploration.draw(state, registry, "mr")

    state = exploration.draw(state, registry, _IND)  # gracz zaczyna od drugiej planety
    assert state.exploration is not None
    assert state.exploration.current is not None
    assert state.exploration.current.planet == _IND
    with pytest.raises(ValueError, match="Resolve the revealed"):
        exploration.draw(state, registry, _CULT)

    # Po rozstrzygnięciu ostatnia planeta w kolejce ujawnia kartę sama.
    option = next(o for o in exploration.options_for(state, registry) if o.enabled)
    state = exploration.resolve(state, registry, option.id, _first_param(option))
    ex = state.exploration
    assert ex is not None and ex.current is not None
    assert ex.current.planet == _CULT and ex.queue == []


@ruling("R_exploration/rules-reference/2.3")
def test_multi_trait_planet_needs_deck_choice(registry: StaticDataRegistry) -> None:
    state = exploration.begin_exploration(_state(), registry, "p1", "000", [_DUAL])
    ex = state.exploration
    assert ex is not None and ex.current is None  # brak automatu — trzeba wybrać talię
    with pytest.raises(ValueError, match="Choose which"):
        exploration.draw(state, registry, _DUAL)
    with pytest.raises(ValueError, match="no hazardous"):
        exploration.draw(state, registry, _DUAL, "hazardous")
    drawn = exploration.draw(state, registry, _DUAL, "cultural")
    assert drawn.exploration is not None and drawn.exploration.current is not None
    assert drawn.exploration.current.deck == "cultural"


@ruling("R_exploration/rules-reference/2.4")
def test_finish_requires_everything_resolved(registry: StaticDataRegistry) -> None:
    state = exploration.begin_exploration(_state(), registry, "p1", "000", [_CULT])
    with pytest.raises(ValueError, match="Finish exploring"):
        exploration.finish(state)
    option = next(o for o in exploration.options_for(state, registry) if o.enabled)
    state = exploration.resolve(state, registry, option.id, _first_param(option))
    assert exploration.finish(state).exploration is None


def _first_param(option: exploration.ExploreOption) -> str | None:
    return option.params[0][0] if option.params else None


def test_every_planet_card_can_be_resolved(registry: StaticDataRegistry) -> None:
    """Każda karta talii planetarnej ma co najmniej jedną dostępną opcję i da się ją zamknąć."""
    for card_id, card in _cards(registry).items():
        if (card.type or "").lower() not in exploration.PLANET_DECKS:
            continue
        state = _state(planets={_CULT: {"mech": 1, "infantry": 1}})
        state.players["p1"].commodity_value = 3
        state.players["p1"].trade_goods = 1
        state.players["p1"].cc_reinf = 2
        state.players["p1"].exhausted_planets = [_CULT]
        state.exploration = ExplorationState(
            player_id="p1",
            position="000",
            current=ExploreCurrent(
                planet=_CULT, deck=(card.type or "").lower(), card_id=card_id
            ),
        )
        option = next(o for o in exploration.options_for(state, registry) if o.enabled)
        done = exploration.resolve(state, registry, option.id, _first_param(option))
        assert done.exploration is not None and done.exploration.current is None, card.name


# --------------------------------------------------------------------- odkładanie kart


@ruling(
    "R_exploration/rules-reference/7",
    "R_exploration/rules-reference/9",
    "R_relics/rules-reference/1.1",
)
def test_instant_card_goes_to_discard_and_fragment_to_player(
    registry: StaticDataRegistry,
) -> None:
    state = _with_card(_state(planets={_CULT: {"infantry": 1}}), registry, "Mercenary Outfit")
    done = exploration.resolve(state, registry, "place_infantry")
    assert done.exploration is not None
    assert done.exploration.log[-1]["fate"] == "discarded"
    assert done.decks.exploration_discard["cultural"] == [_card_id(registry, "Mercenary Outfit")]
    assert done.systems["000"].planet_units[_CULT]["p1"]["infantry"] == 2

    frag = _with_card(_state(), registry, "Cultural Relic Fragment")
    kept = exploration.resolve(frag, registry, "keep")
    assert kept.players["p1"].relic_fragments == [_card_id(registry, "Cultural Relic Fragment")]
    assert kept.decks.exploration_discard.get("cultural", []) == []


@ruling("R_exploration/rules-reference/8", "R_attach/rules-reference/1")
def test_attach_stays_with_planet(registry: StaticDataRegistry) -> None:
    state = _with_card(_state(), registry, "Dyson Sphere")
    done = exploration.resolve(state, registry, "attach")
    assert done.planet_attachments == {_CULT: [_card_id(registry, "Dyson Sphere")]}
    assert done.decks.exploration_discard.get("cultural", []) == []


@ruling("C_exploration_cards/demilitarized-zone/2")
def test_demilitarized_zone_clears_the_planet(registry: StaticDataRegistry) -> None:
    state = _with_card(
        _state(planets={_CULT: {"infantry": 2, "pds": 1}}), registry, "Demilitarized Zone"
    )
    done = exploration.resolve(state, registry, "attach")
    system = done.systems["000"]
    assert system.planet_units.get(_CULT, {}) == {}
    # Piechota zawrócona na orbitę bez pojemności - jedyne legalne usunięcie (RULES.md 39.6 C5).
    assert system.space_units.get("p1", {}) == {}


def test_pax_dmz_space_area_is_always_offered(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_exploration_cards: ground forces may ALWAYS go to space, so nothing is stranded."""
    state = _with_card(
        _state(space={"carrier": 1}, planets={_CULT: {"infantry": 2, "pds": 1}}),
        pax_registry,
        "Demilitarized Zone",
    )
    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(pax_registry)
    try:
        options = {o.id: o for o in exploration.options_for(state, pax_registry)}
        # No other controlled planet: the space area is the only way out.
        assert "attach" not in options
        assert options["attach_space"].params == ()
        done = exploration.resolve(state, pax_registry, "attach_space")
    finally:
        rules_hooks.bind_registry(previous)
    system = done.systems["000"]
    assert system.planet_units.get(_CULT, {}) == {}
    assert system.space_units["p1"]["infantry"] == 2  # not stranded, kept by the carrier
    assert not any(
        "pds" in by_type for units in system.planet_units.values() for by_type in units.values()
    )
    assert done.planet_attachments == {_CULT: ["dmz"]}


def test_paid_exploration_cost_picks_only_the_influence_one(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Preservation of Historical Sites: exploring an industrial planet costs 1 influence.
    With ready planets worth 0, 0 and 1 influence, the central picker exhausts only the 1 -
    the old smallest-first walk also exhausted a 0-value planet."""
    zeros = [
        p.id
        for p in sorted(pax_registry.planets.values(), key=lambda p: p.id)
        if p.influence == 0 and p.id != _IND
    ][:2]
    one = next(
        p.id
        for p in sorted(pax_registry.planets.values(), key=lambda p: p.id)
        if p.influence == 1 and p.id not in (*zeros, _IND)
    )
    state = _state()
    state.systems["000"].planet_owners.update(
        {_IND: "p1", zeros[0]: "p1", zeros[1]: "p1", one: "p1"}
    )
    state.players["p1"].exhausted_planets = [_IND]  # the explored planet pays nothing
    state.players["p1"].trade_goods = 3
    state.decks.agenda_laws["absol_sites"] = "for"  # Preservation of Historical Sites
    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(pax_registry)
    try:
        assert exploration.exploration_cost(state, pax_registry, "p1", _IND) == 1
        assert exploration.pay_exploration_cost(state, pax_registry, "p1", _IND) is True
    finally:
        rules_hooks.bind_registry(previous)
    assert set(state.players["p1"].exhausted_planets) == {_IND, one}
    assert state.players["p1"].trade_goods == 3


def test_paid_exploration_cost_with_trade_good_worth_two(
    pax_registry: StaticDataRegistry,
) -> None:
    """Mirror Computing (a trade good worth 2): exploring a cultural planet costs 2 with only
    a 1-influence ready planet - the central picker spends ONE trade good (worth 2) and
    exhausts no planet, instead of the planet plus a trade good."""
    one = next(
        p.id
        for p in sorted(pax_registry.planets.values(), key=lambda p: p.id)
        if p.influence == 1 and p.id != _CULT
    )
    state = _state()
    state.systems["000"].planet_owners.update({_CULT: "p1", one: "p1"})
    state.players["p1"].exhausted_planets = [_CULT]  # the explored planet pays nothing
    state.players["p1"].technologies = ["mc"]  # Mirror Computing: 1 TG = 2 influence
    state.players["p1"].trade_goods = 3
    state.decks.agenda_laws["absol_sites"] = "for"  # Preservation of Historical Sites
    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(pax_registry)
    try:
        from src.core import payment

        assert payment.trade_good_value(state, "p1") == 2
        assert exploration.exploration_cost(state, pax_registry, "p1", _CULT) == 2
        assert exploration.pay_exploration_cost(state, pax_registry, "p1", _CULT) is True
    finally:
        rules_hooks.bind_registry(previous)
    assert state.players["p1"].exhausted_planets == [_CULT]  # the 1-influence planet stays ready
    assert state.players["p1"].trade_goods == 2  # exactly one trade good spent


@ruling("R_purge/rules-reference/1", "R_exploration/rules-reference/7")
def test_token_card_is_purged(registry: StaticDataRegistry) -> None:
    state = _with_card(_state(), registry, "Gamma Wormhole")
    done = exploration.resolve(state, registry, "place")
    assert done.decks.exploration_discard.get("cultural", []) == []
    assert done.exploration is not None and done.exploration.log[-1]["fate"] == "purged"
    assert done.systems["000"].wormhole_tokens == ["GAMMA"]


def test_gamma_token_links_systems_through_the_grid() -> None:
    grid = HexGrid()
    grid.place_system("000", _TILE, anomalies=set())
    grid.place_system("301", "27", anomalies=set())  # daleko od 000 — brak sąsiedztwa
    grid.build_edges()
    assert not grid.are_adjacent("000", "301")
    grid.sync_token_wormholes({"000": ["GAMMA"], "301": ["GAMMA"]})
    assert grid.are_adjacent("000", "301")
    grid.sync_token_wormholes({})  # np. po Undo — żetony znikają, mapa wraca
    assert not grid.are_adjacent("000", "301")


# ---------------------------------------------------------- statystyki z attachmentów


def test_attachments_change_planet_stats(registry: StaticDataRegistry) -> None:
    base = registry.planets[_PLAIN]
    state = _state()
    assert planet_stats(state, registry, _PLAIN) == PlanetStats(
        base.resources, base.influence, ()
    )
    state.planet_attachments = {_PLAIN: [_card_id(registry, "Dyson Sphere")]}
    stats = planet_stats(state, registry, _PLAIN)
    assert stats is not None
    assert (stats.resources, stats.influence) == (base.resources + 2, base.influence + 1)
    # Wspólny widok „efektywnych planet" dla kodu liczącego po rejestrze.
    assert resources_of(state, registry, _PLAIN) == stats.resources


def test_research_facility_gives_specialty_then_bonus_instead(
    registry: StaticDataRegistry,
) -> None:
    base = registry.planets[_PLAIN]
    state = _state()
    biotic, cyber = _card_id(registry, "Biotic Research Facility"), _card_id(
        registry, "Cybernetic Research Facility"
    )
    # Cybernetic as the first facility: the planet gains its specialty, values unchanged.
    state.planet_attachments = {_PLAIN: [cyber]}
    cyber_first = planet_stats(state, registry, _PLAIN)
    assert cyber_first is not None and cyber_first.tech_specialties == ("cybernetic",)
    assert (cyber_first.resources, cyber_first.influence) == (base.resources, base.influence)
    assert [a.id for a in attachment_defs(state, registry, _PLAIN)] == ["cybernetic"]
    state.planet_attachments = {_PLAIN: [biotic]}
    first = planet_stats(state, registry, _PLAIN)
    assert first is not None and first.tech_specialties == ("biotic",)
    assert (first.resources, first.influence) == (base.resources, base.influence)
    # Druga fabryka: planeta ma już specjalność → +1/+1 ZAMIAST kolejnej.
    state.planet_attachments = {_PLAIN: [biotic, cyber]}
    second = planet_stats(state, registry, _PLAIN)
    assert second is not None and second.tech_specialties == ("biotic",)
    assert (second.resources, second.influence) == (base.resources + 1, base.influence + 1)
    # Żeton na mapie: druga fabryka to wariant „stat” z assetów (grafika +1/+1), jak w AsyncTI4.
    assert [a.id for a in attachment_defs(state, registry, _PLAIN)] == [
        "biotic",
        "cyberneticstat",
    ]


def test_research_facility_on_planet_with_specialty_uses_stat_token(
    registry: StaticDataRegistry,
) -> None:
    """Archon Vail (propulsion) + Warfare Research Facility: +1/+1 i żeton ``warfarestat``."""
    # Warfare as the first facility on a planet without a specialty: gains the red
    # specialty instead, values unchanged (the other branch of the card text).
    plain_base = registry.planets[_PLAIN]
    plain_state = _state()
    plain_state.planet_attachments = {
        _PLAIN: [_card_id(registry, "Warfare Research Facility")]
    }
    plain_stats = planet_stats(plain_state, registry, _PLAIN)
    assert plain_stats is not None and plain_stats.tech_specialties == ("warfare",)
    assert (plain_stats.resources, plain_stats.influence) == (
        plain_base.resources,
        plain_base.influence,
    )
    assert [a.id for a in attachment_defs(plain_state, registry, _PLAIN)] == ["warfare"]
    base = registry.planets["archonvail"]
    state = _state()
    state.planet_attachments = {"archonvail": [_card_id(registry, "Warfare Research Facility")]}
    stats = planet_stats(state, registry, "archonvail")
    assert stats is not None and stats.tech_specialties == ("propulsion",)
    assert (stats.resources, stats.influence) == (base.resources + 1, base.influence + 1)
    assert [a.id for a in attachment_defs(state, registry, "archonvail")] == ["warfarestat"]


def test_attachments_feed_production_budget(registry: StaticDataRegistry) -> None:
    state = _state()
    state.systems["000"].planet_owners[_CULT] = "p1"
    before = production.available_budget(state, registry, "p1")
    state.planet_attachments = {_CULT: [_card_id(registry, "Mining World")]}  # +2 zasoby
    assert production.available_budget(state, registry, "p1") == before + 2


# ------------------------------------------------------------------------- Freelancers


@ruling("R_planets/notes/3")
def test_freelancers_opens_one_unit_production_paid_with_influence(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid()
    state = _with_card(
        _state(planets={_CULT: {"infantry": 1}}), registry, "Freelancers"
    )
    state.systems["000"].planet_owners[_CULT] = "p1"
    state.players["p1"].controlled_planets = [_CULT]
    planet = registry.planets[_CULT]
    opened = exploration.resolve(state, registry, "produce")
    grant = opened.production_grant
    assert grant is not None and grant.units == 1 and grant.influence_as_resources
    # Okno eksploracji czeka na produkcję.
    with pytest.raises(ValueError, match="production first"):
        exploration.finish(opened)

    # Wpływ liczy się jak zasoby: planeta płaci max(zasoby, wpływ); limit = 1 sztuka.
    assert production.pay_value(opened, registry, _CULT, "p1") == max(
        planet.resources, planet.influence
    )
    with pytest.raises(ValueError, match="limit exceeded"):
        production.produce(
            opened, grid, registry, "p1",
            [production.ProductionOrder("infantry", 3, _CULT)],
        )
    opened.players["p1"].trade_goods = 5
    done = production.produce(
        opened, grid, registry, "p1",
        [production.ProductionOrder("infantry", 1, _CULT)],
        production.Spend(planets=(), trade_goods=1),
    )
    assert done.production_grant is None
    assert done.production_used == 0  # nie zużywa limitu kroku PRODUCTION
    assert done.systems["000"].planet_units[_CULT]["p1"]["infantry"] == 2
    # Po produkcji eksplorację można zamknąć.
    assert exploration.finish(done).exploration is None


def test_freelancers_off_turn_produces_in_the_explored_system_with_influence(
    registry: StaticDataRegistry,
) -> None:
    """Exploration on another player's turn outside the active system (Naaz-Rokha agent):
    "produce 1 unit in THIS system" still works there, and influence pays for it."""
    grid = _grid()
    state = _with_card(_state(planets={_CULT: {"infantry": 1}}), registry, "Freelancers")
    state.active_player_id = "p2"
    state.active_system = "999"
    state.systems["000"].planet_owners[_CULT] = "p1"
    state.players["p1"].controlled_planets = [_CULT]
    options = {o.id: o for o in exploration.options_for(state, registry)}
    assert options["produce"].enabled

    opened = exploration.resolve(state, registry, "produce")
    grant = opened.production_grant
    assert grant is not None and grant.free and grant.position == "000"
    assert production.production_player(opened) == "p1"
    assert production.production_system(opened) == "000"
    # Tiamat: 1 resource, 2 influence - alone it pays for a 2-cost cruiser.
    assert production.pay_value(opened, registry, _CULT, "p1") == 2
    done = production.produce(
        opened, grid, registry, "p1",
        [production.ProductionOrder("cruiser", 1, "space")],
        production.Spend(planets=(_CULT,), trade_goods=0),
    )
    assert done.systems["000"].space_units["p1"]["cruiser"] == 1
    assert _CULT in done.players["p1"].exhausted_planets
    assert done.production_grant is None


def test_freelancers_in_own_tactical_action_stays_tied_to_active_system(
    registry: StaticDataRegistry,
) -> None:
    state = _with_card(_state(), registry, "Freelancers")
    grant = exploration.resolve(state, registry, "produce").production_grant
    assert grant is not None and not grant.free


def test_freelancers_can_be_skipped(registry: StaticDataRegistry) -> None:
    state = _with_card(_state(), registry, "Freelancers")
    opened = exploration.resolve(state, registry, "produce")
    assert production.skip_grant(opened).production_grant is None
    with pytest.raises(ValueError, match="no card-granted"):
        production.skip_grant(_state())


# ---------------------------------------------------------------------- skutki kart


def test_core_mine_needs_mech_or_infantry(registry: StaticDataRegistry) -> None:
    bare = _with_card(_state(planets={_CULT: {"mech": 1}}), registry, "Core Mine")
    options = {o.id: o for o in exploration.options_for(bare, registry)}
    assert options["mech"].enabled and not options["infantry"].enabled
    with pytest.raises(ValueError, match="No infantry"):
        exploration.resolve(bare, registry, "infantry")
    assert exploration.resolve(bare, registry, "mech").players["p1"].trade_goods == 1

    grunts = _with_card(_state(planets={_CULT: {"infantry": 2}}), registry, "Core Mine")
    paid = exploration.resolve(grunts, registry, "infantry")
    assert paid.players["p1"].trade_goods == 1
    assert paid.systems["000"].planet_units[_CULT]["p1"]["infantry"] == 1


def test_volatile_fuel_source_gives_command_token_to_chosen_pool(
    registry: StaticDataRegistry,
) -> None:
    state = _with_card(_state(planets={_CULT: {"mech": 1}}), registry, "Volatile Fuel Source")
    state.players["p1"].cc_reinf = 2
    with pytest.raises(ValueError, match="Choose a value"):
        exploration.resolve(state, registry, "mech")
    done = exploration.resolve(state, registry, "mech", "fleet")
    player = done.players["p1"]
    assert (player.fleet_cc, player.cc_reinf) == (4, 1)

    empty = state.clone()
    empty.players["p1"].cc_reinf = 0
    with pytest.raises(ValueError, match="reinforcements"):
        exploration.resolve(empty, registry, "mech", "fleet")

    # The other precondition branch: remove 1 infantry from this planet instead.
    grunts = _with_card(_state(planets={_CULT: {"infantry": 2}}), registry, "Volatile Fuel Source")
    grunts.players["p1"].cc_reinf = 2
    options = {o.id: o for o in exploration.options_for(grunts, registry)}
    assert options["infantry"].enabled and not options["mech"].enabled
    paid = exploration.resolve(grunts, registry, "infantry", "fleet")
    assert (paid.players["p1"].fleet_cc, paid.players["p1"].cc_reinf) == (4, 1)
    assert paid.systems["000"].planet_units[_CULT]["p1"]["infantry"] == 1  # one was removed


def test_expedition_readies_the_planet(registry: StaticDataRegistry) -> None:
    state = _with_card(_state(planets={_CULT: {"mech": 1}}), registry, "Expedition")
    state.players["p1"].exhausted_planets = [_CULT]
    done = exploration.resolve(state, registry, "mech")
    assert done.players["p1"].exhausted_planets == []

    # The other precondition branch: remove 1 infantry from this planet instead.
    grunts = _with_card(_state(planets={_CULT: {"infantry": 2}}), registry, "Expedition")
    grunts.players["p1"].exhausted_planets = [_CULT]
    options = {o.id: o for o in exploration.options_for(grunts, registry)}
    assert options["infantry"].enabled and not options["mech"].enabled
    paid = exploration.resolve(grunts, registry, "infantry")
    assert paid.players["p1"].exhausted_planets == []  # the planet is readied
    assert paid.systems["000"].planet_units[_CULT]["p1"]["infantry"] == 1  # one was removed


@ruling("C_exploration_cards/abandoned-warehouses/1")
def test_commodities_are_capped_by_commodity_value(registry: StaticDataRegistry) -> None:
    state = _with_card(_state(), registry, "Abandoned Warehouses", _IND)
    player = state.players["p1"]
    player.commodity_value, player.commodities = 3, 2
    gained = exploration.resolve(state, registry, "gain")
    assert gained.players["p1"].commodities == 3

    player.commodities = 3
    options = {o.id: o for o in exploration.options_for(state, registry)}
    assert not options["gain"].enabled
    converted = exploration.resolve(state, registry, "convert", "2")
    assert (converted.players["p1"].commodities, converted.players["p1"].trade_goods) == (1, 2)


def test_functioning_base_spends_to_draw_action_card(registry: StaticDataRegistry) -> None:
    state = _with_card(_state(), registry, "Functioning Base", _IND)
    state.decks.action_card_deck = ["ac1", "ac2"]
    state.players["p1"].trade_goods = 1
    with pytest.raises(ValueError, match="no commodities"):
        exploration.resolve(state, registry, "draw_commodity")
    done = exploration.resolve(state, registry, "draw_tg")
    assert done.players["p1"].private.action_cards == ["ac1"]
    assert done.players["p1"].trade_goods == 0


def test_local_fabricators_places_mech(registry: StaticDataRegistry) -> None:
    state = _with_card(_state(), registry, "Local Fabricators", _IND)
    state.players["p1"].commodities = 1
    done = exploration.resolve(state, registry, "mech_commodity")
    assert done.systems["000"].planet_units[_IND]["p1"]["mech"] == 1
    assert done.players["p1"].commodities == 0


# -------------------------------------------------------------------------------- talie


@ruling("R_exploration/rules-reference/7.1")
def test_empty_deck_is_reshuffled_from_discard(registry: StaticDataRegistry) -> None:
    state = _state()
    state.decks.exploration_deck["cultural"] = []
    state.decks.exploration_discard["cultural"] = ["frln1", "frln2"]
    drawn = exploration.begin_exploration(state, registry, "p1", "000", [_CULT])
    assert drawn.exploration is not None and drawn.exploration.current is not None
    assert drawn.exploration.current.card_id in {"frln1", "frln2"}
    assert len(drawn.decks.exploration_deck["cultural"]) == 1
    assert drawn.decks.exploration_discard["cultural"] == []


def test_deck_is_seedable(registry: StaticDataRegistry) -> None:
    def first(seed: int) -> str:
        state = exploration.begin_exploration(_state(seed=seed), registry, "p1", "000", [_CULT])
        assert state.exploration is not None and state.exploration.current is not None
        return state.exploration.current.card_id

    assert first(3) == first(3)


# ------------------------------------------------------------------ podpięcie do inwazji


@ruling("R_exploration/rules-reference/1")
def test_capturing_unowned_planets_opens_exploration(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = invasion.begin_invasion(_state({"infantry": 2}), grid, registry)
    state = invasion.commit_ground_forces(
        state, registry, {_CULT: {"infantry": 1}, _IND: {"infantry": 1}}
    )
    state = invasion.advance(state, grid, registry)  # → Establish Control
    ex = state.exploration
    assert ex is not None and ex.player_id == "p1" and ex.position == "000"
    assert sorted(ex.queue) == sorted([_CULT, _IND])  # dwie planety → gracz wybiera kolejność

    # Dopóki eksploracja trwa, nie można zamknąć inwazji ani opuścić kroku.
    with pytest.raises(ValueError, match="Finish exploring"):
        invasion.advance(state, grid, registry)
    with pytest.raises(ValueError, match="Exploration is in progress"):
        tactical.next_step(state)
    with pytest.raises(ValueError, match="Exploration is in progress"):
        tactical.end_action(state)

    for _ in range(2):
        if state.exploration is not None and state.exploration.current is None:
            state = exploration.draw(state, registry, state.exploration.queue[0])
        option = next(o for o in exploration.options_for(state, registry) if o.enabled)
        state = exploration.resolve(state, registry, option.id, _first_param(option))
    assert state.exploration is not None and len(state.exploration.log) == 2
    state = exploration.finish(state)
    assert invasion.advance(state, grid, registry).invasion is None


@ruling("R_exploration/rules-reference/1")
def test_owned_or_traitless_planets_are_not_explored(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _state({"infantry": 1})
    state.systems["000"].planet_owners[_CULT] = "p2"  # kontrolowana przez innego gracza
    state.players["p2"].controlled_planets = [_CULT]
    state = invasion.begin_invasion(state, grid, registry)
    state = invasion.commit_ground_forces(state, registry, {_CULT: {"infantry": 1}})
    state = invasion.advance(state, grid, registry)
    # (Atakujący nie wygrał walki — nie ma obrońcy, więc przejmuje planetę, ale NIE eksploruje.)
    assert state.invasion is not None
    assert state.exploration is None


# ---------------------------------------------------- cele „planety z attachmentami"


def test_attachment_objectives_count_only_attached_planets(registry: StaticDataRegistry) -> None:
    from src.core import objective_progress

    state = _state()
    system = state.systems["000"]
    system.planet_owners = {_CULT: "p1", _IND: "p1"}
    state.players["p1"].controlled_planets = [_CULT, _IND]
    grid = HexGrid()

    def progress() -> int | None:
        return objective_progress.progress(state, registry, grid, "p1", "lost_outposts")

    assert progress() == 0
    # Gamma Wormhole to żeton w systemie, NIE attachment planety — nie liczy się do celu.
    system.wormhole_tokens = ["GAMMA"]
    assert progress() == 0
    state.planet_attachments = {_CULT: [_card_id(registry, "Dyson Sphere")]}
    assert progress() == 1
    state.planet_attachments[_IND] = [_card_id(registry, "Mining World")]
    assert progress() == 2
    # Attachment na planecie, której gracz nie kontroluje, się nie liczy.
    system.planet_owners[_IND] = "p2"
    assert progress() == 1


def test_resolving_a_planet_card_fires_planet_explored(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Po rozstrzygnięciu karty eksploracji planety emitowane jest PLANET_EXPLORED (hooki)."""
    from src.core import triggers
    from src.core.game_events import GameEvent

    fired: list[dict[str, object]] = []
    real_fire = triggers.fire

    def spy(state, event, moment, **kwargs):  # type: ignore[no-untyped-def]
        if event is GameEvent.PLANET_EXPLORED:
            fired.append(dict(kwargs.get("ctx") or {}))
        return real_fire(state, event, moment, **kwargs)

    monkeypatch.setattr(triggers, "fire", spy)
    state = _with_card(_state(), registry, "Dyson Sphere")
    exploration.resolve(state, registry, "attach")
    assert len(fired) == 1
    assert fired[0]["planet"] == _CULT and fired[0]["player"] == "p1"
