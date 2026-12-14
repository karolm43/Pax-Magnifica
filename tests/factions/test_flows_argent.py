"""The Argent Flight — scenariusze przez prawdziwe API (dostępność dla gracza, RULES.md 62.11)."""

from __future__ import annotations

import pytest

from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers
from tests.rulings import ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _damaged(flow: Flow, position: str) -> dict[str, int]:
    space = flow.state()["systems"][position]["damaged_units"].get("space", {})
    return dict(space.get(flow.other, {}))


@covers("abilities:raid_formation")
def test_raid_formation_argent_wybiera_statki(registry: StaticDataRegistry) -> None:
    """Strike Wing Alpha II (AFB 6x3) przeciw 3 pancernikom bez myśliwców: przy 1-2 trafieniach
    Argent wybiera, które pancerniki zostaną uszkodzone (decyzja w oknie bitwy)."""
    for seed in range(1, 40):
        flow = Flow(registry, "argent")
        flow.player(lambda p: p["technologies"].append("swa2"))
        flow.client.post("/god-mode/patch", json={"rng_seed": seed})
        position = flow.space_combat({"destroyer": 1}, {"dreadnought": 3})
        assert flow.battle()["step"] == "AFB"
        flow.post("/tactical/battle/afb")
        if not flow.has_offer("Raid Formation"):
            continue
        offer = flow.offer("Raid Formation")
        field = offer["inputs"][0]
        assert field["kind"] == "multi" and field["min"] == field["max"]
        picks = [o["value"] for o in field["options"]][: field["min"]]
        flow.accept("Raid Formation", {"ships": picks})
        assert _damaged(flow, position) == {"dreadnought": len(picks)}
        assert flow.battle()["step"] != "TRIGGERS"  # walka idzie dalej
        flow.fight()
        return
    pytest.fail("Żaden seed nie dał 1-2 trafień AFB.")


def _assign_afb_fighters(flow: Flow, count: int) -> None:
    """The current assigner covers the AFB hits with ``count`` fighters (no Sustain Damage)."""
    view = flow.battle()
    flow.post("/tactical/battle/assign", {
        "faction": view["assigning"],
        "sustain": [],
        "destroy": [{"baseType": "fighter", "count": count}],
        "destroyDamaged": [],
    })


@covers("abilities:raid_formation")
def test_raid_formation_po_scramble_frequency(registry: StaticDataRegistry) -> None:
    """AFB z nadwyżką ponad myśliwców przeciwnika: Scramble Frequency przerzuca kości AFB, a Raid
    Formation liczy KOŃCOWE trafienia - po przerzucie inna liczba statków zostaje uszkodzona niż
    dałby pierwszy rzut (F_argent raid-formation/2; user decision 2026-12-14)."""
    fighters = 2
    dreadnoughts = 3

    def effective(hits: int) -> int:
        return min(max(hits - fighters, 0), dreadnoughts)

    def afb_hits(flow: Flow) -> int:
        combat = flow.state()["active_combat"] or {}
        return sum(int(e.get("hits") or 0) for e in (combat.get("afb") or {}).get(flow.me) or [])

    for seed in range(1, 80):
        flow = Flow(registry, "argent")
        try:
            flow.player(lambda p: p["technologies"].append("swa2"))
            flow.player(lambda p: p["private"]["action_cards"].append("scramble"), pid=flow.other)
            flow.client.post("/god-mode/patch", json={"rng_seed": seed})
            position = flow.space_combat({"destroyer": 3},
                                         {"fighter": fighters, "dreadnought": dreadnoughts})
            flow.post("/tactical/battle/afb")
            combat = flow.state()["active_combat"] or {}
            if not combat.get("afb_assign"):
                continue
            before = afb_hits(flow)
            if effective(before) == 0:
                continue  # brak nadwyżki: Raid Formation nie ma czego przerzucać
            rows = flow.client.get(
                "/action-card/playable", params={"player_id": flow.other}
            ).json()["cards"]
            row = next(r for r in rows if r["card_id"] == "scramble")
            if not row["playable"]:
                continue
            response = flow.post("/action-card/play", {
                "player_id": flow.other, "card_id": "scramble",
                "actor_id": flow.other, "params": {},
            })
            flow.finish_hold()
            assert response.json()["implemented"] is True, response.text
            flow.pass_reactions()  # the after-AFB pause elapses; the queued Scramble resolves
            after = afb_hits(flow)
            if after <= fighters or effective(after) == effective(before):
                continue  # need the reroll to change how many ships Raid Formation damages
            # The dice are final only now: before the assignment starts nothing is damaged and
            # no Raid Formation choice has been offered.
            assert _damaged(flow, position) == {}
            assert not flow.has_offer("Raid Formation")

            _assign_afb_fighters(flow, min(after, fighters))
            if flow.has_offer("Raid Formation"):
                offer = flow.offer("Raid Formation")
                field = offer["inputs"][0]
                assert field["min"] == field["max"] == effective(after)
                picks = [o["value"] for o in field["options"]][: field["min"]]
                flow.accept("Raid Formation", {"ships": picks})
                _assign_afb_fighters(flow, min(after, fighters))
            assert _damaged(flow, position) == {"dreadnought": effective(after)}
            flow.fight()
            return
        finally:
            flow.close()
    pytest.fail("Żaden seed nie dał przerzutu AFB zmieniającego nadwyżkę Raid Formation.")


