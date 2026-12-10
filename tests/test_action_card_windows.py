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
from src.core import rules_hooks, variants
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
SLIPS_CARD = "abs"  # "At the start of the agenda phase": the reveal draws the deck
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


def _hold_steps(flow: Flow, player_id: str) -> Json:
    body: Json = flow.client.get(
        "/hold/candidates", params={"player_id": player_id}
    ).json()
    return body


def _finish_status_steps(flow: Flow) -> None:
    """Score and redistribute; the last step ends the status phase by itself (T-0276)."""
    flow.to_status()
    state = flow.state()
    for player_id in state["seating_order"]:
        flow.post("/status/finish-scoring", {"player_id": player_id}, ok=False)
    state = flow.state()
    unassigned = (state.get("status") or {}).get("unassigned_cc", {})
    for player_id in state["seating_order"]:
        player = state["players"][player_id]
        flow.post(
            "/status/redistribute",
            {
                "player_id": player_id,
                "tactical": player["tactical_cc"] + int(unassigned.get(player_id, 0)),
                "fleet": player["fleet_cc"],
                "strategic": player["strategic_cc"],
            },
        )


def _agenda_phase(flow: Flow) -> Json:
    """Enter the agenda phase (needs the Custodians token off Mecatol Rex)."""
    flow.post("/god-mode/patch", {"custodians_removed": True})
    flow.to_status()
    flow.finish_status()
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
    klass, _closes, _block = audit._point_class(  # noqa: SLF001 - the audit's own contract
        ("turn", "start"), unknown, SELF, audit.PLAIN, "", False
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
        klass, _closes, _block = audit._point_class(  # noqa: SLF001
            point, rule, SELF, audit.PLAIN, "", False
        )
        assert klass == audit.WAITS, point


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
    # The Defense windows come from the helper of invasion_windows (decorator line 160).
    assert any("reactions_invasion.py:160" in where for where in rows["mjets1"].providers)
    assert any("reactions_invasion.py:160" in where for where in rows["scramble"].providers)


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
    assert rows[SLIPS_CARD].klass == audit.SLIPS
    assert rows[SLIPS_CARD].rewindable  # it IS rewindable in general - the deck change blocks it
    assert rows["stability"].klass == audit.SLIPS
    assert rows["stability"].rewindable  # rewindable in general - the phase change blocks it
    # The engine windows decide the per-card class (review of T-0255).
    assert rows["sh1"].klass == audit.WAITS  # the combat assignment queue asks the holder
    assert rows["courageous"].klass == audit.WAITS  # same queue, destroyed ship still assigning
    assert rows["crashlanding"].klass == audit.WAITS  # same queue
    assert rows["rout"].klass == audit.WAITS  # the announce-retreats queue starts with them
    assert rows["mjets1"].klass == audit.HOLDER_GATED  # Space Cannon target assigns the hits
    assert rows["blitz"].klass == audit.HOLDER_GATED  # the attacker's own next step
    assert rows["scramble"].klass == audit.REWIND  # any other player may force the reroll
    assert rows["emergency"].klass == audit.REWIND
    assert rows["emergency"].block == audit.ROLL
    assert rows["fire_team"].klass == audit.REWIND
    assert rows["fire_team"].block == audit.ROLL
    assert rows["bunker"].klass == audit.REWIND
    assert rows["bunker"].block == audit.ROLL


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


def test_agenda_start_card_slips_when_the_first_agenda_is_revealed(
    registry: StaticDataRegistry,
) -> None:
    """slips: the first agenda reveal draws the deck; no window and no rewind are left."""
    with Flow(registry, "sol", "letnev") as flow:
        state = _agenda_phase(flow)
        speaker = state["speaker_id"]
        holder = flow.me if flow.me != speaker else flow.other
        flow.player(
            lambda p: p["private"].__setitem__("action_cards", [SLIPS_CARD]), holder
        )

        row = _row(flow, holder, SLIPS_CARD)
        assert row["playable"] is True and row["hold_seq"] is None

        flow.post("/agenda/reveal", {"player_id": speaker})

        row = _row(flow, holder, SLIPS_CARD)
        assert row["playable"] is False and row["hold_seq"] is None
        body = _hold_steps(flow, holder)
        assert body["steps"] == []
        assert "deck" in (body["limitReason"] or "").casefold()


def test_status_return_card_slips_when_the_round_changes(
    registry: StaticDataRegistry,
) -> None:
    """slips: the status step returns the cards and starts the next round in one step."""
    with Flow(registry, "sol", "letnev") as flow:
        flow.player(
            lambda p: p["private"].__setitem__("action_cards", ["stability"]), flow.other
        )
        _finish_status_steps(flow)
        # T-0276: the last redistribute already closed the status phase and started the next
        # round, so the card has slipped by the time the helper returns.
        assert flow.state()["phase"] == "STRATEGY"
        row = _row(flow, flow.other, "stability")
        assert row["playable"] is False and row["hold_seq"] is None
        body = _hold_steps(flow, flow.other)
        assert body["steps"] == []
        assert "phase" in (body["limitReason"] or "").casefold()
