from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from src.core import (
    action_cards,
    board_graph,
    exploration,
    invasion,
    reaction_pause,
    rules_hooks,
    variants,
)
from src.core.game_state import (
    AgendaPhaseState,
    AgendaStep,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.hooks import action_cards_units
from src.core.registry import StaticDataRegistry
from tests.pax_kit import bound_registry
from tests.test_pax_ruling_coverage import pax_ruling


@pytest.fixture
def grid() -> Iterator[HexGrid]:
    built = HexGrid()
    built.place_system("000", "09", anomalies=set())  # maaluuk, druaa
    built.place_system("101", "20", anomalies=set())  # vefutii
    built.build_edges()
    board_graph.bind_grid_provider(lambda: built)
    yield built
    board_graph.bind_grid_provider(None)


def _lucky_state(
    *,
    dice: list[int],
    modifier: int = 0,
    planet: str = "maaluuk",
    defender: str = "p2",
) -> GameState:
    entry = {
        "phase": "DEFENSE",
        "planet": planet,
        "defender": defender,
        "rolls": [{
            "owner": defender,
            "baseType": "pds",
            "name": "PDS",
            "count": 1,
            "hitsOn": 5,
            "dice": list(dice),
            "hits": 0,
            "modifier": modifier,
            "extraDice": 0,
        }],
        "hits": 0,
        "passed": False,
        "losses": {},
        "sustained": {},
    }
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.INVASION,
        seating_order=["p1", "p2", "p3"],
        players={
            pid: PlayerState(player_id=pid, color=pid) for pid in ("p1", "p2", "p3")
        },
        systems={
            "000": SystemState(
                position="000",
                system_id="09",
                planet_owners={planet: defender},
            ),
            "101": SystemState(position="101", system_id="20"),
        },
        invasion=InvasionState(
            position="000",
            attacker="p1",
            phase=InvasionPhase.SPACE_CANNON_DEFENSE,
            log=[entry],
        ),
    )
    state.decks.content_set = variants.PAX
    state.players[defender].private.action_cards = ["lucky"]
    return state


def _option_values(field: dict[str, Any]) -> list[Any]:
    return [option["value"] for option in field["options"]]


def _lucky_inputs(
    state: GameState, registry: StaticDataRegistry, player: str = "p2"
) -> list[dict[str, Any]]:
    return action_cards.card_inputs(state, registry, player, "lucky")[1]


# ------------------------------------------------------------------------------------- Lucky Shot


@pax_ruling("C_action_cards/lucky-shot/1", "C_action_cards/lucky-shot/2")
def test_pax_lucky_shot_is_offered_after_scd_roll_and_picks_one_target_per_die(
    pax_registry: StaticDataRegistry, grid: HexGrid
) -> None:
    state = _lucky_state(dice=[5, 2])
    active = state.systems["000"]
    active.space_units = {
        "p1": {"cruiser": 2},
        "p2": {"destroyer": 1},
        "neutral": {"destroyer": 1},
    }
    active.planet_units = {
        "maaluuk": {
            "p1": {"infantry": 2, "pds": 1},
            "p2": {"infantry": 1},
        },
        "druaa": {"p1": {"spacedock": 1}},
    }
    state.systems["101"].space_units = {"p1": {"fighter": 1, "destroyer": 1}}
    with bound_registry(pax_registry):
        row = next(
            row for row in action_cards.playability(state, pax_registry, "p2")
            if row["card_id"] == "lucky"
        )
        assert row["playable"] and row["implemented"] and row["reaction"]
        inputs = _lucky_inputs(state, pax_registry)
        assert [field["key"] for field in inputs] == ["target_0", "target_1"]
        die5 = _option_values(inputs[0])
        die2 = _option_values(inputs[1])
        cruiser = "000|space|p1|cruiser"
        infantry = "000|maaluuk|p1|infantry"
        adjacent_destroyer = "101|space|p1|destroyer"
        assert cruiser in die5 and infantry in die5 and adjacent_destroyer in die5
        # Cruiser costs 2: not lower than the die result 2 (strictly lower).
        assert cruiser not in die2
        assert infantry in die2 and adjacent_destroyer in die2
        # Structures have no cost, own units and neutral units are never targets.
        assert not any("pds" in str(v) for v in die5)
        assert not any("spacedock" in str(v) for v in die5)
        assert not any("|p2|" in str(v) for v in die5)
        assert not any("|neutral|" in str(v) for v in die5)

        before_destroyer = state.systems["101"].space_units["p1"]["destroyer"]
        played, implemented = action_cards.play_action_card(
            state, pax_registry, "p2", "lucky",
            {"target_0": cruiser, "target_1": infantry},
        )
    assert implemented
    assert played.systems["000"].space_units["p1"]["cruiser"] == 1
    assert played.systems["000"].planet_units["maaluuk"]["p1"]["infantry"] == 1
    assert played.systems["101"].space_units["p1"]["destroyer"] == before_destroyer
    # The roll is claimed: a second Lucky Shot has no window for the same roll.
    played.players["p2"].private.action_cards = ["lucky"]
    with bound_registry(pax_registry):
        row = next(
            row for row in action_cards.playability(played, pax_registry, "p2")
            if row["card_id"] == "lucky"
        )
        assert not row["playable"]


