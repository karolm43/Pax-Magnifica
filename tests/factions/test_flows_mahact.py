"""The Mahact Gene-Sorcerers — scenarios through the real API (availability, RULES.md 62.23)."""

from __future__ import annotations

import pytest

from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _me(flow: Flow, pid: str | None = None) -> Json:
    return flow.state()["players"][pid or flow.me]  # type: ignore[no-any-return]


def _to_vote(flow: Flow, deck: list[str]) -> None:
    """Status -> agenda with a fixed deck -> reveal -> the rival is about to vote."""
    flow.post("/god-mode/patch", {"custodians_removed": True})
    flow.to_status()
    flow.finish_status()
    service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
    state = service.current_state().clone()
    assert state.phase.value == "AGENDA"
    state.decks.agenda_deck = list(deck)
    state.decks.agenda_deck_seeded = True
    service.replace_state(state, label="test")
    flow.post("/agenda/reveal", {"player_id": state.speaker_id})
    if flow.state()["agenda"]["vote_order"][0] == flow.me:
        flow.post("/agenda/abstain", {"player_id": flow.me})


def test_edict_po_wygranej_walce(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "mahact")
    reinf = _me(flow, flow.other)["cc_reinf"]
    position = flow.space_combat({"dreadnought": 3}, {"destroyer": 1})
    flow.fight()
    state = flow.state()
    # RULES.md 64.5: the note names the system, so the signature can find its tile.
    notes = [n for n in state["ability_notes"] if n["component"] == "abilities:edict"]
    assert notes and notes[-1]["position"] == position
    assert _me(flow)["foreign_fleet_tokens"] == [flow.other]
    assert _me(flow, flow.other)["cc_reinf"] == reinf - 1


@covers("technologies:gr")
def test_genetic_recombination_w_glosowaniu(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "mahact")
    flow.player(lambda p: p["technologies"].append("gr"))
    _to_vote(flow, ["regulations"])
    assert flow.state()["agenda"]["vote_order"][0] in (flow.other, flow.me)
    assert flow.playable()["gr"]["playable"]
    flow.use("technology", "gr", {"outcome": "against"})
    assert "gr" in _me(flow)["exhausted_technologies"]
    decision = flow.offer("Genetic Recombination", flow.other)
    assert "auto" not in decision["inputs"][0]
    flow.accept("Genetic Recombination", {"choice": "vote"}, pid=flow.other)
    planets = [p for p in _me(flow, flow.other)["controlled_planets"]]
    resp = flow.post("/agenda/vote", {"player_id": flow.other, "outcome": "for",
                                      "planets": planets}, ok=False)
    assert resp.status_code == 422 and "Genetic Recombination" in resp.text
    flow.post("/agenda/vote", {"player_id": flow.other, "outcome": "against", "planets": planets})
    assert flow.state()["agenda"]["votes"][flow.other]["outcome"] == "against"


@covers("leaders:mahacthero")
def test_benediction_przez_api(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "mahact")
    source, dest = flow.plain_pair()
    flow.clear_space(source)
    flow.clear_space(dest)
    flow.space(source, flow.me, {"cruiser": 2})
    flow.space(dest, flow.other, {"destroyer": 1})
    flow.player(lambda p: p["leader_states"].__setitem__("mahacthero", "unlocked"))
    assert flow.playable()["mahacthero"]["playable"]
    flow.use("leader", "mahacthero", {"source": source, "destination": dest})
    state = flow.state()
    combat = state["active_combat"]
    assert combat["position"] == dest and combat["no_retreat"]
    assert combat["attacker"] == flow.me
    assert state["players"][flow.me]["leader_states"]["mahacthero"] == "purged"
    flow.fight()
    assert flow.battle().get("step") in (None, "DONE")


@covers("promissory_notes:scepter")
def test_scepter_na_poczatku_fazy_strategii(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "mahact")
    position, _ = flow.plain_pair()
    flow.space(position, flow.other, {"cruiser": 1})
    flow.give_note("scepter", flow.other)

    def to_strategy(s: Json) -> None:
        for p in s["players"].values():
            p["strategy_cards"] = []
            p["exhausted_strategy_cards"] = []

    flow.edit(to_strategy, phase="STRATEGY", active=flow.me)
    row = flow.notes_playable(flow.other)["scepter"]
    assert row["playable"], row
    flow.play_note(flow.other, "scepter", {"system": position})
    state = flow.state()
    assert flow.me in state["systems"][position]["command_tokens"]  # the Mahact places too
    assert "scepter" in state["players"][flow.me]["private"]["promissory_notes"]


@covers("units:mahact_mech")
def test_starlancer_konczy_ture_rywala(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "mahact")
    position, _ = flow.plain_pair()
    flow.space(position, flow.me, {"mech": 1})
    flow.player(lambda p: p.__setitem__("foreign_fleet_tokens", [flow.other]))
    flow.edit(active=flow.other)
    flow.activate(position)
    flow.accept("Starlancer")
    state = flow.state()
    assert state["players"][flow.me]["foreign_fleet_tokens"] == []
    if flow.has_offer("Starlancer", flow.other):
        flow.accept("Starlancer", {"pool": "tactical"}, pid=flow.other)
    if (flow.state().get("turn_end_window") or {}).get("held"):
        # T-0863: a forced end holds for the rival's affordable expedition - End Turn declines it.
        flow.decline_all()
    assert flow.state()["active_player_id"] == flow.me  # the rival's turn ended


@covers("pax:technologies:cl2")
def test_pax_crimson_legionnaire_returns_captured_infantry(
    registry: StaticDataRegistry,
) -> None:
    """The PAX card's start-of-turn placement runs through the API; no offer when one answer."""
    from src.core import variants

    pax = StaticDataRegistry(content_set=variants.PAX)
    flow = Flow(pax, "mahact", pax=True)
    flow.player(lambda p: p.update(
        technologies=[*p["technologies"], "cl2"], infantry_ii_on_card=1
    ))
    planet = flow.planets(flow.home)[0]
    units_before = flow.state()["systems"][flow.home]["planet_units"][planet][flow.me][
        "infantry"
    ]
    flow.other_turn()
    flow.decline_all()
    if flow.state().get("pending_window"):
        flow.client.post("/window/close", json={})
    flow.pass_and_end(flow.other)  # the turn of ``me`` starts: the captured infantry returns
    me = _me(flow)
    assert me["infantry_ii_on_card"] == 0
    after = flow.state()["systems"][flow.home]["planet_units"][planet][flow.me]["infantry"]
    assert after == units_before + 1


@covers("breakthroughs:mahactbt")
def test_vaults_of_the_heir_przez_api(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "mahact")
    flow.player(lambda p: p.__setitem__("breakthrough_unlocked", True))
    tech = sorted(_me(flow)["technologies"])[0]
    assert flow.playable()["mahactbt"]["playable"]
    flow.use("breakthrough", "mahactbt", {"technology": tech})
    me = _me(flow)
    assert tech not in me["technologies"] and tech in me["purged_technologies"]
    assert len(me["relics"]) == 1
