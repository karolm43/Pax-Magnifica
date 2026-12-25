"""Testy eksploracji planet po Establish Control (RULES.md 46)."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.core import (
    exploration,
    invasion,
    production,
    rules_hooks,
    step_settle,
    tactical,
    variants,
)
from src.core.components import ComponentCategory, ExplorationDef
from src.core.game_state import (
    ControlType,
    ExplorationState,
    ExploreCurrent,
    GameState,
    Phase,
    PlayerState,
    ProductionGrant,
    SystemState,
    TacticalStep,
    WindowType,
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
        # The automatic exploration flow (draw with no choice, resolve with no choice, close)
        # is the bot / covered-seat path since T-0929; human-seat tests use ``_human_state``.
        players={
            pid: PlayerState(player_id=pid, color=pid, control_type=ControlType.BOT)
            for pid in ("p1", "p2")
        },
        systems={"000": system},
        rng_seed=seed,
    )


def _human_state(
    space: dict[str, int] | None = None,
    planets: dict[str, dict[str, int]] | None = None,
    *,
    seed: int = 7,
) -> GameState:
    """The same table with a person at the p1 and p2 seats (T-0929 manual exploration)."""
    state = _state(space, planets, seed=seed)
    for player in state.players.values():
        player.control_type = ControlType.HUMAN
    return state


def _settled(state: GameState, registry: StaticDataRegistry) -> GameState:
    """The post-step rules every commit runs - a waiting exploration goes on there (T-0906)."""
    return step_settle.settle_step(state, registry, 0.0, "test:step")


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


def _choice_card_id(registry: StaticDataRegistry, deck: str) -> str:
    """A card of ``deck`` whose resolution asks (an effect next to a skip) - it must stay
    revealed under T-0906, unlike a card with nothing to choose."""
    state = _state(planets={_CULT: {"infantry": 1, "mech": 1}})
    state.players["p1"].trade_goods = 5
    state.players["p1"].commodity_value = 4
    state.players["p1"].cc_reinf = 2
    for cid, card in _cards(registry).items():
        if (card.type or "").lower() != deck:
            continue
        probe = state.clone()
        probe.exploration = ExplorationState(
            player_id="p1", position="000",
            current=ExploreCurrent(planet=_CULT, deck=deck, card_id=cid),
        )
        enabled = [o for o in exploration.options_for(probe, registry) if o.enabled]
        if len(enabled) < 2:
            continue
        # Resolving the first enabled option must not open a production grant (Freelancers):
        # the flow tests click through draw/resolve and expect the window to finish after.
        probe_done = exploration.resolve(
            probe, registry, enabled[0].id,
            enabled[0].params[0][0] if enabled[0].params else None,
        )
        if probe_done.production_grant is None:
            return cid
    raise AssertionError(f"no choice card in deck {deck}")


@ruling("R_exploration/rules-reference/2", "R_exploration/rules-reference/2.1")
def test_single_planet_draws_card_automatically(registry: StaticDataRegistry) -> None:
    state = _state()
    # A choice card on top (T-0906 leaves it for the player); the deck is preset, so the
    # lazy seed/shuffle does not run and the drawn card is known.
    choice = _choice_card_id(registry, "cultural")
    state.decks.exploration_deck["cultural"] = [choice]
    state = exploration.begin_exploration(state, registry, "p1", "000", [_CULT])
    ex = state.exploration
    assert ex is not None
    assert ex.queue == [] and ex.current is not None
    assert ex.current.planet == _CULT and ex.current.deck == "cultural"
    assert ex.current.card_id == choice
    card = exploration.card_def(registry, ex.current.card_id)
    assert card.type == "Cultural"
    # The drawn card left the (preset) deck.
    assert state.decks.exploration_deck["cultural"] == []


@ruling("R_exploration/rules-reference/2.2")
def test_planets_without_traits_are_not_explored(registry: StaticDataRegistry) -> None:
    state = exploration.begin_exploration(_state(), registry, "p1", "000", ["mr", "maaluuk"])
    assert state.exploration is None


@ruling("R_exploration/rules-reference/2.4", "R_exploration/notes/4")
def test_multiple_planets_player_chooses_order(registry: StaticDataRegistry) -> None:
    preset = _state()
    preset.decks.exploration_deck["cultural"] = [_choice_card_id(registry, "cultural")]
    preset.decks.exploration_deck["industrial"] = [_choice_card_id(registry, "industrial")]
    state = exploration.begin_exploration(preset, registry, "p1", "000", [_CULT, _IND])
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
    ex = _settled(state, registry).exploration
    assert ex is not None and ex.current is not None
    assert ex.current.planet == _CULT and ex.queue == []


@ruling("R_exploration/rules-reference/2.3")
def test_multi_trait_planet_needs_deck_choice(registry: StaticDataRegistry) -> None:
    preset = _state()
    # A card with a choice on top of BOTH decks: it stays revealed, so it names its deck.
    choice = {deck: _choice_card_id(registry, deck) for deck in ("cultural", "industrial")}
    preset.decks.exploration_deck.update({deck: [card] for deck, card in choice.items()})
    state = exploration.begin_exploration(preset, registry, "p1", "000", [_DUAL])
    ex = state.exploration
    assert ex is not None and ex.current is None  # brak automatu — trzeba wybrać talię
    with pytest.raises(ValueError, match="Choose which"):
        exploration.draw(state, registry, _DUAL)
    with pytest.raises(ValueError, match="no hazardous"):
        exploration.draw(state, registry, _DUAL, "hazardous")
    for deck, other in (("cultural", "industrial"), ("industrial", "cultural")):
        drawn = exploration.draw(state, registry, _DUAL, deck)
        assert drawn.exploration is not None and drawn.exploration.current is not None
        assert drawn.exploration.current.deck == deck
        assert drawn.exploration.current.card_id == choice[deck]
        assert drawn.decks.exploration_deck[deck] == []
        assert drawn.decks.exploration_deck[other] == [choice[other]]  # untouched


@ruling("R_exploration/rules-reference/2.4")
def test_finish_requires_everything_resolved(registry: StaticDataRegistry) -> None:
    # A card with a choice (effect next to a skip) still waits, so finish is refused...
    state = _with_card(_state(planets={_CULT: {"infantry": 1}}), registry, "Mercenary Outfit")
    with pytest.raises(ValueError, match="Finish exploring"):
        exploration.finish(state)
    # ...and resolving the last card finishes the exploration by itself (T-0906).
    state = exploration.resolve(state, registry, "place_infantry")
    assert state.exploration is None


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
        # T-0906: resolving the only card finishes the exploration itself (exploration gone)
        # or leaves it open with nothing revealed (e.g. a production grant is pending);
        # the resolution is recorded in the outcomes either way (the Activity feed's source).
        assert done.exploration is None or done.exploration.current is None, card.name
        assert done.exploration_outcomes[-1]["cardId"] == card_id, card.name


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
    assert done.exploration is None  # T-0906: nothing left to decide - it finished itself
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
    assert done.exploration is None  # T-0906: finished itself (the log went with the window)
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
    # The step that ends the production ends the exploration too (T-0906: nothing to decide).
    assert _settled(done, registry).exploration is None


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

    # T-0906: a drawn card with nothing to choose resolves (and the whole exploration
    # finishes) by itself, so the loop only clicks where a choice actually remains.
    for _ in range(6):
        if state.exploration is None:
            break
        if state.exploration.current is None:
            state = exploration.draw(state, registry, state.exploration.queue[0])
        if state.exploration is not None and state.exploration.current is not None:
            option = next(o for o in exploration.options_for(state, registry) if o.enabled)
            state = exploration.resolve(state, registry, option.id, _first_param(option))
    assert state.exploration is None
    explored = [str(outcome["planet"]) for outcome in state.exploration_outcomes]
    assert sorted(explored) == sorted([_CULT, _IND])  # each planet once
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


# --- cards with nothing to choose resolve themselves (T-0906) -----------------------------------


def test_attachment_card_needs_no_click(registry: StaticDataRegistry) -> None:
    """Done-when: an attachment explored on a planet attaches without any click, and the
    one-planet exploration finishes itself. (The bot's draw action lands on this same core
    path - ``begin_exploration``/``draw``.)"""
    state = _state()
    dyson = _card_id(registry, "Dyson Sphere")
    state.decks.exploration_deck["cultural"] = [dyson]
    done = exploration.begin_exploration(state, registry, "p1", "000", [_CULT])
    assert done.exploration is None  # drawn, resolved and finished - no click anywhere
    assert done.planet_attachments == {_CULT: [dyson]}


def test_card_with_a_choice_still_asks(registry: StaticDataRegistry) -> None:
    """A skip next to an effect is a choice: Mercenary Outfit stays revealed, undecided."""
    state = _state(planets={_CULT: {"infantry": 1}})
    state.decks.exploration_deck["cultural"] = [_card_id(registry, "Mercenary Outfit")]
    done = exploration.begin_exploration(state, registry, "p1", "000", [_CULT])
    assert done.exploration is not None and done.exploration.current is not None
    assert done.exploration.current.card_id == _card_id(registry, "Mercenary Outfit")
    assert done.systems["000"].planet_units[_CULT]["p1"]["infantry"] == 1  # not placed yet


def _frontier_card(registry: StaticDataRegistry, name: str) -> GameState:
    state = _state()
    state.systems["000"].frontier_token = True
    state.decks.exploration_deck["frontier"] = [_card_id(registry, name)]
    exploration.queue_frontiers(state, registry, "p1", ["000"])
    return state


def test_card_with_a_parameter_still_asks(registry: StaticDataRegistry) -> None:
    """Ion Storm: one option, but the face-up side is a parameter - it still asks."""
    state = _frontier_card(registry, "Ion Storm")
    assert state.exploration is not None and state.exploration.current is not None
    assert state.exploration.current.card_id == _card_id(registry, "Ion Storm")
    options = exploration.options_for(state, registry)
    assert len(options) == 1 and options[0].params  # the side must be picked


def test_card_with_a_may_still_asks(registry: StaticDataRegistry) -> None:
    """Enigmatic Device: one enabled option, but the card text says "may" - it still asks."""
    state = _frontier_card(registry, "Enigmatic Device")
    assert state.exploration is not None and state.exploration.current is not None
    assert state.exploration.current.card_id == _card_id(registry, "Enigmatic Device")
    assert state.players["p1"].frontier_cards == []  # not kept by itself


def test_auto_does_not_draw_next_planet_while_grant_pending(
    registry: StaticDataRegistry,
) -> None:
    """T-0906 attempt 2 (point 3): Freelancers opens a production grant with one planet left
    in the queue - the next planet is NOT drawn until the grant is answered; producing then
    resumes the exploration (``after_grant``) and only then is the next card drawn."""
    grid = _grid()
    state = _state(planets={_CULT: {"infantry": 1}})
    state.systems["000"].planet_owners[_CULT] = "p1"
    state.players["p1"].controlled_planets = [_CULT]
    state.decks.exploration_deck["cultural"] = [_card_id(registry, "Freelancers")]
    state.decks.exploration_deck["industrial"] = [_choice_card_id(registry, "industrial")]
    state = exploration.begin_exploration(state, registry, "p1", "000", [_CULT, _IND])
    state = exploration.draw(state, registry, _CULT)
    assert state.exploration is not None and state.exploration.current is not None
    assert state.exploration.current.card_id == _card_id(registry, "Freelancers")

    opened = exploration.resolve(state, registry, "produce")
    assert opened.production_grant is not None
    assert opened.exploration is not None
    assert opened.exploration.current is None  # the grant answers first...
    assert opened.exploration.queue == [_IND]  # ...so the next planet was not drawn

    opened.players["p1"].trade_goods = 5
    done = production.produce(
        opened, grid, registry, "p1",
        [production.ProductionOrder("infantry", 1, _CULT)],
        production.Spend(planets=(), trade_goods=1),
    )
    assert done.production_grant is None
    done = _settled(done, registry)
    assert done.exploration is not None and done.exploration.current is not None
    assert done.exploration.current.planet == _IND  # drawn only after the grant ended


def _dmz_over_capacity(registry: StaticDataRegistry) -> GameState:
    """Both planets wait for exploration, a Demilitarized Zone lies on top of the first deck
    and a card with a choice on the second. The two infantry it sends to orbit join a carrier
    already holding 3 fighters: one unit over its capacity of 4, and p1 chooses which."""
    state = _state({"carrier": 1, "fighter": 3}, {_CULT: {"infantry": 2}})
    state.decks.exploration_deck["cultural"] = [_card_id(registry, "Demilitarized Zone")]
    state.decks.exploration_deck["industrial"] = [_choice_card_id(registry, "industrial")]
    return exploration.begin_exploration(state, registry, "p1", "000", [_CULT, _IND])


def test_exploration_resumes_only_after_the_fleet_pool_window(
    registry: StaticDataRegistry,
) -> None:
    """T-0906 attempt 3 (point 4): the CAPACITY window of a DMZ is followed by a fleet pool
    window; the next planet is drawn when the LAST limit window closes, not before."""
    from src.core import capacity, fleet_pool

    start = _dmz_over_capacity(registry)
    start.systems["000"].space_units["p1"]["destroyer"] = 1
    start.players["p1"].fleet_cc = 1  # carrier + destroyer: one ship over the pool
    state = exploration.draw(start, registry, _CULT)
    assert state.pending_window is not None
    assert state.pending_window.window_type is WindowType.CAPACITY
    assert state.exploration is not None and state.exploration.queue == [_IND]
    assert state.exploration.current is None

    state = _settled(capacity.resolve_capacity(state, registry, "p1", {"fighter": 1}), registry)
    assert state.pending_window is not None
    assert state.pending_window.window_type is WindowType.FLEET_POOL
    assert state.exploration is not None and state.exploration.current is None  # still waits
    assert state.exploration.queue == [_IND]

    state = _settled(
        fleet_pool.resolve_fleet_pool(state, registry, "p1", {"destroyer": 1}), registry
    )
    assert state.pending_window is None
    assert state.exploration is not None and state.exploration.current is not None
    assert state.exploration.current.planet == _IND


def test_exploration_resumes_after_a_grant_of_another_source(
    registry: StaticDataRegistry,
) -> None:
    """T-0906 attempt 3 (point 4): the production grant did not come from an exploration card,
    so no "planet explored" event waits - the exploration still goes on when it ends."""
    state = _state()
    state.decks.exploration_deck["industrial"] = [_choice_card_id(registry, "industrial")]
    state.production_grant = ProductionGrant(
        player_id="p1", position="000", source="Another card"
    )
    state = exploration.begin_exploration(state, registry, "p1", "000", [_IND])
    assert state.exploration is not None and state.exploration.current is None  # it waits
    assert state.exploration.deferred_explored == []

    done = _settled(production.skip_grant(state), registry)
    assert done.exploration is not None and done.exploration.current is not None
    assert done.exploration.current.planet == _IND


def test_disabled_only_card_does_not_auto_resolve(registry: StaticDataRegistry) -> None:
    """Point 9: a card whose only option is disabled (Derelict Vessel, empty secret deck)
    has nothing enabled to resolve itself with - it stays revealed, undecided."""
    state = _state()
    state.systems["000"].frontier_token = True
    state.decks.secret_objective_deck = []
    state.decks.exploration_deck["frontier"] = [_card_id(registry, "Derelict Vessel")]
    exploration.queue_frontiers(state, registry, "p1", ["000"])
    assert state.exploration is not None and state.exploration.current is not None
    assert state.exploration.current.card_id == _card_id(registry, "Derelict Vessel")
    options = exploration.options_for(state, registry)
    assert options and not any(o.enabled for o in options)
    assert state.exploration_outcomes == []


def test_fragment_card_resolves_without_a_click(registry: StaticDataRegistry) -> None:
    """Point 9: a relic fragment explored on a planet goes to the play area by itself."""
    state = _state()
    fragment = _card_id(registry, "Cultural Relic Fragment")
    state.decks.exploration_deck["cultural"] = [fragment]
    done = exploration.begin_exploration(state, registry, "p1", "000", [_CULT])
    assert done.exploration is None
    assert done.players["p1"].relic_fragments == [fragment]
    assert done.exploration_outcomes[-1]["fate"] == "kept"


def test_several_planets_chain_without_clicks(registry: StaticDataRegistry) -> None:
    """Point 9: several planets - each no-choice card resolves itself in turn (the second
    planet is drawn by the same step) until the exploration finishes itself."""
    state = _state()
    dyson = _card_id(registry, "Dyson Sphere")
    biotic = _card_id(registry, "Biotic Research Facility")
    state.decks.exploration_deck["cultural"] = [dyson]
    state.decks.exploration_deck["industrial"] = [biotic]
    state = exploration.begin_exploration(state, registry, "p1", "000", [_CULT, _IND])
    assert state.exploration is not None and state.exploration.current is None  # order is a choice
    # The only click: which planet first.
    done = _settled(exploration.draw(state, registry, _CULT), registry)
    assert done.exploration is None  # both attachments landed, window finished itself
    assert done.planet_attachments == {_CULT: [dyson], _IND: [biotic]}
    assert [e["cardId"] for e in done.exploration_outcomes] == [dyson, biotic]


# ------------------------------------------------------- human explorer (T-0929)
# A person at the table always draws each card and closes the window by hand; the automatic
# flow above is the bot / covered-seat path now.


def _first_enabled(state: GameState, registry: StaticDataRegistry) -> exploration.ExploreOption:
    return next(o for o in exploration.options_for(state, registry) if o.enabled)


def _resolve_first(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Take the first enabled option of the revealed card, resolve and settle."""
    option = _first_enabled(state, registry)
    resolved = exploration.resolve(
        state, registry, option.id, option.params[0][0] if option.params else None
    )
    return _settled(resolved, registry)


