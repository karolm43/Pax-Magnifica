"""Cooperative registration options (RULES.md 54.15 e): ``mutual``, ``target``, ``owner_picks``,
``ACTION:`` components and technologies on request, proxies (Ssruu) and shared keys (Deepgloom)."""

from __future__ import annotations

import pytest

from src.core import cooperative, rules_hooks
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow

ALPHA = "creussalpha"


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(registry)


def _offer_inputs(flow: Flow, name: str) -> dict[str, list[str]]:
    offer = flow.offer(name)
    return {i["key"]: [o["value"] for o in i.get("options", [])] for i in offer["inputs"]}


# --- mutual + target: Carth of Golden Sands ------------------------------------------------------


def test_mutual_component_keeps_the_owner_prompt_and_is_requestable(
    registry: StaticDataRegistry,
) -> None:
    flow = Flow(registry, "hacan")
    assert f"{flow.me}:hacanagent" in flow.available()  # mutual: the Hacan is still prompted
    assert flow.has_boost("Carth of Golden Sands", flow.other)


def test_target_limits_the_deal_to_the_requester(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "hacan")
    flow.request_boost("Carth of Golden Sands", flow.other)
    assert _offer_inputs(flow, "Carth of Golden Sands")["target"] == [flow.other]
    offer = flow.offer("Carth of Golden Sands")
    resp = flow.post("/offers/accept", {
        "actor_id": flow.me, "offer_id": offer["id"], "params": {"target": "self"},
    }, ok=False)
    assert resp.status_code == 422  # the deal is for the requester, not the Hacan's own use
    flow.accept("Carth of Golden Sands", {"target": flow.other})
    state = flow.state()
    assert state["players"][flow.other]["commodities"] == state["players"][flow.other][
        "commodity_value"]
    assert state["players"][flow.me]["commodities"] == 0


# --- ACTION: technology on request: Wormhole Generator -------------------------------------------


def test_action_technology_deal_uses_the_owners_component_action(
    registry: StaticDataRegistry,
) -> None:
    flow = Flow(registry, "ghost")
    flow.player(lambda p: p["technologies"].append("wg"))
    target, _ = flow.plain_pair()
    assert flow.has_boost("Wormhole Generator", flow.other)
    flow.request_boost("Wormhole Generator", flow.other)
    offer = flow.offer("Wormhole Generator")
    assert offer["player_id"] == flow.me  # owner_picks: the Creuss decides the details
    flow.accept("Wormhole Generator", {"token": ALPHA, "position": target})
    state = flow.state()
    assert "wg" in state["players"][flow.me]["exhausted_technologies"]
    assert state["systems"][target]["faction_tokens"]["space"][ALPHA] == flow.me
    assert not flow.has_boost("Wormhole Generator", flow.other)  # exhausted / action used


def test_action_component_is_requestable_only_on_the_owners_turn(
    registry: StaticDataRegistry,
) -> None:
    flow = Flow(registry, "ghost")
    flow.player(lambda p: p["technologies"].append("wg"))
    flow.other_turn()
    assert not flow.has_boost("Wormhole Generator", flow.other)  # RULES.md 31.8


# --- Deepgloom Executable: one key, a hook AND a window use --------------------------------------


def test_shared_key_keeps_separate_specs(registry: StaticDataRegistry) -> None:
    key = "breakthroughs:yssarilbt"
    assert cooperative.is_pull(key)
    hook = cooperative.spec_for(key, component=False)
    lend = cooperative.spec_for(key, component=True)
    assert hook is not None and hook.mutual and hook.target is None
    assert lend is not None and lend.mutual and lend.target == "player"


def test_deepgloom_lend_on_request_goes_to_the_requester(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "yssaril")
    flow.player(lambda p: p.update(breakthrough_unlocked=True))
    assert f"{flow.me}:yssarilbt" in flow.available()  # the Yssaril keeps its own window
    flow.request_boost("Deepgloom Executable", flow.other)
    assert _offer_inputs(flow, "Deepgloom Executable")["player"] == [flow.other]
    flow.accept("Deepgloom Executable", {"player": flow.other})
    effects = flow.state()["active_effects"]
    assert any(e["key"] == "breakthroughs:yssarilbt:stall_tactics" and e["owner"] == flow.other
               for e in effects)


# --- Ssruu: a copied pull agent is a boost of the Yssaril ----------------------------------------


def test_ssruu_copy_of_a_pull_agent_is_requestable(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "yssaril", other="saar")
    target, _ = flow.plain_pair()
    flow.activate(target)
    flow.decline_all()
    flow.pass_reactions()
    flow.end_turn()
    flow.post("/tactical/activate", {"position": target})  # the Saar activates
    rows = [b for b in flow.boosts(flow.other) if b["name"] == "Captain Mendosa"]
    assert [r["owner"] for r in rows] == [flow.me]  # Ssruu's copy; the Saar's own is an offer
    assert flow.has_offer("Captain Mendosa", flow.other)


