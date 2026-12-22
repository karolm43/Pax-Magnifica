"""The Xxcha Kingdom — scenariusze przez prawdziwe API (dostępność dla gracza, RULES.md 62.9)."""

from __future__ import annotations

import pytest

from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers
from tests.test_pax_ruling_coverage import pax_ruling

_CARD = "industrial_initiative"  # karta ACTION bez celów (gain TG za planety przemysłowe)


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _with_planet_system(flow: Flow, registry: StaticDataRegistry) -> tuple[str, str]:
    """Sąsiad domu Xxcha dostaje kafel z 1 planetą (rzadka mapa startowa ma tylko domy)."""
    position = flow.neighbor_of(flow.home)
    tile = next(
        sid for sid, s in sorted(registry.systems.items())
        if len(s.planets) == 1 and sid.isdigit() and 19 <= int(sid) <= 30
    )
    flow.set_tile(position, tile)
    return position, registry.systems[tile].planets[0]


def _to_agenda(flow: Flow, deck: list[str]) -> str:
    """Status → agenda z ustaloną talią agend; zwraca mówcę."""
    flow.post("/god-mode/patch", {"custodians_removed": True})
    flow.to_status()
    flow.finish_status()
    service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
    state = service.current_state().clone()
    assert state.phase.value == "AGENDA"
    state.decks.agenda_deck = list(deck)
    state.decks.agenda_deck_seeded = True
    service.replace_state(state, label="test")
    return str(state.speaker_id)


