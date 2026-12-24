"""Official action cards through the real API (T-0293): one scenario per timing window.

Each scenario reaches its window, proves the card is playable for the holder
(``/action-card/playable``), plays it through the player routes and checks one visible effect.
The card lab (``tests/lab_build.py``) freezes the game at the first player-facing helper call of a
scenario; action cards have no helper of their own (``flow_harness`` is out of scope), so every
scenario calls ``flow.offers(seat)`` exactly at the usable moment - the saved state is the one a
player opens in the library with the card playable in hand. RULINGS: R_action_cards, RULES.md 53.
"""

from __future__ import annotations

import random
from typing import Any

import pytest

from src.core import exploration, variants
from src.core.game_state import GameState
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, covers


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


def _give(flow: Flow, pid: str, card: str) -> None:
    """God-Mode: the action card is in ``pid``'s hand."""
    flow.player(lambda player: player["private"]["action_cards"].append(card), pid=pid)


def _row(flow: Flow, pid: str, card: str) -> dict[str, Any]:
    """The card's row from ``/action-card/playable`` (what the client lets the player drag)."""
    rows = flow.client.get(
        "/action-card/playable", params={"player_id": pid}
    ).json()["cards"]
    return next(row for row in rows if row["card_id"] == card)


def _usable(flow: Flow, pid: str, card: str) -> dict[str, Any]:
    """Assert ``card`` is playable for ``pid`` and leave the lab save at this moment."""
    flow.offers(pid)  # T-0281: the first player-facing helper call is the lab's saved game
    row = _row(flow, pid, card)
    assert row["playable"], row
    return row


def _play(flow: Flow, pid: str, card: str, params: dict[str, Any] | None = None) -> Any:
    """Play the card through the route a player uses, then release a possible hold window."""
    response = flow.post("/action-card/play", {
        "player_id": pid, "card_id": card, "actor_id": pid, "params": params or {},
    })
    flow.finish_hold()  # a possible Sabotage window: nobody cancels, it expires
    assert response.json()["implemented"] is True, response.text
    return response


def _effects(state: dict[str, Any]) -> set[str]:
    return {str(effect["key"]) for effect in state["active_effects"]}


def _hand(flow: Flow, pid: str) -> list[str]:
    data = flow.state()
    return list(data["players"][pid]["private"]["action_cards"])


def _units(flow: Flow, position: str, pid: str, planet: str = "") -> dict[str, int]:
    """Units of ``pid`` in a system's space area or on a planet."""
    system = flow.state()["systems"][position]
    if planet:
        return dict(system["planet_units"].get(planet, {}).get(pid, {}))
    return dict(system["space_units"].get(pid, {}))


def _infantry(flow: Flow, position: str, pid: str, planet: str = "") -> int:
    return int(_units(flow, position, pid, planet).get("infantry", 0))


def _assert_activity(flow: Flow, card: str) -> None:
    """The play reached the Activity feed as a public ``action_card`` fact for ``card``."""
    entries = flow.client.get("/history/activity").json()["entries"]
    facts = [fact for entry in entries for fact in entry["activity"]["facts"]]
    assert any(
        fact["type"] in {"action_card", "action_card_discarded"} and fact["value"] == card
        for fact in facts
    ), facts


# --------------------------------------------------------- a system activated (fs1, upgrade)


@covers("action_cards:fs1")
def test_flank_speed_boosts_the_ships_of_this_tactical_action(
    registry: StaticDataRegistry,
) -> None:
    """Flank Speed: the card only adds a lasting effect for this tactical action."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position = flow.plain_pair()[0]
        flow.space(position, flow.me, {"carrier": 1})
        flow.activate(position)
        _give(flow, flow.me, "fs1")
        _usable(flow, flow.me, "fs1")
        _play(flow, flow.me, "fs1")
        state = flow.state()
        assert "action_cards:fs1" in _effects(state)
        assert "fs1" in state["decks"]["action_card_discard"]
    finally:
        flow.close()


@covers("action_cards:upgrade")
def test_upgrade_swaps_the_cruiser_for_a_dreadnought(
    registry: StaticDataRegistry,
) -> None:
    """Upgrade: one cruiser in the activated system becomes a dreadnought."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position = flow.plain_pair()[0]
        flow.space(position, flow.me, {"cruiser": 1})
        _give(flow, flow.me, "upgrade")
        flow.activate(position)
        _usable(flow, flow.me, "upgrade")
        _play(flow, flow.me, "upgrade", {"source": ""})  # from reinforcements
        assert _units(flow, position, flow.me) == {"dreadnought": 1}
    finally:
        flow.close()


# ------------------------------------------------------------ a combat round (mb1, retreat)


@covers("action_cards:mb1")
def test_morale_boost_modifies_this_combat_rounds_rolls(
    registry: StaticDataRegistry,
) -> None:
    """Morale Boost: a lasting effect for this combat round; the card goes to the discard."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        flow.space_combat({"cruiser": 2}, {"cruiser": 2})
        _give(flow, flow.me, "mb1")
        _usable(flow, flow.me, "mb1")
        _play(flow, flow.me, "mb1")
        state = flow.state()
        assert "action_cards:mb1" in _effects(state)
        assert "mb1" in state["decks"]["action_card_discard"]
    finally:
        flow.close()


@covers("action_cards:mb1")
def test_morale_boost_plays_in_the_pause_before_round_one_afb(
    registry: StaticDataRegistry,
) -> None:
    """T-0312: round 1 pauses before AFB (54.10); Morale Boost plays inside that pause."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        _give(flow, flow.me, "mb1")  # dealt before combat starts, so the pause opens for it
        flow.space_combat({"destroyer": 2}, {"cruiser": 1})  # AFB-capable: combat waits at AFB
        state = flow.state()
        pause = state["reaction_pause"]
        assert pause is not None and pause["label"] == "Start of combat", pause
        assert flow.battle()["step"] == "AFB"

        blocked = flow.client.post("/tactical/battle/afb", json={})
        assert blocked.status_code == 422 and "react" in blocked.json()["detail"]

        _usable(flow, flow.me, "mb1")
        _play(flow, flow.me, "mb1")
        # Attempt 2/blocker 1: the queue counts as answered - the sole eligible player's
        # answer quick-closes the pause, so the queued Morale Boost resolves in that settle.
        assert "mb1" not in _hand(flow, flow.me)
        assert "action_cards:mb1" in _effects(flow.state())

        flow.pass_reactions()  # the AFB roll may go ahead now
        flow.post("/tactical/battle/afb")
        assert flow.battle()["step"] != "AFB"
    finally:
        flow.close()


@covers("action_cards:mb1")
@covers("action_cards:s_retreat1")
def test_two_plays_in_one_pause_resolve_in_rule_order(
    registry: StaticDataRegistry,
) -> None:
    """T-0316: two seats queue in one pause; the rules - not click order - decide who goes first.

    The defender queues Skilled Retreat first, the attacker (active player) Morale Boost second.
    After the pause, Morale Boost resolves first (discard order proves it), a new pause opens,
    then Skilled Retreat resolves and ends the combat in a draw.
    """
    flow = Flow(registry, "sol", other="letnev")
    try:
        _position, destination = flow.plain_pair()
        _give(flow, flow.me, "mb1")  # attacker (active player)
        _give(flow, flow.other, "s_retreat1")  # defender
        flow.space_combat({"destroyer": 2}, {"cruiser": 1})  # AFB-capable: combat waits at AFB
        state = flow.state()
        assert state["reaction_pause"] is not None and state["reaction_pause"]["label"] == (
            "Start of combat"
        ), state["reaction_pause"]

        _play(flow, flow.other, "s_retreat1", {"destination": destination})  # defender clicks first
        assert "s_retreat1" in _hand(flow, flow.other)  # queued, still in hand
        # Direct post (not ``_play``): ``_play`` would finish the Sabotage hold for us.
        flow.post("/action-card/play", {
            "player_id": flow.me, "card_id": "mb1", "actor_id": flow.me, "params": {},
        })  # attacker queues second
        # Attempt 2/blocker 1: each queue counts as answered, so the second queue
        # quick-closes the pause (quick windows on) and Morale Boost resolved first into
        # its Sabotage hold in that same settle - effect not landed, retreat still queued.
        state = flow.state()
        assert state.get("held_play") is not None and state["held_play"]["card_id"] == "mb1"
        assert "s_retreat1" in _hand(flow, flow.other)
        assert "action_cards:mb1" not in _effects(state)

        # T-0353/3+5: the hold lands the effect, THEN a fresh pause opens before the
        # retreat resolves.
        flow.finish_hold()  # nobody Sabotages: the effect lands, a new pause opens
        flow.pass_reactions()  # that pause elapses -> Skilled Retreat resolves
        state = flow.state()
        discard = state["decks"]["action_card_discard"]
        assert discard.index("mb1") < discard.index("s_retreat1")  # rule order, not click order
        assert state["systems"][destination]["space_units"][flow.other] == {"cruiser": 1}
        assert state["active_combat"]["outcome"] == "draw"
    finally:
        flow.close()