def draw_by_hand(
    state: GameState, registry: StaticDataRegistry, player_id: str, planet: str
) -> GameState:
    """The person ``player_id`` is asked to draw exactly ``planet`` and draws it (T-0929).

    Nothing is revealed before the click; after it the planet's card is on the table, or already
    resolved when it left nothing to choose (T-0906). For tests about WHO explores WHAT."""
    ex = state.exploration
    assert ex is not None and ex.player_id == player_id and ex.current is None
    assert ex.queue == [planet]
    before = len(state.exploration_outcomes)
    deck = exploration.planet_traits(registry, planet, state)[0]
    drawn = exploration.draw(state, registry, planet, deck)
    assert drawn.exploration is not None and drawn.exploration.queue == []
    current = drawn.exploration.current
    if current is not None:
        assert current.planet == planet and len(drawn.exploration_outcomes) == before
    else:
        assert len(drawn.exploration_outcomes) == before + 1
        outcome = drawn.exploration_outcomes[-1]
        assert (outcome["player"], outcome["planet"]) == (player_id, planet)
    return drawn


def _draw_resolve(
    state: GameState, registry: StaticDataRegistry, planet: str
) -> GameState:
    """Draw one planet by hand, resolve its card with the first enabled option and settle."""
    return _resolve_first(exploration.draw(state, registry, planet), registry)


