"""Action-card window audit: the classification is what the game actually does (T-0255).

The static part classifies every action card of the official and PAX sets exactly once, derives
the engine facts (pause moments, irreversible kinds, provider windows) and cross-checks the
hand-declared closing steps. The API part proves each class on a real game
(``tests/factions/flow_harness``): the holder has the card, the other player makes the fastest
legal next move, and the test asserts what the class claims.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from src.audit import action_card_windows as audit
from src.core import exploration, rules_hooks, variants
from src.core.components import ComponentCategory
from src.core.reaction_cards import SELF
from src.core.reaction_pause import PAUSE_POINTS
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow

Json = dict[str, Any]

# Examples picked from the audit output (``python -m src.audit.action_card_windows``).
WAITS_CARD = "sabo1"  # Sabotage: the hold-play window waits (timed)
PAUSE_CARD = "veto"  # "When an agenda is revealed": the protective pause waits (54.10)
HOLDER_CARD = "nav_suite"  # "After you activate a system": the active player's own first move
REWIND_CARD = "counterstroke"  # "After ANOTHER player activates a system": the rival's move
AGENDA_START_CARD = "abs"  # "At the start of the agenda phase": the start pause waits (54.10)
STRATEGY_START_CARD = "investments"  # strategy-phase start: the pause waits (T-0324)
RETURN_CARD = "stability"  # "When you would return ...": the strategy-return pause waits (54.10)
ASSIGN_CARD = "sh1"  # "Before you assign hits": the assignment queue asks the holder


@pytest.fixture(autouse=True)
def _rebind_official(registry: StaticDataRegistry) -> Iterator[None]:
    """``analyse`` binds the registry it audits; leave the session fixture bound afterwards."""
    yield
    rules_hooks.bind_registry(registry)


def _cards(flow: Flow, player_id: str) -> list[Json]:
    rows: list[Json] = flow.client.get(
        "/action-card/playable", params={"player_id": player_id}
    ).json()["cards"]
    return rows


def _row(flow: Flow, player_id: str, card_id: str) -> Json:
    return next(row for row in _cards(flow, player_id) if row["card_id"] == card_id)


def _effects(state: Json) -> set[str]:
    return {str(effect["key"]) for effect in state["active_effects"]}


def _give(flow: Flow, player_id: str, card_id: str) -> None:
    """God-Mode: the action card is in the player's hand (nothing is settled)."""
    flow.player(
        lambda player: player["private"]["action_cards"].append(card_id), player_id
    )


def _play(flow: Flow, player_id: str, card_id: str, params: Json | None = None) -> None:
    """Play the card through the player route, then release a possible hold window."""
    response = flow.post("/action-card/play", {
        "player_id": player_id, "card_id": card_id, "actor_id": player_id,
        "params": params or {},
    })
    flow.finish_hold()
    assert response.json()["implemented"] is True, response.text


def _hold_steps(flow: Flow, player_id: str) -> Json:
    body: Json = flow.client.get(
        "/hold/candidates", params={"player_id": player_id}
    ).json()
    return body


def _finish_status_steps(flow: Flow, *, stop_at: str | None = None) -> None:
    """Score and redistribute; the last step ends the status phase by itself (T-0276).

    ``stop_at`` = the protective pause to leave open (T-0307: the strategy-card return or the
    next phase's start); by default the harness lets every pause elapse (54.11).
    """
    flow.to_status()
    flow.finish_status(stop_at=stop_at)


def _agenda_phase(flow: Flow) -> Json:
    """Enter the agenda phase (needs the Custodians token off Mecatol Rex)."""
    flow.post("/god-mode/patch", {"custodians_removed": True})
    flow.to_status()
    flow.finish_status()  # T-0307: releases the return and the agenda-start pauses
    state = flow.state()
    assert state["phase"] == "AGENDA"
    return state


# ---------------------------------------------------------------- engine facts and coverage


@pytest.mark.parametrize("content_set", [variants.OFFICIAL, variants.PAX])
def test_every_action_card_is_classified_exactly_once(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry, content_set: str
) -> None:
    target = registry if content_set == variants.OFFICIAL else pax_registry
    rows = audit.analyse(target)
    cards = sorted(target.catalog.all(ComponentCategory.ACTION_CARD))
    assert sorted(row.card_id for row in rows) == cards
    assert all(row.klass in audit.CLASSES for row in rows)