# --- Letani Ospha end to end: listed on the Arborec's turn, a deal, the ship owner decides -------


def _owned(flow: Flow, pid: str | None = None) -> set[str]:
    data = flow.client.get("/boosts", params={"player_id": pid or flow.me}).json()
    return {row["source"] for row in data["owned"]}


def test_letani_ospha_is_requestable_on_the_arborecs_turn(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "arborec")
    assert "leaders:arborecagent" in _owned(flow)  # the Arborec sets its terms
    rows = [b for b in flow.boosts(flow.other) if b["source"] == "leaders:arborecagent"]
    assert [(r["owner"], r["name"]) for r in rows] == [(flow.me, "Letani Ospha")]
    flow.request_boost("Letani Ospha", flow.other)
    ships = _offer_inputs(flow, "Letani Ospha")["ship"]
    assert ships and all(s.startswith(f"{flow.other}|") for s in ships)  # target: the requester
    flow.accept("Letani Ospha", {"ship": ships[0]})
    assert flow.has_offer("replace a ship", flow.other)  # the ship's owner picks the replacement
    assert not flow.has_boost("Letani Ospha", flow.other)  # exhausted / action used


def test_letani_ospha_is_not_requestable_on_another_turn(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "arborec")
    flow.other_turn()
    assert not flow.has_boost("Letani Ospha", flow.other)  # ACTION: the Arborec's turn only
    assert "leaders:arborecagent" in _owned(flow)  # the owner's panel still lists it


# --- Owner's panel: hook pulls on technologies and units, units not on the board ----------------


def test_owner_panel_lists_pull_technologies_and_faction_units(
    registry: StaticDataRegistry,
) -> None:
    flow = Flow(registry, "empyrean")
    flow.player(lambda p: p["technologies"].append("as"))
    owned = _owned(flow)
    assert {"technologies:as", "units:empyrean_flagship", "units:empyrean_mech"} <= owned
    ghost = Flow(registry, "ghost")
    assert "units:ghost_mech" in _owned(ghost)  # Icarus Drive, before any mech is built


def test_owner_panel_skips_technologies_the_player_lacks(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "empyrean")
    flow.player(lambda p: p.update(technologies=[t for t in p["technologies"] if t != "as"]))
    assert "technologies:as" not in _owned(flow)
    assert not {s for s in _owned(Flow(registry, "sol")) if s.startswith("units:")}


# --- Visionaria Select: an ACTION breakthrough other players may ask for -------------------------


def test_visionaria_select_is_requestable(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "deepwrought")
    for _ in range(2):
        offer = flow.offer("starting research")
        flow.accept("starting research", {"technology": offer["inputs"][0]["options"][0]["value"]})
    flow.player(lambda p: p.update(breakthrough_unlocked=True, breakthrough_exhausted=False))
    flow.player(lambda p: p.update(trade_goods=0), flow.other)
    assert not flow.has_boost("Visionaria Select", flow.other)  # cannot take part
    flow.player(lambda p: p.update(trade_goods=3), flow.other)
    assert "breakthroughs:deepwroughtbt" in _owned(flow)
    flow.request_boost("Visionaria Select", flow.other)
    flow.accept("Visionaria Select", {})
    assert flow.state()["players"][flow.me]["breakthrough_exhausted"]
    assert flow.has_offer("take part", flow.other)  # the requester still decides to take part


# --- Guard: every ticked component of an implemented faction is registered ----------------------

_TICKED = (  # docs/archive/faction_components_checklist.md, [x] rows of implemented factions
    "leaders:arborecagent", "leaders:argentagent", "leaders:cabalagent",
    "abilities:aetherpassage", "leaders:empyreanagent", "breakthroughs:empyreanbt",
    "technologies:as", "units:empyrean_flagship", "units:empyrean_mech",
    "leaders:ghostagent", "technologies:wg", "units:ghost_mech",
    "leaders:hacanagent", "leaders:jolnaragent", "leaders:l1z1xagent", "leaders:letnevagent",
    "leaders:mentakagent", "leaders:muaatagent", "leaders:naaluagent-te", "breakthroughs:naalubt",
    "leaders:naazagent", "leaders:nekroagent", "leaders:nomadagentmercer",
    "leaders:nomadagentthundarian",
    "breakthroughs:nomadbt", "leaders:saaragent", "leaders:sardakkagent", "leaders:solagent",
    "leaders:titansagent", "breakthroughs:titansbt", "leaders:winnuagent", "leaders:winnuhero",
    "leaders:xxchaagent", "leaders:yinagent", "breakthroughs:yssarilbt",
    "leaders:deepwroughtagent", "breakthroughs:deepwroughtbt",
)


@pytest.mark.parametrize("key", _TICKED)
def test_ticked_component_is_cooperative(key: str) -> None:
    assert cooperative.is_pull(key), key