@covers("action_cards:s_retreat1")
def test_skilled_retreat_moves_the_fleet_and_ends_the_combat_in_a_draw(
    registry: StaticDataRegistry,
) -> None:
    """Skilled Retreat: all my ships leave the active system and the combat ends in a draw."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position, destination = flow.plain_pair()
        flow.space_combat({"cruiser": 2}, {"cruiser": 2})
        _give(flow, flow.me, "s_retreat1")
        _usable(flow, flow.me, "s_retreat1")
        _play(flow, flow.me, "s_retreat1", {"destination": destination})
        state = flow.state()
        assert not state["systems"][position]["space_units"].get(flow.me, {})
        assert state["systems"][destination]["space_units"][flow.me] == {"cruiser": 2}
        assert state["active_combat"]["outcome"] == "draw"
    finally:
        flow.close()


# ------------------------------------------------ Space Cannon hits (dh1, mjets1)


def _pds_shot(flow: Flow, mine: dict[str, int] | None = None) -> str:
    """Opponent's PDS fires at my ``mine`` units (default: a dreadnought): one pending hit.

    Returns the active system. The card under test is given by the scenario afterwards, at the
    moment that matters (assign hits / after SUSTAIN DAMAGE).
    """
    position = flow.plain_pair()[0]
    flow.set_tile(position, "19")  # a tile with a planet to hold the PDS (Wellon)
    flow.ground(position, "wellon", flow.other, {"pds": 1})
    flow.space(position, flow.me, mine or {"dreadnought": 1})
    flow.activate(position)
    flow.to_step("SPACE_CANNON")
    state = flow.state()
    counter = int(state.get("rng_counter") or 0)
    seed = next(  # a PDS hits on 6+
        s for s in range(1, 600)
        if random.Random(f"{s}:{counter}").randint(1, 10) >= 6
    )
    flow.post("/god-mode/patch", {"rng_seed": seed})
    flow.post("/tactical/space-cannon/fire", {
        "faction": state["players"][flow.other]["faction"],
        "target": state["players"][flow.me]["faction"],
    })
    pending = flow.client.get("/tactical/space-cannon").json()["pending"]
    assert pending is not None and pending["hits"] == 1, pending
    return position


@covers("action_cards:dh1")
def test_direct_hit_destroys_the_ship_that_sustained_the_hit(
    registry: StaticDataRegistry,
) -> None:
    """Direct Hit: the shooter destroys the ship that cancelled the hit with SUSTAIN DAMAGE."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position = _pds_shot(flow)
        my_faction = flow.state()["players"][flow.me]["faction"]
        flow.post("/tactical/space-cannon/assign", {
            "faction": my_faction,
            "sustain": [{"baseType": "dreadnought", "count": 1}],
        })
        _give(flow, flow.other, "dh1")
        _usable(flow, flow.other, "dh1")
        _play(flow, flow.other, "dh1", {"ship": "dreadnought"})
        assert not flow.state()["systems"][position]["space_units"].get(flow.me)
    finally:
        flow.close()


@covers("action_cards:mjets1")
def test_maneuvering_jets_cancels_one_space_cannon_hit(
    registry: StaticDataRegistry,
) -> None:
    """Maneuvering Jets: one pending Space Cannon hit is cancelled before assignment."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        _pds_shot(flow)
        _give(flow, flow.me, "mjets1")
        _usable(flow, flow.me, "mjets1")
        _play(flow, flow.me, "mjets1")
        state = flow.state()
        assert "action_cards:mjets_used" in _effects(state)
        assert flow.client.get("/tactical/space-cannon").json()["pending"] is None
    finally:
        flow.close()


# ------------------------------------- another player's ANTI-FIGHTER BARRAGE (scramble)


def _afb_dice(seed: int, counter: int, count: int) -> list[int]:
    """The dice ``core/dice.py`` produces from ``(seed, counter)`` - a repeatable roll."""
    rng = random.Random(f"{seed}:{counter}")
    return [rng.randint(1, 10) for _ in range(count)]


def _seeded_afb(flow: Flow, *, dice: int) -> list[int]:
    """God-Mode the RNG seed so the AFB roll hits and the Scramble reroll gives other dice."""
    counter = int(flow.state()["rng_counter"])
    for seed in range(1, 2000):
        first = _afb_dice(seed, counter, dice)
        fresh = _afb_dice(seed, counter + 1, dice)
        hits = sum(1 for die in first if die >= 9)
        if hits and sum(1 for die in fresh if die >= 9) != hits:
            response = flow.client.post("/god-mode/patch", json={"rng_seed": seed})
            assert response.status_code == 200, response.text
            return fresh
    raise AssertionError("no seed produced a hitting AFB roll with a changed reroll")


@covers("action_cards:scramble")
def test_scramble_frequency_rerolls_an_anti_fighter_barrage(
    registry: StaticDataRegistry,
) -> None:
    """Scramble Frequency: the opponent rerolls all AFB dice before the hits are assigned."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        flow.player(lambda p: p.update(fleet_cc=20))
        flow.player(lambda p: p.update(fleet_cc=20), flow.other)
        position = flow.space_combat(
            {"destroyer": 8}, {"carrier": 1, "dreadnought": 1, "fighter": 4}
        )

        _give(flow, flow.other, "scramble")
        fresh = _seeded_afb(flow, dice=16)  # 8 destroyers x 2 dice
        flow.post("/tactical/battle/afb")
        combat = flow.state()["active_combat"]
        assert combat is not None and combat["afb_assign"], combat
        before = [die for entry in combat["afb"][flow.me] for die in entry["dice"]]
        assert sum(1 for die in before if die >= 9) > 0  # the roll the card answers
        _usable(flow, flow.other, "scramble")  # “another player makes … a roll”
        _play(flow, flow.other, "scramble")
        flow.pass_reactions()  # T-0316: the after-AFB pause elapses; the queued Scramble resolves
        state = flow.state()
        combat = state["active_combat"]
        after = [die for entry in combat["afb"][flow.me] for die in entry["dice"]]
        assert after == fresh and after != before
        hits = sum(1 for die in after if die >= 9)
        assert combat["pending_hits"][flow.other] == min(hits, 4)
        assert state["table_roll"]["kind"] == "scramble_frequency"
        assert state["table_roll"]["dice"] == after  # the physical d10 on the stage
        assert state["systems"][position]["space_units"][flow.other]["fighter"] == 4
    finally:
        flow.close()


# ------------------------------------ another player's landing / card (parley, sabo1)


@covers("action_cards:parley")
def test_parley_returns_the_committed_units_to_space(
    registry: StaticDataRegistry,
) -> None:
    """Parley: the defender sends the attacker's just-committed units back to the space area."""
    flow = Flow(registry, "hacan", other="sol")  # Hacan's home has two planets (the helper's setup)
    try:
        target = flow.invade_own_home(attackers=1)
        home = str(flow.state()["players"][flow.me]["home_position"])
        _give(flow, flow.other, "parley")
        flow.post("/tactical/invasion/commit", {"commits": [
            {"planet": target, "baseType": "infantry", "count": 1},
        ]})
        _usable(flow, flow.other, "parley")
        _play(flow, flow.other, "parley", {"planet": target})
        flow.pass_reactions()  # T-0316: the commit pause elapses, the queued Parley resolves
        state = flow.state()
        assert _infantry(flow, home, flow.me, target) == 0
        assert _infantry(flow, home, flow.me) == 1
        assert flow.me not in state["systems"][home]["planet_units"][target]
    finally:
        flow.close()