def test_human_one_planet_draws_by_hand_resolves_and_closes_with_done(
    registry: StaticDataRegistry,
) -> None:
    state = _human_state()
    choice = _choice_card_id(registry, "cultural")
    state.decks.exploration_deck["cultural"] = [choice]
    opened = exploration.begin_exploration(state, registry, "p1", "000", [_CULT])
    ex = opened.exploration
    assert ex is not None and ex.queue == [_CULT] and ex.current is None
    assert not exploration.draws_itself(opened, registry)

    drawn = exploration.draw(opened, registry, _CULT)
    current = drawn.exploration.current if drawn.exploration else None
    assert current is not None and current.planet == _CULT and current.card_id == choice

    option = _first_enabled(drawn, registry)
    resolved = exploration.resolve(
        drawn, registry, option.id, option.params[0][0] if option.params else None
    )
    ex = resolved.exploration
    assert ex is not None and ex.current is None and ex.queue == []
    assert ex.log[-1]["planet"] == _CULT and ex.log[-1]["cardId"] == choice
    assert resolved.exploration_outcomes[-1]["cardId"] == choice
    assert exploration.finish(resolved).exploration is None


def test_human_no_choice_card_resolves_with_the_draw_click_and_stays_open(
    registry: StaticDataRegistry,
) -> None:
    state = _human_state()
    dyson = _card_id(registry, "Dyson Sphere")
    state.decks.exploration_deck["cultural"] = [dyson]
    opened = exploration.begin_exploration(state, registry, "p1", "000", [_CULT])
    assert opened.exploration is not None and opened.exploration.queue == [_CULT]

    drawn = exploration.draw(opened, registry, _CULT)
    assert drawn.planet_attachments == {_CULT: [dyson]}
    ex = drawn.exploration
    assert ex is not None and ex.current is None and ex.queue == []
    assert ex.log[-1]["planet"] == _CULT and ex.log[-1]["cardId"] == dyson
    assert exploration.finish(drawn).exploration is None