@pytest.mark.parametrize("content_set", [variants.OFFICIAL, variants.PAX])
def test_every_window_point_has_a_rule(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry, content_set: str
) -> None:
    target = registry if content_set == variants.OFFICIAL else pax_registry
    for row in audit.analyse(target):
        for point in row.points:
            assert point in audit.RULES, f"{row.card_id}: no rule for {point}"


def test_every_rule_gate_is_known_and_unknown_gates_are_unreachable() -> None:
    assert {rule.gate for rule in audit.RULES.values()} <= audit.GATES
    unknown = audit.PointRule("not-a-gate", "x")
    # Probe point is not pause-covered (turn/start waits since T-0398).
    klass, _closes, _block = audit._point_class(  # noqa: SLF001 - the audit's own contract
        ("turn", "end"), unknown, SELF, audit.PLAIN, "", False
    )
    assert klass == audit.UNREACHABLE
    missing, _closes, _block = audit._point_class(  # noqa: SLF001
        ("no.such", "point"), None, SELF, audit.PLAIN, "", False
    )
    assert missing == audit.UNREACHABLE


def test_pause_points_come_from_reaction_pause() -> None:
    expected = {
        (event.value, moment.value)
        for key, covered in PAUSE_POINTS.items()
        for event, moment in (key, *covered)
    }
    assert audit.pause_coverage() == expected
    for point in expected:
        rule = audit.RULES.get(point) or audit.PointRule("other", "probe")
        gated = audit.GATED_BY_PHASE.get(point)
        # The pause is gated in this phase (any one of its phases proves the WAITS branch).
        phase = next(iter(gated)) if gated else ""
        klass, _closes, _block = audit._point_class(  # noqa: SLF001
            point, rule, SELF, audit.PLAIN, phase, False
        )
        assert klass == audit.WAITS, point
    # T-0307 + T-0324: (PHASE, START) is gated in the agenda phase (the first reveal waits) and
    # in the strategy phase (the first pick waits - Manipulate Investments, Summit).
    assert set(audit.GATED_BY_PHASE) <= expected
    assert audit.GATED_BY_PHASE[("phase", "start")] == frozenset({"agenda", "strategy"})
    for phase in ("agenda", "strategy"):
        klass, closes, _block = audit._point_class(  # noqa: SLF001
            ("phase", "start"), audit.RULES[("phase", "start")], SELF, audit.PLAIN, phase, False
        )
        assert klass == audit.WAITS and closes == "protective pause (54.10)", phase


def test_block_kinds_are_irreversible_in_hold_rewind() -> None:
    reasons = audit.irreversible_reasons()
    assert set(reasons) == set(audit.BLOCK_KINDS)
    assert all(reason for reason in reasons.values()), reasons
    assert len(set(reasons.values())) == len(reasons)  # three distinct engine reasons
    assert {rule.block for rule in audit.RULES.values()} <= audit.BLOCK_KINDS | {None}


# ---------------------------------------------------------------------------------- providers


def test_provider_line_is_the_decorator() -> None:
    for entries in audit.providers().values():
        for provider in entries:
            path, line = provider.where.rsplit(":", 1)
            text = (audit.SRC.parent / path).read_text(encoding="utf-8-sig")
            assert text.splitlines()[int(line) - 1].strip() == "@window_provider"


def test_provider_context_is_gated_by_the_engine_window() -> None:
    tokens = {
        audit.ASSIGN_QUEUE: "CombatStep.ASSIGN",
        audit.RETREAT_QUEUE: "COMBAT_RETREAT",
        audit.TARGET_ASSIGN: "target",
        audit.SPACE_CANNON_STEP: "is_open",
    }
    for point, entries in audit.providers().items():
        for provider in entries:
            context = audit._context(provider.function, point)  # noqa: SLF001
            token = tokens.get(context)
            if token is not None:
                assert token in provider.source, (point, provider.function, context)
            if context == audit.SPACE_CANNON_STEP:
                assert "space_cannon" in provider.source, (point, provider.function)