@covers("action_cards:parley")
def test_parley_plays_in_the_pause_after_a_commit(
    registry: StaticDataRegistry,
) -> None:
    """T-0312: after units are committed the game pauses (54.10); Parley plays inside it."""
    flow = Flow(registry, "hacan", other="sol")  # Hacan's home has two planets (the helper's setup)
    try:
        target = flow.invade_own_home(attackers=1)
        home = str(flow.state()["players"][flow.me]["home_position"])
        _give(flow, flow.other, "parley")
        flow.post("/tactical/invasion/commit", {"commits": [
            {"planet": target, "baseType": "infantry", "count": 1},
        ]})
        pause = flow.state()["reaction_pause"]
        assert pause is not None and pause["label"] == "After units are committed", pause

        blocked = flow.client.post("/tactical/invasion/next", json={})
        assert blocked.status_code == 422 and "react" in blocked.json()["detail"]

        _usable(flow, flow.other, "parley")
        _play(flow, flow.other, "parley", {"planet": target})
        # Attempt 2/blocker 1: the sole eligible answer quick-closes the pause, so the
        # queued Parley resolves in that same settle.
        assert _infantry(flow, home, flow.me, target) == 0
        flow.pass_reactions()  # any post-effect pause elapses too
        assert _infantry(flow, home, flow.me, target) == 0
        assert _infantry(flow, home, flow.me) == 1
    finally:
        flow.close()


@covers("action_cards:sabo1")
def test_sabotage_cancels_another_players_action_card(
    registry: StaticDataRegistry,
) -> None:
    """Sabotage: the held card never resolves (no trade goods, no action taken)."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position = flow.plain_pair()[0]
        flow.set_tile(position, "19")
        flow.ground(position, "wellon", flow.other, {"infantry": 1})  # would gain 1 TG
        flow.edit(active=flow.other)
        _give(flow, flow.other, "industrial_initiative")
        _give(flow, flow.me, "sabo1")
        before = int(flow.state()["players"][flow.other]["trade_goods"])
        flow.post("/action-card/play", {
            "player_id": flow.other, "card_id": "industrial_initiative",
            "actor_id": flow.other, "params": {},
        })
        held = flow.state()["held_play"]
        assert held is not None and held["card_id"] == "industrial_initiative", held
        _usable(flow, flow.me, "sabo1")
        _play(flow, flow.me, "sabo1")
        state = flow.state()
        assert state["held_play"] is None
        assert int(state["players"][flow.other]["trade_goods"]) == before  # never resolved
        assert "industrial_initiative" in state["decks"]["action_card_discard"]
        assert not state["players"][flow.other]["took_action_this_turn"]
    finally:
        flow.close()


# ------------------------------------------------------- the agenda phase (distinguished)


def _to_agenda(flow: Flow, deck: list[str]) -> str:
    """Status -> agenda phase with a fixed agenda deck; returns the speaker."""
    flow.post("/god-mode/patch", {"custodians_removed": True})
    flow.to_status()
    flow.finish_status()  # T-0307: lets the new return/agenda-start pauses elapse
    service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
    state = GameState.model_validate(service.current_state())
    state.decks.agenda_deck = list(deck)
    state.decks.agenda_deck_seeded = True
    service.replace_state(state, label="test")
    assert state.phase.value == "AGENDA"
    return str(state.speaker_id)


@covers("action_cards:distinguished")
def test_distinguished_councilor_casts_five_more_votes(
    registry: StaticDataRegistry,
) -> None:
    """Distinguished Councilor: after my own vote, 5 additional votes on that outcome."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        speaker = _to_agenda(flow, ["classified", "conscription"])
        flow.post("/agenda/reveal", {"player_id": speaker})
        _give(flow, flow.me, "distinguished")
        planets = [
            planet for planet in flow.planets(flow.home)
            if (registry.planets[planet].influence or 0) > 0
        ]
        flow.post("/agenda/vote", {
            "player_id": flow.me, "outcome": "for", "planets": planets,
        })
        before = int(flow.state()["agenda"]["votes"][flow.me]["votes"])
        _usable(flow, flow.me, "distinguished")
        _play(flow, flow.me, "distinguished")
        flow.pass_reactions()  # T-0651: the after-votes pause queues the play
        flow.finish_hold()
        after = int(flow.state()["agenda"]["votes"][flow.me]["votes"])
        assert after == before + 5
    finally:
        flow.close()


# ------------------------------------------------ the agenda start and the strategy return (T-0307)


@covers("action_cards:abs")
def test_ancient_burial_sites_plays_in_the_agenda_start_pause(
    registry: StaticDataRegistry,
) -> None:
    """abs: the agenda phase starts with a pause; the holder exhausts cultural planets."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        flow.post("/god-mode/patch", {"custodians_removed": True})
        flow.to_status()
        speaker = flow.state()["speaker_id"]
        holder = flow.me if flow.me != speaker else flow.other
        # The pause opens on the step that ENTERS the agenda phase, so the card is dealt first.
        _give(flow, holder, "abs")
        flow.finish_status(stop_at="phase/start")  # the return pauses elapse, this one waits

        state = flow.state()
        assert state["phase"] == "AGENDA"
        pause = state["reaction_pause"]
        assert pause is not None and (pause["event"], pause["moment"]) == ("phase", "start")
        _usable(flow, holder, "abs")

        system_id = next(
            system_id for system_id in sorted(registry.systems)
            if len(registry.systems[system_id].planets) == 1
            and exploration.planet_traits(
                registry, registry.systems[system_id].planets[0]
            ) == ["cultural"]
        )
        position = flow.plain_pair()[0]
        flow.set_tile(position, system_id)
        planet = flow.planets(position)[0]
        flow.ground(position, planet, flow.other, {"infantry": 1})

        _play(flow, holder, "abs", {"player": flow.other})
        state = flow.state()
        # T-0316: queued in the pause (54.17) - nothing has happened yet.
        assert planet not in state["players"][flow.other]["exhausted_planets"]
        assert "abs" in _hand(flow, holder)

        # T-0353/5, order pinned: hold -> effect -> new pause. The pause elapses and the
        # queued abs resolves into its Sabotage hold with NO new pause during the hold...
        flow.pass_reactions()
        state = flow.state()
        assert state.get("held_play") is not None and state["held_play"]["card_id"] == "abs"
        assert state.get("reaction_pause") is None
        assert planet not in state["players"][flow.other]["exhausted_planets"]
        # ...finishing the hold lands the effect and opens the post-effect pause...
        flow.finish_hold()
        state = flow.state()
        assert planet in state["players"][flow.other]["exhausted_planets"]
        assert state.get("reaction_pause") is not None
        # ...which then elapses with nothing left queued.
        flow.pass_reactions()
        state = flow.state()
        assert planet in state["players"][flow.other]["exhausted_planets"]
        assert "abs" not in _hand(flow, holder)
    finally:
        flow.close()


@covers("action_cards:stability")
def test_political_stability_plays_in_the_strategy_return_pause(
    registry: StaticDataRegistry,
) -> None:
    """stability: the last status step pauses; the holder keeps the strategy cards for a round."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        flow.to_status()
        # Dealt BEFORE the return pause opens (attempt 3/blocker 1): a holder dealt the card
        # only after the open was engine-auto-passed and may no longer queue a play.
        _give(flow, flow.me, "stability")
        _give(flow, flow.other, "stability")
        flow.finish_status(stop_at="strategy.cards_returned/when")  # the card's window stays open
        state = flow.state()
        # T-0307: the round does not change until the pause is over.
        assert state["phase"] == "STATUS"
        pause = state["reaction_pause"]
        assert pause is not None and pause["event"] == "strategy.cards_returned"
        holder = str(pause["subject"])
        kept = sorted(flow.state()["players"][holder]["strategy_cards"])
        assert kept

        _usable(flow, holder, "stability")
        _play(flow, holder, "stability")
        state = flow.state()
        # Attempt 3/blocker 1: the sole eligible answer quick-closes the pause, so the
        # queued stability resolved (hold finished by ``_play``) in that same settle.
        assert "action_cards:stability" in _effects(state)
        assert state["phase"] == "STATUS"  # the round still waits for the re-opened pause

        flow.pass_reactions()  # the remaining pause(s) and the next phase start elapse
        state = flow.state()
        assert state["phase"] == "STRATEGY" and state["round_number"] == 2
        assert sorted(state["players"][holder]["strategy_cards"]) == kept
    finally:
        flow.close()


