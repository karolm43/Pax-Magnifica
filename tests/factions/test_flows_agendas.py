"""API flow scenarios for agendas with no ``@covers`` scenario yet (T-0430).

One scenario per agenda id the compliance sweep listed as untested: 6 official
(``conscription``, ``incentive``, ``minister_antiquities``, ``minister_sciences``,
``rep_govt``, ``unconventional``), the PAX variants of those plus ``classified`` /
``grant_reallocation``, and the PAX-only Absol ids. ``@covers`` keys are
content-set-agnostic, so every shared id gets one scenario per content set,
each asserting that variant's own text from ``assets/`` (Attempt 2). Each
scenario reveals the agenda in a real agenda phase through the API
(``/agenda/*``), votes, confirms, and observes the one-time effect now or the
law's lasting effect at the moment it matters (next production, research,
vote, Imperial scoring), with an Activity-feed assertion.
"""

from __future__ import annotations

import pytest

from src.core import map_string, technology, variants
from src.core.components import ComponentCategory
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


# --------------------------------------------------------------------- helpers


def _ready(flow: Flow, card: str, *, laws: dict[str, str] | None = None) -> None:
    """God-Mode staging (the pattern of ``test_flows_absol``): agenda phase at
    REVEAL with a one-card seeded deck, ``me`` as speaker."""
    data = flow.state()
    data["phase"] = "AGENDA"
    data["agenda"] = {"step": "REVEAL"}
    data["decks"]["agenda_deck"] = [card]
    data["decks"]["agenda_deck_seeded"] = True
    data["speaker_id"] = flow.me
    data["active_player_id"] = flow.me
    data["decks"]["agenda_laws"].update(laws or {})
    resp = flow.client.put("/state", json=data)
    assert resp.status_code == 200, resp.text


def _ballots(flow: Flow, outcomes: dict[str, str]) -> None:
    """Everyone votes in vote order; ``"abstain"`` (or missing) abstains. A vote
    exhausts the voter's first influential home planet."""
    for pid in list(flow.state()["agenda"]["vote_order"]):
        outcome = outcomes.get(pid, "abstain")
        if outcome == "abstain":
            flow.post("/agenda/abstain", {"player_id": pid})
            continue
        home = str(flow.state()["players"][pid]["home_position"])
        planets = flow.planets(home)
        exhausted = set(flow.state()["players"][pid]["exhausted_planets"])
        planet = next(
            (
                p for p in planets
                if p not in exhausted
                and (flow.registry.planets[p].influence or 0) > 0
            ),
            planets[0],
        )
        flow.post("/agenda/vote", {
            "player_id": pid, "outcome": outcome, "planets": [planet],
        })


def _confirm(flow: Flow) -> None:
    if flow.state()["agenda"]["step"] == "COUNTED":
        flow.post("/agenda/confirm", {"player_id": flow.me})
    flow.pass_reactions()


def _resolve(flow: Flow, card: str, outcomes: dict[str, str]) -> None:
    _ready(flow, card)
    flow.post("/agenda/reveal", {"player_id": flow.me})
    _ballots(flow, outcomes)
    _confirm(flow)


def _facts(flow: Flow) -> list[Json]:
    entries = flow.client.get("/history/activity").json()["entries"]
    return [fact for entry in entries for fact in entry["activity"]["facts"]]


def _assert_agenda_activity(flow: Flow, card: str) -> None:
    """The feed records the agenda: directives as ``agenda``, laws as
    ``law_enacted``, both with the agenda id as the fact value."""
    assert any(
        fact["type"] in ("agenda", "law_enacted") and fact["value"] == card
        for fact in _facts(flow)
    ), [f for f in _facts(flow) if card in str(f["value"])]


def _industrial_count(flow: Flow, pid: str) -> int:
    """Planets ``pid`` controls whose type is INDUSTRIAL (assets planet data)."""
    total = 0
    for system in flow.state()["systems"].values():
        for planet, owner in (system.get("planet_owners") or {}).items():
            if owner != pid:
                continue
            planet_def = flow.registry.planets[planet]
            types = [planet_def.planet_type, *(planet_def.planet_types or [])]
            if "INDUSTRIAL" in types:
                total += 1
    return total


# ------------------------------------------------------------------ official 6