def _form(flow: Flow, kind: str, component: str) -> Json:
    resp = flow.client.get(
        f"/faction-component/{kind}/{component}/form", params={"player_id": flow.me}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()  # type: ignore[no-any-return]


@covers("abilities:peace_accords")
def test_peace_accords_po_diplomacy(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "xxcha")
    position, planet = _with_planet_system(flow, registry)

    def diplomacy(p: Json) -> None:
        p["strategy_cards"] = [2]

    flow.player(diplomacy)
    flow.post("/strategy/play", {"player_id": flow.me, "initiative": 2})
    flow.post("/strategy/primary-step", {"player_id": flow.me, "payload": {"system": flow.home}})
    flow.post("/strategy/primary-step", {"player_id": flow.me, "payload": {"planets": []}})
    offer = flow.offer("Peace Accords")
    values = [o["value"] for o in offer["inputs"][0]["options"]]
    assert f"{position}|{planet}" in values
    flow.accept("Peace Accords", {"planet": f"{position}|{planet}"})
    state = flow.state()
    assert state["systems"][position]["planet_owners"][planet] == flow.me
    assert planet in state["players"][flow.me]["exhausted_planets"]
    # RULES.md 64.5: the note names the system, so the signature can find its tile.
    notes = [n for n in flow.state()["ability_notes"]
             if n["component"] == "abilities:peace_accords"]
    assert notes and notes[-1]["position"] == position


@covers("abilities:quash")
def test_quash_podmienia_agende(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "xxcha")
    speaker = _to_agenda(flow, ["mutiny", "minister_peace", "minister_war"])
    flow.post("/agenda/reveal", {"player_id": speaker})
    tokens = flow.state()["players"][flow.me]["strategic_cc"]
    assert tokens >= 1
    assert f"{flow.me}:quash" in flow.available()
    flow.use("ability", "quash")
    state = flow.state()
    assert state["agenda"]["agenda_id"] == "minister_peace"
    assert state["players"][flow.me]["strategic_cc"] == tokens - 1


@covers("promissory_notes:favor")
def test_political_favor_u_rywala(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "xxcha")
    note = flow.give_note("favor", flow.other)
    speaker = _to_agenda(flow, ["mutiny", "minister_peace", "minister_war"])
    flow.post("/agenda/reveal", {"player_id": speaker})
    tokens = flow.state()["players"][flow.me]["strategic_cc"]
    row = flow.notes_playable(flow.other)[note]
    assert row["playable"], row["reason"]
    flow.play_note(flow.other, note)
    flow.pass_reactions()  # T-0353: queued in the agenda pause; elapse it to resolve
    state = flow.state()
    assert state["agenda"]["agenda_id"] == "minister_peace"
    assert state["players"][flow.me]["strategic_cc"] == tokens - 1
    assert note in state["players"][flow.me]["private"]["promissory_notes"]  # wraca do Xxcha


def _instinct(p: Json) -> None:
    p["technologies"].append("it")
    p.update(strategic_cc=2)
    p["private"]["action_cards"] = []  # Xxcha bez kart - i tak może anulować (jawne)


@covers("technologies:it")
def test_instinct_training_anuluje_karte_rywala(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "xxcha")
    flow.player(_instinct)
    flow.other_turn()
    flow.pass_reactions()  # T-0353: elapse the turn-start protective pause first
    flow.player(lambda p: p["private"].update(action_cards=[_CARD]), flow.other)
    flow.post("/action-card/play", {"player_id": flow.other, "card_id": _CARD, "params": {}})
    held = flow.state()["held_play"]
    assert held is not None and held["card_id"] == _CARD
    assert f"{flow.me}:it" in flow.available()
    flow.use("technology", "it")
    state = flow.state()
    assert state["held_play"] is None
    assert _CARD in state["decks"]["action_card_discard"]
    me = state["players"][flow.me]
    assert "it" in me["exhausted_technologies"] and me["strategic_cc"] == 1
    # Anulowana karta ACTION oddaje akcję tury (F_xxcha) - rywal może zrobić inną akcję.
    assert not state["players"][flow.other]["took_action_this_turn"]


def test_instinct_training_anuluje_sabotage(registry: StaticDataRegistry) -> None:
    """F_xxcha: Instinct Training może anulować Sabotage - karta Xxcha działa mimo Sabotage."""
    flow = Flow(registry, "xxcha")
    flow.player(_instinct)
    flow.player(lambda p: p["private"].update(action_cards=[_CARD]))
    flow.player(lambda p: p["private"].update(action_cards=["sabo1"]), flow.other)
    flow.post("/action-card/play", {"player_id": flow.me, "card_id": _CARD, "params": {}})
    flow.post("/action-card/play", {"player_id": flow.other, "card_id": "sabo1", "params": {}})
    held = flow.state()["held_play"]
    assert held["counter"]["card_id"] == "sabo1"
    flow.use("technology", "it")
    state = flow.state()
    assert state["held_play"]["counter"] is None and state["held_play"]["card_id"] == _CARD
    assert "sabo1" in state["decks"]["action_card_discard"]
    flow.finish_hold()
    state = flow.state()
    assert state["held_play"] is None
    assert _CARD in state["decks"]["action_card_discard"]  # rozstrzygnięta zwykłą ścieżką


@covers("technologies:nf")
def test_nullification_field_konczy_ture(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "xxcha")
    def nullification(p: Json) -> None:
        p["technologies"].append("nf")
        p.update(strategic_cc=2)

    flow.player(nullification)
    flow.other_turn()
    _, target = flow.plain_pair()
    flow.space(target, flow.me, {"cruiser": 1})
    flow.post("/tactical/activate", {"position": target})
    flow.accept("Nullification Field")
    if (flow.state().get("turn_end_window") or {}).get("held"):
        # T-0863: the forced end holds for the rival's affordable expedition - End Turn declines it.
        flow.decline_all()
    state = flow.state()
    assert state["tactical_step"] is None and state["active_system"] is None
    assert state["active_player_id"] == flow.me  # tura rywala skończona
    assert "nf" in state["players"][flow.me]["exhausted_technologies"]


@covers("leaders:xxchaagent")
def test_ggrocuto_rinn_odnawia_planete(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "xxcha")
    planet = flow.planets(flow.home)[0]
    flow.player(lambda p: p.update(exhausted_planets=[planet]))
    assert flow.playable()["xxchaagent"]["playable"], flow.playable()["xxchaagent"]["reason"]
    values = [o["value"] for o in _form(flow, "leader", "xxchaagent")["inputs"][0]["options"]]
    removal = next(v for v in values if v.startswith(f"{flow.home}|{planet}|") and
                   not v.endswith("|none"))
    infantry = flow.state()["systems"][flow.home]["planet_units"][planet][flow.me]["infantry"]
    flow.use("leader", "xxchaagent", {"planet": removal})
    state = flow.state()
    assert planet not in state["players"][flow.me]["exhausted_planets"]
    units = state["systems"][flow.home]["planet_units"][planet][flow.me]
    assert units.get("infantry", 0) == infantry - 1
    assert state["players"][flow.me]["leader_states"]["xxchaagent"] == "exhausted"


@covers("leaders:xxchahero-te")
def test_xxekir_grom_stawia_pds_i_mechy(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "xxcha")
    planets = flow.planets(flow.home)
    def hero(p: Json) -> None:
        p["leader_states"]["xxchahero-te"] = "unlocked"
        p["exhausted_planets"] = list(planets)

    flow.player(hero)
    assert flow.playable()["xxchahero-te"]["playable"]
    options = [o["value"] for o in _form(flow, "leader", "xxchahero-te")["inputs"][0]["options"]]
    mech = next(v for v in options if v.startswith(f"mech|{planets[0]}|"))
    pds = next(v for v in options if v.startswith(f"pds|{planets[0]}|"))
    before = flow.state()["systems"][flow.home]["planet_units"][planets[0]][flow.me]
    flow.use("leader", "xxchahero-te", {"units": [mech, pds]})
    state = flow.state()
    after = state["systems"][flow.home]["planet_units"][planets[0]][flow.me]
    assert after.get("mech", 0) == before.get("mech", 0) + 1
    assert after.get("pds", 0) == before.get("pds", 0) + 1
    exhausted = state["players"][flow.me]["exhausted_planets"]
    assert planets[0] not in exhausted and all(p in exhausted for p in planets[1:])
    assert state["players"][flow.me]["leader_states"]["xxchahero-te"] == "purged"


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    from src.core import variants

    return StaticDataRegistry(content_set=variants.PAX)


@covers("pax:leaders:xxchaagent")
@pax_ruling("C_leaders/ggrocuto-rinn/1", "C_leaders/ggrocuto-rinn/5")
def test_pax_ggrocuto_readies_any_planet(pax_registry: StaticDataRegistry) -> None:
    flow = Flow(pax_registry, "xxcha", pax=True)
    position, _ = flow.plain_pair()
    flow.set_tile(position, "26")
    planet = flow.planets(position)[0]
    flow.ground(position, planet, flow.me, {"infantry": 1})
    flow.player(lambda p: p.update(exhausted_planets=[planet]))
    assert f"{flow.me}:xxchaagent" in flow.available()  # the "At any time" window is open
    assert flow.playable()["xxchaagent"]["playable"], flow.playable()["xxchaagent"]["reason"]
    flow.use("leader", "xxchaagent", {"planet": f"{position}|{planet}|none"})
    assert planet not in flow.state()["players"][flow.me]["exhausted_planets"]


@covers("pax:leaders:xxchaagent")
@pax_ruling(
    "C_leaders/ggrocuto-rinn/2", "C_leaders/ggrocuto-rinn/3", "C_leaders/ggrocuto-rinn/4",
    "C_leaders/ggrocuto-rinn/5",
)
def test_pax_ggrocuto_readies_an_opponents_planet_and_its_own_system(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX: any exhausted planet (not only yours); removal from the planet's own system too."""
    flow = Flow(pax_registry, "xxcha", pax=True)
    position, _ = flow.plain_pair()
    flow.set_tile(position, "27")  # New Albion + Starpoint
    planets = flow.planets(position)
    ready_planet, remove_planet = planets[0], planets[1]

    def setup(s: Json) -> None:
        s["players"][flow.me]["exhausted_planets"] = []
        s["players"][flow.other]["exhausted_planets"] = [ready_planet]
        system = s["systems"][position]
        system["planet_units"].setdefault(ready_planet, {})[flow.other] = {"infantry": 1}
        system["planet_owners"][ready_planet] = flow.other
        system["planet_units"].setdefault(remove_planet, {})[flow.me] = {"infantry": 1}
        system["planet_owners"][remove_planet] = flow.me

    flow.edit(setup)
    assert flow.playable()["xxchaagent"]["playable"], flow.playable()["xxchaagent"]["reason"]
    values = [o["value"] for o in _form(flow, "leader", "xxchaagent")["inputs"][0]["options"]]
    assert f"{position}|{ready_planet}|none" in values
    removal = next(
        value for value in values
        if value.startswith(f"{position}|{ready_planet}|{position}|{remove_planet}|")
    )
    flow.use("leader", "xxchaagent", {"planet": removal})
    state = flow.state()
    assert ready_planet not in state["players"][flow.other]["exhausted_planets"]
    assert state["systems"][position]["planet_units"][remove_planet].get(flow.me, {}).get(
        "infantry", 0
    ) == 0


@covers("pax:leaders:xxchacommander")
def test_pax_qanoj_vote_bonus(pax_registry: StaticDataRegistry) -> None:
    flow = Flow(pax_registry, "xxcha", pax=True)
    flow.player(lambda p: p["leader_states"].update(xxchacommander="unlocked"))
    planet = flow.planets(flow.home)[0]
    influence = int(flow.registry.planets[planet].influence or 0)
    speaker = _to_agenda(flow, ["mutiny", "minister_peace", "minister_war"])
    flow.post("/agenda/reveal", {"player_id": speaker})
    for _ in range(6):
        agenda = flow.state()["agenda"]
        if agenda["step"] == "VOTE" and agenda["unresolvable"]:
            flow.post("/agenda/discard", {"player_id": flow.state()["speaker_id"]})
            flow.post("/agenda/reveal", {"player_id": flow.state()["speaker_id"]})
            continue
        if agenda["step"] == "VOTE":
            break
        flow.post("/agenda/continue", {"player_id": flow.state()["speaker_id"]}, ok=False)
    flow.post("/agenda/abstain", {"player_id": flow.other}, ok=False)
    flow.post("/agenda/vote", {"player_id": flow.me, "outcome": "for", "planets": [planet]})
    votes = flow.state()["agenda"]["votes"][flow.me]["votes"]
    assert votes == influence + 1  # Qanoj: +1 vote per planet exhausted to vote


@covers("pax:leaders:xxchacommander")
def test_pax_qanoj_moves_a_unit_into_coexistence(pax_registry: StaticDataRegistry) -> None:
    flow = Flow(pax_registry, "xxcha", pax=True)
    flow.player(lambda p: p["leader_states"].update(xxchacommander="unlocked"))
    position, planet = _with_planet_system(flow, pax_registry)
    home_planet = flow.planets(flow.home)[0]

    def setup(s: Json) -> None:
        s["players"][flow.me]["exhausted_planets"] = [home_planet]
        s["systems"][flow.home]["planet_units"].setdefault(home_planet, {})[flow.me] = {
            "infantry": 1}
        s["systems"][position]["planet_units"].setdefault(planet, {})[flow.other] = {
            "infantry": 1}
        s["systems"][position]["planet_owners"][planet] = flow.other

    flow.edit(setup)
    assert flow.playable()["xxchaagent"]["playable"], flow.playable()["xxchaagent"]["reason"]
    flow.use("leader", "xxchaagent", {"planet": f"{flow.home}|{home_planet}|none"})
    assert flow.has_offer("Elder Qanoj")
    flow.accept("Elder Qanoj", {
        "move": f"{flow.home}|{home_planet}|infantry|{position}|{planet}",
    })
    assert flow.me in flow.state()["systems"][position]["coexisting"][planet]


# ------------------------------------------------------------------ PAX technologies (T-0114)


@covers("pax:technologies:it")
def test_pax_instinct_training_uses_its_own_window(pax_registry: StaticDataRegistry) -> None:
    """PAX Instinct Training cancels another player's action card without a strategy token."""
    flow = Flow(pax_registry, "xxcha", pax=True)
    flow.player(lambda p: p["technologies"].append("it"))
    row = flow.playable()["it"]
    assert row["mode"] == "window"
    assert "action card" in str(row["reason"])