@covers("action_cards:summit")
def test_summit_plays_in_the_strategy_start_pause(
    registry: StaticDataRegistry,
) -> None:
    """summit (T-0324): the strategy phase starts with a pause; the first pick waits for it."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        flow.to_status()
        speaker = flow.state()["speaker_id"]
        holder = flow.me if flow.me != speaker else flow.other
        # The pause opens on the step that ENTERS the strategy phase, so the card is dealt first.
        _give(flow, holder, "summit")
        flow.finish_status(stop_at="phase/start")  # the return pauses elapse, this one waits

        state = flow.state()
        assert state["phase"] == "STRATEGY"
        pause = state["reaction_pause"]
        assert pause is not None and (pause["event"], pause["moment"]) == ("phase", "start")
        assert pause["label"] == "At the start of the strategy phase"
        _usable(flow, holder, "summit")

        # The speaker's first pick is refused while the pause is open (HTTP 422, no pick made).
        refused = flow.client.post(
            "/strategy/pick", json={"player_id": speaker, "initiative": 1}
        )
        assert refused.status_code == 422 and "react" in refused.json()["detail"]
        assert flow.state()["players"][speaker]["strategy_cards"] == []

        before = flow.state()["players"][holder]
        fleet_before, reinf_before = int(before["fleet_cc"]), int(before["cc_reinf"])
        _play(flow, holder, "summit", {"pools": ["fleet", "fleet"]})
        for _ in range(4):  # pause elapses -> the queued Summit resolves (a hold may follow)
            if flow.state().get("held_play") is not None:
                flow.finish_hold()
            elif flow.state().get("reaction_pause") is not None:
                flow.pass_reactions()
            else:
                break
        state = flow.state()
        assert "summit" not in _hand(flow, holder)
        assert int(state["players"][holder]["fleet_cc"]) == fleet_before + 2
        assert int(state["players"][holder]["cc_reinf"]) == reinf_before - 2

        # Only now may the speaker pick.
        picked = flow.client.post(
            "/strategy/pick", json={"player_id": speaker, "initiative": 1}
        )
        assert picked.status_code == 200, picked.text
        assert 1 in flow.state()["players"][speaker]["strategy_cards"]
    finally:
        flow.close()


# --------------------------------------------------------------------------- ACTION window cards


def _controlled_planets(flow: Flow, pid: str) -> list[str]:
    """Planets ``pid`` owns, from the map state (the home planets at setup)."""
    return [
        planet
        for system in flow.state()["systems"].values()
        for planet, owner in system["planet_owners"].items()
        if owner == pid
    ]


@covers("action_cards:ghost_ship")
def test_ghost_ship_places_a_destroyer_in_a_wormhole_system(
    registry: StaticDataRegistry,
) -> None:
    """Ghost Ship: a destroyer appears in a non-home system with a wormhole."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        state = flow.state()
        homes = {str(player["home_position"]) for player in state["players"].values()}
        position = next(
            pos for pos in sorted(state["systems"])
            if pos not in homes
            and registry.systems[state["systems"][pos]["system_id"]].wormholes
        )
        _give(flow, flow.me, "ghost_ship")
        _usable(flow, flow.me, "ghost_ship")
        _play(flow, flow.me, "ghost_ship", {"position": position})
        assert _units(flow, position, flow.me) == {"destroyer": 1}
    finally:
        flow.close()


@covers("action_cards:f_deployment")
def test_frontline_deployment_places_three_infantry(
    registry: StaticDataRegistry,
) -> None:
    """Frontline Deployment: 3 infantry land on one planet I control."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        planet = flow.planets(flow.home)[0]
        before = _infantry(flow, flow.home, flow.me, planet)
        _give(flow, flow.me, "f_deployment")
        _usable(flow, flow.me, "f_deployment")
        _play(flow, flow.me, "f_deployment", {"planet": planet})
        assert _infantry(flow, flow.home, flow.me, planet) == before + 3
    finally:
        flow.close()


@covers("action_cards:plague")
def test_plague_rolls_one_die_per_infantry_and_kills_on_six(
    registry: StaticDataRegistry,
) -> None:
    """Plague: a table roll for each infantry on another player's planet."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        planet = next(
            planet for planet in flow.planets(flow.other_home)
            if _infantry(flow, flow.other_home, flow.other, planet) > 0
        )
        before = _infantry(flow, flow.other_home, flow.other, planet)
        _give(flow, flow.me, "plague")
        _usable(flow, flow.me, "plague")
        state = flow.state()
        counter = int(state.get("rng_counter") or 0)
        seed = next(  # the first die kills one infantry on 6+
            s for s in range(1, 600)
            if random.Random(f"{s}:{counter}").randint(1, 10) >= 6
        )
        flow.post("/god-mode/patch", {"rng_seed": seed})
        _play(flow, flow.me, "plague", {"planet": planet})
        state = flow.state()
        assert _infantry(flow, flow.other_home, flow.other, planet) < before
        assert state["table_roll"]["kind"] == "plague"
        assert len(state["table_roll"]["dice"]) == before
    finally:
        flow.close()


@covers("action_cards:messiah")
def test_rise_of_a_messiah_places_one_infantry_on_each_planet(
    registry: StaticDataRegistry,
) -> None:
    """Rise of a Messiah: 1 infantry on each planet I control."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        planets = _controlled_planets(flow, flow.me)
        before = {
            planet: _infantry(flow, flow.home, flow.me, planet) for planet in planets
        }
        _give(flow, flow.me, "messiah")
        _usable(flow, flow.me, "messiah")
        _play(flow, flow.me, "messiah")
        for planet in planets:
            assert _infantry(flow, flow.home, flow.me, planet) == before[planet] + 1
    finally:
        flow.close()


@covers("action_cards:industrial_initiative")
def test_industrial_initiative_gains_a_trade_good_per_industrial_planet(
    registry: StaticDataRegistry,
) -> None:
    """Industrial Initiative: 1 trade good for each industrial planet I control."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position = flow.plain_pair()[0]
        industrial = next(
            system_id for system_id in sorted(registry.systems)
            if len(registry.systems[system_id].planets) == 1
            and exploration.planet_traits(
                registry, registry.systems[system_id].planets[0]
            ) == ["industrial"]
        )
        flow.set_tile(position, industrial)
        planet = flow.planets(position)[0]
        flow.ground(position, planet, flow.me, {"infantry": 1})
        before = int(flow.state()["players"][flow.me]["trade_goods"])
        _give(flow, flow.me, "industrial_initiative")
        _usable(flow, flow.me, "industrial_initiative")
        _play(flow, flow.me, "industrial_initiative")
        after = int(flow.state()["players"][flow.me]["trade_goods"])
        assert after == before + 1
        assert planet in _controlled_planets(flow, flow.me)
        assert not _hand(flow, flow.me)
    finally:
        flow.close()


# --------------------------------------------------- ACTION cards without a window (T-0429)