@covers("pax:agendas:conscription")
def test_regulated_conscription_pax_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Regulated Conscription, For: 1 TG per industrial planet now, and the
    law makes the next production pay full price per fighter/infantry."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        home_planet = str(flow.planets(flow.home)[0])
        flow.ground(flow.home, home_planet, flow.me, {"spacedock": 1})
        before_tg = flow.state()["players"][flow.me]["trade_goods"]
        industrial = _industrial_count(flow, flow.me)
        _resolve(flow, "conscription", {flow.me: "for", flow.other: "abstain"})
        state = flow.state()
        assert state["decks"]["agenda_laws"].get("conscription") == "for"
        assert state["players"][flow.me]["trade_goods"] == before_tg + industrial
        _assert_agenda_activity(flow, "conscription")
        # Lasting effect: 2 infantry cost 2 TG under the law (dual production
        # would pay 1 TG for the pair).
        flow.player(lambda p: p.update(trade_goods=5, passed=False))
        flow.edit(phase="ACTION", active=flow.me)
        flow.activate(flow.home)
        flow.to_step("PRODUCTION")
        flow.post("/tactical/produce", {
            "faction": flow.state()["players"][flow.me]["faction"],
            "orders": [{"baseType": "infantry", "count": 2, "zone": home_planet}],
            "spend": {"planets": [], "tradeGoods": 2},
        })
        after = flow.state()
        assert after["players"][flow.me]["trade_goods"] == 3
        placed = after["systems"][flow.home]["planet_units"][home_planet][flow.me]
        assert placed.get("infantry", 0) >= 2
    finally:
        flow.close()


@covers("agendas:conscription")
def test_regulated_conscription_official_through_the_api(
    registry: StaticDataRegistry,
) -> None:
    """Official Regulated Conscription, For (assets base text): no trade-good
    clause - only the production law. An industrial planet under my control
    pays nothing, and 2 infantry still cost 2 TG at the next production."""
    flow = Flow(registry, "sol", other="arborec")
    try:
        home_planet = str(flow.planets(flow.home)[0])
        flow.ground(flow.home, home_planet, flow.me, {"spacedock": 1})
        # One industrial planet of mine (Wellon, tile 19 in assets).
        position, _ = flow.plain_pair()
        flow.set_tile(position, "19")
        wellon = str(flow.planets(position)[0])
        flow.ground(position, wellon, flow.me, {})
        assert _industrial_count(flow, flow.me) == 1
        before_tg = flow.state()["players"][flow.me]["trade_goods"]
        _resolve(flow, "conscription", {flow.me: "for", flow.other: "abstain"})
        state = flow.state()
        assert state["decks"]["agenda_laws"].get("conscription") == "for"
        assert state["players"][flow.me]["trade_goods"] == before_tg  # no TG clause
        _assert_agenda_activity(flow, "conscription")
        flow.player(lambda p: p.update(trade_goods=5, passed=False))
        flow.edit(phase="ACTION", active=flow.me)
        flow.activate(flow.home)
        flow.to_step("PRODUCTION")
        flow.post("/tactical/produce", {
            "faction": flow.state()["players"][flow.me]["faction"],
            "orders": [{"baseType": "infantry", "count": 2, "zone": home_planet}],
            "spend": {"planets": [], "tradeGoods": 2},
        })
        after = flow.state()
        assert after["players"][flow.me]["trade_goods"] == 3
        placed = after["systems"][flow.home]["planet_units"][home_planet][flow.me]
        assert placed.get("infantry", 0) >= 2
    finally:
        flow.close()


@covers("agendas:incentive")
def test_incentive_program_reveals_stage_one_through_the_api(
    registry: StaticDataRegistry,
) -> None:
    """For: the top stage I objective is drawn and revealed face up."""
    flow = Flow(registry, "sol", other="arborec")
    try:
        expected = flow.state()["objectives"]["stage1_deck"][0]
        _resolve(flow, "incentive", {flow.me: "for", flow.other: "abstain"})
        state = flow.state()
        assert expected in state["objectives"]["revealed"]
        assert state["objectives"]["stage1_deck"][0] != expected
        assert "incentive" not in state["decks"]["agenda_laws"]  # a directive
        _assert_agenda_activity(flow, "incentive")
    finally:
        flow.close()