def test_pax_lucky_shot_pause_after_scd_roll(
    pax_registry: StaticDataRegistry, grid: HexGrid
) -> None:
    state = _lucky_state(dice=[3], modifier=1)
    state.players["p2"].private.action_cards = ["lucky"]
    with bound_registry(pax_registry):
        reaction_pause.sync(state, pax_registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None
    assert (pause.event, pause.moment) == ("unit.ability_used", "after")
    assert pause.label == "After the Space Cannon Defense roll"
    assert pause.subject == "p2"
    assert pause.eligible == ["p2"]


@pax_ruling("C_action_cards/lucky-shot/2")
def test_pax_lucky_shot_uses_modified_die_result_and_ground_forces_are_targets(
    pax_registry: StaticDataRegistry, grid: HexGrid
) -> None:
    # Raw 3 + 1 = 4: a carrier (cost 3) is a legal target; a dreadnought (4) is not.
    state = _lucky_state(dice=[3], modifier=1)
    state.systems["000"].space_units = {"p1": {"carrier": 1, "dreadnought": 1}}
    state.systems["000"].planet_units = {"maaluuk": {"p1": {"infantry": 1}}}
    with bound_registry(pax_registry):
        options = _option_values(_lucky_inputs(state, pax_registry)[0])
    assert "000|space|p1|carrier" in options
    assert "000|space|p1|dreadnought" not in options
    assert "000|maaluuk|p1|infantry" in options  # ground forces on planets are legal

    # Raw 3 - 1 = 2: the carrier (3) is out, destroyer (1) and infantry (0.5) remain.
    state = _lucky_state(dice=[3], modifier=-1)
    state.systems["000"].space_units = {"p1": {"carrier": 1, "destroyer": 1}}
    with bound_registry(pax_registry):
        options = _option_values(_lucky_inputs(state, pax_registry)[0])
    assert "000|space|p1|carrier" not in options
    assert "000|space|p1|destroyer" in options

    # Die result 1: fighter and infantry cost 0.5 (lower), destroyer costs 1 (not lower).
    state = _lucky_state(dice=[1])
    state.systems["000"].space_units = {"p1": {"fighter": 2, "destroyer": 1}}
    state.systems["000"].planet_units = {"maaluuk": {"p1": {"infantry": 1}}}
    with bound_registry(pax_registry):
        options = _option_values(_lucky_inputs(state, pax_registry)[0])
    assert "000|space|p1|fighter" in options
    assert "000|maaluuk|p1|infantry" in options
    assert "000|space|p1|destroyer" not in options


@pax_ruling("C_action_cards/lucky-shot/3", "C_action_cards/lucky-shot/5")
def test_pax_lucky_shot_excludes_structures_own_and_neutral_units(
    pax_registry: StaticDataRegistry, grid: HexGrid
) -> None:
    state = _lucky_state(dice=[9])
    sys0 = state.systems["000"]
    sys0.space_units = {
        "p1": {"cruiser": 1},
        "p2": {"dreadnought": 1},  # own unit
        "neutral": {"destroyer": 1},  # neutral is not "another player's unit"
        "p3": {"fighter": 1},
    }
    sys0.planet_units = {
        "maaluuk": {"p1": {"pds": 1, "spacedock": 1, "infantry": 1}},
    }
    with bound_registry(pax_registry):
        targets = action_cards_units.pax_lucky_targets(state, pax_registry, "p2")
        keys = {target["key"] for target in targets}
        options = _option_values(_lucky_inputs(state, pax_registry)[0])
    assert "000|space|p1|cruiser" in keys
    assert "000|space|p3|fighter" in keys
    assert "000|maaluuk|p1|infantry" in keys
    for forbidden in (
        "000|space|p2|dreadnought",
        "000|space|neutral|destroyer",
        "000|maaluuk|p1|pds",
        "000|maaluuk|p1|spacedock",
    ):
        assert forbidden not in keys
        assert forbidden not in options
    # A structure / own unit is refused by the effect as well.
    with bound_registry(pax_registry):
        with pytest.raises(ValueError):
            action_cards.play_action_card(
                state, pax_registry, "p2", "lucky",
                {"target_0": "000|maaluuk|p1|pds"},
            )


@pax_ruling("C_action_cards/lucky-shot/4")
def test_pax_lucky_shot_destroys_directly_and_sustain_damage_cannot_prevent(
    pax_registry: StaticDataRegistry, grid: HexGrid
) -> None:
    state = _lucky_state(dice=[6])
    state.systems["000"].space_units = {"p1": {"dreadnought": 1}}
    with bound_registry(pax_registry):
        played, implemented = action_cards.play_action_card(
            state, pax_registry, "p2", "lucky",
            {"target_0": "000|space|p1|dreadnought"},
        )
    assert implemented
    assert "dreadnought" not in played.systems["000"].space_units.get("p1", {})
    assert played.pending_offers == []
    assert not played.systems["000"].damaged_units


@pax_ruling("C_action_cards/lucky-shot/1")
def test_pax_lucky_shot_rejects_two_dice_destroying_the_same_single_unit(
    pax_registry: StaticDataRegistry, grid: HexGrid
) -> None:
    state = _lucky_state(dice=[5, 5])
    state.systems["000"].planet_units = {"maaluuk": {"p1": {"infantry": 1}}}
    with bound_registry(pax_registry):
        with pytest.raises(ValueError, match="more times"):
            action_cards.play_action_card(
                state, pax_registry, "p2", "lucky",
                {
                    "target_0": "000|maaluuk|p1|infantry",
                    "target_1": "000|maaluuk|p1|infantry",
                },
            )


@pax_ruling("C_action_cards/lucky-shot/6")
def test_pax_lucky_shot_destruction_survives_a_later_scramble_reroll(
    pax_registry: StaticDataRegistry, grid: HexGrid
) -> None:
    """A later Scramble Frequency reroll does not undo a Lucky Shot that already resolved."""
    for seed in range(1, 200):
        state = _lucky_state(dice=[6])
        state.rng_seed = seed
        inv = state.invasion
        assert inv is not None
        inv.defense_pending["maaluuk"] = 1
        inv.log[0]["hits"] = 1
        state.players["p1"].private.action_cards = ["scramble"]
        state.systems["000"].space_units = {"p1": {"cruiser": 1}}
        with bound_registry(pax_registry):
            destroyed, implemented = action_cards.play_action_card(
                state, pax_registry, "p2", "lucky",
                {"target_0": "000|space|p1|cruiser"},
            )
            assert implemented
            assert "cruiser" not in destroyed.systems["000"].space_units.get("p1", {})
            rerolled, scramble_implemented = action_cards.play_action_card(
                destroyed, pax_registry, "p1", "scramble",
            )
        assert scramble_implemented
        assert rerolled.invasion is not None
        entry = rerolled.invasion.log[-1]
        if entry["rolls"][0]["dice"] != [1]:
            continue
        assert entry["rerolled"] is True
        # Die 1 is lower than a cruiser's cost 2, so a Lucky Shot re-read after the reroll
        # could not have destroyed it; the unit stays destroyed.
        assert "cruiser" not in rerolled.systems["000"].space_units.get("p1", {})
        return
    raise AssertionError("no seed produced a low Scramble Frequency reroll")


@pax_ruling("C_action_cards/lucky-shot/7")
def test_pax_lucky_shot_leaves_the_space_cannon_defense_hits_unchanged(
    pax_registry: StaticDataRegistry, grid: HexGrid
) -> None:
    """Lucky Shot does not consume or cancel the dice's hits: the landing forces still take them."""
    state = _lucky_state(dice=[6])
    inv = state.invasion
    assert inv is not None
    inv.defense_pending["maaluuk"] = 1
    inv.log[0]["hits"] = 1
    inv.committed = {"maaluuk": {"infantry": 3}}
    state.systems["000"].planet_units = {"maaluuk": {"p1": {"infantry": 3}}}
    state.systems["000"].space_units = {"p1": {"cruiser": 1}}
    with bound_registry(pax_registry):
        played, implemented = action_cards.play_action_card(
            state, pax_registry, "p2", "lucky",
            {"target_0": "000|space|p1|cruiser"},
        )
        assert implemented
        assert "cruiser" not in played.systems["000"].space_units.get("p1", {})
        assert played.invasion is not None
        assert played.invasion.defense_pending == {"maaluuk": 1}
        assert played.invasion.log[0]["hits"] == 1
        done = invasion.assign_defense_hits(
            played, grid, pax_registry, "maaluuk",
            sustain={}, destroy={"infantry": 1}, destroy_damaged={},
        )
    assert done.invasion is not None
    assert done.systems["000"].planet_units["maaluuk"]["p1"]["infantry"] == 2
    assert done.invasion.defense_pending == {}
    assert "maaluuk" in done.invasion.defense_resolved


# --------------------------------------------------------------------------- Ancient Burial Sites


def _planets_for_traits(registry: StaticDataRegistry) -> dict[str, str]:
    """One planet for each trait (cultural / hazardous / industrial)."""
    found: dict[str, str] = {}
    for planet in sorted(registry.planets):
        traits = exploration.planet_traits(registry, planet, None)
        if len(traits) == 1 and traits[0] not in found:
            found[traits[0]] = planet
        if len(found) == 3:
            break
    assert set(found) == {"cultural", "hazardous", "industrial"}, found
    return found


def _planets_with_trait(registry: StaticDataRegistry, trait: str) -> list[str]:
    return [
        planet for planet in sorted(registry.planets)
        if exploration.planet_traits(registry, planet, None) == [trait]
    ]


def _abs_state(registry: StaticDataRegistry, owners: dict[str, str]) -> GameState:
    state = GameState(
        phase=Phase.AGENDA,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        custodians_removed=True,
        players={
            pid: PlayerState(player_id=pid, color=pid) for pid in ("p1", "p2", "p3")
        },
        systems={
            "000": SystemState(
                position="000", system_id="09", planet_owners=dict(owners)
            )
        },
        agenda=AgendaPhaseState(step=AgendaStep.REVEAL, agenda_number=1),
    )
    state.decks.agenda_deck = ["revolution"]
    state.decks.agenda_deck_seeded = True
    state.decks.content_set = variants.PAX
    state.players["p1"].private.action_cards = ["abs"]
    return state


@pax_ruling("C_action_cards/ancient-burial-sites/1")
def test_pax_ancient_burial_sites_exhausts_the_trait_for_every_player(
    pax_registry: StaticDataRegistry,
) -> None:
    planets = _planets_for_traits(pax_registry)
    cultural = planets["cultural"]
    cultural_two = next(
        p for p in _planets_with_trait(pax_registry, "cultural") if p != cultural
    )
    hazardous = planets["hazardous"]
    industrial = planets["industrial"]
    owners = {cultural: "p1", hazardous: "p1", industrial: "p2"}
    state = _abs_state(pax_registry, owners)
    # p2 also controls another cultural planet; p3 owns none of the chosen trait.
    state.systems["101"] = SystemState(
        position="101", system_id="20", planet_owners={cultural_two: "p2"}
    )
    state.players["p2"].exhausted_planets = [cultural_two]  # already exhausted stays
    with bound_registry(pax_registry):
        row = next(
            row for row in action_cards.playability(state, pax_registry, "p1")
            if row["card_id"] == "abs"
        )
        assert row["playable"] and row["implemented"] and row["reaction"]
        inputs = action_cards.card_inputs(state, pax_registry, "p1", "abs")[1]
        assert _option_values(inputs[0]) == ["cultural", "hazardous", "industrial"]
        played, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "abs", {"trait": "cultural"}
        )
    assert implemented
    assert played.players["p1"].exhausted_planets == [cultural]
    assert played.players["p2"].exhausted_planets == [cultural_two]
    assert played.players["p3"].exhausted_planets == []
    assert hazardous not in played.players["p1"].exhausted_planets
    assert industrial not in played.players["p2"].exhausted_planets
    # A player with no planet of the trait keeps what they had.
    assert played.players["p3"].exhausted_planets == []