@covers("action_cards:cripple")
def test_cripple_defenses_destroys_each_pds_on_the_chosen_planet(
    registry: StaticDataRegistry,
) -> None:
    """Cripple Defenses (ACTION): every PDS on the chosen planet is destroyed."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position = flow.plain_pair()[0]
        flow.set_tile(position, "19")
        flow.ground(position, "wellon", flow.other, {"pds": 2, "infantry": 1})
        _give(flow, flow.me, "cripple")
        _usable(flow, flow.me, "cripple")
        _play(flow, flow.me, "cripple", {"planet": "wellon"})
        assert _units(flow, position, flow.other, "wellon") == {"infantry": 1}
        _assert_activity(flow, "cripple")
    finally:
        flow.close()


@covers("action_cards:insub")
def test_insubordination_returns_another_players_tactic_token(
    registry: StaticDataRegistry,
) -> None:
    """Insubordination (ACTION): one tactic-pool token of another player returns to their pool."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        flow.player(lambda p: p.update(tactical_cc=3, cc_reinf=0), flow.other)
        before = flow.state()["players"][flow.other]
        _give(flow, flow.me, "insub")
        _usable(flow, flow.me, "insub")
        _play(flow, flow.me, "insub", {"player": flow.other})
        after = flow.state()["players"][flow.other]
        assert int(after["tactical_cc"]) == int(before["tactical_cc"]) - 1
        assert int(after["cc_reinf"]) == int(before["cc_reinf"]) + 1
        _assert_activity(flow, "insub")
    finally:
        flow.close()


@covers("action_cards:unexpected")
def test_unexpected_action_removes_my_board_token(
    registry: StaticDataRegistry,
) -> None:
    """Unexpected Action (ACTION): my command token leaves the board back to reinforcements."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position = flow.plain_pair()[0]
        flow.edit(lambda s: s["systems"][position].update(command_tokens=[flow.me]))
        before = int(flow.state()["players"][flow.me]["cc_reinf"])
        _give(flow, flow.me, "unexpected")
        _usable(flow, flow.me, "unexpected")
        _play(flow, flow.me, "unexpected", {"position": position})
        state = flow.state()
        assert state["systems"][position]["command_tokens"] == []
        assert int(state["players"][flow.me]["cc_reinf"]) == before + 1
        _assert_activity(flow, "unexpected")
    finally:
        flow.close()


@covers("action_cards:scuttle")
def test_scuttle_returns_ships_and_pays_their_cost(
    registry: StaticDataRegistry,
) -> None:
    """Scuttle (ACTION): chosen non-fighter ships return; TG gained equal their combined cost."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position = flow.plain_pair()[0]
        flow.space(position, flow.me, {"destroyer": 1, "cruiser": 1})
        flow.player(lambda p: p.update(trade_goods=0))
        _give(flow, flow.me, "scuttle")
        _usable(flow, flow.me, "scuttle")
        ships = [
            {"position": position, "base_type": "destroyer"},
            {"position": position, "base_type": "cruiser"},
        ]
        _play(flow, flow.me, "scuttle", {"ships": ships})
        state = flow.state()
        assert _units(flow, position, flow.me) == {}
        # Destroyer I cost 1 + Cruiser I cost 2 (assets `units`), per the card text.
        assert int(state["players"][flow.me]["trade_goods"]) == 3
        _assert_activity(flow, "scuttle")
    finally:
        flow.close()


@covers(
    "action_cards:piratecontract1",
    "action_cards:piratecontract2",
    "action_cards:piratecontract3",
    "action_cards:piratecontract4",
)
@pytest.mark.parametrize(
    "card", ["piratecontract1", "piratecontract2", "piratecontract3", "piratecontract4"]
)
def test_pirate_contract_places_a_neutral_destroyer(
    registry: StaticDataRegistry, card: str
) -> None:
    """Pirate Contract (ACTION, 4 copies): a neutral destroyer in an empty non-home system."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position = flow.plain_pair()[0]
        _give(flow, flow.me, card)
        _usable(flow, flow.me, card)
        _play(flow, flow.me, card, {"position": position})
        assert _units(flow, position, NEUTRAL_PLAYER_ID) == {"destroyer": 1}
        _assert_activity(flow, card)
    finally:
        flow.close()


@covers("action_cards:piratefleet")
def test_pirate_fleet_places_the_neutral_fleet_for_three_resources(
    registry: StaticDataRegistry,
) -> None:
    """Pirate Fleet (ACTION): spend 3 resources to place the whole neutral fleet."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position = flow.plain_pair()[0]
        flow.player(lambda p: p.update(trade_goods=5))
        _give(flow, flow.me, "piratefleet")
        _usable(flow, flow.me, "piratefleet")
        _play(flow, flow.me, "piratefleet", {"position": position, "trade_goods": 3})
        state = flow.state()
        assert _units(flow, position, NEUTRAL_PLAYER_ID) == {
            "carrier": 1, "cruiser": 1, "destroyer": 1, "fighter": 2,
        }
        assert int(state["players"][flow.me]["trade_goods"]) == 2
        _assert_activity(flow, "piratefleet")
    finally:
        flow.close()


@covers("action_cards:seize")
def test_seize_artifact_takes_a_fragment_from_a_neighbor(
    registry: StaticDataRegistry,
) -> None:
    """Seize Artifact (ACTION): a neighbor's relic fragment of my choice becomes mine."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position = flow.plain_pair()[0]
        # Co-presence in one system makes the two players neighbors (R_neighbors).
        flow.space(position, flow.me, {"cruiser": 1})
        flow.space(position, flow.other, {"cruiser": 1})
        flow.player(lambda p: p.update(relic_fragments=["crf1", "hrf1"]), flow.other)
        _give(flow, flow.me, "seize")
        _usable(flow, flow.me, "seize")
        _play(flow, flow.me, "seize", {"player": flow.other, "fragment": "hrf1"})
        state = flow.state()
        assert state["players"][flow.me]["relic_fragments"] == ["hrf1"]
        assert state["players"][flow.other]["relic_fragments"] == ["crf1"]
        _assert_activity(flow, "seize")
    finally:
        flow.close()


@covers("action_cards:probe")
def test_exploration_probe_explores_a_frontier_token_by_my_ships(
    registry: StaticDataRegistry,
) -> None:
    """Exploration Probe (ACTION): the frontier token next to my ship is explored."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position, destination = flow.plain_pair()
        flow.space(position, flow.me, {"cruiser": 1})
        flow.edit(lambda s: s["systems"][destination].update(frontier_token=True))
        _give(flow, flow.me, "probe")
        _usable(flow, flow.me, "probe")
        _play(flow, flow.me, "probe", {"position": destination})
        state = flow.state()
        assert state["systems"][destination]["frontier_token"] is False
        assert state["exploration"] is not None
        assert state["exploration"]["current"]["deck"] == "frontier"
        _assert_activity(flow, "probe")
    finally:
        flow.close()


# --------------------------------------- after a system is activated (rally, counterstroke, fsb)


@covers("action_cards:rally")
def test_rally_places_two_tokens_in_my_fleet_pool(
    registry: StaticDataRegistry,
) -> None:
    """Rally: after I activate a system with another player's ships, 2 tokens to my fleet pool."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position = flow.plain_pair()[0]
        flow.space(position, flow.other, {"cruiser": 1})
        flow.activate(position)
        before = flow.state()["players"][flow.me]
        _give(flow, flow.me, "rally")
        _usable(flow, flow.me, "rally")
        _play(flow, flow.me, "rally")
        after = flow.state()["players"][flow.me]
        assert int(after["fleet_cc"]) == int(before["fleet_cc"]) + 2
        assert int(after["cc_reinf"]) == int(before["cc_reinf"]) - 2
        _assert_activity(flow, "rally")
    finally:
        flow.close()


@covers("action_cards:counterstroke")
def test_counterstroke_returns_my_token_to_my_tactic_pool(
    registry: StaticDataRegistry,
) -> None:
    """Counterstroke: another player activates a system with my token; it returns to my pool."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position = flow.plain_pair()[0]
        flow.edit(lambda s: s["systems"][position].update(command_tokens=[flow.me]))
        flow.edit(active=flow.other)
        _give(flow, flow.me, "counterstroke")
        before = int(flow.state()["players"][flow.me]["tactical_cc"])
        flow.activate(position)
        _usable(flow, flow.me, "counterstroke")
        _play(flow, flow.me, "counterstroke")
        state = flow.state()
        assert flow.me not in state["systems"][position]["command_tokens"]
        assert int(state["players"][flow.me]["tactical_cc"]) == before + 1
        _assert_activity(flow, "counterstroke")
    finally:
        flow.close()