@covers("pax:agendas:incentive")
def test_incentive_program_pax_top_voter_draws_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Incentive Program, For: a stage I objective is revealed and the
    top "For" voter who does not score it draws 2 action cards."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        expected = flow.state()["objectives"]["stage1_deck"][0]
        cards = sorted(pax_registry.catalog.all(ComponentCategory.ACTION_CARD))
        data = flow.state()
        data["decks"]["action_card_deck"] = cards[:6]
        resp = flow.client.put("/state", json=data)
        assert resp.status_code == 200, resp.text
        hand_before = len(flow.state()["players"][flow.me]["private"]["action_cards"])
        _resolve(flow, "incentive", {flow.me: "for", flow.other: "abstain"})
        assert expected in flow.state()["objectives"]["revealed"]
        flow.pass_reactions()
        if flow.has_offer("Incentive Program", flow.me):
            offer = flow.offer("Incentive Program", flow.me)
            options = {
                str(option["value"])
                for item in offer["inputs"] for option in item.get("options", [])
            }
            assert "draw" in options, options
            flow.accept("Incentive Program", {"take": "draw"}, pid=flow.me)
        state = flow.state()
        assert len(state["players"][flow.me]["private"]["action_cards"]) == (
            hand_before + 2
        )
        _assert_agenda_activity(flow, "incentive")
    finally:
        flow.close()


@covers("agendas:minister_antiquities")
def test_minister_of_antiquities_elects_a_relic_holder(
    registry: StaticDataRegistry,
) -> None:
    """Elect Player: the elected player gains 1 relic from the deck."""
    flow = Flow(registry, "sol", other="arborec")
    try:
        expected_relic = flow.state()["decks"]["relic_deck"][0]
        _resolve(
            flow, "minister_antiquities",
            {flow.me: flow.me, flow.other: "abstain"},
        )
        state = flow.state()
        assert expected_relic in state["players"][flow.me]["relics"]
        _assert_agenda_activity(flow, "minister_antiquities")
    finally:
        flow.close()