def test_provider_attribution_follows_the_card_module(registry: StaticDataRegistry) -> None:
    rows = {row.card_id: row for row in audit.analyse(registry)}
    # Maneuvering Jets is a Space Cannon Defense card: not the combat assignment provider.
    assert rows["mjets1"].providers
    assert all("reactions_invasion" in where for where in rows["mjets1"].providers)
    assert not any("reactions_combat" in where for where in rows["mjets1"].providers)
    # Shields Holding is the combat assignment card: not the Space Cannon provider.
    assert rows["sh1"].providers
    assert all("reactions_combat" in where for where in rows["sh1"].providers)
    # The Defense windows come from the helper of invasion_windows: derive the expected
    # decorator line from the provider function itself (T-0353/11 - no hard-coded line).
    import inspect

    from src.core.hooks import reactions_invasion

    _lines, start = inspect.getsourcelines(reactions_invasion.invasion_windows)
    expected = f"reactions_invasion.py:{start}"
    assert any(expected in where for where in rows["mjets1"].providers)
    assert any(expected in where for where in rows["scramble"].providers)


def test_analyse_all_restores_the_bound_registry(registry: StaticDataRegistry) -> None:
    before = rules_hooks.bound_registry()
    audit.analyse_all()
    assert rules_hooks.bound_registry() is before


def test_unreachable_is_cross_checked_with_timing_reach(
    registry: StaticDataRegistry,
) -> None:
    dead = audit.dead_hand_keys(registry)
    rows = audit.analyse(registry)
    assert not [row.card_id for row in rows if row.klass == audit.UNREACHABLE]
    assert not [key for key in dead if key.startswith("action_cards:")]


def test_scenario_cards_have_the_claimed_class(registry: StaticDataRegistry) -> None:
    rows = {row.card_id: row for row in audit.analyse(registry)}
    assert rows[WAITS_CARD].klass == audit.WAITS
    assert rows[PAUSE_CARD].klass == audit.WAITS
    assert rows[HOLDER_CARD].klass == audit.HOLDER_GATED
    assert rows[REWIND_CARD].klass == audit.REWIND
    # T-0307: both former slips now wait for the protective pause (54.10).
    assert rows[AGENDA_START_CARD].klass == audit.WAITS
    assert rows[AGENDA_START_CARD].rewindable  # rewindable in general - the deck change blocks it
    assert rows[RETURN_CARD].klass == audit.WAITS
    assert rows[RETURN_CARD].rewindable  # rewindable in general - the phase change blocks it
    # T-0324: the same pause point now waits at the strategy-phase start too - the first pick
    # is gated by ``pick_strategy_card``, so both strategy-start cards wait.
    assert rows[STRATEGY_START_CARD].klass == audit.WAITS
    assert rows[STRATEGY_START_CARD].block is None
    assert rows["summit"].klass == audit.WAITS
    assert rows["summit"].block is None
    # The engine windows decide the per-card class (review of T-0255).
    assert rows["sh1"].klass == audit.WAITS  # the combat assignment queue asks the holder
    assert rows["courageous"].klass == audit.WAITS  # same queue, destroyed ship still assigning
    assert rows["crashlanding"].klass == audit.WAITS  # same queue
    assert rows["rout"].klass == audit.WAITS  # the announce-retreats queue starts with them
    assert rows["mjets1"].klass == audit.WAITS  # hits-assigned pause point covers it (T-0400)
    # T-0312: the start-of-invasion pause (54.10) is stronger than the attacker's own step.
    assert rows["blitz"].klass == audit.WAITS
    assert rows["disable"].klass == audit.WAITS
    assert rows["scramble"].klass == audit.REWIND  # any other player may force the reroll
    # T-0312: the windows a die roll used to close now wait for the protective pause (54.10).
    assert rows["emergency"].klass == audit.WAITS
    assert rows["emergency"].block is None
    assert rows["fire_team"].klass == audit.WAITS
    assert rows["fire_team"].block is None
    assert rows["bunker"].klass == audit.WAITS
    assert rows["bunker"].block is None


@pytest.mark.parametrize("content_set", [variants.OFFICIAL, variants.PAX])
def test_no_action_card_window_slips(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry, content_set: str
) -> None:
    """T-0307: the last two slipping windows (``abs``, ``stability``) wait for the pause."""
    target = registry if content_set == variants.OFFICIAL else pax_registry
    slips = [(row.card_id, row.closes) for row in audit.analyse(target) if row.klass == audit.SLIPS]
    assert slips == []


# ----------------------------------------------------------------------------- real API games