@covers("action_cards:fsb")
def test_forward_supply_base_pays_me_and_a_chosen_player(
    registry: StaticDataRegistry,
) -> None:
    """Forward Supply Base: another player activates a system with my units; TG to me and them."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position = flow.plain_pair()[0]
        flow.space(position, flow.me, {"cruiser": 1})
        flow.player(lambda p: p.update(trade_goods=0))
        flow.player(lambda p: p.update(trade_goods=0), flow.other)
        flow.edit(active=flow.other)
        _give(flow, flow.me, "fsb")
        flow.activate(position)
        _usable(flow, flow.me, "fsb")
        _play(flow, flow.me, "fsb", {"player": flow.other})
        state = flow.state()
        assert int(state["players"][flow.me]["trade_goods"]) == 3
        assert int(state["players"][flow.other]["trade_goods"]) == 1
        _assert_activity(flow, "fsb")
    finally:
        flow.close()


# ------------------------------------------------- invasion start and combat rounds (T-0429)


@covers("action_cards:blitz")
def test_blitz_grants_bombardment_at_the_start_of_the_invasion(
    registry: StaticDataRegistry,
) -> None:
    """Blitz: at the start of my invasion my ships without BOMBARDMENT gain it (phase reopens)."""
    flow = Flow(registry, "hacan", other="sol")
    try:
        flow.invade_own_home(attackers=1)  # a carrier in space: no BOMBARDMENT of its own
        _give(flow, flow.me, "blitz")
        _usable(flow, flow.me, "blitz")
        _play(flow, flow.me, "blitz")
        state = flow.state()
        assert "action_cards:blitz" in _effects(state)
        assert state["invasion"]["phase"] == "BOMBARDMENT", state["invasion"]
        _assert_activity(flow, "blitz")
    finally:
        flow.close()


@covers("action_cards:f_prototype")
def test_fighter_prototype_adds_a_round_effect_for_my_fighters(
    registry: StaticDataRegistry,
) -> None:
    """Fighter Prototype: at the start of round 1, a lasting effect for this combat round."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        _give(flow, flow.me, "f_prototype")  # dealt before combat, so the pause opens for it
        flow.space_combat({"destroyer": 1, "carrier": 1, "fighter": 2}, {"cruiser": 1})
        state = flow.state()
        assert state["reaction_pause"] is not None and state["reaction_pause"]["label"] == (
            "Start of combat"
        ), state["reaction_pause"]
        _usable(flow, flow.me, "f_prototype")
        _play(flow, flow.me, "f_prototype")
        flow.pass_reactions()
        state = flow.state()
        assert "action_cards:f_prototype" in _effects(state)
        assert "f_prototype" in state["decks"]["action_card_discard"]
        _assert_activity(flow, "f_prototype")
    finally:
        flow.close()


@covers("action_cards:salvage")
def test_salvage_after_winning_takes_the_losers_commodities(
    registry: StaticDataRegistry,
) -> None:
    """Salvage (official): after I win the space combat, the loser gives me their commodities."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        flow.player(lambda p: p.update(commodities=4, trade_goods=0), flow.other)
        flow.player(lambda p: p.update(trade_goods=0))
        flow.space_combat({"dreadnought": 2}, {"destroyer": 1})
        flow.fight()
        state = flow.state()
        assert state["active_combat"]["outcome"] == "winner", state["active_combat"]
        assert state["active_combat"]["winner"] == flow.me, state["active_combat"]
        # The loser holds whatever commodities survived to the play (faction clamp at setup).
        loser_commodities = int(state["players"][flow.other]["commodities"])
        my_tg_before = int(state["players"][flow.me]["trade_goods"])
        assert loser_commodities > 0
        _give(flow, flow.me, "salvage")
        _usable(flow, flow.me, "salvage")
        _play(flow, flow.me, "salvage")
        state = flow.state()
        assert int(state["players"][flow.other]["commodities"]) == 0
        assert int(state["players"][flow.me]["trade_goods"]) == my_tg_before + loser_commodities
        _assert_activity(flow, "salvage")
    finally:
        flow.close()


@covers("action_cards:crashlanding")
def test_crash_landing_lands_an_infantry_from_orbit(
    registry: StaticDataRegistry,
) -> None:
    """Crash Landing: the trigger (1 pending hit vs my only ship) fires, 1 infantry lands, then
    the hit is resolved and destroys the carrier."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position = _pds_shot(flow, {"carrier": 1, "infantry": 2})
        # Trigger state, before the card: one pending hit that covers my only ship (the carrier).
        pending = flow.client.get("/tactical/space-cannon").json()["pending"]
        assert pending is not None and pending["hits"] == 1, pending
        assert pending["target"] == flow.state()["players"][flow.me]["faction"], pending
        assert _units(flow, position, flow.me) == {"carrier": 1, "infantry": 2}

        _give(flow, flow.me, "crashlanding")
        _usable(flow, flow.me, "crashlanding")
        _play(flow, flow.me, "crashlanding", {"unit": "infantry", "planet": "wellon"})
        assert _infantry(flow, position, flow.me, "wellon") == 1
        assert _infantry(flow, position, flow.me) == 1
        # The hit is still pending assignment - the card plays in the "when destroyed" window.
        pending = flow.client.get("/tactical/space-cannon").json()["pending"]
        assert pending is not None and pending["hits"] == 1, pending

        my_faction = flow.state()["players"][flow.me]["faction"]
        flow.post("/tactical/space-cannon/assign", {
            "faction": my_faction,
            "losses": [{"baseType": "carrier", "count": 1}],
        })
        assert flow.client.get("/tactical/space-cannon").json()["pending"] is None
        assert _units(flow, position, flow.me).get("carrier", 0) == 0
        assert _infantry(flow, position, flow.me, "wellon") == 1
        _assert_activity(flow, "crashlanding")
    finally:
        flow.close()


# ------------------------------------------------------- transactions and strategy (T-0429)


