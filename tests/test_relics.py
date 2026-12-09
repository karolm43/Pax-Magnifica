"""Relikty (RULES.md 59): formularze, zagrywalność ACTION, efekty pasywne i zdarzeniowe.

Odpowiednik smoke testu kart akcji: dla WSZYSTKICH reliktów aktywnej talii sprawdza formularz i
zagrywalność, a dla zakodowanych efektów - skutek na stanie (relikt zostaje, wyczerpuje się albo
jest purge'owany).
"""

from __future__ import annotations

import random
from collections.abc import Iterator
from typing import Any, Literal, cast

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.demo_map import build_demo_grid
from src.core import (
    agenda_phase,
    battle,
    battle_rerolls,
    board_graph,
    control,
    economy,
    exhaust,
    objectives,
    offer_inputs,
    offers,
    payment,
    planet_stats,
    production,
    relic_actions,
    relic_cards,
    relic_planets,
    relics,
    rules_hooks,
    secret_objectives,
    space_cannon,
    technology,
    timing,
    triggers,
    unit_ops,
    variants,
)
from src.core.event_store import EventStore
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    GameState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
    WindowType,
)
from src.core.objectives import deck_card_ids
from src.core.production import ProductionOrder
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from tests.pax_kit import bound_registry
from tests.rulings import ruling
from tests.test_battle import _afb_assigned
from tests.test_pax_ruling_coverage import pax_ruling

# Relikty z nagłówkiem „ACTION:” w tekście karty (assets/data/relics, aktywne źródła).
ACTION_RELICS = {
    "codex", "dynamiscore", "nanoforge", "stellarconverter", "titanprototype",
    "bookoflatvinia", "circletofthevoid", "thesilverflame",
}


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True, scope="module")
def _grid(registry: StaticDataRegistry) -> Iterator[None]:
    grid = build_demo_grid(registry)
    previous = board_graph._PROVIDER
    board_graph.bind_grid_provider(lambda: grid)
    yield
    board_graph.bind_grid_provider(previous)


def _state(registry: StaticDataRegistry, held: list[str]) -> GameState:
    """p1 (aktywny, z relikwiami ``held``) i p2 na mapie demo, każdy z 3 systemami i planetami."""
    grid = build_demo_grid(registry)
    systems = {
        pos: SystemState(position=pos, system_id=grid.system_id_at(pos))
        for pos in sorted(grid.positions)
    }
    for owner, positions in (("p1", ("101", "102", "103")), ("p2", ("104", "105", "106"))):
        for position in positions:
            system = systems[position]
            for planet in registry.systems[system.system_id].planets:
                system.planet_owners[planet] = owner
                system.planet_units[planet] = {owner: {"infantry": 1}}
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="sol", home_position="103",
                commodity_value=3, relics=list(held),
            ),
            "p2": PlayerState(
                player_id="p2", color="blue", faction="arborec", home_position="105",
                commodity_value=2,
            ),
        },
        systems=systems,
    )
    for pid, player in state.players.items():
        player.controlled_planets = [
            p for s in systems.values() for p, o in s.planet_owners.items() if o == pid
        ]
    return state


def _first_planet(state: GameState) -> tuple[str, str]:
    """Pierwsza pozycja systemu z planetą p1 i jej id."""
    for position, system in state.systems.items():
        for planet, owner in system.planet_owners.items():
            if owner == "p1":
                return position, planet
    raise AssertionError("brak planety p1")


def _pick(inputs: list[dict[str, Any]], key: str) -> Any:
    item = next(i for i in inputs if i["key"] == key)
    return item["options"][0]["value"]


# ------------------------------------------------------------------------------ wszystkie relikty


@ruling("R_relics/rules-reference/3")
def test_every_relic_has_form_and_playability(registry: StaticDataRegistry) -> None:
    ids = deck_card_ids(registry, "relic")
    assert ids, "talia reliktów jest pusta"
    state = _state(registry, ids)
    rows = {row["relic_id"]: row for row in relic_cards.playability(state, registry, "p1")}
    assert set(rows) == set(ids)
    for relic_id in ids:
        info = relic_actions.form(state, registry, "p1", relic_id)
        assert info["kind"] == ("action" if relic_id in ACTION_RELICS else "passive"), relic_id
        assert info["name"] and info["text"]
        row = rows[relic_id]
        assert row["kind"] == info["kind"]
        if info["kind"] == "passive":
            assert row["playable"] is False and row["reason"]


def test_action_relic_set_matches_card_text(registry: StaticDataRegistry) -> None:
    found = {
        r for r in deck_card_ids(registry, "relic") if relic_actions.is_action_relic(registry, r)
    }
    assert found == ACTION_RELICS


def test_playing_unowned_or_passive_relic_is_rejected(registry: StaticDataRegistry) -> None:
    state = _state(registry, ["shard"])
    with pytest.raises(ValueError):
        relic_cards.play_relic(state, registry, "p1", "codex")  # nie ma go
    with pytest.raises(ValueError):
        relic_cards.play_relic(state, registry, "p1", "shard")  # pasywny


def test_relic_action_only_on_own_turn(registry: StaticDataRegistry) -> None:
    state = _state(registry, ["dynamiscore"])
    state.active_player_id = "p2"
    row = relic_cards.playability(state, registry, "p1")[0]
    assert row["playable"] is False and row["reason"]


# ------------------------------------------------------------------------------ efekty ACTION


def test_dynamis_core_passive_and_action(registry: StaticDataRegistry) -> None:
    state = _state(registry, ["dynamiscore"])
    assert economy.commodity_value(state, "p1") == 5  # 3 + 2 z karty
    state.players["p1"].commodities = 5
    new_state, implemented = relic_cards.play_relic(state, registry, "p1", "dynamiscore")
    assert implemented
    player = new_state.players["p1"]
    assert player.trade_goods == 5  # TG równe commodity value Z bonusem (liczone przed purge)
    assert "dynamiscore" not in player.relics and "dynamiscore" in new_state.decks.purged
    assert player.commodities == 3  # nadmiar wraca do puli po utracie karty
    assert player.took_action_this_turn
    assert state.players["p1"].trade_goods == 0  # wejście nie zmutowane


def test_codex_takes_cards_from_discard(registry: StaticDataRegistry) -> None:
    state = _state(registry, ["codex"])
    discard = deck_card_ids(registry, "action_card")[:5]
    state.decks.action_card_discard = list(discard)
    # Talia nie może być pusta: pusty stos odrzuconych tasuje się w talię od razu (C_relics).
    state.decks.action_card_deck = deck_card_ids(registry, "action_card")[5:6]
    new_state, _ = relic_cards.play_relic(
        state, registry, "p1", "codex", {"cards": [discard[0], discard[3]]}
    )
    assert sorted(new_state.players["p1"].private.action_cards) == sorted([discard[0], discard[3]])
    assert len(new_state.decks.action_card_discard) == 3
    assert "codex" not in new_state.players["p1"].relics
    with pytest.raises(ValueError):
        relic_cards.play_relic(state, registry, "p1", "codex", {"cards": ["no_such_card"]})
    with pytest.raises(ValueError):
        relic_cards.play_relic(state, registry, "p1", "codex", {"cards": discard[:4]})


def test_book_of_latvinia_gives_speaker_without_all_specialties(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry, ["bookoflatvinia"])
    state.speaker_id = "p2"
    new_state, implemented = relic_cards.play_relic(state, registry, "p1", "bookoflatvinia")
    assert implemented
    assert new_state.speaker_id == "p1"
    assert new_state.players["p1"].victory_points == 0
    assert "bookoflatvinia" in new_state.decks.purged


def test_book_of_latvinia_gives_vp_with_all_four_specialties(registry: StaticDataRegistry) -> None:
    state = _state(registry, ["bookoflatvinia"])
    by_color: dict[str, str] = {}
    for planet_id, planet in registry.planets.items():
        for spec in planet.tech_specialties or []:
            by_color.setdefault(spec.upper(), planet_id)
    assert {"BIOTIC", "CYBERNETIC", "PROPULSION", "WARFARE"} <= set(by_color)
    system = state.systems["101"]
    for planet_id in by_color.values():
        system.planet_owners[planet_id] = "p1"
    new_state, _ = relic_cards.play_relic(state, registry, "p1", "bookoflatvinia")
    assert new_state.players["p1"].victory_points == 1


def test_nano_forge_attaches_and_makes_planet_legendary(registry: StaticDataRegistry) -> None:
    state = _state(registry, ["nanoforge"])
    # Własna planeta nielegendarna i nie-domowa (planety demo p1 to dom i legenda).
    plain = next(
        p for p in state.systems["104"].planet_owners
        if not registry.planets[p].legendary_ability_name
        and p not in {"jord", "nestphar"}
    )
    state.systems["104"].planet_owners[plain] = "p1"
    form = relic_actions.form(state, registry, "p1", "nanoforge")
    planet = _pick(form["inputs"], "planet")
    assert planet == plain
    before = planet_stats.planet_stats(state, registry, planet)
    assert before is not None
    new_state, _ = relic_cards.play_relic(state, registry, "p1", "nanoforge", {"planet": planet})
    after = planet_stats.planet_stats(new_state, registry, planet)
    assert after is not None
    assert after.resources == before.resources + 2 and after.influence == before.influence + 2
    assert planet_stats.is_legendary(new_state, registry, planet)
    assert "nanoforge" not in new_state.players["p1"].relics
    assert new_state.planet_attachments[planet] == ["nanoforge"]
    # Po przyczepieniu akcji nie da się powtórzyć (karty nie ma już przed graczem).
    with pytest.raises(ValueError):
        relic_cards.play_relic(
            new_state.model_copy(update={"players": new_state.players}), registry, "p1",
            "nanoforge", {"planet": planet},
        )


def test_circlet_exhausts_and_blocks_when_exhausted(registry: StaticDataRegistry) -> None:
    state = _state(registry, ["circletofthevoid"])
    state.systems["102"].frontier_token = True
    row = relic_cards.playability(state, registry, "p1")[0]
    assert row["playable"] is True
    new_state, _ = relic_cards.play_relic(
        state, registry, "p1", "circletofthevoid", {"position": "102"}
    )
    assert "circletofthevoid" in new_state.players["p1"].exhausted_relics
    assert "circletofthevoid" in new_state.players["p1"].relics
    blocked = relic_cards.playability(
        new_state.model_copy(update={"active_player_id": "p1"}), registry, "p1"
    )[0]
    assert blocked["playable"] is False


def test_circlet_rejects_frontier_with_foreign_ships(registry: StaticDataRegistry) -> None:
    state = _state(registry, ["circletofthevoid"])
    state.systems["102"].frontier_token = True
    state.systems["102"].space_units = {"p2": {"destroyer": 1}}
    with pytest.raises(ValueError):
        relic_cards.play_relic(state, registry, "p1", "circletofthevoid", {"position": "102"})


def test_stellar_converter_destroys_adjacent_planet(registry: StaticDataRegistry) -> None:
    state = _state(registry, ["stellarconverter"])
    grid = build_demo_grid(registry)
    source = "101"
    state.systems[source].space_units = {"p1": {"dreadnought": 1}}
    target_pos = next(
        pos for pos in sorted(grid.neighbors(source))
        if pos in ("104", "105", "106")
        and any(
            registry.planets[p].legendary_ability_name is None
            for p in registry.systems[state.systems[pos].system_id].planets
        )
    ) if any(p in ("104", "105", "106") for p in grid.neighbors(source)) else None
    if target_pos is None:
        pytest.skip("mapa demo: system 101 nie sąsiaduje z żadnym systemem p2")
    form = relic_actions.form(state, registry, "p1", "stellarconverter")
    options = form["inputs"][0]["options"]
    assert options, "brak legalnego celu mimo okrętu z Bombardment obok"
    planet = options[0]["value"]
    new_state, _ = relic_cards.play_relic(
        state, registry, "p1", "stellarconverter", {"planet": planet}
    )
    destroyed = [s for s in new_state.systems.values() if planet in s.destroyed_planets]
    assert len(destroyed) == 1
    assert planet not in destroyed[0].planet_owners
    assert planet not in destroyed[0].planet_units
    assert "stellarconverter" in new_state.decks.purged


# ------------------------------------------------------------------------------ Silver Flame


class _Rng:
    def __init__(self, value: int) -> None:
        self.value = value

    def randint(self, _low: int, _high: int) -> int:
        return self.value