def test_sabotage_hold_window_waits(registry: StaticDataRegistry) -> None:
    """waits (hold): the hold-play window is timed and blocks every other move."""
    with Flow(registry, "sol", "letnev") as flow:
        flow.player(
            lambda p: p["private"].__setitem__("action_cards", ["economic_initiative"])
        )
        flow.player(
            lambda p: p["private"].__setitem__("action_cards", [WAITS_CARD]), flow.other
        )
        played = flow.post(
            "/action-card/play",
            {"player_id": flow.me, "card_id": "economic_initiative", "params": {}},
        )
        assert played.json()["held"] is True
        assert flow.state()["held_play"] is not None

        row = _row(flow, flow.other, WAITS_CARD)
        assert row["playable"] is True and row["hold_seq"] is None  # window open NOW

        refused = flow.post("/turn/end", {"player_id": flow.me}, ok=False)
        assert refused.status_code == 422
        assert "Sabotage" in refused.json()["detail"]
        assert _row(flow, flow.other, WAITS_CARD)["playable"] is True

        flow.finish_hold()  # the fixed window time elapses
        assert _row(flow, flow.other, WAITS_CARD)["playable"] is False


def test_protective_pause_holds_the_agenda_reveal(registry: StaticDataRegistry) -> None:
    """waits (pause, 54.10): the reveal pause blocks the first vote and keeps the card playable."""
    with Flow(registry, "sol", "letnev") as flow:
        state = _agenda_phase(flow)
        speaker = state["speaker_id"]
        holder = flow.me if flow.me != speaker else flow.other
        flow.player(
            lambda p: p["private"].__setitem__("action_cards", [PAUSE_CARD]), holder
        )
        flow.post("/agenda/reveal", {"player_id": speaker})

        pause = flow.state()["reaction_pause"]
        assert pause is not None and pause["event"] == "agenda.revealed"
        row = _row(flow, holder, PAUSE_CARD)
        assert row["playable"] is True and row["hold_seq"] is None

        # The first voter's fastest legal move is refused by the pause, not by turn order.
        voter = flow.state()["agenda"]["vote_order"][0]
        blocked = flow.client.post(
            "/agenda/vote",
            json={"player_id": voter, "outcome": "elect_planet", "planets": []},
        )
        assert blocked.status_code == 422
        assert "Players may react now" in blocked.json()["detail"]

        flow.pass_reactions()  # the fixed pause time elapses
        assert flow.state()["reaction_pause"] is None
        after = flow.client.post(
            "/agenda/vote",
            json={"player_id": voter, "outcome": "elect_planet", "planets": []},
        )
        assert after.status_code == 422  # a vote rule now, not the pause
        assert "Players may react now" not in after.json()["detail"]


def test_activation_window_stays_open_for_the_holder(registry: StaticDataRegistry) -> None:
    """holder-gated: the rival has no legal move; only the holder's own first move closes it."""
    with Flow(registry, "sol", "letnev") as flow:
        flow.player(lambda p: p["private"].__setitem__("action_cards", [HOLDER_CARD]))
        source, target = flow.plain_pair()
        flow.space(source, flow.me, {"carrier": 1})
        flow.activate(target)

        row = _row(flow, flow.me, HOLDER_CARD)
        assert row["playable"] is True and row["hold_seq"] is None

        # Send the rival's moves as the rival: the refusal names the rival and allows only the
        # holder, so it is the holder's turn (the window is there) and not an actor mismatch.
        refused = flow.client.post(
            "/turn/end",
            json={"player_id": flow.other},
            headers={"X-Actor-Id": flow.other},
        )
        assert refused.status_code == 403
        assert "may not do this" in refused.json()["detail"]
        assert "allowed:" in refused.json()["detail"].casefold()
        activated = flow.client.post(
            "/tactical/activate",
            json={"position": source},
            headers={"X-Actor-Id": flow.other},
        )
        assert activated.status_code == 403
        row = _row(flow, flow.me, HOLDER_CARD)
        assert row["playable"] is True and row["hold_seq"] is None

        # The holder's own first ship move closes the window; only HOLD is left.
        flow.move(source, target, {"carrier": 1})
        row = _row(flow, flow.me, HOLDER_CARD)
        assert row["hold_seq"] is not None


