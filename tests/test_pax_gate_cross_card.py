"""Official faction abilities that read a replaced PAX card by id (T-0107, R67 §67.8 point 7).

Pillage, Technological Singularity and Mitosis each read another component by a hardcoded id.
In a PAX game the replaced card is inert ("Interim state" paragraph of R67 §67.8), so the official
clause must not run even where the PAX text repeats part of it; an official game is unchanged.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from src.core import rules_hooks, variants
from src.core.game_state import ActiveCombat, GameState, Phase, PlayerState, SystemState
from src.core.hooks.factions import arborec, mentak, nekro
from src.core.registry import StaticDataRegistry


@pytest.fixture(scope="module")
def official() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def pax() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


@pytest.fixture(autouse=True)
def _loaded(official: StaticDataRegistry) -> Iterator[None]:
    """Load the hook packages (they fill the side registries) and bind the official registry."""
    rules_hooks.all_hooks()
    rules_hooks.bind_registry(official)
    yield
    rules_hooks.bind_registry(official)


# --- Mentak Pillage vs Promise of Protection ----------------------------------------------------


def _pillage_state() -> GameState:
    """p1 = Mentak in 000; p2 = Sol in the neighbouring 101 with 3 trade goods and the note."""
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="mentak", trade_goods=1),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol", trade_goods=3),
        },
        systems={
            "000": SystemState(
                position="000", system_id="18", space_units={"p1": {"cruiser": 1}}
            ),
            "101": SystemState(
                position="101", system_id="20", space_units={"p2": {"cruiser": 1}}
            ),
            "301": SystemState(position="301", system_id="21"),
        },
    )
    state.players["p2"].promissory_notes_in_play = ["pop"]
    return state


def test_official_promise_of_protection_still_stops_pillage(
    official: StaticDataRegistry,
) -> None:
    rules_hooks.bind_registry(official)
    reason = mentak.pillage_reason(_pillage_state(), "p1", "p2")
    assert reason is not None and "Promise of Protection" in reason


def test_pax_promise_of_protection_does_not_stop_pillage(pax: StaticDataRegistry) -> None:
    """The PAX Promise has no Pillage clause (R67 §67.8 point 7: no official logic under PAX)."""
    rules_hooks.bind_registry(pax)
    state = _pillage_state()
    assert mentak.pillage_reason(state, "p1", "p2") is None
    mentak.pillage_on_gain(state, "p1", {"player": "p2", "params": {"take": "trade_good"}})
    assert state.players["p1"].trade_goods == 2
    assert state.players["p2"].trade_goods == 2


# --- Nekro Technological Singularity vs Antivirus -----------------------------------------------

_SINGULARITY_CTX: dict[str, Any] = {"player": "p2", "position": "104"}


def _singularity_state() -> GameState:
    """p1 = the Nekro in a space combat at 104; p2 = Sol, owns Neural Motivator, holds the note."""
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="nekro"),
            "p2": PlayerState(
                player_id="p2", color="blue", faction="sol", technologies=["nm"]
            ),
        },
        systems={"104": SystemState(position="104", system_id="46")},
    )
    state.active_combat = ActiveCombat(
        kind="space", position="104", attacker="p1", defender="p2"
    )
    state.players["p2"].promissory_notes_in_play = ["antivirus"]
    return state


def test_official_antivirus_still_blocks_singularity(official: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(official)
    state = _singularity_state()
    assert nekro.antivirus_protects(state, "p2") is True
    assert nekro._singularity_ready(state, "p1", _SINGULARITY_CTX) is False


def test_pax_antivirus_does_not_block_singularity(pax: StaticDataRegistry) -> None:
    """The PAX Antivirus has no Singularity clause; only the official text protects."""
    rules_hooks.bind_registry(pax)
    state = _singularity_state()
    assert nekro.antivirus_protects(state, "p2") is False
    assert nekro._singularity_ready(state, "p1", _SINGULARITY_CTX) is True


# --- Arborec Mitosis vs Letani Behemoth's DEPLOY ------------------------------------------------


def _mitosis_state() -> GameState:
    """p1 = Arborec, controls Industrex with 2 infantry; the mech variant is resolved from data."""
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="102",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="green", faction="arborec", trade_goods=4),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
        },
        systems={
            "102": SystemState(position="102", system_id="115"),
            "103": SystemState(position="103", system_id="19"),
        },
        rng_seed=7,
    )
    state.systems["102"].planet_owners = {"industrex": "p1"}
    state.systems["102"].planet_units = {"industrex": {"p1": {"infantry": 2}}}
    return state


def _mitosis_options(
    state: GameState, registry: StaticDataRegistry
) -> list[dict[str, Any]]:
    inputs = arborec.mitosis_inputs(state, registry, "p1", {})
    return [option for option in inputs[0]["options"]]


def test_official_mitosis_offers_the_letani_behemoth_conversion(
    official: StaticDataRegistry,
) -> None:
    rules_hooks.bind_registry(official)
    state = _mitosis_state()
    assert arborec._has_mech_option(state, official, "p1") is True
    assert any("Letani Behemoth" in option["label"] for option in _mitosis_options(state, official))
    assert "units:arborec_mech" in rules_hooks.covered_components(official)


def test_pax_mitosis_offers_no_mech_conversion(pax: StaticDataRegistry) -> None:
    """PAX's Letani Behemoth has no DEPLOY: no option, no inputs, no forced conversion.

    The official branch stays off whatever PAX registers for the unit: the phase ticket might
    add a PAX Letani Behemoth registration, and this test must keep passing.
    """
    rules_hooks.bind_registry(pax)
    state = _mitosis_state()
    assert arborec._has_mech_option(state, pax, "p1") is False
    options = _mitosis_options(state, pax)
    assert not any("Letani Behemoth" in option["label"] for option in options)
    assert any("1 infantry on" in option["label"] for option in options)
    with pytest.raises(ValueError, match="DEPLOY is not in play"):
        arborec.mitosis(state, "p1", {"params": {"mitosis": "mech|102|industrex"}})