def test_human_two_planets_two_draws_both_cards_and_one_finish(
    registry: StaticDataRegistry,
) -> None:
    state = _human_state()
    choice = {deck: _choice_card_id(registry, deck) for deck in ("cultural", "industrial")}
    state.decks.exploration_deck.update({deck: [card] for deck, card in choice.items()})
    opened = exploration.begin_exploration(state, registry, "p1", "000", [_CULT, _IND])
    assert opened.exploration is not None
    assert opened.exploration.queue == [_CULT, _IND] and opened.exploration.current is None
    assert not exploration.draws_itself(opened, registry)

    first = _draw_resolve(opened, registry, _CULT)
    ex = first.exploration
    assert ex is not None and ex.current is None and ex.queue == [_IND]
    assert [e["cardId"] for e in ex.log] == [choice["cultural"]]

    second = exploration.draw(first, registry, _IND)
    option = _first_enabled(second, registry)
    second = exploration.resolve(
        second, registry, option.id, option.params[0][0] if option.params else None
    )
    ex = second.exploration
    assert ex is not None and ex.current is None and ex.queue == []
    assert [e["cardId"] for e in ex.log] == [choice["cultural"], choice["industrial"]]
    assert ex.log[1]["planet"] == _IND
    assert exploration.finish(second).exploration is None


def test_human_two_traits_planet_asks_for_the_deck(registry: StaticDataRegistry) -> None:
    state = _human_state()
    choice = {deck: _choice_card_id(registry, deck) for deck in ("cultural", "industrial")}
    state.decks.exploration_deck.update({deck: [card] for deck, card in choice.items()})
    opened = exploration.begin_exploration(state, registry, "p1", "000", [_DUAL])
    assert opened.exploration is not None
    assert opened.exploration.queue == [_DUAL] and opened.exploration.current is None
    with pytest.raises(ValueError, match="Choose which"):
        exploration.draw(opened, registry, _DUAL)
    drawn = exploration.draw(opened, registry, _DUAL, "industrial")
    assert drawn.exploration is not None and drawn.exploration.current is not None
    assert drawn.exploration.current.deck == "industrial"
    assert drawn.exploration.current.card_id == choice["industrial"]


def _frontier_offer(state: GameState):  # type: ignore[no-untyped-def]
    from src.core import triggers

    return next(o for o in triggers.offers_for(state, "p1") if "frontier" in o.label.lower())