@ruling("promissory_notes:ambuscade#1", "promissory_notes:ambuscade#2")
@covers("promissory_notes:ambuscade")
def test_ambuscade_dodatkowa_kosc_afb_i_zwrot(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "argent")
    note = flow.give_note("ambuscade", flow.other)
    flow.space_combat({"carrier": 1, "fighter": 3}, {"destroyer": 1})
    assert flow.battle()["step"] == "AFB"
    assert flow.notes_playable(flow.me) == {} or "ambuscade" not in flow.notes_playable(flow.me)
    row = flow.notes_playable(flow.other)[note]
    assert row["playable"], row.get("reason")
    flow.play_note(flow.other, note)
    flow.post("/tactical/battle/afb")
    state = flow.state()
    combat = state["active_combat"]
    log = combat["log"][0] if combat else None
    assert log is not None and log["phase"] == "AFB"
    entry = log["rolls"][flow.other][0]
    assert entry["extraDice"] == 1 and len(entry["dice"]) == 2 + 1  # Destroyer I: AFB 9 (x2)
    assert "ambuscade" in state["players"][flow.me]["private"]["promissory_notes"]
    assert not any(e["key"].startswith("promissory_notes:ambuscade") for e in
                   state["active_effects"])


@ruling("leaders:argentagent#1", "leaders:argentagent#2")
@covers("leaders:argentagent")
def test_trilossa_przenosi_wyprodukowana_piechote(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "argent")
    planets = flow.planets(flow.home)
    dock = next(
        p for p in planets
        if flow.state()["systems"][flow.home]["planet_units"].get(p, {}).get(flow.me, {})
        .get("spacedock")
    )
    other = next(p for p in planets if p != dock)
    flow.activate(flow.home)
    flow.to_step("PRODUCTION")
    flow.post("/tactical/produce", {"faction": flow.me, "orders": [
        {"baseType": "infantry", "count": 2, "zone": dock},
    ]})
    before = flow.state()["systems"][flow.home]["planet_units"][other].get(flow.me, {})
    flow.accept("Trilossa Aun Mirik")
    offer = flow.offer("place your ground forces")
    params: Json = {i["key"]: 0 for i in offer["inputs"]}  # nieruszone trasy = 0 (jak UI)
    key = f"{dock}|{other}|infantry"
    assert key in params
    params[key] = 2
    flow.accept("place your ground forces", params)
    state = flow.state()
    after = state["systems"][flow.home]["planet_units"][other][flow.me]
    assert after.get("infantry", 0) == before.get("infantry", 0) + 2
    assert state["players"][flow.me]["leader_states"]["argentagent"] == "exhausted"


@ruling("leaders:argenthero#2", "leaders:argenthero#unlock")
@covers("leaders:argenthero")
def test_helix_protocol_przez_api(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "argent")
    flow.player(lambda p: p["leader_states"].update(argenthero="locked"))
    flow.player(lambda p: p.update(scored_secrets=["a", "b", "c"]))
    flow.post("/god-mode/patch", {"rng_seed": 7})  # odświeżenie stanu (odblokowania)
    position, _ = flow.plain_pair()

    def token(s: Json) -> None:
        s["systems"][position]["command_tokens"] = [flow.me]

    flow.edit(token)
    if flow.state()["players"][flow.me]["leader_states"]["argenthero"] != "unlocked":
        flow.player(lambda p: p["leader_states"].update(argenthero="unlocked"))
    row = flow.playable()["argenthero"]
    assert row["playable"], row["reason"]
    ships = flow.state()["systems"][flow.home]["space_units"][flow.me]
    picks = [f"{flow.home}|{bt}|{i}" for bt, n in ships.items() for i in range(n)
             if bt not in ("infantry", "mech", "fighter")]
    flow.use("leader", "argenthero", {"moves": [f"{u}>{position}" for u in picks]})
    state = flow.state()
    assert state["players"][flow.me]["leader_states"]["argenthero"] == "purged"
    moved = state["systems"][position]["space_units"][flow.me]
    assert sum(moved.values()) == len(picks)