@covers("pax:agendas:minister_antiquities")
def test_minister_of_antiquities_pax_relic_instead_of_scoring(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Minister of Antiquities: the elected player gains the card (no
    relic at election); when an Incentive Program objective would be scored,
    the owner draws a relic instead and still draws the cards."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        cards = sorted(pax_registry.catalog.all(ComponentCategory.ACTION_CARD))[:4]
        data = flow.state()
        data["decks"]["relic_deck"] = ["absol_dynamiscore"]
        data["decks"]["relic_deck_seeded"] = True
        data["decks"]["action_card_deck"] = cards
        resp = flow.client.put("/state", json=data)
        assert resp.status_code == 200, resp.text
        _resolve(
            flow, "minister_antiquities",
            {flow.me: flow.me, flow.other: "abstain"},
        )
        state = flow.state()
        assert state["decks"]["agenda_laws"].get("minister_antiquities") == flow.me
        assert state["players"][flow.me]["relics"] == []  # nothing at election
        _assert_agenda_activity(flow, "minister_antiquities")
        for pid in (flow.me, flow.other):
            flow.player(lambda p: p.__setitem__("exhausted_planets", []), pid=pid)
        # The moment the law matters: scoring the Incentive Program objective.
        _resolve(flow, "incentive", {flow.me: "for", flow.other: "abstain"})
        offer = flow.offer("Incentive Program", flow.me)
        options = {
            str(option["value"])
            for item in offer["inputs"] for option in item.get("options", [])
        }
        assert "relic" in options, options
        flow.accept("Incentive Program", {"take": "relic"}, pid=flow.me)
        state = flow.state()
        assert "absol_dynamiscore" in state["players"][flow.me]["relics"]
        assert len(state["players"][flow.me]["private"]["action_cards"]) >= 2
    finally:
        flow.close()


@covers("pax:agendas:minister_sciences")
def test_minister_of_sciences_researches_for_free_next_round(
    pax_registry: StaticDataRegistry,
) -> None:
    """The elected owner resolves the Technology primary without spending
    resources: with 0 trade goods and every planet exhausted, research still
    lands."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        _resolve(
            flow, "minister_sciences",
            {flow.me: flow.me, flow.other: "abstain"},
        )
        assert flow.state()["decks"]["agenda_laws"].get("minister_sciences") == flow.me

        def broke(player: Json) -> None:
            player["trade_goods"] = 0
            player["commodities"] = 0
            player["passed"] = False
            player["technologies"] = []  # even the starting tech is researched anew
            player["strategy_cards"] = [7]  # Technology
            player["exhausted_planets"] = list(flow.planets(flow.home))

        flow.player(broke)
        # A strategy card's primary is played as a strategic action in the
        # action phase (the Jol-Nar flow pattern).
        flow.edit(phase="ACTION", active=flow.me)
        flow.post("/strategy/play", {"player_id": flow.me, "initiative": 7})
        tech = "amd"  # Anti-mass Deflectors: zero prerequisites, in assets
        flow.post("/strategy/primary-step", {
            "player_id": flow.me,
            "payload": {"tech": tech, "planets": [], "trade_goods": 0, "skips": []},
        })
        player = flow.state()["players"][flow.me]
        assert tech in player["technologies"]
        assert player["trade_goods"] == 0  # nothing was (or could be) spent
        _assert_agenda_activity(flow, "minister_sciences")
    finally:
        flow.close()


@covers("agendas:minister_sciences")
def test_minister_of_sciences_official_researches_for_free(
    registry: StaticDataRegistry,
) -> None:
    """Official Minister of Sciences: the elected owner resolves the
    Technology primary/secondary without spending resources (no free-token
    clause in the official text)."""
    flow = Flow(registry, "sol", other="arborec")
    try:
        _resolve(
            flow, "minister_sciences",
            {flow.me: flow.me, flow.other: "abstain"},
        )
        assert flow.state()["decks"]["agenda_laws"].get("minister_sciences") == flow.me

        def broke(player: Json) -> None:
            player["trade_goods"] = 0
            player["commodities"] = 0
            player["passed"] = False
            player["technologies"] = []
            player["strategy_cards"] = [7]  # Technology
            player["exhausted_planets"] = list(flow.planets(flow.home))

        flow.player(broke)
        flow.edit(phase="ACTION", active=flow.me)
        flow.post("/strategy/play", {"player_id": flow.me, "initiative": 7})
        flow.post("/strategy/primary-step", {
            "player_id": flow.me,
            "payload": {
                "tech": "amd", "planets": [], "trade_goods": 0, "skips": [],
            },
        })
        player = flow.state()["players"][flow.me]
        assert "amd" in player["technologies"]
        assert player["trade_goods"] == 0
        _assert_agenda_activity(flow, "minister_sciences")
    finally:
        flow.close()


@covers("agendas:rep_govt")
def test_representative_government_one_vote_each_next_agenda(
    registry: StaticDataRegistry,
) -> None:
    """For passes as a law; on the next agenda planets cannot be exhausted to
    vote and each player casts exactly 1 vote."""
    flow = Flow(registry, "sol", other="arborec")
    try:
        _resolve(flow, "rep_govt", {flow.me: "for", flow.other: "abstain"})
        assert flow.state()["decks"]["agenda_laws"].get("rep_govt") == "for"
        # Ready planets again (the first agenda's vote exhausted mine).
        flow.player(lambda p: p.__setitem__("exhausted_planets", []), pid=flow.me)
        flow.player(lambda p: p.__setitem__("exhausted_planets", []), pid=flow.other)
        # The next agenda under the law (staged; the law itself stayed in play).
        _ready(flow, "mutiny")
        flow.post("/agenda/reveal", {"player_id": flow.me})
        home_planet = str(flow.planets(flow.home)[0])
        # The rival votes first (the speaker votes last): abstain, then my turn.
        flow.post("/agenda/abstain", {"player_id": flow.other})
        refused = flow.post("/agenda/vote", {
            "player_id": flow.me, "outcome": "for", "planets": [home_planet],
        }, ok=False)
        assert refused.status_code == 422, refused.text
        assert "Representative Government" in refused.text
        flow.post("/agenda/vote", {
            "player_id": flow.me, "outcome": "for", "planets": [],
        })
        state = flow.state()
        assert state["agenda"]["votes"][flow.me]["votes"] == 1
        assert home_planet not in state["players"][flow.me]["exhausted_planets"]
        _assert_agenda_activity(flow, "rep_govt")
    finally:
        flow.close()


@covers("pax:agendas:rep_govt")
def test_representative_government_pax_speaker_and_planet_count(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Representative Government, For: the top "For" voter takes the
    speaker token; from the next agenda on, votes count planets exhausted
    (not their influence): two planets cast exactly 2 votes even when their
    influence sums to more."""
    flow = Flow(pax_registry, "jolnar", other="arborec", pax=True)
    try:
        _ready(flow, "rep_govt")
        data = flow.state()
        data["speaker_id"] = flow.other
        resp = flow.client.put("/state", json=data)
        assert resp.status_code == 200, resp.text
        flow.post("/agenda/reveal", {"player_id": flow.other})
        _ballots(flow, {flow.me: "for", flow.other: "abstain"})
        if flow.state()["agenda"]["step"] == "COUNTED":
            flow.post("/agenda/confirm", {"player_id": flow.other})
        flow.pass_reactions()
        state = flow.state()
        assert state["decks"]["agenda_laws"].get("rep_govt") == "for"
        assert state["speaker_id"] == flow.me  # top "For" voter took the token
        _assert_agenda_activity(flow, "rep_govt")
        # The moment the counting clause matters: the next agenda.
        for pid in (flow.me, flow.other):
            flow.player(lambda p: p.__setitem__("exhausted_planets", []), pid=pid)
        home = str(flow.state()["players"][flow.me]["home_position"])
        vote_planets = [
            p for p in flow.planets(home)
            if (pax_registry.planets[p].influence or 0) > 0
        ]
        assert len(vote_planets) >= 2, vote_planets
        pair = [vote_planets[0], vote_planets[-1]]
        influence_sum = sum(pax_registry.planets[p].influence or 0 for p in pair)
        assert influence_sum != 2, (vote_planets, influence_sum)
        _ready(flow, "mutiny")
        flow.post("/agenda/reveal", {"player_id": flow.me})
        flow.post("/agenda/abstain", {"player_id": flow.other})  # speaker votes last
        flow.post("/agenda/vote", {
            "player_id": flow.me, "outcome": "for", "planets": pair,
        })
        # Two planets exhausted = 2 votes, whatever their influence sums to.
        assert flow.state()["agenda"]["votes"][flow.me]["votes"] == 2
        assert flow.state()["players"][flow.me]["exhausted_planets"]
    finally:
        flow.close()


@covers("agendas:unconventional")
def test_unconventional_measures_for_draws_two_through_the_api(
    registry: StaticDataRegistry,
) -> None:
    """For: each player who voted "For" draws 2 action cards."""
    flow = Flow(registry, "jolnar", other="letnev")
    try:
        before = len(flow.state()["players"][flow.me]["private"]["action_cards"])
        other_before = len(
            flow.state()["players"][flow.other]["private"]["action_cards"]
        )
        _resolve(flow, "unconventional", {flow.me: "for", flow.other: "against"})
        state = flow.state()
        assert state["agenda"]["resolved_outcome"] == "for"
        assert len(state["players"][flow.me]["private"]["action_cards"]) == before + 2
        assert (
            len(state["players"][flow.other]["private"]["action_cards"])
            == other_before
        )  # an "Against" voter gets no token under this text
        _assert_agenda_activity(flow, "unconventional")
    finally:
        flow.close()


# ----------------------------------------------------------------------- PAX 8


@covers("pax:agendas:unconventional")
def test_unconventional_measures_pax_against_voter_gains_a_token(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Unconventional Measures, For: "For" voters draw 2 action cards and
    each "Against" voter gains 1 command token (unlike the official text)."""
    flow = Flow(pax_registry, "jolnar", other="letnev", pax=True)
    try:
        before = len(flow.state()["players"][flow.me]["private"]["action_cards"])
        rival = flow.state()["players"][flow.other]
        _resolve(flow, "unconventional", {flow.me: "for", flow.other: "against"})
        state = flow.state()
        assert state["agenda"]["resolved_outcome"] == "for"
        assert len(state["players"][flow.me]["private"]["action_cards"]) == before + 2
        if flow.has_offer("Unconventional Measures", flow.other):
            flow.accept(
                "Unconventional Measures", {"pools": ["strategic"]}, pid=flow.other,
            )
        after = flow.state()["players"][flow.other]
        assert after["strategic_cc"] == rival["strategic_cc"] + 1
        assert after["cc_reinf"] == rival["cc_reinf"] - 1
        _assert_agenda_activity(flow, "unconventional")
    finally:
        flow.close()


@covers("pax:agendas:classified")
def test_classified_document_leaks_pax_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Classified Document Leak: the elected scored secret becomes public;
    the top voter for it (here its original owner, who may not score it again)
    draws 2 action cards instead."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        secret = "dp"  # Drive the Debate (assets secret objectives)
        assert secret in list(pax_registry.catalog.all(ComponentCategory.SECRET_OBJECTIVE))
        data = flow.state()
        data["players"][flow.other]["scored_secrets"] = [secret]
        resp = flow.client.put("/state", json=data)
        assert resp.status_code == 200, resp.text
        hand_before = len(
            flow.state()["players"][flow.other]["private"]["action_cards"]
        )
        _resolve(flow, "classified", {flow.other: secret, flow.me: "abstain"})
        state = flow.state()
        assert secret in state["objectives"]["revealed"]
        assert secret not in state["players"][flow.other]["scored_secrets"]
        assert len(state["players"][flow.other]["private"]["action_cards"]) == (
            hand_before + 2
        )
        _assert_agenda_activity(flow, "classified")
    finally:
        flow.close()


@covers("agendas:classified")
def test_classified_document_leaks_official_through_the_api(
    registry: StaticDataRegistry,
) -> None:
    """Official Classified Document Leaks: the elected scored secret becomes
    a public objective (no score-it-or-draw clause in the official text);
    its original owner can never score it again."""
    flow = Flow(registry, "sol", other="arborec")
    try:
        secret = "dp"
        assert secret in list(registry.catalog.all(ComponentCategory.SECRET_OBJECTIVE))
        data = flow.state()
        data["players"][flow.other]["scored_secrets"] = [secret]
        resp = flow.client.put("/state", json=data)
        assert resp.status_code == 200, resp.text
        hand_before = len(flow.state()["players"][flow.me]["private"]["action_cards"])
        _resolve(flow, "classified", {flow.me: secret, flow.other: "abstain"})
        state = flow.state()
        assert secret in state["objectives"]["revealed"]
        assert secret not in state["players"][flow.other]["scored_secrets"]
        assert state["objectives"]["scored"].get(secret) == [flow.other]
        assert len(state["players"][flow.me]["private"]["action_cards"]) == hand_before
        _assert_agenda_activity(flow, "classified")
    finally:
        flow.close()


@covers("pax:agendas:grant_reallocation")
def test_research_grant_allocation_pax_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """The elected player researches any 1 non-faction technology for free;
    the other top voter may buy that technology (2 TG per prerequisite)."""
    flow = Flow(pax_registry, "hacan", other="arborec", pax=True)
    try:
        _resolve(
            flow, "grant_reallocation",
            {flow.other: flow.me, flow.me: "abstain"},
        )
        offer = flow.offer("Research Grant Allocation", flow.me)
        field = offer["inputs"][0]
        assert field["kind"] == "research"
        tech = next(
            row["id"] for row in field["research"]["tree"]
            if row["status"] == "available" and not row["faction"]
        )
        before = flow.state()["players"][flow.me]
        flow.accept(
            "Research Grant Allocation", {"research": {"tech": tech}}, pid=flow.me,
        )
        after = flow.state()["players"][flow.me]
        assert tech in after["technologies"]
        assert after["trade_goods"] == before["trade_goods"]  # research is free
        flow.accept("gain that technology", {"pay": "yes"}, pid=flow.other)
        assert tech in flow.state()["players"][flow.other]["technologies"]
        _assert_agenda_activity(flow, "grant_reallocation")
    finally:
        flow.close()


@covers("agendas:grant_reallocation")
def test_research_grant_allocation_official_pays_fleet_tokens(
    registry: StaticDataRegistry,
) -> None:
    """Official Research Grant Allocation: the elected player gains any 1
    technology, then removes 1 fleet token per prerequisite (no buy clause)."""
    flow = Flow(registry, "sol", other="arborec")
    try:
        flow.player(lambda p: p.update(fleet_cc=5, passed=False))
        _resolve(
            flow, "grant_reallocation",
            {flow.other: flow.me, flow.me: "abstain"},
        )
        offer = flow.offer("Research Grant Reallocation", flow.me)
        field = offer["inputs"][0]
        assert field["kind"] == "research"
        tech = next(
            str(row["id"]) for row in field["research"]["tree"]
            if row["status"] == "available" and not row["faction"]
            and sum(technology.prerequisites(registry.technologies[str(row["id"])]).values()) >= 1
        )
        prereqs = sum(technology.prerequisites(registry.technologies[tech]).values())
        before_tg = flow.state()["players"][flow.me]["trade_goods"]
        flow.accept(
            "Research Grant Reallocation", {"research": {"tech": tech}}, pid=flow.me,
        )
        player = flow.state()["players"][flow.me]
        assert tech in player["technologies"]
        assert player["fleet_cc"] == 5 - prereqs
        assert player["trade_goods"] == before_tg
        assert not flow.has_offer("gain that technology", flow.other)  # no buy clause
        _assert_agenda_activity(flow, "grant_reallocation")
    finally:
        flow.close()


@covers("pax:agendas:absol_affirmation")
def test_affirmation_against_blocks_the_imperial_point(
    pax_registry: StaticDataRegistry,
) -> None:
    """Against: the law holds the Custodians token, its scorer loses 1 VP, and
    the Imperial primary no longer pays the Mecatol Rex point."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        mecatol = str(pax_registry.systems[
            map_string.mecatol_system_id(pax_registry)
        ].planets[0])
        homes = {str(p["home_position"]) for p in flow.state()["players"].values()}
        position = next(p for p in sorted(flow.state()["systems"]) if p not in homes)

        # PUT the whole state: flow.edit would drop the objectives staging.
        data = flow.state()
        data["systems"][position]["system_id"] = map_string.mecatol_system_id(
            pax_registry
        )
        data["systems"][position]["planet_owners"] = {mecatol: flow.me}
        data["players"][flow.me]["victory_points"] = 2
        data["objectives"]["scored"] = {"custodians": [flow.me]}
        data["players"][flow.me]["strategy_cards"] = [8]  # Imperial
        data["players"][flow.me]["passed"] = False
        resp = flow.client.put("/state", json=data)
        assert resp.status_code == 200, resp.text
        _resolve(flow, "absol_affirmation", {flow.me: "against"})
        state = flow.state()
        assert state["decks"]["agenda_laws"].get("absol_affirmation") == "against"
        assert state["players"][flow.me]["victory_points"] == 1  # Custodians VP lost
        # The Against outcome exhausted Imperial itself; ready it as the next
        # round's status phase would, then play it.
        flow.player(lambda p: p.update(
            passed=False, exhausted_strategy_cards=[]
        ))
        flow.edit(phase="ACTION", active=flow.me)
        flow.post("/strategy/play", {"player_id": flow.me, "initiative": 8})
        options = flow.client.get(
            "/strategy/options", params={"player_id": flow.me}
        ).json()["options"]
        assert options["mecatol"] is True and options["mecatolVPBlocked"] is True
        assert options["will_draw"] is True
        flow.post("/strategy/primary-step", {
            "player_id": flow.me, "payload": {"objective": None},
        })
        assert flow.state()["players"][flow.me]["victory_points"] == 1
        _assert_agenda_activity(flow, "absol_affirmation")
    finally:
        flow.close()