def test_human_frontier_token_is_picked_on_the_map_and_not_drawn_itself(
    registry: StaticDataRegistry,
) -> None:
    from src.core import triggers

    state = _human_state()
    state.systems["001"] = SystemState(position="001", system_id="18", frontier_token=True)
    state.decks.exploration_deck["frontier"] = [_card_id(registry, "Entropic Field")]
    exploration.queue_frontiers(state, registry, "p1", ["001"])
    ex = state.exploration
    assert ex is not None and ex.current is None and ex.frontier_queue == ["001"]
    assert not exploration.draws_itself(state, registry)
    assert state.systems["001"].frontier_token

    offer = _frontier_offer(state)
    state = triggers.accept_offer(state, "p1", offer.id, {"position": "001"})
    ex = state.exploration
    assert ex is not None and ex.current is not None and ex.current.deck == "frontier"
    assert not state.systems["001"].frontier_token


def test_human_several_frontier_tokens_ask_order_each_time(
    registry: StaticDataRegistry,
) -> None:
    from src.core import triggers

    state = _human_state()
    for position in ("001", "002"):
        state.systems[position] = SystemState(
            position=position, system_id="18", frontier_token=True
        )
    state.decks.exploration_deck["frontier"] = [
        _card_id(registry, "Entropic Field"),
        _card_id(registry, "Merchant Station"),
    ]
    exploration.queue_frontiers(state, registry, "p1", ["001", "002"])
    ex = state.exploration
    assert ex is not None and ex.current is None and ex.frontier_queue == ["001", "002"]

    state = triggers.accept_offer(state, "p1", _frontier_offer(state).id, {"position": "002"})
    ex = state.exploration
    assert ex is not None and ex.current is not None and ex.position == "002"
    assert ex.frontier_queue == ["001"]
    state = exploration.resolve(state, registry, "take", "fleet")
    ex = state.exploration
    assert ex is not None and ex.current is None and ex.frontier_queue == ["001"]

    state = triggers.accept_offer(state, "p1", _frontier_offer(state).id, {"position": "001"})
    ex = state.exploration
    assert ex is not None and ex.current is not None and ex.current.deck == "frontier"
    option = _first_enabled(state, registry)
    state = exploration.resolve(
        state, registry, option.id, option.params[0][0] if option.params else None
    )
    assert state.exploration is not None and not state.exploration.frontier_queue
    assert exploration.finish(state).exploration is None


def test_human_frontier_fragments_open_the_next_order_after_a_settle(
    registry: StaticDataRegistry,
) -> None:
    from src.core import triggers

    state = _human_state()
    for position in ("001", "002"):
        state.systems[position] = SystemState(
            position=position, system_id="18", frontier_token=True
        )
    state.decks.exploration_deck["frontier"] = ["urf1", "urf2"]
    exploration.queue_frontiers(state, registry, "p1", ["001", "002"])
    state = triggers.accept_offer(state, "p1", _frontier_offer(state).id, {"position": "002"})
    ex = state.exploration
    assert ex is not None and ex.current is None and ex.frontier_queue == ["001"]
    assert len(state.exploration_outcomes) == 1
    assert state.systems["001"].frontier_token  # the last token waits for the map pick

    state = _settled(state, registry)
    assert state.exploration is not None and state.exploration.current is None
    offer = _frontier_offer(state)
    assert offer.player_id == "p1"
    state = triggers.accept_offer(state, "p1", offer.id, {"position": "001"})
    assert [o["cardId"] for o in state.exploration_outcomes] == ["urf1", "urf2"]
    assert state.exploration is not None
    assert exploration.finish(state).exploration is None


def test_human_freelancers_waits_for_production_then_done(
    registry: StaticDataRegistry,
) -> None:
    state = _human_state(planets={_CULT: {"infantry": 1}})
    state.systems["000"].planet_owners[_CULT] = "p1"
    state.players["p1"].controlled_planets = [_CULT]
    state.decks.exploration_deck["cultural"] = [_card_id(registry, "Freelancers")]
    opened = exploration.begin_exploration(state, registry, "p1", "000", [_CULT])
    drawn = exploration.draw(opened, registry, _CULT)
    produced = exploration.resolve(drawn, registry, "produce")
    assert produced.production_grant is not None
    assert produced.exploration is not None
    with pytest.raises(ValueError, match="production first"):
        exploration.finish(produced)
    done = production.skip_grant(produced)
    assert done.production_grant is None
    settled = _settled(done, registry)
    ex = settled.exploration
    assert ex is not None and ex.current is None and ex.queue == []
    assert ex.log[-1]["cardId"] == _card_id(registry, "Freelancers")
    assert exploration.finish(settled).exploration is None


def test_bot_explorer_still_draws_and_closes_without_a_click(
    registry: StaticDataRegistry,
) -> None:
    state = _state()  # BOT seats
    state.decks.exploration_deck["cultural"] = [_card_id(registry, "Dyson Sphere")]
    done = exploration.begin_exploration(state, registry, "p1", "000", [_CULT])
    assert done.exploration is None
    assert done.planet_attachments == {_CULT: [_card_id(registry, "Dyson Sphere")]}


def test_seat_taken_over_by_a_bot_finishes_the_exploration(
    registry: StaticDataRegistry,
) -> None:
    from src.core import bot_seat

    state = _human_state()
    state.decks.exploration_deck["cultural"] = [_card_id(registry, "Dyson Sphere")]
    opened = exploration.begin_exploration(state, registry, "p1", "000", [_CULT])
    assert opened.exploration is not None and opened.exploration.queue == [_CULT]
    covered = bot_seat.cover_seat(opened, "p1")
    settled = _settled(covered, registry)
    assert settled.exploration is None
    assert settled.planet_attachments == {_CULT: [_card_id(registry, "Dyson Sphere")]}