@pax_ruling("C_action_cards/ancient-burial-sites/2")
def test_pax_ancient_burial_sites_counts_attachment_traits_and_empty_trait(
    pax_registry: StaticDataRegistry,
) -> None:
    planets = _planets_for_traits(pax_registry)
    hazardous = planets["hazardous"]
    state = _abs_state(pax_registry, {hazardous: "p1"})
    # Terraform adds all three traits to the planet (an attachment trait counts).
    state.planet_attachments = {hazardous: ["terraform"]}
    with bound_registry(pax_registry):
        assert "cultural" in exploration.planet_traits(pax_registry, hazardous, state)
        played, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "abs", {"trait": "cultural"}
        )
    assert implemented
    assert played.players["p1"].exhausted_planets == [hazardous]

    # No one has an industrial planet: choosing that trait is legal and exhausts nothing.
    empty = _abs_state(pax_registry, {hazardous: "p1"})
    assert not any(
        "industrial" in exploration.planet_traits(pax_registry, p, empty)
        for p in (hazardous,)
    )
    with bound_registry(pax_registry):
        played_empty, implemented = action_cards.play_action_card(
            empty, pax_registry, "p1", "abs", {"trait": "industrial"}
        )
    assert implemented
    assert played_empty.players["p1"].exhausted_planets == []
    assert played_empty.pending_offers == []