def test_assignment_window_waits_for_the_holder(registry: StaticDataRegistry) -> None:
    """holder-gated (assignment): only the assigner acts; the rival's assign is refused."""
    with Flow(registry, "sol", "letnev") as flow:
        flow.space_combat({"cruiser": 2}, {"carrier": 2})
        flow.decline_all()
        flow.fight(stop=lambda: flow.battle().get("step") == "ASSIGN")
        flow.pass_reactions()  # T-0312: the after-the-roll pause (54.10) elapses first
        battle = flow.battle()
        assigning = battle.get("assigning")
        holder = flow.other if assigning == "letnev" else flow.me
        rival = flow.me if holder == flow.other else flow.other
        flow.player(
            lambda p: p["private"].__setitem__("action_cards", [ASSIGN_CARD]), holder
        )

        row = _row(flow, holder, ASSIGN_CARD)
        assert row["playable"] is True and row["hold_seq"] is None

        # The rival's assign is refused by the assignment queue, not by turn order.
        faction = flow.state()["players"][rival]["faction"]
        refused = flow.client.post(
            "/tactical/battle/assign",
            json={
                "faction": faction,
                "sustain": [],
                "destroy": [],
                "destroyDamaged": [],
            },
            headers={"X-Actor-Id": rival},
        )
        assert refused.status_code == 422
        assert "turn to assign hits" in refused.json()["detail"]

        flow.assign_auto()  # the holder assigns; the window closes
        row = _row(flow, holder, ASSIGN_CARD)
        assert row["hold_seq"] is not None


def test_window_for_the_rival_closes_and_rewind_offers_it(
    registry: StaticDataRegistry,
) -> None:
    """rewind: the rival's first move closes the window; HOLD offers the previous step."""
    with Flow(registry, "sol", "letnev") as flow:
        flow.player(
            lambda p: p["private"].__setitem__("action_cards", [REWIND_CARD]), flow.other
        )
        source, target = flow.plain_pair()

        def token(s: Json) -> None:
            s["systems"][target]["command_tokens"] = [flow.other]

        flow.edit(token)
        flow.space(source, flow.me, {"carrier": 1})
        flow.activate(target)

        row = _row(flow, flow.other, REWIND_CARD)
        assert row["playable"] is True and row["hold_seq"] is None

        flow.move(source, target, {"carrier": 1})  # the rival's fastest legal next move

        row = _row(flow, flow.other, REWIND_CARD)
        assert row["playable"] is True and row["hold_seq"] is not None  # only HOLD is left
        body = _hold_steps(flow, flow.other)
        step = next(
            step
            for step in body["steps"]
            if any(card["card_id"] == REWIND_CARD for card in step["cards"])
        )
        assert step["stepsBack"] == 1


def test_agenda_start_card_waits_for_the_start_pause(registry: StaticDataRegistry) -> None:
    """waits (pause, 54.10): the start of the agenda phase pauses; the reveal is refused."""
    with Flow(registry, "sol", "letnev") as flow:
        flow.post("/god-mode/patch", {"custodians_removed": True})
        speaker = flow.state()["speaker_id"]
        holder = flow.me if flow.me != speaker else flow.other
        # The pause opens on the step that ENTERS the agenda phase, so the card is dealt first.
        _give(flow, holder, AGENDA_START_CARD)
        # The return-strategy-cards pauses come first (every player drew a card in step 3); the
        # harness lets them elapse and waits for the agenda-start pause of this card.
        _finish_status_steps(flow, stop_at="phase/start")
        state = flow.state()
        assert state["phase"] == "AGENDA"
        pause = state["reaction_pause"]
        assert pause is not None and (pause["event"], pause["moment"]) == ("phase", "start")

        row = _row(flow, holder, AGENDA_START_CARD)
        assert row["playable"] is True and row["hold_seq"] is None

        # The speaker's fastest legal move (the first reveal) is refused by the pause.
        refused = flow.client.post("/agenda/reveal", json={"player_id": speaker})
        assert refused.status_code == 422
        assert "Players may react now" in refused.json()["detail"]

        # The card's effect lands while the pause is open: the target's cultural planets exhaust.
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
        _play(flow, holder, AGENDA_START_CARD, {"player": flow.other})
        # T-0316: queued privately in the pause (54.17) - nothing has happened yet.
        queued_state = flow.state()
        assert planet not in queued_state["players"][flow.other]["exhausted_planets"]
        assert AGENDA_START_CARD in queued_state["players"][holder]["private"]["action_cards"]

        if flow.state().get("reaction_pause") is not None:
            flow.release_pause()  # pause elapses; queued card resolves (a hold may follow)
        flow.finish_hold()  # nobody Sabotages it: the effect lands
        assert planet in flow.state()["players"][flow.other]["exhausted_planets"]
        if flow.state().get("reaction_pause") is not None:
            flow.release_pause()  # a fresh pause may have opened after the resolution
        revealed = flow.client.post("/agenda/reveal", json={"player_id": speaker})
        assert revealed.status_code == 200, revealed.text
        assert revealed.json()["state"]["agenda"]["agenda_id"] is not None