def test_save_and_load_in_the_middle_keeps_the_human_exploration(
    registry: StaticDataRegistry,
) -> None:
    state = _human_state()
    choice = _choice_card_id(registry, "cultural")
    state.decks.exploration_deck["cultural"] = [choice]
    opened = exploration.begin_exploration(state, registry, "p1", "000", [_CULT])
    loaded = GameState.model_validate_json(opened.model_dump_json())
    assert loaded.exploration is not None and loaded.exploration.queue == [_CULT]
    assert exploration.human_explorer(loaded)

    drawn = exploration.draw(loaded, registry, _CULT)
    reloaded = GameState.model_validate_json(drawn.model_dump_json())
    assert reloaded.exploration is not None and reloaded.exploration.current is not None
    assert reloaded.exploration.current.planet == _CULT
    option = _first_enabled(reloaded, registry)
    resolved = exploration.resolve(
        reloaded, registry, option.id, option.params[0][0] if option.params else None
    )
    assert resolved.exploration is not None and resolved.exploration.current is None
    assert exploration.finish(resolved).exploration is None


def test_undo_restores_an_open_human_exploration_that_goes_on(
    registry: StaticDataRegistry,
) -> None:
    from src.core import player_undo
    from src.core.player_undo import Step

    base = _human_state()
    base.decks.exploration_deck["cultural"] = [_choice_card_id(registry, "cultural")]
    opened = exploration.begin_exploration(base, registry, "p1", "000", [_CULT])
    later = opened.clone()
    later.players["p1"].trade_goods = 3
    chain = [
        Step(1, "initial", None, base),
        Step(2, "invasion:next", "p1", opened),
        Step(3, "tg:p1", "p1", later),
    ]
    restored, branch, label = player_undo.undo(chain, "p1")
    assert branch == 2 and label.startswith("player-undo:p1:")
    assert restored.exploration is not None and restored.exploration.queue == [_CULT]
    assert exploration.human_explorer(restored)
    drawn = exploration.draw(restored, registry, _CULT)
    assert drawn.exploration is not None and drawn.exploration.current is not None


def test_limits_wait_for_done_and_open_the_window_after_it(
    registry: StaticDataRegistry,
) -> None:
    state = _human_state({"carrier": 1, "fighter": 4, "infantry": 1})
    state.active_system = None
    state.tactical_step = None  # the active tactical system has its own capacity gate
    state.decks.exploration_deck["cultural"] = [_choice_card_id(registry, "cultural")]
    opened = exploration.begin_exploration(state, registry, "p1", "000", [_CULT])
    assert _settled(opened, registry).pending_window is None
    drawn = exploration.draw(opened, registry, _CULT)
    option = _first_enabled(drawn, registry)
    resolved = exploration.resolve(
        drawn, registry, option.id, option.params[0][0] if option.params else None
    )
    assert _settled(resolved, registry).pending_window is None
    after_done = _settled(exploration.finish(resolved), registry)
    assert after_done.pending_window is not None
    assert after_done.pending_window.window_type is WindowType.CAPACITY


def test_gain_control_offer_waits_until_done(registry: StaticDataRegistry) -> None:
    from src.core import triggers
    from src.core.game_events import GameEvent, Moment

    state = _human_state()
    state.players["p1"].technologies = ["ie"]
    state.systems["000"].planet_owners[_CULT] = "p1"
    state.players["p1"].controlled_planets = [_CULT]
    triggers.fire(
        state,
        GameEvent.PLANET_CONTROL_GAINED,
        Moment.AFTER,
        subject="p1",
        ctx={"player": "p1", "planet": _CULT, "position": "000", "previous": None},
    )
    offer = next(
        o for o in triggers.offers_for(state, "p1") if "Integrated Economy" in o.label
    )
    state.decks.exploration_deck["cultural"] = [_card_id(registry, "Dyson Sphere")]
    opened = exploration.begin_exploration(state, registry, "p1", "000", [_CULT])
    drawn = exploration.draw(opened, registry, _CULT)
    ex = drawn.exploration
    assert ex is not None and ex.current is None
    assert any(entry["planet"] == _CULT for entry in ex.log)
    with pytest.raises(ValueError, match="Finish exploring"):
        triggers.accept_offer(drawn, "p1", offer.id, {})
    finished = exploration.finish(drawn)
    accepted = triggers.accept_offer(finished, "p1", offer.id, {})
    assert accepted.production_grant is not None


def test_api_flow_from_landing_through_exploration_to_end_of_turn(
    registry: StaticDataRegistry,
) -> None:
    from fastapi.testclient import TestClient

    from src.api.app import create_app
    from src.core.event_store import EventStore
    from tests.setup_helpers import enter_client

    state = _human_state({"infantry": 2})
    state.players["p1"].took_action_this_turn = True
    state.decks.exploration_deck["cultural"] = [_choice_card_id(registry, "cultural")]
    state.decks.exploration_deck["industrial"] = [_choice_card_id(registry, "industrial")]
    grid = _grid()
    started = invasion.begin_invasion(state, grid, registry)
    client: TestClient = enter_client(
        create_app(registry=registry, store=EventStore(":memory:"), initial_state=started)
    )
    committed = client.post(
        "/tactical/invasion/commit",
        json={
            "commits": [
                {"planet": _CULT, "baseType": "infantry", "count": 1},
                {"planet": _IND, "baseType": "infantry", "count": 1},
            ]
        },
    )
    assert committed.status_code == 200, committed.text
    advanced = client.post("/tactical/invasion/next")
    assert advanced.status_code == 200, advanced.text
    view = client.get("/exploration").json()
    assert view["active"] is True and view["current"] is None
    queue = [q["planet"] for q in view["queue"]]
    assert sorted(queue) == sorted([_CULT, _IND])

    for planet in queue:
        drawn = client.post("/exploration/draw", json={"planet": planet})
        assert drawn.status_code == 200, drawn.text
        view = client.get("/exploration").json()
        assert view["current"]["planet"] == planet
        option = next(o for o in view["current"]["options"] if o["enabled"])
        params = option["params"]
        body = {"option": option["id"], "param": params[0]["id"] if params else None}
        resolved = client.post("/exploration/resolve", json=body)
        assert resolved.status_code == 200, resolved.text
        view = client.get("/exploration").json()
        assert view["active"] is True and view["current"] is None

    assert [entry["planet"] for entry in view["log"]] == queue
    assert view["done"] is True
    assert client.post("/exploration/finish").status_code == 200
    assert client.get("/exploration").json()["active"] is False
    assert client.post("/tactical/invasion/next").status_code == 200
    assert client.post("/tactical/end").status_code == 200
    ended = client.post("/turn/end", json={"player_id": "p1"})
    assert ended.status_code == 200, ended.text
    assert client.get("/state").json()["state"]["active_player_id"] == "p2"