@covers("action_cards:blackmarketdealing")
def test_black_market_dealings_permits_extra_items_in_a_negotiation(
    registry: StaticDataRegistry,
) -> None:
    """Black Market Dealings: at the table it permits an action card as a transaction item -
    the offered `spy` actually changes hands when both sides ready up."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        _give(flow, flow.me, "blackmarketdealing")
        _give(flow, flow.me, "spy")  # the extra item offered below
        position = flow.plain_pair()[0]  # co-presence: neighbors, so a full deal is on the table
        flow.space(position, flow.me, {"cruiser": 1})
        flow.space(position, flow.other, {"cruiser": 1})
        pair = {"player_id": flow.me, "partner_id": flow.other}
        back = {"player_id": flow.other, "partner_id": flow.me}
        flow.post("/transactions/table/open", pair)
        _usable(flow, flow.me, "blackmarketdealing")
        _play(flow, flow.me, "blackmarketdealing")
        assert "action_cards:blackmarketdealing" in _effects(flow.state())

        flow.post("/transactions/table/side", {**pair, "side": {"action_cards": ["spy"]}})
        flow.post("/transactions/table/side", {**back, "side": {}})
        flow.post("/transactions/table/ready", {**pair, "stamp": flow._table_stamp()})
        flow.post("/transactions/table/ready", {**back, "stamp": flow._table_stamp()})
        state = flow.state()
        assert state["transaction_tables"] == []
        assert "spy" in _hand(flow, flow.other) and "spy" not in _hand(flow, flow.me)
        # The card covers one transaction: its effect is consumed by the resolved deal.
        assert "action_cards:blackmarketdealing" not in _effects(state)
        _assert_activity(flow, "blackmarketdealing")
    finally:
        flow.close()


@covers("action_cards:lieinwait")
def test_lie_in_wait_takes_a_card_from_each_transacting_neighbor(
    registry: StaticDataRegistry,
) -> None:
    """Lie in Wait: after 2 neighbors transact, I take 1 action card from each of them."""
    flow = Flow(registry, "sol", other="letnev", third="hacan")
    try:
        position = flow.plain_pair()[0]
        for pid in (flow.me, flow.other, flow.third):  # co-presence: all mutual neighbors
            flow.space(position, pid, {"cruiser": 1})
        flow.player(lambda p: p.update(trade_goods=2), flow.other)
        flow.player(lambda p: p.update(trade_goods=2), flow.third)
        _give(flow, flow.other, "spy")
        _give(flow, flow.other, "plague")  # two cards: the pick below chooses between them
        _give(flow, flow.third, "plague")
        flow.edit(active=flow.other)  # a transaction needs the active player at the table
        pair = {"player_id": flow.other, "partner_id": flow.third}
        back = {"player_id": flow.third, "partner_id": flow.other}
        flow.post("/transactions/table/open", pair)
        flow.post("/transactions/table/side", {**pair, "side": {"trade_goods": 1}})
        flow.post("/transactions/table/side", {**back, "side": {"trade_goods": 1}})
        flow.post("/transactions/table/ready", {**pair, "stamp": flow._table_stamp()})
        flow.post("/transactions/table/ready", {**back, "stamp": flow._table_stamp()})
        assert flow.state()["transaction_tables"] == []

        _give(flow, flow.me, "lieinwait")
        _usable(flow, flow.me, "lieinwait")
        # T-0910 attempt 2: the card is played with {} (no hands in the form); the
        # mandatory pick arrives as an offer after the Sabotage window and is answered
        # through the API - taking "plague" from flow.other, leaving "spy" there.
        _play(flow, flow.me, "lieinwait", {})
        assert "spy" not in _hand(flow, flow.me)
        flow.accept("Lie in Wait", {
            f"card_{flow.other}": "plague", f"card_{flow.third}": "plague",
        })
        assert "plague" in _hand(flow, flow.me)
        assert "spy" in _hand(flow, flow.other)
        assert "plague" not in _hand(flow, flow.third)
        _assert_activity(flow, "lieinwait")
    finally:
        flow.close()


@covers("action_cards:overrule")
def test_overrule_performs_a_primary_without_exhausting_the_card(
    registry: StaticDataRegistry,
) -> None:
    """Overrule (ACTION): perform Leadership's primary; the strategy card stays readied."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        before = flow.state()["players"][flow.me]
        _give(flow, flow.me, "overrule")
        _usable(flow, flow.me, "overrule")
        _play(flow, flow.me, "overrule", {"initiative": 1})
        state = flow.state()
        pending = state["pending_strategy"]
        assert pending is not None and pending["initiative"] == 1, pending
        assert pending["owner_id"] == flow.me, pending

        flow.post("/strategy/primary-step", {"player_id": flow.me, "payload": {}})
        flow.post("/strategy/primary-step", {"player_id": flow.me, "payload": {"tactical": 3}})
        state = flow.state()
        assert int(state["players"][flow.me]["tactical_cc"]) == int(before["tactical_cc"]) + 3
        assert state["pending_strategy"] is None
        assert state["players"][flow.me]["exhausted_strategy_cards"] == before[
            "exhausted_strategy_cards"
        ]
        _assert_activity(flow, "overrule")
    finally:
        flow.close()


# ---------------------------------------------------------------- PAX-only copies (T-0429)


@covers("pax:action_cards:dh2", "pax:action_cards:dh3", "pax:action_cards:dh4")
@pytest.mark.parametrize("card", ["dh2", "dh3", "dh4"])
def test_pax_direct_hit_copies_destroy_the_sustaining_ship(
    pax_registry: StaticDataRegistry, card: str
) -> None:
    """Direct Hit copies 2-4 (PAX deck): the sustaining ship is destroyed, as with dh1."""
    flow = Flow(pax_registry, "sol", other="letnev", pax=True)
    try:
        position = _pds_shot(flow)
        my_faction = flow.state()["players"][flow.me]["faction"]
        flow.post("/tactical/space-cannon/assign", {
            "faction": my_faction,
            "sustain": [{"baseType": "dreadnought", "count": 1}],
        })
        _give(flow, flow.other, card)
        _usable(flow, flow.other, card)
        _play(flow, flow.other, card, {"ship": "dreadnought"})
        assert not flow.state()["systems"][position]["space_units"].get(flow.me)
        _assert_activity(flow, card)
    finally:
        flow.close()


# ------------------------------------------------- PAX 1.1 Hack Election / Overrule (T-0651)


def _pax_agenda_phase(flow: Flow, deck: list[str]) -> str:
    """Status -> agenda phase with a fixed PAX agenda deck; returns the speaker."""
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


def _pending_voter(flow: Flow) -> str | None:
    agenda = flow.state()["agenda"]
    if agenda["step"] != "VOTE":
        return None
    for pid in agenda["vote_order"]:
        if (
            pid not in agenda["votes"]
            and pid not in agenda["abstained"]
            and pid not in agenda["blocked"]
        ):
            return str(pid)
    return None


def _vote_planets(flow: Flow, pid: str) -> list[str]:
    home = str(flow.state()["players"][pid]["home_position"])
    return [p for p in flow.planets(home) if (flow.registry.planets[p].influence or 0) > 0]


@covers("pax:action_cards:hack")
def test_pax_hack_election_moves_a_voters_votes_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """P1: after a vote is cast the reaction banner offers Hack Election; the play moves all
    of that voter's votes to the chosen outcome and the tally shows it."""
    flow = Flow(pax_registry, "sol", other="letnev", third="hacan", pax=True)
    try:
        speaker = _pax_agenda_phase(flow, ["revolution"])
        flow.post("/agenda/reveal", {"player_id": speaker})
        order = [str(pid) for pid in flow.state()["agenda"]["vote_order"]]
        voter = order[-1]
        actor = flow.me if flow.me != voter else flow.other
        while (current := _pending_voter(flow)) is not None and current != voter:
            flow.post("/agenda/abstain", {"player_id": current})
        assert _pending_voter(flow) == voter
        _give(flow, actor, "hack")
        planets = _vote_planets(flow, voter)
        assert planets
        flow.post("/agenda/vote", {
            "player_id": voter, "outcome": "for", "planets": planets,
        })
        pause = flow.state()["reaction_pause"]
        assert pause is not None
        assert (pause["event"], pause["moment"]) == ("agenda.votes_cast", "after"), pause
        assert pause["label"] == "After votes are cast"
        _usable(flow, actor, "hack")
        before = flow.state()["agenda"]["votes"][voter]
        _play(flow, actor, "hack", {"outcome": "against"})
        flow.pass_reactions()  # queued play resolves when the pause closes
        flow.finish_hold()
        after = flow.state()["agenda"]["votes"][voter]
        assert after["outcome"] == "against"
        assert after["votes"] == before["votes"]
        _assert_activity(flow, "hack")
        entries = flow.client.get("/history/activity").json()["entries"]
        facts = [fact for entry in entries for fact in entry["activity"]["facts"]]
        assert any(
            fact["type"] == "votes_moved" and fact["player_id"] == voter
            and fact["value"] == "against" and fact["detail"] == "for"
            for fact in facts
        ), facts
    finally:
        flow.close()