@covers("pax:agendas:absol_hyperlane")
def test_hyperlane_for_researches_propulsion_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """For: the top "For" voter researches 1 propulsion technology; the law
    stays in play."""
    flow = Flow(pax_registry, "hacan", other="arborec", pax=True)
    try:
        flow.player(lambda p: p.__setitem__("technologies", []), pid=flow.me)
        _resolve(flow, "absol_hyperlane", {flow.me: "for", flow.other: "abstain"})
        assert any(o["name"].startswith("Hyperlane") for o in flow.offers(flow.me)), (
            flow.offers(flow.me)
        )
        offer = flow.offer("Hyperlane Development Program: research", flow.me)
        tech_field = next(f for f in offer["inputs"] if f["key"] == "tech")
        offered = [str(option["value"]) for option in tech_field["options"]]
        assert offered
        assert all(
            technology.tech_color(pax_registry.technologies[tech]) == "PROPULSION"
            for tech in offered
        )
        flow.accept(
            "Hyperlane Development Program: research",
            {"tech": offered[0], "skips": []}, pid=flow.me,
        )
        state = flow.state()
        assert offered[0] in state["players"][flow.me]["technologies"]
        assert state["decks"]["agenda_laws"].get("absol_hyperlane") == "for"
        _assert_agenda_activity(flow, "absol_hyperlane")
    finally:
        flow.close()