def test_human_three_planets_are_drawn_in_the_players_order(registry: StaticDataRegistry) -> None:
    state = _human_state()
    choice = {deck: _choice_card_id(registry, deck) for deck in ("cultural", "industrial")}
    state.decks.exploration_deck["cultural"] = [choice["cultural"], choice["cultural"]]
    state.decks.exploration_deck["industrial"] = [choice["industrial"]]
    opened = exploration.begin_exploration(state, registry, "p1", "000", [_CULT, _IND, _PLAIN])
    assert opened.exploration is not None
    assert opened.exploration.queue == [_CULT, _IND, _PLAIN]

    order = [_PLAIN, _IND, _CULT]
    current = opened
    for planet in order:
        drawn = exploration.draw(current, registry, planet)
        ex = drawn.exploration
        assert ex is not None and ex.current is not None and ex.current.planet == planet
        assert planet not in ex.queue
        current = _resolve_first(drawn, registry)
        assert current.exploration is not None and current.exploration.current is None

    ex = current.exploration
    assert ex is not None and ex.queue == []
    assert [entry["planet"] for entry in ex.log] == order
    assert exploration.finish(current).exploration is None


def test_human_same_card_for_two_planets_keeps_both_entries(
    registry: StaticDataRegistry,
) -> None:
    state = _human_state()
    card = _choice_card_id(registry, "cultural")
    state.decks.exploration_deck["cultural"] = [card, card]
    opened = exploration.begin_exploration(state, registry, "p1", "000", [_CULT, _PLAIN])
    assert opened.exploration is not None

    current = opened
    for planet in (_CULT, _PLAIN):
        drawn = exploration.draw(current, registry, planet)
        ex = drawn.exploration
        assert ex is not None and ex.current is not None
        assert ex.current.card_id == card and ex.current.planet == planet
        current = _resolve_first(drawn, registry)

    ex = current.exploration
    assert ex is not None
    assert [(entry["planet"], entry["cardId"]) for entry in ex.log] == [
        (_CULT, card),
        (_PLAIN, card),
    ]
    assert [entry["cardId"] for entry in current.exploration_outcomes] == [card, card]
    assert current.decks.exploration_discard["cultural"] == [card, card]
    assert exploration.finish(current).exploration is None


def test_human_scanlink_exploration_draws_by_hand(registry: StaticDataRegistry) -> None:
    from src.core import triggers
    from src.core.game_events import GameEvent, Moment

    state = _human_state()
    state.players["p1"].technologies = ["sdn"]
    state.systems["101"] = SystemState(
        position="101",
        system_id=_TILE,
        planet_units={_CULT: {"p1": {"infantry": 1}}},
    )
    card = _choice_card_id(registry, "cultural")
    state.decks.exploration_deck["cultural"] = [card]
    triggers.fire(
        state,
        GameEvent.SYSTEM_ACTIVATED,
        Moment.AFTER,
        subject="p1",
        ctx={"player": "p1", "position": "101"},
    )
    offer = next(o for o in state.pending_offers if "Scanlink" in o.label)
    assert not offer.mandatory and state.exploration is None

    started = triggers.accept_offer(state, "p1", offer.id, {"planet": _CULT})
    ex = started.exploration
    assert ex is not None and ex.queue == [_CULT] and ex.current is None
    assert not exploration.draws_itself(started, registry)

    drawn = _settled(started, registry)
    assert drawn.exploration is not None and drawn.exploration.current is None
    assert drawn.exploration.queue == [_CULT]
    manually = exploration.draw(drawn, registry, _CULT)
    assert manually.exploration is not None and manually.exploration.current is not None
    assert manually.exploration.current.card_id == card
    resolved = _resolve_first(manually, registry)
    assert resolved.exploration is not None and resolved.exploration.log[-1]["cardId"] == card
    assert exploration.finish(resolved).exploration is None


def test_seat_covered_between_first_and_second_draw_continues_automatically(
    registry: StaticDataRegistry,
) -> None:
    from src.core import bot_seat

    state = _human_state()
    first_card = _choice_card_id(registry, "industrial")
    second_card = _card_id(registry, "Dyson Sphere")
    state.decks.exploration_deck["industrial"] = [first_card]
    state.decks.exploration_deck["cultural"] = [second_card]
    opened = exploration.begin_exploration(state, registry, "p1", "000", [_IND, _CULT])
    assert opened.exploration is not None

    resolved = _draw_resolve(opened, registry, _IND)
    assert resolved.exploration is not None
    assert resolved.exploration.current is None and resolved.exploration.queue == [_CULT]
    assert resolved.exploration_outcomes  # only the first card; the second waits for the cover

    covered = bot_seat.cover_seat(resolved, "p1")
    assert not exploration.human_explorer(covered)
    settled = _settled(covered, registry)
    assert settled.exploration is None
    assert settled.planet_attachments == {_CULT: [second_card]}
    assert [entry["cardId"] for entry in settled.exploration_outcomes] == [
        first_card,
        second_card,
    ]


