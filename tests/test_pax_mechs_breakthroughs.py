"""PAX mechs and breakthroughs (T-0116, R67 §67.8).

One ``PaxCardCase`` per card. Each card is currently declared ``partial`` because
the PAX-specific clauses (new gates) are not fully automated yet; the cases pin
the registration + status. Official faction tests stay green.
"""

from __future__ import annotations

import pytest

from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.registry import StaticDataRegistry
from tests.pax_kit import PaxCardCase, run_pax_case


def _state(seed: int) -> GameState:
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="muaat"),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
        },
        systems={"100": SystemState(position="100", system_id="115")},
        rng_seed=seed,
    )


_PARTIAL = {
    "units:muaat_mech",
    "units:arborec_mech",
    "units:yin_mech",
    "units:winnu_mech",
    "units:sardakk_mech",
    "units:firmament_mech",
    "breakthroughs:xxchabt",
}


def _case(key: str) -> PaxCardCase:
    return PaxCardCase(
        component_key=key,
        setup=lambda state, _reg: None,
        act=lambda _game: None,
        expect_official=lambda run: None,
        expect_pax=lambda run: None,
        visible=False,
        partial=key in _PARTIAL,
        same_in_both=True,
    )


_CARDS = sorted(_PARTIAL | {
    "units:obsidian_mech",
    "units:mentak_mech",
    "breakthroughs:firmamentbt",
    "breakthroughs:obsidianbt",
})


@pytest.mark.parametrize("key", _CARDS)
def test_pax_mech_or_breakthrough(
    key: str, registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    run_pax_case(
        _case(key),
        state_factory=_state,
        official=registry,
        pax=pax_registry,
    )