@covers("pax:agendas:absol_limits")
def test_term_limits_for_locks_the_speaker_out_of_the_token(
    pax_registry: StaticDataRegistry,
) -> None:
    """For: the speaker's token goes on the card; that player may not take the
    speaker token back (Mutiny's "top For voter takes the speaker" is refused)."""
    flow = Flow(pax_registry, "hacan", other="arborec", pax=True)
    try:
        _resolve(flow, "absol_limits", {flow.me: "for", flow.other: "abstain"})
        state = flow.state()
        assert state["decks"]["agenda_laws"].get("absol_limits") == "for"
        tokens = state["decks"]["agenda_law_tokens"].get("absol_limits") or {}
        holders = tokens.keys() if isinstance(tokens, dict) else tokens
        assert flow.me in holders, state["decks"]["agenda_law_tokens"]
        # Next agenda: the rival speaks, I am the top "For" voter on Mutiny -
        # its speaker-taking clause must not hand me the token.
        _ready(flow, "mutiny")
        data = flow.state()
        data["speaker_id"] = flow.other
        resp = flow.client.put("/state", json=data)
        assert resp.status_code == 200, resp.text
        flow.post("/agenda/reveal", {"player_id": flow.other})
        _ballots(flow, {flow.me: "for", flow.other: "abstain"})
        if flow.state()["agenda"]["step"] == "COUNTED":
            flow.post("/agenda/confirm", {"player_id": flow.other})
        flow.pass_reactions()
        assert flow.state()["speaker_id"] == flow.other
        _assert_agenda_activity(flow, "absol_limits")
    finally:
        flow.close()


