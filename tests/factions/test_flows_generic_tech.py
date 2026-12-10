"""Generic technologies through the real API (T-0308).

One scenario per interactive clause of a technology that is not a faction technology. Today:
Predictive Intelligence's end-of-turn command-token redistribution, the "pools" offer card of
the decision-window sweep. No ``@covers``: ``test_flow_coverage`` only knows faction components
(and action cards), so a generic technology key would fail its typo guard.
"""

from __future__ import annotations

import pytest

from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def test_predictive_intelligence_redistributes_command_tokens_at_turn_end(
    registry: StaticDataRegistry,
) -> None:
    """A ready Predictive Intelligence owner ends the turn and accepts a redistribution.

    The offer is the pools card (inputs keyed tactical / fleet / strategic); accepting exhausts
    the card and moves one token from the strategy to the tactic pool, keeping the fleet pool -
    and with it the fleet-pool window - untouched.
    """
    flow = Flow(registry, "sol")
    try:
        flow.player(lambda p: p["technologies"].append("pi"))
        position, _ = flow.plain_pair()
        flow.activate(position)
        flow.decline_all()
        flow.end_turn()

        assert flow.has_offer("Predictive Intelligence", flow.me)
        offer = flow.offer("Predictive Intelligence", flow.me)
        assert [item["key"] for item in offer["inputs"]] == [
            "tactical", "fleet", "strategic"
        ]

        before = flow.state()["players"][flow.me]
        tactical = int(before["tactical_cc"])
        fleet = int(before["fleet_cc"])
        strategic = int(before["strategic_cc"])
        assert strategic >= 1  # a token leaves the strategic pool, never the fleet pool
        flow.accept("Predictive Intelligence", {
            "tactical": tactical + 1, "fleet": fleet, "strategic": strategic - 1,
        })

        after = flow.state()["players"][flow.me]
        assert (int(after["tactical_cc"]), int(after["fleet_cc"])) == (
            tactical + 1, fleet
        )
        assert int(after["strategic_cc"]) == strategic - 1
        assert "pi" in after["exhausted_technologies"]
    finally:
        flow.close()