@pax_ruling("C_action_cards/ancient-burial-sites/3")
def test_pax_ancient_burial_sites_is_a_plain_exhaust(
    pax_registry: StaticDataRegistry,
) -> None:
    planets = _planets_for_traits(pax_registry)
    cultural = planets["cultural"]
    state = _abs_state(pax_registry, {cultural: "p1"})
    state.players["p1"].trade_goods = 3
    before_tg = state.players["p1"].trade_goods
    with bound_registry(pax_registry):
        played, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "abs", {"trait": "cultural"}
        )
    assert implemented
    assert played.players["p1"].exhausted_planets == [cultural]
    assert played.players["p1"].trade_goods == before_tg
    assert played.pending_offers == []
    assert played.pending_window is None


# ----------------------------------------------------------------------------- official versions


def test_official_lucky_shot_and_ancient_burial_sites_are_unchanged(
    registry: StaticDataRegistry,
) -> None:
    key_lucky = "action_cards:lucky"
    key_abs = "action_cards:abs"
    with bound_registry(registry):
        official_lucky = rules_hooks.effect_for(key_lucky)
        official_abs = rules_hooks.effect_for(key_abs)
        assert official_lucky is not None and official_abs is not None
        assert rules_hooks.inputs_for(key_lucky) is not None
        assert rules_hooks.inputs_for(key_abs) is not None
        assert official_lucky.__name__ == "lucky_shot"
        assert official_abs.__name__ == "ancient_burial_sites"
    # PAX registrations are separate functions, never the official ones.
    pax = StaticDataRegistry(content_set=variants.PAX)
    with bound_registry(pax):
        pax_lucky = rules_hooks.effect_for(key_lucky)
        pax_abs = rules_hooks.effect_for(key_abs)
        assert pax_lucky is not None and pax_abs is not None
        assert pax_lucky is not official_lucky and pax_abs is not official_abs
        assert pax_lucky.__name__ == "lucky_shot_pax"
        assert pax_abs.__name__ == "ancient_burial_sites_pax"
        lucky_inputs = rules_hooks.inputs_for(key_lucky)
        abs_inputs = rules_hooks.inputs_for(key_abs)
        assert lucky_inputs is not None and abs_inputs is not None
        assert lucky_inputs.__name__ == "lucky_pax_inputs"
        assert abs_inputs.__name__ == "abs_pax_inputs"