@covers("pax:agendas:absol_pax")
def test_pax_magnifica_for_pays_strategy_tokens(pax_registry: StaticDataRegistry) -> None:
    """For: Warfare is exhausted and the top "For" voter adds 2 command tokens
    to their strategy pool."""
    flow = Flow(pax_registry, "hacan", other="arborec", pax=True)
    try:
        # Warfare is initiative 6 in the PAX strategy set (assets).
        flow.player(lambda p: p.__setitem__("strategy_cards", [6]), pid=flow.me)
        # No Ceasefire notes in anyone's hand: nothing to redistribute.
        for pid in (flow.me, flow.other):
            flow.player(
                lambda p: p["private"].__setitem__(
                    "promissory_notes",
                    [n for n in p["private"]["promissory_notes"]
                     if not n.endswith("_cf")],
                ),
                pid=pid,
            )
        before = flow.state()["players"][flow.me]
        _resolve(flow, "absol_pax", {flow.me: "for", flow.other: "abstain"})
        state = flow.state()
        assert state["decks"]["agenda_laws"].get("absol_pax") == "for"
        player = state["players"][flow.me]
        assert player["strategic_cc"] == before["strategic_cc"] + 2
        assert player["cc_reinf"] == before["cc_reinf"] - 2
        assert 6 in player["exhausted_strategy_cards"]  # Warfare exhausted
        _assert_agenda_activity(flow, "absol_pax")
    finally:
        flow.close()