def test_strategy_start_card_waits_for_the_start_pause(registry: StaticDataRegistry) -> None:
    """waits (pause, 54.10, T-0324): the strategy phase starts with a pause; the pick waits."""
    with Flow(registry, "sol", "letnev") as flow:
        speaker = flow.state()["speaker_id"]
        holder = flow.me if flow.me != speaker else flow.other
        # The pause opens on the step that ENTERS the strategy phase, so the card is dealt first.
        _give(flow, holder, STRATEGY_START_CARD)
        # The return-strategy-cards pauses come first; the harness lets them elapse and waits
        # for the strategy-start pause of this card.
        _finish_status_steps(flow, stop_at="phase/start")
        state = flow.state()
        assert state["phase"] == "STRATEGY"
        pause = state["reaction_pause"]
        assert pause is not None and (pause["event"], pause["moment"]) == ("phase", "start")

        row = _row(flow, holder, STRATEGY_START_CARD)
        assert row["playable"] is True and row["hold_seq"] is None

        # The speaker's fastest legal move (the first strategy pick) is refused by the pause.
        refused = flow.client.post(
            "/strategy/pick", json={"player_id": speaker, "initiative": 1}
        )
        assert refused.status_code == 422, refused.text
        assert "Players may react now" in refused.json()["detail"]
        assert flow.state()["players"][speaker]["strategy_cards"] == []

        # The card's effect lands while the pause is open (queued privately, 54.17).
        _play(flow, holder, STRATEGY_START_CARD, {"tg_1": 2, "tg_2": 2, "tg_3": 1})
        for _ in range(4):  # pause elapses -> queued card resolves (a hold may follow)
            if flow.state().get("held_play") is not None:
                flow.finish_hold()
            elif flow.state().get("reaction_pause") is not None:
                flow.pass_reactions()
            else:
                break
        state = flow.state()
        assert STRATEGY_START_CARD not in state["players"][holder]["private"]["action_cards"]
        placed = state["strategy_card_tg"]
        assert (placed.get("1"), placed.get("2"), placed.get("3")) == (2, 2, 1)

        picked = flow.client.post(
            "/strategy/pick", json={"player_id": speaker, "initiative": 1}
        )
        assert picked.status_code == 200, picked.text
        assert 1 in flow.state()["players"][speaker]["strategy_cards"]


def test_status_return_card_waits_for_the_return_pause(registry: StaticDataRegistry) -> None:
    """waits (pause, 54.10): the last status step pauses; the round changes only afterwards."""
    with Flow(registry, "sol", "letnev") as flow:
        # Dealt BEFORE the return pause opens (attempt 3/blocker 1): a holder dealt the card
        # only after the open was engine-auto-passed and may no longer queue a play.
        _give(flow, flow.me, RETURN_CARD)
        _give(flow, flow.other, RETURN_CARD)
        _finish_status_steps(flow, stop_at="strategy.cards_returned/when")
        state = flow.state()
        # T-0307: the automatic advance waits for the pause instead of closing the round.
        assert state["phase"] == "STATUS"
        pause = state["reaction_pause"]
        assert pause is not None and pause["event"] == "strategy.cards_returned"
        holder = pause["subject"]

        row = _row(flow, holder, RETURN_CARD)
        assert row["playable"] is True and row["hold_seq"] is None

        _play(flow, holder, RETURN_CARD)
        state = flow.state()
        # Attempt 3/blocker 1: the sole eligible answer quick-closes the pause, so the
        # queued stability resolved (hold finished by ``_play``) in that same settle.
        assert "action_cards:stability" in _effects(state)
        assert state["phase"] == "STATUS"  # still waiting: the re-opened pause is open

        kept = sorted(state["players"][holder]["strategy_cards"])
        assert kept
        flow.pass_reactions()  # the remaining pause(s) and the next phase start elapse

        state = flow.state()
        assert state["phase"] == "STRATEGY" and state["round_number"] == 2
        assert sorted(state["players"][holder]["strategy_cards"]) == kept