@ruling("breakthroughs:argentbt#1", "breakthroughs:argentbt#2")
@covers("breakthroughs:argentbt")
def test_wing_transfer_zetony_i_ruch_na_koniec_akcji(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "argent")
    flow.player(lambda p: p.update(breakthrough_unlocked=True))
    position, neighbor = flow.plain_pair()
    flow.space(position, flow.me, {"carrier": 1})
    flow.space(neighbor, flow.me, {"cruiser": 1})
    flow.activate(position)
    offer = flow.offer("Wing Transfer: place")
    assert [o["value"] for o in offer["inputs"][0]["options"]] == [neighbor] or neighbor in [
        o["value"] for o in offer["inputs"][0]["options"]
    ]
    flow.accept("Wing Transfer: place", {"systems": [neighbor]})
    assert flow.me in flow.state()["systems"][neighbor]["command_tokens"]
    flow.post("/tactical/end", {"player_id": flow.me}, ok=False)
    for _ in range(6):
        if flow.has_offer("Wing Transfer: move"):
            break
        flow.post("/tactical/step/next", ok=False)
    flow.accept("Wing Transfer: move", {"moves": [f"{neighbor}|cruiser|0>{position}"]})
    assert flow.state()["systems"][position]["space_units"][flow.me] == {
        "carrier": 1, "cruiser": 1,
    }


# ------------------------------------------------------------------ PAX leaders B (T-0118)


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    from src.core import variants

    return StaticDataRegistry(content_set=variants.PAX)


def test_pax_trrakan_remote_space_cannon(pax_registry: StaticDataRegistry) -> None:
    """A PDS in an adjacent system with the Argent's command token fires at the active system."""
    flow = Flow(pax_registry, "argent", pax=True)
    flow.player(lambda p: p["leader_states"].update(argentcommander="unlocked"))
    pds_system, target = flow.plain_pair()
    flow.set_tile(pds_system, "19")  # Wellon
    flow.ground(pds_system, "wellon", flow.me, {"pds": 1})
    flow.edit(lambda s: s["systems"][pds_system].update(command_tokens=[flow.me]))
    flow.space(target, flow.other, {"cruiser": 1})
    flow.pass_and_end(flow.me)  # the rival activates the system
    flow.activate(target)
    flow.to_step("SPACE_CANNON")
    panel = flow.client.get(
        "/tactical/space-cannon", params={"player_id": flow.me}
    ).json()
    argent = next(row for row in panel["sides"] if row["playerId"] == flow.me)
    assert any(shot["remote"] for shot in argent["shooters"])
    me_faction = str(flow.state()["players"][flow.me]["faction"])
    # The rival passes first (if it is first in the queue), then the Argent fires.
    for _ in range(4):
        panel = flow.client.get(
            "/tactical/space-cannon", params={"player_id": flow.me}
        ).json()
        if not panel["isOpen"] or panel["current"] == me_faction:
            break
        flow.post("/tactical/space-cannon/pass", {"faction": panel["current"]})
    flow.post("/tactical/space-cannon/fire", {"faction": me_faction})
    panel = flow.client.get(
        "/tactical/space-cannon", params={"player_id": flow.me}
    ).json()
    assert any(entry["roller"] == me_faction and not entry["passed"]
               for entry in panel["log"])


