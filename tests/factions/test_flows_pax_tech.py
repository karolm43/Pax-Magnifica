"""PAX generic technologies through the API (T-0205).

One scenario per interactive clause: the client routes a player uses, including the offer
endpoint. Today: X-89 Bacterial Weapon's "when your ground forces would be destroyed" offer in a
ground combat.
"""

from __future__ import annotations

from typing import Any

import pytest

from src.core import variants
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow

Json = dict[str, Any]

_TILE = "26"  # a plain tile with one planet


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


def _pax_ground_combat(
    flow: Flow, mine: dict[str, int], theirs: dict[str, int]
) -> str:
    """``me`` lands ``mine`` on a rival's planet holding ``theirs`` and starts the ground combat."""
    position, _ = flow.plain_pair()
    flow.set_tile(position, _TILE)
    planet = flow.planets(position)[0]
    flow.ground(position, planet, flow.other, theirs)
    flow.space(position, flow.me, {"carrier": 1, **mine})
    flow.activate(position)
    flow.to_step("INVASION")
    if flow.state()["invasion"] is None:
        flow.post("/tactical/invasion/begin")
    while flow.state()["invasion"]["phase"] != "COMMIT":
        flow.post("/tactical/invasion/next")
    flow.post("/tactical/invasion/commit", {"commits": [
        {"planet": planet, "baseType": bt, "count": n} for bt, n in mine.items()
    ]})
    for _ in range(4):
        if flow.state()["invasion"]["phase"] == "GROUND_COMBAT":
            break
        flow.post("/tactical/invasion/next")
    flow.post("/tactical/battle/start", {"planet": planet})
    return planet


def test_pax_x89_prevention_offer_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """The offer pops up before the ground-combat assignment; accepting it exhausts the card and
    reduces the hits the owner has to assign (the real ``/offers`` routes)."""
    flow = Flow(pax_registry, "muaat", pax=True)
    flow.player(lambda p: p["technologies"].append("x89c4"), flow.other)
    _pax_ground_combat(flow, {"infantry": 4}, {"infantry": 3})
    flow.fight(stop=lambda: flow.has_offer("half of the destroyed", flow.other))
    assert flow.has_offer("half of the destroyed", flow.other)
    other_faction = flow.state()["players"][flow.other]["faction"]
    before = int(flow.battle()["pendingHits"].get(other_faction, 0))
    assert before > 0
    flow.accept("half of the destroyed", pid=flow.other)
    after = int(flow.battle()["pendingHits"].get(other_faction, 0))
    assert after < before
    assert "x89c4" in flow.state()["players"][flow.other]["exhausted_technologies"]
