"""Move signatures for novelty search (RULES.md 65.8; T-0732).

A signature is pure data from what the bot may see: decision context (open timing window type,
else phase), the action kind and the id of the component the action names. Unit ids,
coordinates, counts and payment splits stay out.
"""

from __future__ import annotations

from typing import get_args

import pytest

from src.core.game_state import GameState, TimingWindow, WindowType
from src.core.objective_payment import ObjectivePayment
from src.engine import actions as act
from src.engine import actions_components as cmp
from src.engine import actions_tactical as tac
from src.engine.actions_tactical import CargoItem, ProduceItem
from src.engine.observation import Observation
from src.engine.signature import COMPONENT_ID_FIELDS, action_signature, decision_context

PLAYER = "p1"


def _observation(view: GameState | None = None) -> Observation:
    return Observation(player_id=PLAYER, view=view if view is not None else GameState())


def test_tactical_moves_with_different_units_share_a_signature() -> None:
    observation = _observation()
    first = tac.TacticalMove(
        player_id=PLAYER,
        from_position="101",
        ships={"carrier": 1},
        cargo=(CargoItem(base_type="infantry", count=1),),
    )
    second = tac.TacticalMove(
        player_id=PLAYER,
        from_position="202",
        ships={"dreadnought": 2, "fighter": 3},
    )

    assert action_signature(first, observation) == action_signature(second, observation)
    assert action_signature(first, observation) == "phase:STRATEGY|tactical_move"


def test_two_different_action_cards_do_not_share_a_signature() -> None:
    observation = _observation()
    first = tac.ActionCardPlay(player_id=PLAYER, card_id="reactor_meltdown")
    second = tac.ActionCardPlay(player_id=PLAYER, card_id="direct_hit")
    same_card_other_params = tac.ActionCardPlay(
        player_id=PLAYER, card_id="reactor_meltdown", params={"planet": "010"}
    )

    assert action_signature(first, observation) != action_signature(second, observation)
    assert action_signature(first, observation) == action_signature(
        same_card_other_params, observation
    )
    assert "card:reactor_meltdown" in action_signature(first, observation)


def test_coordinates_counts_and_payment_splits_are_not_part_of_the_signature() -> None:
    observation = _observation()
    activate_a = tac.TacticalActivate(player_id=PLAYER, position="101")
    activate_b = tac.TacticalActivate(player_id=PLAYER, position="302")
    produce_a = tac.TacticalProduce(
        player_id=PLAYER,
        orders=(ProduceItem(base_type="infantry", count=1, zone="101|0"),),
        spend_planets=("101",),
        spend_trade_goods=0,
    )
    produce_b = tac.TacticalProduce(
        player_id=PLAYER,
        orders=(ProduceItem(base_type="war_sun", count=3, zone="202|space"),),
        spend_planets=("202", "303"),
        spend_trade_goods=5,
    )
    score_a = act.StatusScore(
        player_id=PLAYER, objective_kind="public", objective_id="obj_one",
        payment=ObjectivePayment(planets=["101"], trade_goods=0),
    )
    score_b = act.StatusScore(
        player_id=PLAYER, objective_kind="public", objective_id="obj_one",
        payment=ObjectivePayment(planets=[], trade_goods=4),
    )

    assert action_signature(activate_a, observation) == action_signature(
        activate_b, observation
    )
    assert action_signature(produce_a, observation) == action_signature(produce_b, observation)
    assert action_signature(score_a, observation) == action_signature(score_b, observation)


@pytest.mark.parametrize(
    ("first", "second", "label"),
    [
        (
            cmp.RelicPlay(player_id=PLAYER, relic_id="shard_of_the_throne"),
            cmp.RelicPlay(player_id=PLAYER, relic_id="crown_of_thalnos"),
            "relic",
        ),
        (
            cmp.FactionComponentPlay(
                player_id=PLAYER, component_kind="leader", component_id="agent_sol"
            ),
            cmp.FactionComponentPlay(
                player_id=PLAYER, component_kind="leader", component_id="commander_sol"
            ),
            "component",
        ),
        (
            cmp.TechnologyAbility(player_id=PLAYER, tech_id="psychoarchaeology"),
            cmp.TechnologyAbility(player_id=PLAYER, tech_id="x_other_tech"),
            "tech",
        ),
        (
            cmp.PromissoryPlay(player_id=PLAYER, note_id="trade_agreement"),
            cmp.PromissoryPlay(player_id=PLAYER, note_id="military_support"),
            "promissory",
        ),
        (
            act.LawTokenSpend(player_id=PLAYER, law="absol_edict"),
            act.LawTokenSpend(player_id=PLAYER, law="other_law"),
            "law",
        ),
        (
            act.AgendaRider(player_id=PLAYER, card="rider_one"),
            act.AgendaRider(player_id=PLAYER, card="rider_two"),
            "card",
        ),
        (
            act.ObjectiveClaim(player_id=PLAYER, objective_id="obj_one"),
            act.ObjectiveClaim(player_id=PLAYER, objective_id="obj_two"),
            "objective",
        ),
    ],
)
def test_component_ids_separate_signatures(
    first: act.Action, second: act.Action, label: str
) -> None:
    observation = _observation()

    assert action_signature(first, observation) != action_signature(second, observation)
    assert f"|{label}:" in action_signature(first, observation)


def test_every_component_field_in_the_one_table_is_a_string_field_of_some_action() -> None:
    """The table names real string fields; a typo would silently never be read."""
    union = get_args(act.Action)[0]  # Action = Annotated[Union[...], Field(discriminator=...)]
    known_fields: set[str] = set()
    for action_cls in get_args(union):
        for name, info in getattr(action_cls, "model_fields", {}).items():
            if getattr(info, "annotation", None) is str:
                known_fields.add(name)

    assert set(COMPONENT_ID_FIELDS) <= known_fields


def test_pending_window_context_changes_the_signature() -> None:
    action = tac.ActionCardPlay(player_id=PLAYER, card_id="reactor_meltdown")
    phase_only = _observation()
    reaction = _observation(
        GameState(
            pending_window=TimingWindow(window_type=WindowType.REACTION, queue=[PLAYER])
        )
    )
    cannon = _observation(
        GameState(
            pending_window=TimingWindow(window_type=WindowType.SPACE_CANNON, queue=[PLAYER])
        )
    )

    assert decision_context(phase_only) == "phase:STRATEGY"
    assert decision_context(reaction) == "window:REACTION"
    assert action_signature(action, phase_only) != action_signature(action, reaction)
    assert action_signature(action, reaction) != action_signature(action, cannon)
    assert action_signature(action, reaction).startswith("window:REACTION|action_card_play")