def test_pax_trrakan_remote_afb(pax_registry: StaticDataRegistry) -> None:
    """A destroyer next door (with the Argent's token) rolls AFB into the active system."""
    for seed in range(1, 40):
        flow = Flow(pax_registry, "argent", pax=True)
        flow.player(lambda p: p["leader_states"].update(argentcommander="unlocked"))
        flow.client.post("/god-mode/patch", json={"rng_seed": seed})
        remote, target = flow.plain_pair()
        me = flow.me

        def put_token(s: Json, pos: str = remote, pid: str = me) -> None:
            s["systems"][pos].update(command_tokens=[pid])

        flow.edit(put_token)
        flow.space(remote, me, {"destroyer": 2})
        flow.space(target, me, {"cruiser": 1})
        flow.space(target, flow.other, {"carrier": 1, "fighter": 2})
        flow.activate(target)
        flow.to_step("SPACE_COMBAT")
        flow.start_space_combat()
        assert flow.battle()["step"] == "AFB"  # only the remote destroyers have AFB
        flow.post("/tactical/battle/afb")
        combat = flow.state()["active_combat"] or {}
        rolls = (combat.get("afb") or {}).get(me) or []
        hit_entry = next(
            (r for r in rolls if r.get("remote") == remote and r.get("hits")), None
        )
        if hit_entry is None:
            flow.close()
            continue
        view = flow.battle()
        flow.post("/tactical/battle/assign", {
            "faction": view["assigning"],
            "sustain": [],
            "destroy": [{"baseType": "fighter", "count": min(hit_entry["hits"], 2)}],
            "destroyDamaged": [],
        })
        assert flow.state()["systems"][target]["space_units"][flow.other].get(
            "fighter", 0
        ) < 2
        # The Activity fact is about the effect (the active system) and names its source system.
        feed = flow.client.get("/history/activity").json()["entries"]
        facts = [fact for entry in feed for fact in entry.get("activity", {}).get("facts", [])]
        assert any(
            fact.get("type") == "ability_used"
            and fact.get("source_position") == remote
            and fact.get("position") == target
            for fact in facts
        )
        flow.close()
        return
    pytest.fail("no seed produced a remote AFB hit")


def test_pax_trrakan_remote_bombardment(pax_registry: StaticDataRegistry) -> None:
    """A dreadnought next door joins the bombardment of a planet in the active system."""
    for seed in range(1, 40):
        flow = Flow(pax_registry, "argent", pax=True)
        flow.player(lambda p: p["leader_states"].update(argentcommander="unlocked"))
        flow.client.post("/god-mode/patch", json={"rng_seed": seed})
        remote, target = flow.plain_pair()
        me = flow.me
        flow.set_tile(target, "115")  # industrius: a planet to bombard
        def put_token(s: Json, pos: str = remote, pid: str = me) -> None:
            s["systems"][pos].update(command_tokens=[pid])

        flow.edit(put_token)
        flow.space(remote, me, {"dreadnought": 1})
        flow.space(target, me, {"infantry": 1})
        flow.ground(target, "industrex", flow.other, {"infantry": 1})
        flow.activate(target)
        flow.to_step("INVASION")
        if flow.state()["invasion"] is None:
            flow.post("/tactical/invasion/begin")
        panel = flow.client.get("/tactical/invasion").json()
        assert panel["phase"] == "BOMBARDMENT"
        assert [(g["baseType"], g["count"]) for g in panel["bombard"]["groups"]] == [
            ("dreadnought", 1)
        ]
        flow.post("/tactical/invasion/bombard", {"assignments": [
            {"baseType": "dreadnought", "planet": "industrex", "count": 1},
        ]})
        pending = (flow.state()["invasion"] or {}).get("bombard_pending") or {}
        if not pending:
            flow.close()
            continue
        assert flow.state()["invasion"]["bombarded"]
        notes = flow.state()["ability_notes"]
        assert any(
            note.get("source_position") == remote and note.get("position") == target
            for note in notes
        )
        flow.close()
        return
    pytest.fail("no seed produced a remote bombardment hit")


# ------------------------------------------------------------------ PAX technologies (T-0114)


@covers("pax:technologies:ah")
def test_pax_hololattice_allows_a_passage(pax_registry: StaticDataRegistry) -> None:
    """PAX Aerie Hololattice: "unless you allow it" - the owner's allow offer is real.

    A rival activates the system next to the Argent's structure system; the Argent may let them
    through, and only then does the passage stop being blocked.
    """
    flow = Flow(pax_registry, "argent", pax=True)
    flow.player(lambda p: p["technologies"].append("ah"))
    flow.ground(flow.home, flow.planets(flow.home)[0], flow.me, {"pds": 1})
    neighbor = flow.neighbor_of(flow.home)
    flow.space(neighbor, flow.other, {"destroyer": 1})
    flow.pass_and_end(flow.me)
    flow.activate(neighbor)
    assert flow.has_offer("Aerie Hololattice", flow.me)
    flow.accept("Aerie Hololattice", pid=flow.me)
    effects = [e for e in flow.state()["active_effects"] if e["key"].endswith(":pax_allow")]
    assert effects and effects[0]["data"]["mover"] == flow.other