def test_silver_flame_roll_ten_gives_vp(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.core.hooks import relics_actions

    monkeypatch.setattr(relics_actions, "next_rng", lambda _s: _Rng(10))
    state = _state(registry, ["thesilverflame"])
    new_state, implemented = relic_cards.play_relic(state, registry, "p1", "thesilverflame")
    assert implemented
    assert new_state.players["p1"].victory_points == 1
    assert "thesilverflame" in new_state.decks.purged
    assert new_state.table_roll is not None and new_state.table_roll["dice"] == [10]


def test_silver_flame_failure_purges_home_system(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.core.hooks import relics_actions

    monkeypatch.setattr(relics_actions, "next_rng", lambda _s: _Rng(4))
    state = _state(registry, ["thesilverflame"])
    home = state.systems["103"]
    home.space_units = {"p1": {"destroyer": 1}}
    new_state, _ = relic_cards.play_relic(state, registry, "p1", "thesilverflame")
    assert new_state.players["p1"].victory_points == 0
    assert "103" not in new_state.systems  # R_purge: the tile is removed from the game
    assert new_state.purged_systems == ["103"]
    assert new_state.fracture.in_play


# ------------------------------------------------------ The Silver Flame (PAX, T-0241)


def _pax_state(registry: StaticDataRegistry, held: list[str]) -> GameState:
    """``_state`` with the PAX content set (the variant gates read the bound registry)."""
    state = _state(registry, held)
    state.decks.content_set = variants.PAX
    return state


def test_silver_flame_pax_ten_purges_the_card_and_gives_a_point(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.core.hooks import relics_pax_b

    monkeypatch.setattr(relics_pax_b, "next_rng", lambda _s: _Rng(10))
    state = _pax_state(pax_registry, ["thesilverflame"])
    with bound_registry(pax_registry):
        new_state, implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "thesilverflame"
        )
    assert implemented
    player = new_state.players["p1"]
    assert player.victory_points == 1
    assert "thesilverflame" in new_state.decks.purged
    assert player.placed_relics == []  # a 10 purges the card, it is not placed next to the board
    assert "103" in new_state.systems  # the home system survives
    assert new_state.table_roll is not None and new_state.table_roll["dice"] == [10]


def test_silver_flame_pax_failure_places_the_card_next_to_the_board(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.core import transaction
    from src.core.hooks import relics_pax_b

    monkeypatch.setattr(relics_pax_b, "next_rng", lambda _s: _Rng(4))
    state = _pax_state(pax_registry, ["thesilverflame"])
    with bound_registry(pax_registry):
        new_state, _ = relic_cards.play_relic(
            state, pax_registry, "p1", "thesilverflame"
        )
        assert transaction.tradable_relics(new_state, "p1", "p2") == []
    player = new_state.players["p1"]
    assert player.victory_points == 0
    assert player.relics == [] and player.placed_relics == ["thesilverflame"]
    assert "thesilverflame" not in new_state.decks.purged
    assert "103" not in new_state.systems and new_state.purged_systems == ["103"]
    assert new_state.fracture.in_play
    assert new_state.table_roll is not None and new_state.table_roll["dice"] == [4]
    # The card next to the board is not usable any more (not in front of the player, no proxy).
    assert relic_actions.usable(new_state, "p1", "thesilverflame") is False
    with pytest.raises(ValueError):
        relic_cards.play_relic(new_state, pax_registry, "p1", "thesilverflame")


def test_silver_flame_pax_scoring_needs_a_planet_in_a_home_system(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.core.hooks import relics_pax_b

    monkeypatch.setattr(relics_pax_b, "next_rng", lambda _s: _Rng(4))
    state = _pax_state(pax_registry, ["thesilverflame"])
    with bound_registry(pax_registry):
        new_state, _ = relic_cards.play_relic(
            state, pax_registry, "p1", "thesilverflame"
        )
        # The purged home system blocks public scoring...
        assert objectives.controls_home_planets(new_state, pax_registry, "p1") is False
        # ...and a planet outside every home system does not unlock it...
        assert "industrex" in new_state.systems["102"].planet_owners  # p1's, not a home planet
        assert objectives.controls_home_planets(new_state, pax_registry, "p1") is False
        # ...but a planet in a player's home system does (Mentak's Moll Primus, tile 104).
        new_state.players["p2"].faction = "mentak"
        new_state.systems["104"].planet_owners["mollprimus"] = "p1"
        assert objectives.controls_home_planets(new_state, pax_registry, "p1") is True
        # The gate is the one the scoring path uses.
        objective_id = deck_card_ids(
            pax_registry, "public_stage_1_objective", new_state
        )[0]
        new_state.objectives.revealed = [objective_id]
        with pytest.raises(ValueError) as error:
            objectives.score_public(
                new_state, pax_registry, grid_from_state(new_state, pax_registry),
                "p1", objective_id, ignore_phase=True,
            )
        assert "cannot score public objectives" not in str(error.value)


def test_silver_flame_pax_scoring_accepts_any_planet_of_a_home_system(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The card says "a planet in a player's home system", not "the home faction's planets"."""
    from src.core.hooks import relics_pax_b

    monkeypatch.setattr(relics_pax_b, "next_rng", lambda _s: _Rng(4))
    state = _pax_state(pax_registry, ["thesilverflame"])
    state.players["p2"].faction = "mentak"  # home tile 02 sits on position 104
    state.systems["104"].added_planets = ["vefutii"]  # a planet placed into the home system
    state.systems["104"].planet_owners["vefutii"] = "p1"
    with bound_registry(pax_registry):
        new_state, _ = relic_cards.play_relic(
            state, pax_registry, "p1", "thesilverflame"
        )
        assert objectives.controls_home_planets(new_state, pax_registry, "p1") is True


def test_silver_flame_pax_scoring_counts_an_off_board_home(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ghost/Crimson homes are off the board: their home planets live in ``offboard_planets``."""
    from src.core.hooks import relics_pax_b

    monkeypatch.setattr(relics_pax_b, "next_rng", lambda _s: _Rng(4))
    state = _pax_state(pax_registry, ["thesilverflame"])
    state.players["p2"].faction = "ghost"
    state.players["p2"].home_position = "105"
    creuss = pax_registry.factions["ghost"].home_planets[0]
    state.offboard_planets = {creuss: "p1"}
    with bound_registry(pax_registry):
        new_state, _ = relic_cards.play_relic(
            state, pax_registry, "p1", "thesilverflame"
        )
        assert objectives.controls_home_planets(new_state, pax_registry, "p1") is True
        new_state.offboard_planets = {creuss: "p2"}
        assert objectives.controls_home_planets(new_state, pax_registry, "p1") is False


def test_silver_flame_official_failure_grants_no_scoring_permission(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.core.hooks import relics_actions

    monkeypatch.setattr(relics_actions, "next_rng", lambda _s: _Rng(4))
    state = _state(registry, ["thesilverflame"])
    new_state, _ = relic_cards.play_relic(state, registry, "p1", "thesilverflame")
    assert "thesilverflame" in new_state.decks.purged
    assert new_state.players["p1"].placed_relics == []
    new_state.players["p2"].faction = "mentak"
    new_state.systems["104"].planet_owners["mollprimus"] = "p1"
    assert objectives.controls_home_planets(new_state, registry, "p1") is False


# ------------------------------------------------ Metali Void Armaments (PAX, T-0241)


def _armaments_state(
    registry: StaticDataRegistry,
    *,
    own: tuple[str, int] = ("carrier", 3),
    theirs: tuple[str, int] = ("destroyer", 1),
) -> GameState:
    """Space combat in 101 (Beta Rift, no planets) plus 3 planetless systems and 1 hyperlane.

    The combat is in ROUND 2: round 1's offer belongs to the start-of-combat window and is
    exercised through ``battle.start_combat`` (``_armaments_start_state``).

    Planetless: 101 (Beta Rift), 104 -> Entropic Scar (114), 105 -> Empty System (46).
    Not counted: 106 -> a hyperlane tile (83a), 000 Mecatol Rex and 102/103 have planets.
    """
    state = _pax_state(registry, ["metalivoidarmaments"])
    state.systems["101"].space_units = {
        "p1": {own[0]: own[1]}, "p2": {theirs[0]: theirs[1]},
    }
    state.systems["104"].system_id = "114"
    state.systems["105"].system_id = "46"
    state.systems["106"].system_id = "83a"
    state.active_combat = ActiveCombat(
        kind="space", position="101", attacker="p1", defender="p2", round=2
    )
    return state


def _armaments_start_state(
    registry: StaticDataRegistry,
    *,
    own: tuple[str, int] = ("destroyer", 1),
    theirs: tuple[str, int] = ("destroyer", 1),
) -> GameState:
    """The same board before the combat starts (``start_combat`` fires the round-1 window)."""
    state = _armaments_state(registry, own=own, theirs=theirs)
    state.active_combat = None
    state.active_system = "101"
    state.tactical_step = TacticalStep.SPACE_COMBAT
    return state


def _open_armaments_round(state: GameState, registry: StaticDataRegistry) -> None:
    """Fires the round-start window on ``state`` (mutates it, as ``begin_round_in_place`` does)."""
    battle.begin_round_in_place(state, grid_from_state(state, registry))


def _accept_armaments(state: GameState, registry: StaticDataRegistry) -> GameState:
    offer = next(o for o in state.pending_offers if o.player_id == "p1")
    accepted = triggers.accept_offer(state, "p1", offer.id, {})
    return battle.resume_parked(accepted, registry)


def test_armaments_pax_rolls_one_die_per_planetless_system(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.core.hooks import relics_pax_b

    monkeypatch.setattr(relics_pax_b, "next_rng", lambda _s: _Rng(3))
    state = _armaments_state(pax_registry)
    with bound_registry(pax_registry):
        _open_armaments_round(state, pax_registry)
        assert [offer.player_id for offer in state.pending_offers] == ["p1"]
        accepted = _accept_armaments(state, pax_registry)
    assert accepted.table_roll is not None
    assert accepted.table_roll["dice"] == [3, 3, 3]  # hyperlane and frontier-less only
    assert accepted.table_roll["label"] == "Metali Void Armaments"
    assert "metalivoidarmaments" in accepted.decks.purged
    # 3 hits: the destroyer absorbs 1, the excess 2 go to the owner's carrier.
    assert accepted.active_combat is not None
    assert accepted.active_combat.pending_hits == {"p2": 1, "p1": 2}


def test_armaments_pax_skips_a_system_with_a_frontier_token(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.core.hooks import relics_pax_b

    monkeypatch.setattr(relics_pax_b, "next_rng", lambda _s: _Rng(3))
    state = _armaments_state(pax_registry)
    state.systems["104"].frontier_token = True
    with bound_registry(pax_registry):
        _open_armaments_round(state, pax_registry)
        accepted = _accept_armaments(state, pax_registry)
    assert accepted.table_roll is not None
    assert accepted.table_roll["dice"] == [3, 3]
    assert accepted.active_combat is not None
    assert accepted.active_combat.pending_hits == {"p2": 1, "p1": 1}


def test_armaments_pax_without_opponent_non_fighter_ships_hits_the_owner(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.core.hooks import relics_pax_b

    monkeypatch.setattr(relics_pax_b, "next_rng", lambda _s: _Rng(3))
    state = _armaments_state(pax_registry, theirs=("fighter", 2))
    with bound_registry(pax_registry):
        _open_armaments_round(state, pax_registry)
        accepted = _accept_armaments(state, pax_registry)
    assert accepted.active_combat is not None
    assert accepted.active_combat.pending_hits == {"p1": 3}


def test_armaments_pax_excess_is_lost_without_owner_non_fighter_ships(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The owner's fighters cannot take the excess: the hit the carrier would have taken is gone."""
    from src.core.hooks import relics_pax_b

    monkeypatch.setattr(relics_pax_b, "next_rng", lambda _s: _Rng(3))
    state = _armaments_state(pax_registry, own=("fighter", 3))
    with bound_registry(pax_registry):
        _open_armaments_round(state, pax_registry)
        accepted = _accept_armaments(state, pax_registry)
    assert accepted.active_combat is not None
    assert accepted.active_combat.pending_hits == {"p2": 1}


def test_armaments_pax_counts_a_destroyed_planet_as_absent(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.core.hooks import relics_pax_b

    monkeypatch.setattr(relics_pax_b, "next_rng", lambda _s: _Rng(3))
    state = _armaments_state(pax_registry)
    state.systems["102"].destroyed_planets = ["industrex"]
    with bound_registry(pax_registry):
        _open_armaments_round(state, pax_registry)
        accepted = _accept_armaments(state, pax_registry)
    assert accepted.table_roll is not None
    assert accepted.table_roll["dice"] == [3, 3, 3, 3]


def test_armaments_pax_decline_keeps_the_card(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.core.hooks import relics_pax_b

    monkeypatch.setattr(relics_pax_b, "next_rng", lambda _s: _Rng(3))
    state = _armaments_state(pax_registry)
    with bound_registry(pax_registry):
        _open_armaments_round(state, pax_registry)
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        declined = triggers.decline_offer(state, "p1", offer.id)
    assert "metalivoidarmaments" in declined.players["p1"].relics
    assert declined.table_roll is None
    assert declined.active_combat is not None
    assert declined.active_combat.start_hits == {}


def test_armaments_pax_sustain_damage_is_counted_for_the_opponent(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A dreadnought can cancel 1 of the directed hits with SUSTAIN DAMAGE and take the other."""
    from src.core.hooks import relics_pax_b

    monkeypatch.setattr(relics_pax_b, "next_rng", lambda _s: _Rng(3))
    state = _armaments_state(pax_registry, theirs=("dreadnought", 1))
    with bound_registry(pax_registry):
        _open_armaments_round(state, pax_registry)
        accepted = _accept_armaments(state, pax_registry)
        assert accepted.active_combat is not None
        combat = accepted.active_combat
        assert combat.pending_hits == {"p2": 2, "p1": 1}
        # The dreadnought absorbs both hits: one SUSTAIN DAMAGE, one destroys it.
        grid = grid_from_state(accepted, pax_registry)
        assigned = battle.assign_combat_hits(
            accepted, grid, pax_registry, "p2",
            sustain={"dreadnought": 1}, destroy={}, destroy_damaged={"dreadnought": 1},
        )
    assert assigned.systems["101"].space_units.get("p2", {}).get("dreadnought", 0) == 0


# --- Round 1: the start-of-combat window, before ANTI-FIGHTER BARRAGE -------------------------


def _purge_offer(state: GameState) -> Any:
    """The card's own offer (the kept official AFB offer has an "Armaments" label too)."""
    return next(o for o in state.pending_offers if "purge" in o.label)


def test_armaments_pax_round_one_offer_comes_before_afb(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R_space_combat 11-12, 48: round 1 is the start-of-combat window, before AFB."""
    from src.core.hooks import relics_pax_b

    monkeypatch.setattr(relics_pax_b, "next_rng", lambda _s: _Rng(3))
    grid = build_demo_grid(pax_registry)
    state = _armaments_start_state(pax_registry)
    with bound_registry(pax_registry):
        started = battle.start_combat(state, grid, pax_registry)
        assert started.active_combat is not None
        assert started.active_combat.round == 1
        assert started.active_combat.step is CombatStep.TRIGGERS  # AFB not reached yet
        # Both Armaments abilities are offered: the kept official AFB and the PAX purge.
        assert any("purge" in o.label for o in started.pending_offers)
        assert any("barrage" in o.label.lower() for o in started.pending_offers)
        accepted = triggers.accept_offer(started, "p1", _purge_offer(started).id, {})
        # A purged card leaves no live offer behind (its AFB offer is withdrawn too).
        assert accepted.pending_offers == []
        resumed = battle.resume_parked(accepted, pax_registry)
    assert resumed.active_combat is not None
    # The card's hits are assigned before AFB (start-of-combat hits, not round-start ones).
    assert resumed.active_combat.start_assign is True
    assert resumed.active_combat.pending_hits == {"p2": 1, "p1": 1}


def test_armaments_pax_round_one_offer_survives_a_fatal_afb(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The offer exists even in a combat AFB would end - it is made before AFB resolves."""
    from src.core.hooks import relics_pax_b

    monkeypatch.setattr(relics_pax_b, "next_rng", lambda _s: _Rng(3))
    monkeypatch.setattr(
        battle, "roll_dice", lambda _s, count, _sides=10: (_s, [10] * count)
    )
    grid = build_demo_grid(pax_registry)
    state = _armaments_start_state(
        pax_registry, own=("destroyer", 1), theirs=("fighter", 2)
    )
    with bound_registry(pax_registry):
        started = battle.start_combat(state, grid, pax_registry)
        declined = triggers.decline_offer(started, "p1", _purge_offer(started).id)
        # The kept official AFB offer is still open; decline it too so the combat can go on.
        afb = next(o for o in declined.pending_offers if "barrage" in o.label.lower())
        cleared = triggers.decline_offer(declined, "p1", afb.id)
        at_afb = battle.resume_parked(cleared, pax_registry)
        assert at_afb.active_combat is not None
        assert at_afb.active_combat.step is CombatStep.AFB
        ended = _afb_assigned(at_afb, pax_registry)
    assert ended.active_combat is not None
    assert ended.active_combat.step is CombatStep.DONE


def test_armaments_official_game_has_no_round_start_offer(
    registry: StaticDataRegistry,
) -> None:
    state = _armaments_state(registry)
    state.decks.content_set = variants.OFFICIAL
    with bound_registry(registry):
        _open_armaments_round(state, registry)
    assert state.pending_offers == []


def test_armaments_pax_keeps_the_official_anti_fighter_barrage(
    pax_registry: StaticDataRegistry, registry: StaticDataRegistry
) -> None:
    state = _armaments_state(pax_registry)
    with bound_registry(pax_registry):
        assert rules_hooks.forbidden(
            rules_hooks.POINT_COMBAT_AFB_GRANTED, state, "p1"
        ) == {"6:3"}
    official = _armaments_state(registry)
    official.decks.content_set = variants.OFFICIAL
    with bound_registry(registry):
        assert rules_hooks.forbidden(
            rules_hooks.POINT_COMBAT_AFB_GRANTED, official, "p1"
        ) == {"6:3"}


# ------------------------------------------------------------------------------ pasywne


def test_shard_vp_on_gain_and_loss(registry: StaticDataRegistry) -> None:
    state = _state(registry, [])
    state.players["p2"].relics = ["shard"]
    relics.transfer(state, "p2", "p1", "shard")
    assert state.players["p1"].victory_points == 1  # „when you gain this card”
    assert state.players["p2"].victory_points == -1  # „when you lose this card”
    assert state.objectives.point_sources["relics:shard"] == {"p1": 1, "p2": -1}
    assert state.players["p1"].relics == ["shard"] and not state.players["p2"].relics


def test_shard_passes_with_legendary_planet(registry: StaticDataRegistry) -> None:
    legendary = next(
        pid for pid, p in registry.planets.items() if p.legendary_ability_name
    )
    state = _state(registry, [])
    state.players["p2"].relics = ["shard"]
    state.systems["104"].planet_owners[legendary] = "p2"
    control.set_planet_control(state, "104", legendary, "p1", registry)
    assert state.players["p1"].relics == ["shard"]
    assert state.players["p1"].victory_points == 1
    assert state.players["p2"].victory_points == -1


def test_shard_passes_with_planet_in_home_system(registry: StaticDataRegistry) -> None:
    state = _state(registry, [])
    state.players["p2"].relics = ["shard"]
    home_planet = next(iter(state.systems["105"].planet_owners))
    control.set_planet_control(state, "105", home_planet, "p1", registry)
    assert state.players["p1"].relics == ["shard"]


# ------------------------------------------------------------------ Shard copies (T-0245)


def _pax_shard_state(pax: StaticDataRegistry, copies: int) -> GameState:
    """Empty p1/p2 board in a PAX game that owns ``copies`` Shard of the Throne cards."""
    state = _state(pax, [])
    state.decks.content_set = "pax-1.0"
    state.decks.pax_shard_copies = copies
    return state


def test_pax_shard_draws_number_the_physical_copies() -> None:
    """Two drawn Shard copies are two different cards (numbers 1..N), the state id stays one."""
    pax = StaticDataRegistry(content_set=variants.PAX)
    with bound_registry(pax):
        state = _pax_shard_state(pax, 2)
        relics.ensure_relic_deck(state, pax, random.Random(11))
        assert state.decks.relic_deck.count("shard") == 2
        queue = list(state.decks.relic_copy_queue["shard"])
        assert sorted(queue) == [1, 2]
        # Draw the two Shard slots in deck order: each draw takes the next copy number.
        while "shard" in state.decks.relic_deck:
            while state.decks.relic_deck[0] != "shard":
                state.decks.relic_deck.pop(0)
            assert relics.draw_relic(state, pax, "p1") == "shard"
        assert state.players["p1"].relics == ["shard", "shard"]
        # Ascending numbers = the order of the relic's occurrences in the hand, so the rack's
        # n-th chip is the n-th number even when the deck yielded them out of order.
        assert state.players["p1"].relic_copies["shard"] == sorted(queue)
        assert sorted(state.players["p1"].relic_copies["shard"]) == [1, 2]
        # The reveal names the copy that was drawn, so the scene can show its own lore.
        assert state.relic_reveal is not None
        assert state.relic_reveal["copy"] == queue[-1]
        # Rules unchanged: each copy gained its own victory point.
        assert state.players["p1"].victory_points == 2


def test_pax_shard_transfer_moves_exactly_one_numbered_copy() -> None:
    """The transferred card is the same physical copy at the new owner; VP and votes follow
    the number of copies, not the display numbers."""
    pax = StaticDataRegistry(content_set=variants.PAX)
    with bound_registry(pax):
        state = _pax_shard_state(pax, 3)
        state.players["p1"].relics = ["shard", "shard"]
        state.players["p1"].relic_copies = {"shard": [1, 3]}
        state.players["p1"].victory_points = 2
        assert agenda_phase.extra_votes(state, pax, "p1", base_votes=1) == 4
        relics.transfer(state, "p1", "p2", "shard", registry=pax)
        assert state.players["p1"].relics == ["shard"]
        assert state.players["p1"].relic_copies == {"shard": [3]}
        assert state.players["p2"].relics == ["shard"]
        assert state.players["p2"].relic_copies == {"shard": [1]}
        assert state.players["p1"].victory_points == 1
        assert state.players["p2"].victory_points == 1
        assert agenda_phase.extra_votes(state, pax, "p1", base_votes=1) == 2
        assert agenda_phase.extra_votes(state, pax, "p2", base_votes=1) == 2
        # A copy received into a hand that already has a higher number keeps the list
        # ascending, so the n-th occurrence still pairs with the n-th number (rack).
        relics.transfer(state, "p2", "p1", "shard", registry=pax)
        assert state.players["p1"].relics == ["shard", "shard"]
        assert state.players["p1"].relic_copies == {"shard": [1, 3]}
        assert state.players["p2"].relic_copies == {}


def test_pax_shard_purge_removes_one_copy_number() -> None:
    pax = StaticDataRegistry(content_set=variants.PAX)
    with bound_registry(pax):
        state = _pax_shard_state(pax, 3)
        state.players["p1"].relics = ["shard", "shard"]
        state.players["p1"].relic_copies = {"shard": [2, 3]}
        relics.purge_relic(state, "p1", "shard", registry=pax)
        assert state.players["p1"].relics == ["shard"]
        assert state.players["p1"].relic_copies == {"shard": [3]}
        assert "shard" in state.decks.purged


def test_official_shard_has_no_copy_numbers(registry: StaticDataRegistry) -> None:
    """An official game keeps the plain single card - no number, no reveal copy."""
    state = _state(registry, [])
    state.decks.relic_deck = ["shard"]
    state.decks.relic_deck_seeded = True
    assert relics.draw_relic(state, registry, "p1") == "shard"
    assert state.players["p1"].relics == ["shard"]
    assert state.players["p1"].relic_copies == {}
    assert state.relic_reveal is not None and "copy" not in state.relic_reveal


def test_god_mode_relic_edit_resyncs_copy_numbers() -> None:
    """A God-Mode hand edit drops stale copy numbers, frees a stolen card's number and gives
    a newly taken copy a free one (T-0245)."""
    from src.core import board_edit
    from src.core.hex_grid import HexGrid

    pax = StaticDataRegistry(content_set=variants.PAX)
    with bound_registry(pax):
        state = _pax_shard_state(pax, 3)
        state.players["p1"].relics = ["shard", "shard"]
        state.players["p1"].relic_copies = {"shard": [1, 3]}
        state.players["p2"].relics = ["shard"]
        state.players["p2"].relic_copies = {"shard": [2]}

        edited = board_edit.edit_player(
            state, HexGrid(), pax, "p1", {"relics": ["shard", "codex"]}
        )
        # One copy left: the held number stays, the dropped copy's number goes with it.
        assert edited.players["p1"].relics == ["shard", "codex"]
        assert edited.players["p1"].relic_copies == {"shard": [1]}
        # The card was taken from p2: its hand and its stale number are gone.
        assert edited.players["p2"].relics == []
        assert edited.players["p2"].relic_copies == {}

        # A copy taken out of the deck is numbered with the lowest free number.
        seeded = _pax_shard_state(pax, 2)
        seeded.decks.relic_deck = ["shard", "shard"]
        seeded.decks.relic_deck_seeded = True
        added = board_edit.edit_player(
            seeded, HexGrid(), pax, "p1", {"relics": ["shard"]}
        )
        assert added.players["p1"].relic_copies == {"shard": [1]}


def test_obsidian_raises_secret_limit(registry: StaticDataRegistry) -> None:
    state = _state(registry, [])
    assert secret_objectives.secret_limit(state, "p1") == 3
    state.players["p1"].relics = ["obsidian"]
    assert secret_objectives.secret_limit(state, "p1") == 4


def test_relics_ready_in_status_phase_helper(registry: StaticDataRegistry) -> None:
    state = _state(registry, ["circletofthevoid", "heartofixth"])
    exhaust.exhaust_relic(state, "p1", "circletofthevoid")
    exhaust.exhaust_relic(state, "p1", "circletofthevoid")  # idempotentne
    assert state.players["p1"].exhausted_relics == ["circletofthevoid"]
    assert not relics.is_ready(state, "p1", "circletofthevoid")
    exhaust.ready_all_relics(state, "p1")
    assert relics.is_ready(state, "p1", "circletofthevoid")


@ruling("R_purge/rules-reference/1", "R_purge/rules-reference/2")
def test_purged_relic_is_not_returned_to_deck(registry: StaticDataRegistry) -> None:
    state = _state(registry, ["codex"])
    relics.purge_relic(state, "p1", "codex")
    assert "codex" not in state.decks.relic_deck and "codex" not in state.decks.relic_discard
    assert "codex" in state.decks.purged


# ------------------------------------------------------------------------------ API


def _client(registry: StaticDataRegistry, held: list[str]) -> TestClient:
    return TestClient(
        create_app(
            registry=registry, store=EventStore(":memory:"), initial_state=_state(registry, held)
        )
    )


def test_relic_endpoints_playable_inputs_and_play(registry: StaticDataRegistry) -> None:
    client = _client(registry, ["dynamiscore", "shard"])
    playable = client.get("/relic/playable", params={"player_id": "p1"}).json()["relics"]
    by_id = {row["relic_id"]: row for row in playable}
    assert by_id["dynamiscore"]["kind"] == "action" and by_id["dynamiscore"]["playable"] is True
    assert by_id["shard"]["kind"] == "passive" and by_id["shard"]["playable"] is False

    form = client.get("/relic/dynamiscore/inputs", params={"player_id": "p1"}).json()
    assert form["kind"] == "action" and form["implemented"] is True and form["inputs"] == []

    resp = client.post(
        "/relic/play", json={"player_id": "p1", "relic_id": "dynamiscore"},
        headers={"X-Actor-Id": "p1"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["implemented"] is True
    me = client.get("/state").json()["state"]["players"]["p1"]
    assert me["trade_goods"] == 5 and "dynamiscore" not in me["relics"]


def test_offers_endpoint_answers_the_armaments_round_one_offer(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PAX Armaments through the real routes: the start-of-combat offer, then accept."""
    from src.core.hooks import relics_pax_b

    monkeypatch.setattr(relics_pax_b, "next_rng", lambda _s: _Rng(3))
    grid = build_demo_grid(pax_registry)
    state = _armaments_start_state(pax_registry)
    previous = rules_hooks.bound_registry()
    with bound_registry(pax_registry):
        started = battle.start_combat(state, grid, pax_registry)
    assert started.pending_offers
    client = TestClient(
        create_app(
            registry=pax_registry,
            store=EventStore(":memory:"),
            initial_state=started,
        )
    )
    try:
        offers = client.get("/offers", params={"player_id": "p1"}).json()["offers"]
        armaments = next(o for o in offers if "purge" in o["label"])
        resp = client.post(
            "/offers/accept",
            json={"actor_id": "p1", "offer_id": armaments["id"], "params": {}},
            headers={"X-Actor-Id": "p1"},
        )
        assert resp.status_code == 200, resp.text
        doc = client.get("/state").json()["state"]
        assert "metalivoidarmaments" in doc["decks"]["purged"]
        assert doc["table_roll"]["dice"] == [3, 3, 3]
        # The purged card's kept official AFB offer is gone with it.
        offers_after = client.get("/offers", params={"player_id": "p1"}).json()["offers"]
        assert offers_after == []
    finally:
        client.close()
        rules_hooks.bind_registry(previous)


def test_relic_endpoint_rejects_unowned_and_passive(registry: StaticDataRegistry) -> None:
    client = _client(registry, ["shard"])
    missing = client.post("/relic/play", json={"player_id": "p1", "relic_id": "codex"})
    assert missing.status_code == 422
    passive = client.post("/relic/play", json={"player_id": "p1", "relic_id": "shard"})
    assert passive.status_code == 422
    assert client.get("/relic/codex/inputs", params={"player_id": "p1"}).status_code == 422


def test_relic_endpoint_plays_silver_flame_pax(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PAX ACTION through the real route: a non-10 places the card next to the game board."""
    from src.core.hooks import relics_pax_b

    monkeypatch.setattr(relics_pax_b, "next_rng", lambda _s: _Rng(4))
    previous = rules_hooks.bound_registry()
    client = TestClient(
        create_app(
            registry=pax_registry,
            store=EventStore(":memory:"),
            initial_state=_pax_state(pax_registry, ["thesilverflame"]),
        )
    )
    try:
        playable = client.get("/relic/playable", params={"player_id": "p1"}).json()["relics"]
        by_id = {row["relic_id"]: row for row in playable}
        assert by_id["thesilverflame"]["kind"] == "action"
        assert by_id["thesilverflame"]["playable"] is True

        resp = client.post(
            "/relic/play", json={"player_id": "p1", "relic_id": "thesilverflame"},
            headers={"X-Actor-Id": "p1"},
        )
        assert resp.status_code == 200, resp.text
        state = client.get("/state").json()["state"]
        me = state["players"]["p1"]
        assert me["relics"] == []
        assert "thesilverflame" not in state["decks"]["purged"]
        assert "103" in state["purged_systems"]
        # Next to the game board, visible in web-data (the existing ``placedRelics`` field).
        doc = client.get("/api/public/game/test/web-data").json()
        placed = [
            player["placedRelics"]
            for player in doc["playerData"]
            if player.get("placedRelics")
        ]
        assert placed == [["thesilverflame"]]
    finally:
        client.close()
        rules_hooks.bind_registry(previous)  # the app binds the PAX registry globally


# ------------------------------------------------------------------------------ walka i kości


def _fixed_dice(value: int) -> object:
    def roll(state: GameState, count: int, sides: int = 10) -> tuple[GameState, list[int]]:
        return state, [value] * count

    return roll


def _combat_state(registry: StaticDataRegistry, held: list[str]) -> GameState:
    """Dwa lotniskowce na stronę w systemie 101, walka kosmiczna w kroku rzutów.

    Relikty ``held`` dostaje p1 PO starcie walki (oferty z hooków startu nie wstrzymują testu).
    """
    state = _state(registry, [])
    state.active_system = "101"
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.systems["101"].space_units = {"p1": {"carrier": 2}, "p2": {"carrier": 2}}
    grid = build_demo_grid(registry)
    state = battle.start_combat(state, grid, registry)
    state = battle.announce_retreat(state, grid, "p2", announce=False)
    state.players["p1"].relics = list(held)
    return state


def _rolled(
    registry: StaticDataRegistry, held: list[str], monkeypatch: pytest.MonkeyPatch, value: int = 9
) -> GameState:
    """Stan po rzucie rundy ze STAŁYMI kośćmi (próg trafienia lotniskowca = 9)."""
    monkeypatch.setattr(battle, "roll_dice", _fixed_dice(value))
    return battle.roll_round(_combat_state(registry, held), build_demo_grid(registry), registry)


def test_adjust_die_with_heart_of_ixth(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    grid = build_demo_grid(registry)
    state = _rolled(registry, ["heartofixth"], monkeypatch)
    assert {"player": "p1", "tool": "adjust"} in battle_rerolls.dice_relic_tools(state)
    before = state.active_combat.rolls["p2"][0]["dice"][0]  # type: ignore[union-attr]
    delta = -1 if before > 1 else 1
    new_state = battle_rerolls.adjust_die_with_relic(
        state, grid, registry, "p1", target="p2", entry_index=0, die_index=0, delta=delta
    )
    assert new_state.active_combat.rolls["p2"][0]["dice"][0] == before + delta  # type: ignore[union-attr]
    assert new_state.players["p1"].exhausted_relics == ["heartofixth"]
    # Wyczerpany relikt nie pozwala na kolejną zmianę.
    with pytest.raises(ValueError):
        battle_rerolls.adjust_die_with_relic(
            new_state, grid, registry, "p1", target="p2", entry_index=0, die_index=0, delta=delta
        )


def test_thalnos_reroll_destroys_units_without_hits(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    grid = build_demo_grid(registry)
    state = _rolled(registry, ["thalnos"], monkeypatch)
    # przerzut: 2 + 1 = 3, bez trafień
    monkeypatch.setattr(battle_rerolls, "roll_dice", _fixed_dice(2))
    new_state = battle_rerolls.reroll_with_relic(state, grid, registry, "p1", {0: [0, 1]})
    entry = new_state.active_combat.rolls["p1"][0]  # type: ignore[union-attr]
    assert entry["bonus"] == [1, 1] and entry["rerolled"] == [0, 1]
    survivors = new_state.systems["101"].space_units.get("p1", {}).get("carrier", 0)
    hits_after = sum(
        1 for d, b in zip(entry["dice"], entry["bonus"], strict=True) if d + b >= entry["hitsOn"]
    )
    assert survivors == hits_after == 0  # jednostki bez trafienia po przerzucie giną
    # Bez Crown of Thalnos przerzut jest zabroniony.
    plain = _rolled(registry, [], monkeypatch)
    with pytest.raises(ValueError):
        battle_rerolls.reroll_with_relic(plain, grid, registry, "p1", {0: [0]})


def test_void_shielding_grants_at_most_one_sustain(registry: StaticDataRegistry) -> None:
    state = _combat_state(registry, ["metalivoidshielding"])
    grid = build_demo_grid(registry)
    carrier = next(u for u in battle.side_units(state, grid, registry, "p1"))
    assert carrier.granted == 1 and not carrier.sustain
    state.active_combat.pending_hits = {"p1": 3}  # type: ignore[union-attr]
    assert battle.required_hits(state, grid, registry, "p1") == 3  # 2 statki + 1 nadany Sustain
    ok = battle.plan_losses({"carrier": carrier}, {"carrier": 1}, {"carrier": 1}, {}, 2)
    assert ok["carrier"] == (1, 1)
    with pytest.raises(ValueError):
        battle.plan_losses({"carrier": carrier}, {"carrier": 2}, {}, {}, 2)


def test_armaments_offer_adds_afb_for_the_owner(registry: StaticDataRegistry) -> None:
    from src.core.hooks import relics_combat

    state = _combat_state(registry, ["metalivoidarmaments"])
    relics_combat.metali_void_armaments(state, "p1", {})
    assert state.active_combat.afb_extra == ["p1"]  # type: ignore[union-attr]
    assert rules_hooks.forbidden(rules_hooks.POINT_COMBAT_AFB_GRANTED, state, "p1") == {"6:3"}
    assert rules_hooks.forbidden(rules_hooks.POINT_COMBAT_AFB_GRANTED, state, "p2") == set()


def test_lightrail_gives_space_cannon_to_space_docks(registry: StaticDataRegistry) -> None:
    state = _state(registry, ["lightrailordnance"])
    position, planet = _first_planet(state)
    state.systems[position].planet_units[planet] = {"p1": {"spacedock": 1}}
    shooters = [s for s in space_cannon._system_shooters(state, registry, "p1", position)
                if s.base_type == "spacedock"]
    assert len(shooters) == 1
    assert (shooters[0].hits_on, shooters[0].dice_per_unit, shooters[0].deep) == (5, 2, True)
    state.players["p1"].relics = []
    assert not [s for s in space_cannon._system_shooters(state, registry, "p1", position)
                if s.base_type == "spacedock"]


# ------------------------------------------------------------------------------ ekonomia i badania


def test_triad_is_a_spendable_pseudo_planet(registry: StaticDataRegistry) -> None:
    state = _state(registry, ["thetriad"])
    state.players["p1"].relic_fragments = ["crf1", "crf2", "hrf1"]
    ready = payment.ready_planet_values(state, registry, "p1", "influence")
    assert ready["relic:thetriad"] == 5  # 3 + dwa różne typy fragmentów
    paid = payment.validate_payment(state, registry, "p1", "resources", ["relic:thetriad"], 0)
    assert paid == 5
    payment.apply_payment(state, "p1", ["relic:thetriad"], 0)
    assert state.players["p1"].exhausted_relics == ["thetriad"]
    assert "relic:thetriad" not in payment.ready_planet_values(state, registry, "p1", "influence")
    exhaust.ready_planets(state, "p1", ["relic:thetriad"])  # np. Diplomacy
    assert "relic:thetriad" in payment.ready_planet_values(state, registry, "p1", "influence")
    exhaust.exhaust_planets(state, "p1", ["relic:thetriad"])
    exhaust.ready_all_planets(state, "p1")
    assert state.players["p1"].exhausted_relics == []


def test_relic_planet_values_are_one_readiness_rule(
    registry: StaticDataRegistry,
) -> None:
    """`values` is the ONE place for pseudo-planet values and readiness flags."""
    state = _state(registry, ["thetriad"])
    state.players["p1"].relic_fragments = ["crf1", "hrf1"]
    assert relic_planets.values(state, registry, "p1") == {"relic:thetriad": 5}
    assert relic_planets.values(
        state, registry, "p1", ready_only=True, spendable_only=True
    ) == {"relic:thetriad": 5}

    state.players["p1"].exhausted_relics = ["thetriad"]
    # All-owned view keeps the card (vote/display lists show its state)...
    assert relic_planets.values(state, registry, "p1") == {"relic:thetriad": 5}
    # ...but the one readiness rule drops it for spending/budgets.
    assert relic_planets.values(
        state, registry, "p1", ready_only=True, spendable_only=True
    ) == {}


def test_relic_planet_values_skip_the_vote_only_syncretone(
    pax_registry: StaticDataRegistry,
) -> None:
    """`spendable_only` is the one filter for the Syncretone (votes only, never a payment)."""
    state = _state(pax_registry, ["absol_syncretone", "thetriad"])
    assert "relic:absol_syncretone" in relic_planets.values(
        state, pax_registry, "p1"
    )
    assert relic_planets.values(
        state, pax_registry, "p1", spendable_only=True
    ) == {"relic:thetriad": 3}


def test_triad_payment_field_names_the_relic(registry: StaticDataRegistry) -> None:
    """Payment windows name a pseudo-planet by its relic card, never by the raw id."""
    state = _state(registry, ["thetriad"])
    fields = payment.payment_inputs(state, registry, "p1", "resources", 3)
    labels = {
        option["meta"]["planet"]: option["label"] for option in fields[0]["options"]
    }
    assert labels["relic:thetriad"] == "The Triad (3)"


def test_emelpar_spends_from_reinforcements(registry: StaticDataRegistry) -> None:
    from src.core import command_tokens

    state = _state(registry, ["emelpar"])
    player = state.players["p1"]
    player.strategic_cc, player.cc_reinf = 2, 1
    assert rules_hooks.forbidden(
        rules_hooks.POINT_STRATEGY_TOKEN_FROM_REINFORCEMENTS, state, "p1"
    ) == {"emelpar"}
    command_tokens.spend_strategy_token(state, "p1", source="scepter")
    assert (player.strategic_cc, player.cc_reinf) == (2, 1)
    assert player.exhausted_relics == ["emelpar"]
    with pytest.raises(ValueError):  # wyczerpany relikt
        command_tokens.spend_strategy_token(state, "p1", source="scepter")
    player.exhausted_relics = []
    player.cc_reinf = 0
    with pytest.raises(ValueError):
        command_tokens.spend_strategy_token(state, "p1", source="scepter")
    command_tokens.spend_strategy_token(state, "p1")
    assert player.strategic_cc == 1


def test_prophets_tears_ignores_one_prerequisite(registry: StaticDataRegistry) -> None:
    state = _state(registry, ["prophetstears"])
    pool = technology.tech_pool(state, registry, "p1")
    tech = next(
        t for t in pool.values()
        if sum(technology.prerequisites(t).values()) == 1 and not t.faction
    )
    with pytest.raises(ValueError):
        technology.plan_research(state, registry, "p1", tech.id, [])
    plan = technology.plan_research(state, registry, "p1", tech.id, ["relic:prophetstears"])
    assert plan.exhaust_relics == ("prophetstears",)
    technology.apply_research(state, "p1", plan)
    assert tech.id in state.players["p1"].technologies
    assert state.players["p1"].exhausted_relics == ["prophetstears"]
    with pytest.raises(ValueError):  # wyczerpany relikt nie ignoruje prerekwizytu
        other = next(
            t for t in technology.tech_pool(state, registry, "p1").values()
            if t.id not in state.players["p1"].technologies
            and sum(technology.missing_prerequisites(state, registry, "p1", t).values()) == 1
        )
        technology.plan_research(state, registry, "p1", other.id, ["relic:prophetstears"])


def test_quantumcore_gives_synergy_for_all_colors(registry: StaticDataRegistry) -> None:
    state = _state(registry, [])
    assert technology.synergy(state, registry, "p1") is None
    state.players["p1"].relics = ["quantumcore"]
    assert set(technology.synergy(state, registry, "p1") or ()) == set(technology.COLORS)


# ------------------------------------------------------------------------------ zdarzenia


def test_dominus_orb_lets_units_leave_systems_with_own_command_token(
    registry: StaticDataRegistry,
) -> None:
    from src.core.hooks import relics_events

    state = _state(registry, ["dominusorb"])
    assert not rules_hooks.permits(rules_hooks.POINT_MOVEMENT_IGNORE_OWN_CC, state, "p1")
    relics_events.dominus_orb(state, "p1", {})
    assert "dominusorb" in state.decks.purged
    assert rules_hooks.permits(rules_hooks.POINT_MOVEMENT_IGNORE_OWN_CC, state, "p1")
    assert not rules_hooks.permits(rules_hooks.POINT_MOVEMENT_IGNORE_OWN_CC, state, "p2")


def test_emphidia_purges_for_a_point_with_the_tomb(registry: StaticDataRegistry) -> None:
    from src.core.hooks import relics_events

    state = _state(registry, ["emphidia"])
    assert not relics_events._controls_tomb(state, "p1", {})
    _position, planet = _first_planet(state)
    state.systems[_position].planet_owners[planet] = "p1"
    state.planet_attachments[planet] = ["toe"]  # karta eksploracji „Tomb of Emphidia”
    assert relics_events._controls_tomb(state, "p1", {})
    relics_events.emphidia_tomb(state, "p1", {})
    assert state.players["p1"].victory_points == 1 and "emphidia" in state.decks.purged


def _tomb_status_state(registry: StaticDataRegistry) -> GameState:
    """p1 holds the relic and controls a planet with the Tomb of Emphidia; phase is STATUS."""
    state = _state(registry, ["emphidia"])
    state.phase = Phase.STATUS
    # ``StaticDataRegistry.content_set`` is a plain ``str`` (validated once in the registry), while
    # the decks field is the Literal the hooks branch on - same cast as ``core/new_game.py``.
    state.decks.content_set = cast(
        "Literal['official', 'pax-1.0']", registry.content_set
    )
    _position, planet = _first_planet(state)
    state.planet_attachments[planet] = ["toe"]
    return state


def _tomb_offers(state: GameState, moment: Moment) -> list[Any]:
    """Crown of Emphidia offers for p1 in one status-phase window (``Moment``)."""
    triggers.fire(
        state, GameEvent.PHASE, moment, subject="p1",
        ctx={"player": "p1", "phase": "status"},
    )
    return [offer for offer in state.pending_offers if "Crown of Emphidia" in offer.label]


def test_pax_emphidia_offers_the_tomb_purge_at_the_start_of_the_status_phase(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX card (assets/data/relics/absol.json): "At the start of the status phase, ..."."""
    state = _tomb_status_state(pax_registry)
    with bound_registry(pax_registry):
        offers = _tomb_offers(state, Moment.START)
        assert [offer.player_id for offer in offers] == ["p1"]
        accepted = triggers.accept_offer(state, "p1", offers[0].id, {})
        # The END of the status phase makes no second offer under the PAX text.
        assert _tomb_offers(_tomb_status_state(pax_registry), Moment.END) == []
    assert accepted.players["p1"].victory_points == 1
    assert "emphidia" in accepted.decks.purged


def test_official_emphidia_offers_the_tomb_purge_at_the_end_of_the_status_phase(
    registry: StaticDataRegistry,
) -> None:
    """Official card (assets/data/relics/pok.json): "At the end of the status phase, ..."."""
    state = _tomb_status_state(registry)
    with bound_registry(registry):
        assert _tomb_offers(_tomb_status_state(registry), Moment.START) == []
        offers = _tomb_offers(state, Moment.END)
        assert [offer.player_id for offer in offers] == ["p1"]
        accepted = triggers.accept_offer(state, "p1", offers[0].id, {})
    assert accepted.players["p1"].victory_points == 1
    assert "emphidia" in accepted.decks.purged


def test_neuraloop_replaces_the_revealed_objective(registry: StaticDataRegistry) -> None:
    from src.core.hooks import relics_events

    state = _state(registry, ["neuraloop", "shard"])
    state.objectives.revealed = ["old"]
    state.objectives.stage1_deck = ["s1a", "s1b"]
    state.objectives.stage2_deck = ["s2a"]
    state.decks.secret_objective_deck = ["sec1"]
    relics_events.neuraloop(
        state, "p1", {"objective": "old", "params": {"relic": "relic:shard"}}
    )
    assert "shard" in state.decks.purged and state.players["p1"].victory_points == -1
    assert state.objectives.revealed != ["old"] and len(state.objectives.revealed) == 1
    pool = [*state.objectives.stage1_deck, *state.objectives.stage2_deck,
            *state.decks.secret_objective_deck]
    assert len(pool) == 4 and len(set(pool)) == 4  # wylosowany zdjęty z talii, "old" wraca do talii
    with pytest.raises(ValueError):
        relics_events.neuraloop(
            state, "p1", {"objective": "x", "params": {"relic": "relic:codex"}}
        )


def test_titan_prototype_gives_trade_good_or_structure(registry: StaticDataRegistry) -> None:
    state = _state(registry, ["titanprototype"])
    new_state, implemented = relic_cards.play_relic(
        state, registry, "p1", "titanprototype", {"player": "p2", "placement_p2": "none"},
    )
    assert implemented
    assert new_state.players["p2"].trade_goods == 1
    assert new_state.players["p1"].exhausted_relics == ["titanprototype"]
    row = relic_cards.playability(new_state, registry, "p1")[0]
    assert row["playable"] is False  # agent wyczerpany


def test_titan_prototype_form_per_chosen_player(registry: StaticDataRegistry) -> None:
    """Only the CHOSEN player's answer is asked (``when``), and their payment only unless they
    decline - not one mixed list of every player's structures plus an always-visible payment."""
    state = _state(registry, ["titanprototype"])
    state.players["p2"].trade_goods = 3
    inputs = relic_actions.form(state, registry, "p1", "titanprototype")["inputs"]
    by_key = {i["key"]: i for i in inputs}
    assert by_key["placement_p2"]["when"] == {"key": "player", "in": ["p2"]}
    assert by_key["planets_p2"]["when"] == {"key": "placement_p2", "not_in": ["none"]}
    assert by_key["planets_p2"]["payment"]["tradeGoods"] == "trade_goods_p2"
    assert by_key["trade_goods_p2"]["when"] == {"key": "placement_p2", "not_in": ["none"]}
    assert all(o["value"].startswith("p2|") for o in by_key["placement_p2"]["options"][1:])
    # Declining hides the payment; the bots' minimal answer (first player, decline) is legal.
    assert offer_inputs.validate_params(inputs, {"player": "p2", "placement_p2": "none"}) == {
        "player": "p2", "placement_p2": "none"}
    minimal = offer_inputs.minimal_params(inputs)
    assert minimal == {"player": "p1", "placement_p1": "none"}
    relic_cards.play_relic(state, registry, "p1", "titanprototype", minimal)
    # A structure: the chosen player's planet and payment (3 trade goods here).
    structure = by_key["placement_p2"]["options"][1]["value"]
    _owner, planet, kind = structure.split("|")
    new_state, _ = relic_cards.play_relic(state, registry, "p1", "titanprototype", {
        "player": "p2", "placement_p2": structure, "planets_p2": [], "trade_goods_p2": 3,
    })
    position = next(p for p, s in new_state.systems.items() if planet in s.planet_owners)
    assert new_state.systems[position].planet_units[planet]["p2"].get(kind) == 1
    assert new_state.players["p2"].trade_goods == 0
    with pytest.raises(ValueError, match="valid option"):  # another player's structure
        relic_cards.play_relic(state, registry, "p1", "titanprototype", {
            "player": "p1", "placement_p1": structure, "trade_goods_p1": 0,
        })
    with pytest.raises(ValueError, match="at least 3"):
        relic_cards.play_relic(state, registry, "p1", "titanprototype", {
            "player": "p2", "placement_p2": structure, "trade_goods_p2": 1,
        })


def test_maw_of_worlds_purges_exhausts_planets_and_grants_any_technology(
    registry: StaticDataRegistry,
) -> None:
    from src.core.hooks import relics_passive

    state = _state(registry, ["mawofworlds"])
    pool = technology.tech_pool(state, registry, "p1")
    tech_id = next(iter(pool))
    relics_passive.maw_of_worlds(state, "p1", {"params": {"technology": tech_id}})
    player = state.players["p1"]
    assert tech_id in player.technologies
    assert "mawofworlds" not in player.relics and "mawofworlds" in state.decks.purged
    assert set(player.controlled_planets) <= set(player.exhausted_planets)
    with pytest.raises(ValueError, match="technology you do not own"):
        relics_passive.maw_of_worlds(
            _state(registry, ["mawofworlds"]), "p1", {"params": {"technology": "no_such_tech"}}
        )


def test_relic_error_names_the_relic_not_its_id(registry: StaticDataRegistry) -> None:
    from src.core import rules_hooks

    rules_hooks.bind_registry(registry)
    state = _state(registry, [])
    with pytest.raises(ValueError, match="The Codex"):
        relics.purge_relic(state, "p1", "codex")


# ------------------------------------------------------------------------------ The Forgotten (PAX)

FORGOTTEN = "sigma_forgotten"


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


def _forgotten_state(registry: StaticDataRegistry) -> GameState:
    """PAX state: p1 owns the card and a dock on Industrex (system 102); p2 is the rival."""
    state = _state(registry, [FORGOTTEN])
    state.decks.content_set = variants.PAX
    state.systems["102"].planet_units["industrex"]["p1"]["spacedock"] = 1
    return state


def _third_player(state: GameState) -> GameState:
    """Adds p3 (Hacan) so the recipient rule has somebody to pick between."""
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="hacan")
    return state


def _play_forgotten(
    state: GameState, registry: StaticDataRegistry, *, system: str = "102"
) -> GameState:
    """Drives the ACTION; returns the state with the production window open."""
    new_state, implemented = relic_cards.play_relic(
        state, registry, "p1", FORGOTTEN, {"system": system}
    )
    assert implemented
    return new_state


@pax_ruling("C_relics/the-forgotten/1")
def test_forgotten_is_the_thirtieth_pax_relic(pax_registry: StaticDataRegistry) -> None:
    """T-0246: the Sigma card completes the PAX relic deck (28 unique + 2 extra Shard copies)."""
    ids = variants.game_deck_ids(pax_registry, "relic")
    assert FORGOTTEN in ids
    assert len(ids) == 30
    assert ids.count("shard") == 3


@pax_ruling("C_relics/the-forgotten/2", "C_relics/the-forgotten/4")
def test_forgotten_produces_two_units_at_a_four_resource_discount(
    pax_registry: StaticDataRegistry,
) -> None:
    """R_producing_units: the card's own limit and its combined-cost reduction (-4, never < 0)."""
    state = _forgotten_state(pax_registry)
    with bound_registry(pax_registry):
        opened = _play_forgotten(state, pax_registry)
        grant = opened.production_grant
        assert grant is not None
        assert (grant.units, grant.free, grant.cost_delta) == (2, True, -4.0)
        # 2 dreadnoughts cost 8 together; the card reduces the combined cost to 4.
        assert production.order_cost(
            opened, pax_registry, "p1", [ProductionOrder("dreadnought", 2)]
        ) == 4
        # 2 cruisers cost 4 together; the reduction never goes below 0.
        assert production.order_cost(
            opened, pax_registry, "p1", [ProductionOrder("cruiser", 2)]
        ) == 0
        after = production.produce(
            opened,
            build_demo_grid(pax_registry),
            pax_registry,
            "p1",
            [ProductionOrder("cruiser", 2)],
        )
    assert after.systems["102"].space_units["p1"]["cruiser"] == 2
    assert after.production_grant is None
    # The give waits for the window: the card arrives after the units were placed.
    assert after.players["p2"].relics == [FORGOTTEN]
    assert after.players["p2"].exhausted_relics == [FORGOTTEN]


@pax_ruling("C_relics/the-forgotten/2")
def test_forgotten_counts_each_unit_of_a_fighter_pair_toward_the_limit(
    pax_registry: StaticDataRegistry,
) -> None:
    """R_producing_units 14-16: a fighter icon produces two units and each one uses a slot."""
    state = _forgotten_state(pax_registry)
    with bound_registry(pax_registry):
        opened = _play_forgotten(state, pax_registry)
        assert production.order_cost(
            opened, pax_registry, "p1", [ProductionOrder("fighter", 2)]
        ) == 0  # 2 x 0.5 = 1, reduced by 4
        after = production.produce(
            opened,
            build_demo_grid(pax_registry),
            pax_registry,
            "p1",
            [ProductionOrder("fighter", 2)],
        )
        assert after.systems["102"].space_units["p1"]["fighter"] == 2
        with pytest.raises(ValueError, match="Production limit exceeded"):
            production.produce(
                opened,
                build_demo_grid(pax_registry),
                pax_registry,
                "p1",
                [ProductionOrder("fighter", 3)],
            )


@pax_ruling("C_relics/the-forgotten/3")
def test_forgotten_produces_only_where_a_dock_and_space_or_own_planet_are(
    pax_registry: StaticDataRegistry,
) -> None:
    """R_producing_units 18-21: the chosen system needs the owner's dock; ground forces go on a
    planet the owner controls there, ships go to that system's space area."""
    state = _forgotten_state(pax_registry)
    with bound_registry(pax_registry):
        with pytest.raises(ValueError, match="space dock"):
            relic_cards.play_relic(
                state, pax_registry, "p1", FORGOTTEN, {"system": "103"}
            )
        opened = _play_forgotten(state, pax_registry)
        after = production.produce(
            opened,
            build_demo_grid(pax_registry),
            pax_registry,
            "p1",
            [ProductionOrder("destroyer", 1), ProductionOrder("infantry", 1, zone="industrex")],
        )
    system = after.systems["102"]
    assert system.space_units["p1"]["destroyer"] == 1
    assert system.planet_units["industrex"]["p1"]["infantry"] == 2  # the starting one + the new


def test_forgotten_never_produces_ships_under_enemy_ships(
    pax_registry: StaticDataRegistry,
) -> None:
    """R_producing_units 25: enemy ships in the system blockade its ship production."""
    state = _forgotten_state(pax_registry)
    state.systems["102"].space_units = {"p2": {"destroyer": 1}}
    with bound_registry(pax_registry):
        opened = _play_forgotten(state, pax_registry)
        with pytest.raises(ValueError, match="enemy ships"):
            production.produce(
                opened,
                build_demo_grid(pax_registry),
                pax_registry,
                "p1",
                [ProductionOrder("cruiser", 1)],
            )
        # Ground forces may still be produced.
        after = production.produce(
            opened,
            build_demo_grid(pax_registry),
            pax_registry,
            "p1",
            [ProductionOrder("infantry", 1, zone="industrex")],
        )
    assert after.systems["102"].planet_units["industrex"]["p1"]["infantry"] == 2


@pax_ruling("C_relics/the-forgotten/6")
def test_forgotten_gives_the_card_when_production_is_skipped(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_relics The Forgotten: "Then, give" - nothing moves until the window closes, then the
    card arrives exhausted and readies in the status phase (``exhaust.ready_all_relics``)."""
    state = _forgotten_state(pax_registry)
    with bound_registry(pax_registry):
        opened = _play_forgotten(state, pax_registry)
        owner = opened.players["p1"]
        assert owner.relics == [FORGOTTEN] and owner.exhausted_relics == [FORGOTTEN]
        assert opened.players["p2"].relics == []
        after = production.skip_grant(opened)
        receiver = after.players["p2"]
        assert FORGOTTEN not in after.players["p1"].relics
        assert receiver.relics == [FORGOTTEN]
        assert receiver.exhausted_relics == [FORGOTTEN]
        row = next(
            row for row in relic_cards.playability(after, pax_registry, "p2")
            if row["relic_id"] == FORGOTTEN
        )
        assert row["exhausted"] is True and row["playable"] is False
        exhaust.ready_all_relics(after, "p2")
    assert after.players["p2"].exhausted_relics == []


def test_forgotten_numbers_come_from_the_card_text() -> None:
    """T-0246: the unit limit and the cost reduction are read from the relic text, not Python."""
    from src.core import card_amounts
    from src.core.components import ComponentCategory, RelicDef

    registry = StaticDataRegistry(content_set=variants.PAX)
    key = "relics:sigma_forgotten"
    assert card_amounts.card_amount(registry, key, "units") == 2
    assert card_amounts.card_amount(registry, key, "cost_reduction") == 4

    card = registry.catalog.get(ComponentCategory.RELIC, FORGOTTEN)
    assert isinstance(card, RelicDef)
    patched = card.model_copy(update={"texts": {**card.texts, "text": (
        "ACTION: Exhaust this card to produce up to 1 units in any system that contains 1 of "
        "your space docks. Reduce the combined cost of the produced units by 3. Then, give this "
        "card away."
    )}})
    registry.catalog._tables[ComponentCategory.RELIC][FORGOTTEN] = patched  # noqa: SLF001
    assert card_amounts.card_amount(registry, key, "units") == 1
    assert card_amounts.card_amount(registry, key, "cost_reduction") == 3

    # The effect reads the same numbers, so a text errata changes the grant without Python edits.
    with bound_registry(registry):
        opened = _play_forgotten(_forgotten_state(registry), registry)
    grant = opened.production_grant
    assert grant is not None and (grant.units, grant.cost_delta) == (1, -3.0)


def test_forgotten_is_inert_in_an_official_game() -> None:
    """R67.8: the effect/inputs and the delta registration exist only for the version in play."""
    official = StaticDataRegistry()
    with bound_registry(official):
        assert rules_hooks.effect_for("relics:sigma_forgotten") is None
        assert rules_hooks.inputs_for("relics:sigma_forgotten") is None
        assert rules_hooks.variant_delta_registered("relics:sigma_forgotten") is False
        assert rules_hooks.ability_for("pa") is not None  # the official ability still resolves

    pax = StaticDataRegistry(content_set=variants.PAX)
    with bound_registry(pax):
        assert rules_hooks.effect_for("relics:sigma_forgotten") is not None
        assert rules_hooks.inputs_for("relics:sigma_forgotten") is not None
        assert rules_hooks.variant_delta_registered("relics:sigma_forgotten") is True
        assert rules_hooks.ability_for("pa") is not None  # the PAX variant ability


def test_forgotten_form_asks_only_for_the_system(pax_registry: StaticDataRegistry) -> None:
    """C_relics The Forgotten: the receiver is not a choice, only the dock system is."""
    state = _forgotten_state(pax_registry)
    with bound_registry(pax_registry):
        inputs = relic_actions.form(state, pax_registry, "p1", FORGOTTEN)["inputs"]
    assert [i["key"] for i in inputs] == ["system"]
    assert [o["value"] for o in inputs[0]["options"]] == ["102"]


@pax_ruling("C_relics/the-forgotten/5")
def test_forgotten_goes_to_the_other_player_with_the_fewest_victory_points(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_relics The Forgotten: the receiver is the other player with the fewest victory points."""
    state = _third_player(_forgotten_state(pax_registry))
    state.players["p2"].victory_points = 4
    state.players["p3"].victory_points = 1
    with bound_registry(pax_registry):
        after = production.skip_grant(_play_forgotten(state, pax_registry))
    assert after.players["p3"].relics == [FORGOTTEN]
    assert after.players["p2"].relics == []


@pax_ruling("C_relics/the-forgotten/5")
def test_forgotten_victory_point_tie_follows_initiative_order(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_relics The Forgotten: a tie goes to the tied player earliest in initiative order."""
    state = _third_player(_forgotten_state(pax_registry))
    state.players["p2"].victory_points = 2
    state.players["p3"].victory_points = 2
    state.players["p2"].strategy_cards = [3]
    state.players["p3"].strategy_cards = [1]
    with bound_registry(pax_registry):
        after = production.skip_grant(_play_forgotten(state, pax_registry))
    assert after.players["p3"].relics == [FORGOTTEN]
    assert after.players["p2"].relics == []


@pax_ruling("C_relics/the-forgotten/5")
def test_forgotten_never_returns_to_an_owner_with_the_fewest_victory_points(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_relics The Forgotten: "the player other than you" - the owner is skipped first."""
    state = _third_player(_forgotten_state(pax_registry))
    state.players["p1"].victory_points = 0
    state.players["p2"].victory_points = 3
    state.players["p3"].victory_points = 5
    with bound_registry(pax_registry):
        after = production.skip_grant(_play_forgotten(state, pax_registry))
    assert after.players["p2"].relics == [FORGOTTEN]
    assert FORGOTTEN not in after.players["p1"].relics
    assert after.players["p3"].relics == []


# ------------------------------------------- Metali Void Shielding (PAX, T-0242)

_SHIELDING = "metalivoidshielding"


def _shielding_state(
    registry: StaticDataRegistry,
    *,
    mine: dict[str, int] | None = None,
    theirs: dict[str, int] | None = None,
    owner: str = "p1",
) -> GameState:
    """Space combat in 101; ``owner`` holds Metali Void Shielding."""
    state = _pax_state(registry, [_SHIELDING] if owner == "p1" else [])
    if owner != "p1":
        state.players[owner].relics = [_SHIELDING]
    state.active_system = "101"
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.systems["101"].space_units = {
        "p1": dict(mine or {"destroyer": 2}),
        "p2": dict(theirs or {"destroyer": 1}),
    }
    state.active_combat = ActiveCombat(
        kind="space", position="101", attacker="p1", defender="p2"
    )
    state.active_combat.step = CombatStep.ROLL
    return state


def _combat_pause(
    registry: StaticDataRegistry,
    *,
    mine: dict[str, int] | None = None,
    hits: int = 1,
    losses: dict[str, int] | None = None,
) -> tuple[GameState, Any]:
    """p1 assigns ``hits`` hits in 101; returns the paused state and the grid."""
    state = _shielding_state(registry, mine=mine)
    assert state.active_combat is not None
    state.active_combat.pending_hits = {"p1": hits}
    grid = build_demo_grid(registry)
    with bound_registry(registry):
        state = battle._open_assign(state, grid, registry)
        state = battle.assign_combat_hits(
            state, grid, registry, "p1",
            sustain={}, destroy=dict(losses or {"destroyer": 1}), destroy_damaged={},
        )
    return state, grid


def _shielding_offer(state: GameState) -> Any:
    return next(o for o in state.pending_offers if "Metali Void Shielding" in o.label)


def _accept_shielding(
    state: GameState, grid: Any, registry: StaticDataRegistry, *, owner: str = "p1"
) -> tuple[GameState, dict[str, Any]]:
    with bound_registry(registry):
        offer = _shielding_offer(state)
        (form,) = offers.offer_view(state, registry, offer)["inputs"]
        accepted = offers.accept(
            state, grid, registry, owner, offer.id,
            {"survivors": [form["options"][0]["value"]]},
        )
    return accepted, form


def test_destruction_named_pick_is_capped_by_the_requested_count(
    registry: StaticDataRegistry,
) -> None:
    """T-0240 review: ``exact`` with more units than ``losses`` must not destroy extra units."""
    from src.core import destruction, unit_states

    state = _state(registry, [])
    position, planet = _first_planet(state)
    system = state.systems[position]
    system.planet_units[planet]["p1"] = {"infantry": 5}
    with bound_registry(registry):
        deferred = destruction.destroy(
            state, position, planet, "p1", {"infantry": 1},
            exact={"infantry": unit_states.States(plain=4)},
        )
    assert not deferred
    assert system.planet_units[planet]["p1"]["infantry"] == 4


@pax_ruling("C_relics/metali-void-shielding/3")
def test_shielding_pax_combat_hit_cancels_the_chosen_ship(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0242: a destroyed non-fighter ship pauses, the owner picks it and purges the card.

    The ship stays on the board in its current state (here undamaged - no SUSTAIN DAMAGE was
    used), the card leaves the game and the combat step goes on normally.
    """
    state, grid = _combat_pause(pax_registry)
    assert state.pending_destruction is not None
    assert state.systems["101"].space_units["p1"] == {"destroyer": 2}  # nothing left yet
    accepted, form = _accept_shielding(state, grid, pax_registry)
    assert (form["min"], form["max"]) == (1, 1)
    assert accepted.pending_destruction is None
    assert accepted.systems["101"].space_units["p1"] == {"destroyer": 2}
    assert _SHIELDING in accepted.decks.purged
    assert accepted.players["p1"].relics == []


def test_shielding_pax_decline_destroys_the_ship_and_keeps_the_card(
    pax_registry: StaticDataRegistry,
) -> None:
    state, grid = _combat_pause(pax_registry)
    with bound_registry(pax_registry):
        declined = offers.decline(
            state, grid, pax_registry, "p1", _shielding_offer(state).id
        )
    assert declined.pending_destruction is None
    assert declined.systems["101"].space_units["p1"] == {"destroyer": 1}
    assert _SHIELDING in declined.players["p1"].relics
    assert _SHIELDING not in declined.decks.purged


def test_shielding_pax_ignores_fighters(
    pax_registry: StaticDataRegistry,
) -> None:
    """The card names non-fighter ships: a destroyed fighter opens no offer."""
    state, grid = _combat_pause(pax_registry, mine={"fighter": 2}, losses={"fighter": 1})
    assert state.pending_destruction is None
    assert not [o for o in state.pending_offers if "Metali Void Shielding" in o.label]
    assert state.systems["101"].space_units["p1"] == {"fighter": 1}
    assert _SHIELDING in state.players["p1"].relics


def test_official_shielding_has_no_purge_offer(
    registry: StaticDataRegistry,
) -> None:
    """The official card only grants SUSTAIN DAMAGE; the PAX purge clause is a delta."""
    state = _shielding_state(registry)
    assert state.active_combat is not None
    state.active_combat.pending_hits = {"p1": 1}
    grid = build_demo_grid(registry)
    with bound_registry(registry):
        state = battle._open_assign(state, grid, registry)
        state = battle.assign_combat_hits(
            state, grid, registry, "p1",
            sustain={}, destroy={"destroyer": 1}, destroy_damaged={},
        )
    assert state.pending_destruction is None
    assert state.systems["101"].space_units["p1"] == {"destroyer": 1}


def test_shielding_pax_direct_hit_keeps_the_damaged_ship(
    pax_registry: StaticDataRegistry,
) -> None:
    """Direct Hit after SUSTAIN DAMAGE: the ship is already damaged, the purge keeps it so."""
    state = _shielding_state(pax_registry, mine={"dreadnought": 1})
    assert state.active_combat is not None
    state.active_combat.pending_hits = {"p1": 1}
    state.players["p2"].private.action_cards = ["dh1"]
    grid = build_demo_grid(pax_registry)
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        state = battle._open_assign(state, grid, pax_registry)
        state = battle.assign_combat_hits(
            state, grid, pax_registry, "p1",
            sustain={"dreadnought": 1}, destroy={}, destroy_damaged={},
        )
        effect = rules_hooks.effect_for("action_cards:dh1")
        assert effect is not None
        effect(state, pax_registry, "p2", {"ship": "dreadnought"})
        offer = _shielding_offer(state)
        (form,) = offers.offer_view(state, pax_registry, offer)["inputs"]
        assert form["options"][0]["label"].endswith("(damaged)")
        accepted = offers.accept(
            state, grid, pax_registry, "p1", offer.id,
            {"survivors": [form["options"][0]["value"]]},
        )
    assert accepted.systems["101"].space_units["p1"] == {"dreadnought": 1}
    assert accepted.systems["101"].damaged_units["space"]["p1"]["dreadnought"] == 1
    assert _SHIELDING in accepted.decks.purged


def test_shielding_pax_bad_answer_does_not_purge_the_card(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0242 review: the card is purged only after the answer resolves to a saved ship."""
    from src.core.hooks import relics_pax_b

    state, _grid = _combat_pause(pax_registry)
    offer = _shielding_offer(state)
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        with pytest.raises(ValueError, match="non-fighter"):
            relics_pax_b.metali_void_shielding_pax(
                state, "p1", {**offer.ctx, "params": {"survivors": ["fighter#0"]}}
            )
    assert _SHIELDING in state.players["p1"].relics
    assert _SHIELDING not in state.decks.purged
    assert state.pending_destruction is not None


def test_shielding_pax_direct_hit_forgets_the_sustain_only_when_removed(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0242 review: a repaired-after-sustain ship keeps its 'already sustained' record when
    the purge cancels the Direct Hit; declining removes the ship and the record."""
    from src.core import damage

    def build() -> tuple[GameState, Any]:
        state = _pax_state(pax_registry, [_SHIELDING])
        state.players["p2"].private.action_cards = ["dh1"]
        state.active_system = "101"
        state.systems["101"].space_units = {"p1": {"dreadnought": 1}, "p2": {"destroyer": 1}}
        combat = ActiveCombat(kind="space", position="101", attacker="p2", defender="p1")
        combat.step = CombatStep.ROLL
        combat.sustained_ships = [{
            "player": "p1", "base_type": "dreadnought", "count": 1, "repaired": True,
        }]
        combat.sustain_spent = {"p1|space|dreadnought": 1}
        state.active_combat = combat
        grid = build_demo_grid(pax_registry)
        return state, grid

    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        state, grid = build()
        effect = rules_hooks.effect_for("action_cards:dh1")
        assert effect is not None
        effect(state, pax_registry, "p2", {"ship": "dreadnought"})
        offer = _shielding_offer(state)
        accepted = offers.accept(
            state, grid, pax_registry, "p1", offer.id,
            {"survivors": [offers.offer_view(state, pax_registry, offer)["inputs"][0]
                           ["options"][0]["value"]]},
        )
        declined_state, declined_grid = build()
        effect(declined_state, pax_registry, "p2", {"ship": "dreadnought"})
        declined_offer = _shielding_offer(declined_state)
        declined = offers.decline(
            declined_state, declined_grid, pax_registry, "p1", declined_offer.id
        )
    assert accepted.systems["101"].space_units["p1"] == {"dreadnought": 1}
    assert accepted.active_combat is not None
    assert accepted.active_combat.sustain_spent.get("p1|space|dreadnought") == 1
    assert "dreadnought" not in declined.systems["101"].space_units.get("p1", {})
    assert declined.active_combat is not None
    assert "p1|space|dreadnought" not in declined.active_combat.sustain_spent
    assert damage.sustain_spent(accepted, "101", "space", "p1", "dreadnought") == 1


def test_pax_x89_direct_hit_does_not_forget_the_sustain_while_it_waits(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0242 review: the ground sibling's X-89 pause must not forget the repaired record."""
    from src.core import damage
    from tests.test_pax_tech_generic_b import _state as _ground_state
    from tests.test_pax_tech_generic_b import _techs, _wellon_system

    def build() -> tuple[GameState, Any]:
        system = _wellon_system("000", {"p1": {"infantry": 1}, "p2": {"infantry": 1}})
        state = _ground_state({"000": system})
        state.decks.content_set = variants.PAX
        _techs(state, "p1", "x89c4")
        state.active_system = "000"
        combat = ActiveCombat(
            kind="ground", position="000", planet="wellon", attacker="p2", defender="p1"
        )
        combat.step = CombatStep.ROLL
        combat.sustained_ships = [{
            "player": "p1", "base_type": "infantry", "count": 1, "repaired": True,
            "zone": "wellon",
        }]
        combat.sustain_spent = {"p1|wellon|infantry": 1}
        state.active_combat = combat
        return state, build_demo_grid(pax_registry)

    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        state, grid = build()
        effect = rules_hooks.effect_for("action_cards:dh1")
        assert effect is not None
        effect(state, pax_registry, "p2", {"ship": "infantry"})
        assert state.pending_destruction is not None
        # Still waiting for X-89: the record is untouched.
        assert damage.sustain_spent(state, "000", "wellon", "p1", "infantry") == 1
        offer = next(o for o in state.pending_offers if "X-89" in o.label)
        (form,) = offers.offer_view(state, pax_registry, offer)["inputs"]
        accepted = offers.accept(
            state, grid, pax_registry, "p1", offer.id,
            {"survivors": [form["options"][0]["value"]]},
        )
        declined_state, declined_grid = build()
        effect(declined_state, pax_registry, "p2", {"ship": "infantry"})
        declined_offer = next(o for o in declined_state.pending_offers if "X-89" in o.label)
        declined = offers.decline(
            declined_state, declined_grid, pax_registry, "p1", declined_offer.id
        )
    assert accepted.systems["000"].planet_units["wellon"]["p1"] == {"infantry": 1}
    assert damage.sustain_spent(accepted, "000", "wellon", "p1", "infantry") == 1
    assert declined.systems["000"].planet_units["wellon"].get("p1", {}).get("infantry", 0) == 0
    assert damage.sustain_spent(declined, "000", "wellon", "p1", "infantry") == 0


def test_shielding_pax_space_cannon_keeps_the_ship(
    pax_registry: StaticDataRegistry,
) -> None:
    """SPACE CANNON is not a combat: the same point and pause apply (T-0242)."""
    state = _pax_state(pax_registry, [_SHIELDING])
    state.active_system = "000"
    state.tactical_step = TacticalStep.SPACE_CANNON
    state.systems["000"].space_units = {"p1": {"destroyer": 1}}
    window = timing.open_window(
        state, WindowType.SPACE_CANNON, ["p2"], context={"position": "000"}
    )
    assert window.pending_window is not None
    window.pending_window.context.update(
        {"roller": "p2", "target": "p1", "hits": 1, "rolls": "[]"}
    )
    with bound_registry(pax_registry):
        paused = space_cannon.assign_hits(window, "p1", {"destroyer": 1})
        assert paused.pending_destruction is not None
        offer = _shielding_offer(paused)
        accepted = offers.accept(
            paused, build_demo_grid(pax_registry), pax_registry, "p1", offer.id,
            {"survivors": [offers.offer_view(paused, pax_registry, offer)["inputs"][0]
                           ["options"][0]["value"]]},
        )
    assert accepted.systems["000"].space_units["p1"] == {"destroyer": 1}
    assert space_cannon.pending_hits(accepted) is None
    assert _SHIELDING in accepted.decks.purged


def test_shielding_pax_action_card_keeps_the_owners_ship(
    pax_registry: StaticDataRegistry,
) -> None:
    """Lucky Shot destroys a destroyer; its owner's Metali Void Shielding may cancel it."""
    state = _shielding_state(pax_registry, mine={}, theirs={}, owner="p2")
    state.active_combat = None
    state.active_system = "102"
    state.tactical_step = None
    state.systems["101"].space_units = {}
    state.systems["102"].space_units = {"p2": {"destroyer": 1}}
    grid = build_demo_grid(pax_registry)
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        effect = rules_hooks.effect_for("action_cards:lucky")
        assert effect is not None
        effect(
            state, pax_registry, "p1",
            {"position": "102", "owner": "p2", "base_type": "destroyer"},
        )
        offer = _shielding_offer(state)
        accepted = offers.accept(
            state, grid, pax_registry, "p2", offer.id,
            {"survivors": [offers.offer_view(state, pax_registry, offer)["inputs"][0]
                           ["options"][0]["value"]]},
        )
    assert accepted.systems["102"].space_units["p2"] == {"destroyer": 1}
    assert _SHIELDING in accepted.decks.purged


def test_shielding_pax_lightrail_purge_keeps_a_ship(
    pax_registry: StaticDataRegistry,
) -> None:
    """Lightrail Ordnance's "destroy all ships" is a non-combat relic effect (T-0242)."""
    from src.core.hooks import relics_pax_b

    state = _pax_state(pax_registry, [])
    position, planet = _first_planet(state)
    system = state.systems[position]
    system.planet_units[planet]["p1"] = {"spacedock": 1}
    system.space_units = {"p2": {"destroyer": 1}}
    state.players["p1"].relics = ["lightrailordnance"]
    state.players["p2"].relics = [_SHIELDING]
    with bound_registry(pax_registry):
        relics_pax_b.lightrail_purge(
            state, pax_registry, "p1", {"dock": f"{position}|{planet}|spacedock"}
        )
        offer = _shielding_offer(state)
        accepted = offers.accept(
            state, build_demo_grid(pax_registry), pax_registry, "p2", offer.id,
            {"survivors": [offers.offer_view(state, pax_registry, offer)["inputs"][0]
                           ["options"][0]["value"]]},
        )
    assert accepted.systems[position].space_units["p2"] == {"destroyer": 1}
    assert "lightrailordnance" in accepted.decks.purged
    assert _SHIELDING in accepted.decks.purged


def test_shielding_pax_exotrireme_keeps_an_enemy_ship(
    pax_registry: StaticDataRegistry,
) -> None:
    """Exotrireme II destroys its own dreadnought and the chosen enemy ships (T-0242)."""
    from src.core import triggers as trg
    from tests.factions.test_sardakk import _round_end_ctx
    from tests.factions.test_sardakk import _state as _sardakk_state

    state = _sardakk_state()
    state.decks.content_set = variants.PAX
    state.players["p1"].technologies = ["exo2"]
    state.players["p2"].relics = [_SHIELDING]
    state.systems["102"].space_units["p1"] = {"dreadnought": 1, "carrier": 1}
    state.systems["102"].space_units["p2"] = {"cruiser": 2, "destroyer": 1}
    grid = build_demo_grid(pax_registry)
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        trg.fire(state, GameEvent.COMBAT_ROUND, Moment.END, ctx=_round_end_ctx())
        offer = next(o for o in state.pending_offers if "Exotrireme" in o.label)
        state = trg.accept_offer(
            state, "p1", offer.id, {"ships": ["cruiser#1"]}
        )
        shielding = _shielding_offer(state)
        accepted = offers.accept(
            state, grid, pax_registry, "p2", shielding.id,
            {"survivors": [offers.offer_view(state, pax_registry, shielding)["inputs"][0]
                           ["options"][0]["value"]]},
        )
    assert accepted.systems["102"].space_units["p2"]["cruiser"] == 2
    assert accepted.systems["102"].space_units["p1"].get("dreadnought", 0) == 0


def test_shielding_pax_yin_devotion_keeps_the_sacrifice(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core.hooks.factions import yin
    from tests.factions.test_yin import _state as _yin_state

    state = _yin_state(pax_registry)
    state.decks.content_set = variants.PAX
    state.players["p1"].relics = [_SHIELDING]
    state.systems["102"].space_units = {"p1": {"cruiser": 1}, "p2": {"dreadnought": 1}}
    state.active_combat = ActiveCombat(kind="space", position="102", attacker="p1",
                                       defender="p2")
    grid = build_demo_grid(pax_registry)
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        yin.devotion(state, "p1", {"params": {"ship": "cruiser", "target": "dreadnought"}})
        offer = _shielding_offer(state)
        accepted = offers.accept(
            state, grid, pax_registry, "p1", offer.id,
            {"survivors": [offers.offer_view(state, pax_registry, offer)["inputs"][0]
                           ["options"][0]["value"]]},
        )
    assert accepted.systems["102"].space_units["p1"] == {"cruiser": 1}
    assert _SHIELDING in accepted.decks.purged


def test_shielding_pax_van_hauge_keeps_an_enemy_ship(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core.hooks.factions import yin
    from tests.factions.test_yin import _state as _yin_state

    state = _yin_state(pax_registry)
    state.decks.content_set = variants.PAX
    state.players["p2"].relics = [_SHIELDING]
    # The flagship is already destroyed when its own trigger resolves.
    state.systems["102"].space_units = {"p2": {"cruiser": 1}}
    grid = build_demo_grid(pax_registry)
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        yin.van_hauge(
            state, "p1",
            {"player": "p1", "base_type": "flagship", "zone": "space", "position": "102",
             "event": GameEvent.UNIT_DESTROYED.value, "moment": Moment.AFTER.value},
        )
        offer = _shielding_offer(state)
        accepted = offers.accept(
            state, grid, pax_registry, "p2", offer.id,
            {"survivors": [offers.offer_view(state, pax_registry, offer)["inputs"][0]
                           ["options"][0]["value"]]},
        )
    assert accepted.systems["102"].space_units["p2"] == {"cruiser": 1}
    assert _SHIELDING in accepted.decks.purged


def test_shielding_pax_nova_seed_keeps_a_ship(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core.hooks.factions import muaat
    from tests.factions.test_muaat import RIVAL, _arrive, _hero_state
    from tests.factions.test_muaat import _accept as _muaat_accept

    state = _hero_state()
    state.decks.content_set = variants.PAX
    state.players["p2"].relics = [_SHIELDING]
    state.systems[RIVAL].space_units = {"p2": {"carrier": 1, "fighter": 2}}
    grid = build_demo_grid(pax_registry)
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        _arrive(state, RIVAL)
        paused = _muaat_accept(state, "p1", "Nova Seed")
        offer = _shielding_offer(paused)
        accepted = offers.accept(
            paused, grid, pax_registry, "p2", offer.id,
            {"survivors": [offers.offer_view(paused, pax_registry, offer)["inputs"][0]
                           ["options"][0]["value"]]},
        )
    assert accepted.systems[RIVAL].system_id == muaat.NOVA_SEED_TILE
    assert accepted.systems[RIVAL].space_units["p2"] == {"carrier": 1}
    assert _SHIELDING in accepted.decks.purged


def test_shielding_pax_last_dispatch_keeps_a_ship(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core.hooks.factions import ralnel

    state = _pax_state(pax_registry, [])
    state.players["p1"].relics = []  # the victim holds the shielding instead
    state.players["p2"].relics = [_SHIELDING]
    state.systems["101"].space_units = {"p1": {"flagship": 1}, "p2": {"destroyer": 1}}
    state.active_system = "101"
    grid = build_demo_grid(pax_registry)
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        ralnel.last_dispatch(
            state, "p1",
            {"from": "101", "player": "p1", "ships": {"flagship": 1},
             "params": {"ship": "p2|destroyer"},
             "event": GameEvent.SHIPS_MOVED.value, "moment": Moment.AFTER.value},
        )
        offer = _shielding_offer(state)
        accepted = offers.accept(
            state, grid, pax_registry, "p2", offer.id,
            {"survivors": [offers.offer_view(state, pax_registry, offer)["inputs"][0]
                           ["options"][0]["value"]]},
        )
    assert accepted.systems["101"].space_units["p2"] == {"destroyer": 1}
    assert _SHIELDING in accepted.decks.purged


def test_shielding_pax_assail_keeps_a_ship(
    pax_registry: StaticDataRegistry,
) -> None:
    """Assail (PAX plot) destroys the puppeted player's ships; its owner may keep one."""
    from src.core.hooks.factions import firmament as fm
    from tests.test_pax_action_cards import _fire_reveal, _plot_state, _tactical_state

    state = _plot_state(_tactical_state(1), fm.ASSAIL)
    state.decks.content_set = variants.PAX
    state.players["p2"].relics = [_SHIELDING]
    state.systems["000"] = SystemState(
        position="000", system_id="18", space_units={"p2": {"cruiser": 2}},
    )
    grid = build_demo_grid(pax_registry)
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        state = _fire_reveal(state)
        type_offer = next(o for o in state.pending_offers if o.player_id == "p1")
        state = triggers.accept_offer(
            state, "p1", type_offer.id, {"ship_type": "cruiser"}
        )
        # One system, identical copies: Assail destroys them at once, and the owner answers.
        offer = _shielding_offer(state)
        accepted = offers.accept(
            state, grid, pax_registry, "p2", offer.id,
            {"survivors": [offers.offer_view(state, pax_registry, offer)["inputs"][0]
                           ["options"][0]["value"]]},
        )
    assert accepted.systems["000"].space_units["p2"] == {"cruiser": 2}
    assert _SHIELDING in accepted.decks.purged


def test_shielding_pax_worth_six_keeps_a_ship(
    pax_registry: StaticDataRegistry,
) -> None:
    """Anti-Intellectual Revolution's "worth six" destruction is an agenda effect (T-0242)."""
    from src.core import state_grid
    from src.core.hooks import agendas_pax_4
    from tests.test_pax_agendas_0 import _agenda_state, _by_planet, _three_planets

    state = _agenda_state(
        pax_registry, card="revolution", owners=_by_planet(_three_planets(pax_registry))
    )
    state.decks.content_set = variants.PAX
    state.players["p2"].relics = [_SHIELDING]
    system = state.systems["101"]
    unit_ops.place_units(state, system, "space", "p2", "cruiser", 3)
    # The pick uses "<position>|<zone>|<type>|<index>" (no '#').
    picks = [f"101|space|cruiser|{index}" for index in range(3)]
    with bound_registry(pax_registry):
        agendas_pax_4._destroy_to_worth_six(state, "p2", {"params": {"units": picks}})
        assert state.pending_destruction is not None
        offer = _shielding_offer(state)
        (form,) = offers.offer_view(state, pax_registry, offer)["inputs"]
        assert (form["min"], form["max"]) == (1, 1)
        accepted = offers.accept(
            state, state_grid.grid_from_state(state, pax_registry), pax_registry, "p2",
            offer.id, {"survivors": [form["options"][0]["value"]]},
        )
    assert accepted.systems["101"].space_units["p2"] == {"cruiser": 1}
    assert _SHIELDING in accepted.decks.purged


def test_shielding_pax_wormhole_research_keeps_a_ship(
    pax_registry: StaticDataRegistry,
) -> None:
    """Wormhole Research destroys the ships only when the speaker continues the agenda."""
    from src.core import state_grid, unit_ops, wormhole_research

    state = _pax_state(pax_registry, [])
    state.players["p2"].relics = [_SHIELDING]
    state.systems["101"].space_units = {"p2": {"carrier": 1, "fighter": 2}}
    plan = [{
        "position": "101", "player": "p2", "base_type": "carrier", "count": 1,
        "cause": str(unit_ops.UnitCause.DESTROYED),
    }]
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        paused = state.clone()
        assert wormhole_research._destroy_plan(
            paused, pax_registry, plan, 0, "", finish=False
        )
        assert paused.pending_destruction is not None
        offer = _shielding_offer(paused)
        accepted = offers.accept(
            paused, state_grid.grid_from_state(paused, pax_registry), pax_registry, "p2",
            offer.id,
            {"survivors": [offers.offer_view(paused, pax_registry, offer)["inputs"][0]
                           ["options"][0]["value"]]},
        )
    assert accepted.systems["101"].space_units["p2"]["carrier"] == 1
    assert _SHIELDING in accepted.decks.purged


def test_shielding_pax_lightrail_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """The non-combat relic path through the real routes: /relic/use, then /offers/accept."""
    state = _pax_state(pax_registry, [])
    position, planet = _first_planet(state)
    system = state.systems[position]
    system.planet_units[planet]["p1"] = {"spacedock": 1}
    system.space_units = {"p2": {"destroyer": 1}}
    state.players["p1"].relics = ["lightrailordnance"]
    state.players["p2"].relics = [_SHIELDING]
    client = TestClient(
        create_app(registry=pax_registry, store=EventStore(":memory:"), initial_state=state)
    )
    previous = rules_hooks.bound_registry()
    try:
        resp = client.post(
            "/relic/use",
            json={
                "player_id": "p1", "relic_id": "lightrailordnance",
                "params": {"dock": f"{position}|{planet}|spacedock"},
            },
            headers={"X-Actor-Id": "p1"},
        )
        assert resp.status_code == 200, resp.text
        rows = client.get("/offers", params={"player_id": "p2"}).json()["offers"]
        offer = next(o for o in rows if "Metali Void Shielding" in o["label"])
        pick = offer["inputs"][0]["options"][0]["value"]
        answer = client.post(
            "/offers/accept",
            json={"actor_id": "p2", "offer_id": offer["id"],
                  "params": {"survivors": [pick]}},
            headers={"X-Actor-Id": "p2"},
        )
        assert answer.status_code == 200, answer.text
        doc = client.get("/state").json()["state"]
    finally:
        client.close()
        rules_hooks.bind_registry(previous)
    assert doc["systems"][position]["space_units"]["p2"] == {"destroyer": 1}
    assert _SHIELDING in doc["decks"]["purged"]


def test_shielding_pax_offer_cancels_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """The paused combat hit's offer is answered through the real routes."""
    state, _grid = _combat_pause(pax_registry)
    client = TestClient(
        create_app(
            registry=pax_registry,
            store=EventStore(":memory:"),
            initial_state=state,
        )
    )
    previous = rules_hooks.bound_registry()
    try:
        rows = client.get("/offers", params={"player_id": "p1"}).json()["offers"]
        offer = next(o for o in rows if "Metali Void Shielding" in o["label"])
        pick = offer["inputs"][0]["options"][0]["value"]
        resp = client.post(
            "/offers/accept",
            json={"actor_id": "p1", "offer_id": offer["id"],
                  "params": {"survivors": [pick]}},
            headers={"X-Actor-Id": "p1"},
        )
        assert resp.status_code == 200, resp.text
        doc = client.get("/state").json()["state"]
    finally:
        client.close()
        rules_hooks.bind_registry(previous)
    assert doc["systems"]["101"]["space_units"]["p1"] == {"destroyer": 2}
    assert _SHIELDING in doc["decks"]["purged"]