@covers("pax:action_cards:overrule")
def test_pax_overrule_performs_a_secondary_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """P2: gaining another player's planet offers Overrule; the chosen strategy card's
    secondary resolves without a command token."""
    flow = Flow(pax_registry, "hacan", other="sol", pax=True)
    try:
        target = flow.invade_own_home(attackers=1)
        home = str(flow.state()["players"][flow.me]["home_position"])
        # No defender ground forces: the invasion goes straight to Establish Control.
        flow.ground(home, target, flow.other, {})
        _give(flow, flow.me, "overrule")
        other_cards = list(flow.state()["players"][flow.other]["strategy_cards"])
        assert 3 in other_cards, other_cards  # Politics: secondary draws 2 action cards
        flow.post("/tactical/invasion/commit", {"commits": [
            {"planet": target, "baseType": "infantry", "count": 1},
        ]})
        for _ in range(4):
            invasion = flow.state().get("invasion")
            if invasion and invasion["phase"] == "ESTABLISH":
                break
            flow.post("/tactical/invasion/next")
        assert flow.state()["invasion"]["phase"] == "ESTABLISH"
        pause = flow.state()["reaction_pause"]
        assert pause is not None
        assert (pause["event"], pause["moment"]) == ("planet.control_gained", "after"), pause
        _usable(flow, flow.me, "overrule")
        snapshot = flow.state()
        before = snapshot["players"][flow.me]
        before_other = snapshot["players"][flow.other]
        _play(flow, flow.me, "overrule", {"initiative": 3})
        flow.pass_reactions()  # queued play resolves when the pause closes
        flow.finish_hold()
        state = flow.state()
        assert state["pending_window"] is not None, state["pending_window"]
        assert state["pending_window"]["context"]["initiative"] == 3
        flow.post("/strategy/secondary", {"player_id": flow.me, "execute": True})
        state = flow.state()
        after = state["players"][flow.me]
        assert state["pending_window"] is None
        assert int(after["strategic_cc"]) == int(before["strategic_cc"])  # no token spent
        assert len(after["private"]["action_cards"]) == len(before["private"]["action_cards"]) + 1
        other = state["players"][flow.other]
        assert other["strategy_cards"] == other_cards
        assert other["exhausted_strategy_cards"] == before_other["exhausted_strategy_cards"]
        _assert_activity(flow, "overrule")
        entries = flow.client.get("/history/activity").json()["entries"]
        facts = [fact for entry in entries for fact in entry["activity"]["facts"]]
        assert any(
            fact["type"] == "overrule_performed" and fact["detail"] == "secondary"
            and fact["value"] == "3"
            for fact in facts
        ), facts
    finally:
        flow.close()


# ------------------------------------------ PAX 1.1 Lucky Shot / Burial Sites (T-0652)


def _pass_space_cannon_offense(flow: Flow) -> None:
    """Decline the Space Cannon Offense window so the tactical action reaches INVASION."""
    for _ in range(4):
        panel = flow.client.get(
            "/tactical/space-cannon", params={"player_id": flow.me}
        ).json()
        if not panel["isOpen"]:
            return
        flow.post("/tactical/space-cannon/pass", {"faction": panel["current"]})


def _system_p1_units(flow: Flow, position: str) -> int:
    system = flow.state()["systems"][position]
    total = sum(
        int(count) for units in system["space_units"].values() for count in units.values()
    )
    for by_player in system["planet_units"].values():
        total += sum(int(count) for count in by_player.get(flow.me, {}).values())
    return total


@covers("pax:action_cards:lucky")
def test_pax_lucky_shot_destroys_after_space_cannon_defense_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """P3/U6: the defender who rolled Space Cannon Defense holding Lucky Shot gets the
    pause banner; playing it destroys one of the attacker's units in the active system."""
    flow = Flow(pax_registry, "sol", other="letnev", pax=True)
    try:
        position, _ = flow.plain_pair()
        flow.set_tile(position, "09")  # maaluuk, druaa
        planet = "maaluuk"
        flow.ground(position, planet, flow.other, {"pds": 1})
        flow.space(position, flow.me, {"carrier": 1, "infantry": 2})
        _give(flow, flow.other, "lucky")
        flow.activate(position)
        flow.to_step("SPACE_CANNON")
        _pass_space_cannon_offense(flow)
        flow.to_step("INVASION")
        if flow.state()["invasion"] is None:
            flow.post("/tactical/invasion/begin")
        while flow.state()["invasion"]["phase"] != "COMMIT":
            flow.post("/tactical/invasion/next")
        flow.post("/tactical/invasion/commit", {"commits": [
            {"planet": planet, "baseType": "infantry", "count": 1},
        ]})
        for _ in range(4):
            if flow.state()["invasion"]["phase"] == "SPACE_CANNON_DEFENSE":
                break
            flow.post("/tactical/invasion/next")
        assert flow.state()["invasion"]["phase"] == "SPACE_CANNON_DEFENSE"

        flow.post("/tactical/invasion/defense/fire", {"planet": planet})
        pause = flow.state()["reaction_pause"]
        assert pause is not None
        assert (pause["event"], pause["moment"]) == ("unit.ability_used", "after"), pause
        assert pause["label"] == "After the Space Cannon Defense roll"
        assert pause["subject"] == flow.other
        _usable(flow, flow.other, "lucky")
        inputs = flow.client.get(
            "/action-card/lucky/inputs", params={"player_id": flow.other}
        ).json()["inputs"]
        assert inputs
        first = inputs[0]
        value = next(option["value"] for option in first["options"] if option["value"] != "")
        before_units = _system_p1_units(flow, position)
        _play(flow, flow.other, "lucky", {first["key"]: value})
        flow.pass_reactions()  # queued play resolves when the pause closes
        flow.finish_hold()
        assert _system_p1_units(flow, position) == before_units - 1
        _assert_activity(flow, "lucky")
        entries = flow.client.get("/history/activity").json()["entries"]
        facts = [fact for entry in entries for fact in entry["activity"]["facts"]]
        assert any(fact["type"] == "units" and fact["delta"] == -1 for fact in facts), facts
    finally:
        flow.close()


@covers("pax:action_cards:abs")
def test_pax_ancient_burial_sites_exhausts_every_players_planets_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """P4: Ancient Burial Sites at the start of the agenda phase; the speaker's first reveal
    waits for the pause, then every player's planets of the chosen trait are exhausted."""
    cultural = [
        planet for planet in sorted(pax_registry.planets)
        if exploration.planet_traits(pax_registry, planet, None) == ["cultural"]
    ][:2]
    assert len(cultural) == 2
    flow = Flow(pax_registry, "sol", other="letnev", pax=True)
    try:
        position, _ = flow.plain_pair()

        def place_planets(state: dict[str, Any]) -> None:
            state["systems"][position]["planet_owners"] = {
                cultural[0]: flow.me,
                cultural[1]: flow.other,
            }
            for pid in (flow.me, flow.other):
                state["players"][pid]["exhausted_planets"] = []

        flow.edit(place_planets)
        _give(flow, flow.me, "abs")
        flow.player(lambda player: player.update(exhausted_planets=[]), flow.me)
        flow.post("/god-mode/patch", {"custodians_removed": True})
        flow.to_status()
        flow.finish_status(stop_at="phase/start")
        state = flow.state()
        assert state["phase"] == "AGENDA"
        speaker = state["speaker_id"]
        pause = state["reaction_pause"]
        assert pause is not None
        assert (pause["event"], pause["moment"]) == ("phase", "start"), pause
        blocked = flow.client.post("/agenda/reveal", json={"player_id": speaker})
        assert blocked.status_code == 422
        assert "Players may react now" in blocked.json()["detail"]
        _usable(flow, flow.me, "abs")
        _play(flow, flow.me, "abs", {"trait": "cultural"})
        flow.pass_reactions()
        flow.finish_hold()
        after = flow.state()
        assert cultural[0] in after["players"][flow.me]["exhausted_planets"]
        assert cultural[1] in after["players"][flow.other]["exhausted_planets"]
        _assert_activity(flow, "abs")
        entries = flow.client.get("/history/activity").json()["entries"]
        facts = [fact for entry in entries for fact in entry["activity"]["facts"]]
        assert any(
            fact["type"] == "planet_exhausted" and fact["player_id"] == flow.me
            and fact["value"] == cultural[0]
            for fact in facts
        ), facts
        assert any(
            fact["type"] == "planet_exhausted" and fact["player_id"] == flow.other
            and fact["value"] == cultural[1]
            for fact in facts
        ), facts
        revealed = flow.post("/agenda/reveal", {"player_id": speaker})
        assert revealed.status_code == 200
    finally:
        flow.close()