@covers("pax:agendas:absol_sites")
def test_preservation_for_pays_for_an_attached_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """For: the top "For" voter gains 2 TG per legendary or attached planet
    they control (one attached home planet staged here)."""
    flow = Flow(pax_registry, "hacan", other="arborec", pax=True)
    try:
        from tests.pax_kit import bound_registry

        home_planet = str(flow.planets(flow.home)[0])
        service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
        core_state = service.current_state().clone()
        with bound_registry(pax_registry):
            core_state.planet_attachments[home_planet] = ["dmz"]
        core_state.players[flow.me].trade_goods = 0
        service.replace_state(core_state, label="test")
        _resolve(flow, "absol_sites", {flow.me: "for", flow.other: "abstain"})
        state = flow.state()
        assert state["players"][flow.me]["trade_goods"] == 2
        assert state["decks"]["agenda_laws"].get("absol_sites") == "for"
        _assert_agenda_activity(flow, "absol_sites")
    finally:
        flow.close()


@covers("pax:agendas:absol_spending")
def test_discretionary_spending_against_halves_trade_goods(
    pax_registry: StaticDataRegistry,
) -> None:
    """Against: everyone but the top "Against" voter loses half their trade
    goods, rounded up (a loss, not a spend)."""
    flow = Flow(pax_registry, "hacan", other="arborec", pax=True)
    try:
        flow.player(lambda p: p.__setitem__("trade_goods", 5), pid=flow.me)
        flow.player(lambda p: p.__setitem__("trade_goods", 5), pid=flow.other)
        _resolve(flow, "absol_spending", {flow.me: "against", flow.other: "abstain"})
        state = flow.state()
        assert state["players"][flow.me]["trade_goods"] == 5  # top Against voter
        assert state["players"][flow.other]["trade_goods"] == 2  # loses ceil(5/2)
        _assert_agenda_activity(flow, "absol_spending")
    finally:
        flow.close()