def test_seat_covered_with_a_choice_card_leaves_it_for_the_bot_engine(
    registry: StaticDataRegistry,
) -> None:
    from src.core import bot_seat

    state = _human_state()
    card = _choice_card_id(registry, "cultural")
    second = _choice_card_id(registry, "industrial")
    state.decks.exploration_deck["cultural"] = [card]
    state.decks.exploration_deck["industrial"] = [second]
    opened = exploration.begin_exploration(state, registry, "p1", "000", [_CULT, _IND])
    assert opened.exploration is not None
    drawn = exploration.draw(opened, registry, _CULT)
    ex = drawn.exploration
    assert ex is not None and ex.current is not None and ex.queue == [_IND]

    covered = bot_seat.cover_seat(drawn, "p1")
    settled = _settled(covered, registry)
    ex = settled.exploration
    assert ex is not None and ex.current is not None and ex.current.planet == _CULT
    assert ex.queue == [_IND]
    assert not exploration.human_explorer(settled)

    resolved = _resolve_first(settled, registry)
    ex = resolved.exploration
    assert ex is not None and ex.current is not None and ex.current.planet == _IND
    assert ex.current.card_id == second and ex.queue == []
    # The covering bot keeps going without any click from the person.
    done = _resolve_first(resolved, registry)
    assert done.exploration is None
    assert [entry["cardId"] for entry in done.exploration_outcomes] == [card, second]


def test_missing_explorer_player_is_not_treated_as_human(registry: StaticDataRegistry) -> None:
    state = _human_state()
    state.exploration = ExplorationState(
        player_id="ghost", position="000", queue=[_CULT]
    )
    assert not exploration.human_explorer(state)


def test_missing_explorer_settles_closed_without_drawing_or_gaining(
    registry: StaticDataRegistry,
) -> None:
    state = _human_state()
    card = _choice_card_id(registry, "cultural")
    state.decks.exploration_deck["cultural"] = [card]
    state.exploration = ExplorationState(
        player_id="ghost",
        position="000",
        queue=[_CULT],
        planet_positions={_CULT: "000"},
        pending_gain={_CULT: False},
    )
    settled = _settled(state, registry)
    assert settled.exploration is None
    assert settled.decks.exploration_deck["cultural"] == [card]
    assert settled.decks.exploration_discard.get("cultural", []) == []
    assert _CULT not in settled.systems["000"].planet_owners
    assert _CULT not in settled.players["p1"].controlled_planets
    assert settled.exploration_outcomes == []
    # The game goes on: the next player can open and play an exploration.
    opened = exploration.begin_exploration(settled, registry, "p1", "000", [_CULT])
    assert opened.exploration is not None and opened.exploration.queue == [_CULT]
    assert _draw_resolve(opened, registry, _CULT).exploration is not None


def test_api_undo_and_save_load_between_two_human_draws(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    from fastapi.testclient import TestClient

    from src.api.app import create_app
    from src.core.event_store import EventStore
    from tests.setup_helpers import close_client, enter_client

    state = _human_state()
    culture = _choice_card_id(registry, "cultural")
    industrial = _choice_card_id(registry, "industrial")
    state.decks.exploration_deck["cultural"] = [culture]
    state.decks.exploration_deck["industrial"] = [industrial]
    opened = exploration.begin_exploration(state, registry, "p1", "000", [_CULT, _IND])
    path = tmp_path / "exploration.db"
    store = EventStore(path)
    client: TestClient = enter_client(
        create_app(registry=registry, store=store, initial_state=opened)
    )
    try:
        drawn = client.post("/exploration/draw", json={"planet": _CULT})
        assert drawn.status_code == 200, drawn.text
        view = client.get("/exploration").json()
        assert view["current"]["planet"] == _CULT and [q["planet"] for q in view["queue"]] == [_IND]

        assert client.post("/undo").status_code == 200
        view = client.get("/exploration").json()
        assert view["active"] is True and view["current"] is None
        assert [q["planet"] for q in view["queue"]] == [_CULT, _IND]
        assert view["log"] == []

        assert client.post("/exploration/draw", json={"planet": _CULT}).status_code == 200
        view = client.get("/exploration").json()
        assert view["current"]["planet"] == _CULT
        option = next(o for o in view["current"]["options"] if o["enabled"])
        param = option["params"][0]["id"] if option["params"] else None
        body = {"option": option["id"], "param": param}
        assert client.post("/exploration/resolve", json=body).status_code == 200
        view = client.get("/exploration").json()
        assert view["current"] is None and [q["planet"] for q in view["queue"]] == [_IND]
        assert [(entry["planet"], entry["card"]["cardId"]) for entry in view["log"]] == [
            (_CULT, culture)
        ]
    finally:
        close_client(client)
        store.close()

    reopened_store = EventStore(path)
    reopened: TestClient = enter_client(
        create_app(registry=registry, store=reopened_store)
    )
    try:
        view = reopened.get("/exploration").json()
        assert view["active"] is True and view["current"] is None
        assert [q["planet"] for q in view["queue"]] == [_IND]
        assert [(entry["planet"], entry["card"]["cardId"]) for entry in view["log"]] == [
            (_CULT, culture)
        ]

        assert reopened.post("/exploration/draw", json={"planet": _IND}).status_code == 200
        view = reopened.get("/exploration").json()
        assert view["current"]["planet"] == _IND
        assert view["current"]["card"]["cardId"] == industrial
        option = next(o for o in view["current"]["options"] if o["enabled"])
        param = option["params"][0]["id"] if option["params"] else None
        body = {"option": option["id"], "param": param}
        assert reopened.post("/exploration/resolve", json=body).status_code == 200
        view = reopened.get("/exploration").json()
        assert view["done"] is True
        assert [(entry["planet"], entry["card"]["cardId"]) for entry in view["log"]] == [
            (_CULT, culture),
            (_IND, industrial),
        ]
        assert reopened.post("/exploration/finish").status_code == 200
        assert reopened.get("/exploration").json()["active"] is False
    finally:
        close_client(reopened)
        reopened_store.close()
