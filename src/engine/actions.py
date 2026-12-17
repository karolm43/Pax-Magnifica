"""Katalog akcji gracza dla bota (RULES.md 65.1, plan: ``docs/bot/PLAN.md`` B1).

``Action`` = jedna decyzja gracza jako dane (Pydantic, rozróżniane polem ``kind``), a
``apply_action`` stosuje ją przez DOKŁADNIE te funkcje ``core/`` (i tę samą kontrolę aktora
``core/actor``), które wołają routery ``api/``. Test zgodności (``tests/engine``) pilnuje, że
akcja z katalogu i to samo żądanie HTTP dają identyczny stan.

Zakres B1: decyzje, bez których gra z botem by stanęła (setup, wybór i zagranie karty strategii
z krokami primary, secondary, pas / koniec tury, okna, oferty, przypisanie trafień, status,
agenda, ogłoszenia mówcy, limit ręki, okno hold-play). B5 (``actions_tactical``): aktywacja,
ruch, produkcja, walka, Space Cannon, inwazja, eksploracja, pojemność, karty akcji.

Warstwa nie importuje ``api/``. Nielegalna akcja = ``ValueError`` (HTTP 422) albo
``ActorError`` (HTTP 403) z ``core/``.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field, TypeAdapter

from src.core import actor as actor_rules
from src.core import (
    agenda_phase,
    battle,
    card_hold,
    cooperative,
    faction_components,
    fleet_pool,
    game_setup,
    hand_limit,
    law_tokens,
    objective_events,
    offers,
    phase_flow,
    production,
    queued_plays,
    reaction_pause,
    reaction_prefs,
    settle_labels,
    status_phase,
    step_settle,
    strategic_action,
    strategy_phase,
    tactical,
    turn_flow,
)
from src.core.game_state import GameState
from src.core.objective_payment import ObjectivePayment
from src.core.registry import StaticDataRegistry
from src.engine import actions_components as cmp
from src.engine import actions_social as soc
from src.engine import actions_tactical as tac
from src.engine.action_base import (
    ActionBase,
    Apply,
    Guard,
)
from src.engine.action_base import EngineContext as EngineContext
from src.engine.action_base import claimed as _claimed
from src.engine.action_base import entitled as _entitled

_Base = ActionBase


# --- Setup startowy (RULES.md 45) ------------------------------------------------------------


class SetupSecret(_Base):
    kind: Literal["setup_secret"] = "setup_secret"
    objective_id: str


class SetupHome(_Base):
    kind: Literal["setup_home"] = "setup_home"
    placement: dict[str, dict[str, int]] = Field(default_factory=dict)
    starting_tech: list[str] | None = None


# --- Karty strategii (RULES.md 13, 30) -------------------------------------------------------


class StrategyPick(_Base):
    kind: Literal["strategy_pick"] = "strategy_pick"
    initiative: int
    recipient: str | None = None


class StrategyPlay(_Base):
    kind: Literal["strategy_play"] = "strategy_play"
    initiative: int


class StrategyPrimaryStep(_Base):
    kind: Literal["strategy_primary_step"] = "strategy_primary_step"
    payload: dict[str, Any] = Field(default_factory=dict)


class StrategySecondary(_Base):
    kind: Literal["strategy_secondary"] = "strategy_secondary"
    execute: bool = False
    payload: dict[str, Any] = Field(default_factory=dict)


# --- Tura i ogłoszenia mówcy (RULES.md 31) ---------------------------------------------------


class TurnPass(_Base):
    kind: Literal["turn_pass"] = "turn_pass"


class TurnEnd(_Base):
    kind: Literal["turn_end"] = "turn_end"


class TacticalEnd(_Base):
    kind: Literal["tactical_end"] = "tactical_end"


class ProductionSkip(_Base):
    """„Finish production”: koniec/rezygnacja z produkcji z karty (Construction, Warfare TE)."""

    kind: Literal["production_skip"] = "production_skip"


class PhaseStep(_Base):
    kind: Literal["phase_step"] = "phase_step"


class PhaseNext(_Base):
    kind: Literal["phase_next"] = "phase_next"


class RoundNext(_Base):
    kind: Literal["round_next"] = "round_next"


# --- Okna czasowe, oferty, hold-play (RULES.md 29, 54, 56) -----------------------------------


class OfferAccept(_Base):
    kind: Literal["offer_accept"] = "offer_accept"
    offer_id: str
    params: dict[str, Any] = Field(default_factory=dict)


class OfferDecline(_Base):
    kind: Literal["offer_decline"] = "offer_decline"
    offer_id: str


class HeldPass(_Base):
    kind: Literal["held_pass"] = "held_pass"


class HeldRelease(_Base):
    """Zamknięcie okna hold-play po jego stałym czasie (zegar serwera, RULES.md 54.11)."""

    kind: Literal["held_release"] = "held_release"


class ReactionPauseRelease(_Base):
    """Zamknięcie pauzy ochronnej po jej stałym czasie (RULES.md 54.10-54.11)."""

    kind: Literal["reaction_pause_release"] = "reaction_pause_release"


class DiscardExcess(_Base):
    kind: Literal["discard_excess"] = "discard_excess"
    card_id: str


# --- Walka (RULES.md 39) ---------------------------------------------------------------------


class BattleAssign(_Base):
    kind: Literal["battle_assign"] = "battle_assign"
    sustain: dict[str, int] = Field(default_factory=dict)
    destroy: dict[str, int] = Field(default_factory=dict)
    destroy_damaged: dict[str, int] = Field(default_factory=dict)


class FleetPoolResolve(_Base):
    """Okno FLEET_POOL: statki ponad pulę floty wracają do rezerwy (RULES.md 42)."""

    kind: Literal["fleet_pool_resolve"] = "fleet_pool_resolve"
    remove: dict[str, int] = Field(default_factory=dict)


# --- Faza statusu (RULES.md 32) --------------------------------------------------------------


class StatusFinishScoring(_Base):
    kind: Literal["status_finish_scoring"] = "status_finish_scoring"


class StatusRedistribute(_Base):
    kind: Literal["status_redistribute"] = "status_redistribute"
    tactical: int
    fleet: int
    strategic: int


class StatusScore(_Base):
    """Status phase step 1: score a public / secret / foreign secret (``plot``) objective.

    ``payment=None`` lets the engine pick the cost of "Spend..." objectives (``auto_payment``)."""

    kind: Literal["status_score"] = "status_score"
    objective_kind: Literal["public", "secret", "plot"]
    objective_id: str
    payment: ObjectivePayment | None = None


class ObjectiveClaim(_Base):
    """Score an action/agenda-phase objective whose condition was met (RULES.md 41.5)."""

    kind: Literal["objective_claim"] = "objective_claim"
    objective_id: str


# --- Faza agendy (RULES.md 51) ---------------------------------------------------------------


class AgendaReveal(_Base):
    kind: Literal["agenda_reveal"] = "agenda_reveal"


class AgendaVote(_Base):
    kind: Literal["agenda_vote"] = "agenda_vote"
    outcome: str
    planets: list[str]
    use_predictive: bool = False
    trade_goods: int = 0  # Executive Order: trade goods spent as votes (RULES.md 62.25)


class AgendaAbstain(_Base):
    kind: Literal["agenda_abstain"] = "agenda_abstain"


class AgendaDecide(_Base):
    kind: Literal["agenda_decide"] = "agenda_decide"
    outcome: str


class AgendaConfirm(_Base):
    kind: Literal["agenda_confirm"] = "agenda_confirm"


class AgendaRider(_Base):
    """R_agenda_phase notes/9: a player with 2+ successful riders picks which resolves next."""

    kind: Literal["agenda_rider"] = "agenda_rider"
    card: str


class AgendaDiscard(_Base):
    kind: Literal["agenda_discard"] = "agenda_discard"


class AgendaContinue(_Base):
    kind: Literal["agenda_continue"] = "agenda_continue"


class LawTokenSpend(_Base):
    """PAX Absol law spend (T-0125): discard a control token / pay Nexus' influence."""

    kind: Literal["law_token_spend"] = "law_token_spend"
    law: str
    planets: tuple[str, ...] = ()
    trade_goods: int = 0


Action = Annotated[
    SetupSecret
    | SetupHome
    | StrategyPick
    | StrategyPlay
    | StrategyPrimaryStep
    | StrategySecondary
    | TurnPass
    | TurnEnd
    | TacticalEnd
    | ProductionSkip
    | PhaseStep
    | PhaseNext
    | RoundNext
    | OfferAccept
    | OfferDecline
    | HeldPass
    | HeldRelease
    | ReactionPauseRelease
    | DiscardExcess
    | BattleAssign
    | FleetPoolResolve
    | StatusFinishScoring
    | StatusRedistribute
    | StatusScore
    | ObjectiveClaim
    | AgendaReveal
    | AgendaVote
    | AgendaAbstain
    | AgendaDecide
    | AgendaConfirm
    | AgendaRider
    | AgendaDiscard
    | AgendaContinue
    | LawTokenSpend
    | tac.TacticalAction
    | cmp.RelicPlay
    | cmp.RelicUse
    | cmp.RelicForge
    | cmp.FrontierCardPlay
    | cmp.FactionComponentPlay
    | cmp.PromissoryPlay
    | cmp.TechnologyAbility
    | cmp.ComponentAction
    | cmp.StationConvert
    | cmp.ExpeditionPerform
    | cmp.ThundersEdgePlace
    | cmp.FractureIngress
    | cmp.CaptureReturnOwn
    | cmp.AfbExtraDice
    | cmp.RelicReroll
    | cmp.RelicAdjust
    | soc.TableOpen
    | soc.TableSide
    | soc.TableReady
    | soc.TableClose
    | soc.DebtGive
    | soc.DebtReturn
    | soc.BoostRequest
    | soc.BoostWithdraw
    | soc.ReactionPausePass
    | soc.EpilogueVote,
    Field(discriminator="kind"),
]
"""Dowolna akcja z katalogu (serializowalna: przechodzi do procesu roboczego i z powrotem)."""

ACTION_ADAPTER: TypeAdapter[Action] = TypeAdapter(Action)


# --- Zastosowanie: te same funkcje core/ i ta sama kontrola aktora co routery ------------------

def _apply_battle_assign(state: GameState, ctx: EngineContext, a: BattleAssign) -> GameState:
    return battle.assign_combat_hits(
        state, ctx.grid, ctx.registry, a.player_id,
        sustain=dict(a.sustain), destroy=dict(a.destroy),
        destroy_damaged=dict(a.destroy_damaged),
    )


_HANDLERS: dict[str, tuple[Guard | None, Apply]] = {
    **tac.HANDLERS,
    **cmp.HANDLERS,
    **soc.HANDLERS,
    "setup_secret": (
        _claimed("Choose secret objective"),
        lambda s, c, a: game_setup.choose_secret(s, a.player_id, a.objective_id),
    ),
    "setup_home": (
        _claimed("Set up home"),
        lambda s, c, a: game_setup.set_home_setup(
            s, a.player_id, a.placement, a.starting_tech, registry=c.registry
        ),
    ),
    "strategy_pick": (
        _claimed("Pick strategy card"),
        lambda s, c, a: strategy_phase.pick_strategy_card(
            s, c.registry, a.player_id, a.initiative, recipient=a.recipient
        ),
    ),
    "strategy_play": (
        _claimed("Play strategy card"),
        lambda s, c, a: strategic_action.play_strategy_card(
            s, c.registry, a.player_id, a.initiative, grid=c.grid
        ),
    ),
    "strategy_primary_step": (
        _claimed("Primary ability"),
        lambda s, c, a: strategic_action.submit_primary_step(
            s, c.registry, a.player_id, dict(a.payload), grid=c.grid
        ),
    ),
    "strategy_secondary": (
        _claimed("Secondary ability"),
        lambda s, c, a: strategic_action.resolve_secondary(
            s, c.registry, a.player_id, execute=a.execute, payload=dict(a.payload), grid=c.grid
        ),
    ),
    "turn_pass": (
        _entitled(actor_rules.turn_player, "Turn"),
        lambda s, c, a: turn_flow.pass_turn(s, a.player_id),
    ),
    "turn_end": (
        _entitled(actor_rules.turn_player, "Turn"),
        lambda s, c, a: turn_flow.end_turn(s, a.player_id, registry=c.registry),
    ),
    "tactical_end": (
        _entitled(actor_rules.turn_player, "End tactical action"),
        lambda s, c, a: tactical.end_action(s, c.registry),
    ),
    "production_skip": (
        _entitled(actor_rules.production_grantee, "Skip production"),
        lambda s, c, a: strategic_action.after_standalone_production(
            production.skip_grant(s)
        ),
    ),
    "phase_step": (
        _entitled(actor_rules.turn_player, "Turn"),
        lambda s, c, a: turn_flow.advance_active_player(s, a.player_id, mark_passed=True),
    ),
    "phase_next": (
        _entitled(actor_rules.speaker, "Next phase"),
        lambda s, c, a: phase_flow.announce_next_phase(s, c.registry, a.player_id),
    ),
    "round_next": (
        _entitled(actor_rules.speaker, "New round"),
        lambda s, c, a: phase_flow.announce_next_round(s, c.registry),
    ),
    # Oferty, hold-play i limit ręki: router tylko uzgadnia aktora z treścią (merge_claimed),
    # tożsamość decydenta waliduje core.
    "offer_accept": (
        None,
        lambda s, c, a: offers.accept(
            s, c.grid, c.registry, a.player_id, a.offer_id, dict(a.params)
        ),
    ),
    "offer_decline": (
        None,
        lambda s, c, a: offers.decline(s, c.grid, c.registry, a.player_id, a.offer_id),
    ),
    "held_pass": (None, lambda s, c, a: card_hold.pass_hold(s, c.registry, a.player_id)),
    "held_release": (
        None, lambda s, c, a: card_hold.release(s, c.registry, a.player_id, now=c.now)
    ),
    "reaction_pause_release": (None, lambda s, c, a: reaction_pause.release(s, c.now)),
    "discard_excess": (
        None,
        lambda s, c, a: hand_limit.discard_excess(s, a.player_id, a.card_id),
    ),
    "battle_assign": (_claimed("Assign hits"), _apply_battle_assign),
    "fleet_pool_resolve": (
        _claimed("Resolve fleet pool"),
        lambda s, c, a: fleet_pool.resolve_fleet_pool(
            s, c.registry, a.player_id, dict(a.remove)
        ),
    ),
    "status_finish_scoring": (
        _claimed("Finish scoring"),
        lambda s, c, a: status_phase.finish_scoring(s, c.registry, a.player_id),
    ),
    "status_redistribute": (
        _claimed("Redistribute tokens"),
        lambda s, c, a: status_phase.redistribute(
            s, c.registry, a.player_id, a.tactical, a.fleet, a.strategic
        ),
    ),
    "status_score": (
        _claimed("Score objective"),
        lambda s, c, a: status_phase.score_objective(
            s, c.registry, c.grid, a.player_id, a.objective_kind, a.objective_id, a.payment
        ),
    ),
    "objective_claim": (
        _claimed("Score objective"),
        lambda s, c, a: objective_events.claim(s, c.registry, a.player_id, a.objective_id),
    ),
    "agenda_reveal": (
        _claimed("Reveal agenda"),
        lambda s, c, a: agenda_phase.reveal_agenda(s, c.registry, a.player_id),
    ),
    "agenda_vote": (
        _claimed("Vote"),
        lambda s, c, a: agenda_phase.cast_vote(
            s, c.registry, a.player_id, a.outcome, list(a.planets),
            use_predictive=a.use_predictive, trade_goods=a.trade_goods,
        ),
    ),
    "agenda_abstain": (
        _claimed("Abstain"),
        lambda s, c, a: agenda_phase.abstain(s, c.registry, a.player_id),
    ),
    "agenda_decide": (
        _claimed("Decide outcome"),
        lambda s, c, a: agenda_phase.decide_tie(s, c.registry, a.player_id, a.outcome),
    ),
    "agenda_confirm": (
        _claimed("Confirm outcome"),
        lambda s, c, a: agenda_phase.confirm_outcome(s, c.registry, a.player_id),
    ),
    "agenda_rider": (
        _claimed("Choose rider order"),
        lambda s, c, a: agenda_phase.choose_rider(s, c.registry, a.player_id, a.card),
    ),
    "agenda_discard": (
        _claimed("Discard agenda"),
        lambda s, c, a: agenda_phase.discard_unresolvable(s, c.registry, a.player_id),
    ),
    "agenda_continue": (
        _claimed("Continue agenda"),
        lambda s, c, a: agenda_phase.continue_agenda(s, c.registry, a.player_id),
    ),
    "law_token_spend": (
        _claimed("Spend a law token"),
        lambda s, c, a: law_tokens.spend_law(
            s, a.player_id, a.law,
            {"planets": list(a.planets), "trade_goods": a.trade_goods},
        ),
    ),
}

ACTION_KINDS: frozenset[str] = frozenset(_HANDLERS)
"""Wszystkie rodzaje akcji katalogu (strażnik: każdy ma test zgodności z HTTP)."""


def apply_action(state: GameState, ctx: EngineContext, action: Action) -> GameState:
    """Stosuje akcję gracza ``action.player_id`` do PEŁNEGO stanu gry i zwraca nowy stan.

    Aktor = ``action.player_id`` (bot gra jako swój gracz). Stan wejściowy nie jest mutowany
    (funkcje ``core/`` pracują na klonie).

    Raises:
        ActorError: Gracz nie jest uprawniony do tej akcji teraz (HTTP 403).
        ValueError: Akcja łamie reguły (HTTP 422).
    """
    guard, handler = _HANDLERS[action.kind]
    if guard is not None:
        guard(state, action.player_id)
    return handler(state, ctx, action)


# Kinds that are the client's clock, not a player action: the HTTP middleware records no
# presence for them either (``src/api/app.py`` excludes ``/reaction-pause/release`` and
# ``/action-card/held/release``), so the engine path must not record presence for them.
_CLOCK_KINDS = frozenset({"reaction_pause_release", "held_release"})


def step_label(
    action: Action,
    *,
    before: GameState | None = None,
    after: GameState | None = None,
    registry: StaticDataRegistry | None = None,
) -> str:
    """Etykieta kroku jak w historii serwera (prefiks decyduje o zwolnieniach z limitów).

    Every kind whose HTTP route commits under a shared keep/commit label builds it with
    ``core.settle_labels`` (a queued play commits under the player's pass label, a table move
    under the transaction/table label, ...). ``cooperative.prune`` keeps boosts by label prefix,
    so the engine must settle under the same label the server commits (T-0577).
    """
    if isinstance(action, SetupHome):
        return settle_labels.setup_home(action.player_id)
    if action.kind.startswith("setup_"):
        return f"setup:bot:{action.kind}"  # setup jest zwolniony z limitów, jak w routerach
    if isinstance(action, tac.ActionCardPlay):
        if before is None or after is None:
            raise ValueError("ActionCardPlay label needs before and after states.")
        if queued_plays.queue_outcome(
            before, after, action.player_id, queued_plays.ACTION_CARD, action.card_id
        ):
            return settle_labels.reaction_pause_pass(action.player_id)
        return settle_labels.action_card_play(
            action.card_id, held=after.held_play is not None
        )
    if isinstance(action, cmp.FactionComponentPlay):
        if before is None or after is None or registry is None:
            raise ValueError("FactionComponentPlay label needs states and registry.")
        queued = faction_components.would_queue(
            before, registry, action.component_kind, action.component_id
        ) and queued_plays.queue_outcome(
            before, after, action.player_id, queued_plays.COMPONENT,
            faction_components.component_id(action.component_kind, action.component_id),
        )
        if queued:
            return settle_labels.reaction_pause_pass(action.player_id)
        return settle_labels.component_use(
            action.component_kind, action.component_id, action.player_id
        )
    if isinstance(action, cmp.PromissoryPlay):
        if before is None or after is None:
            raise ValueError("PromissoryPlay label needs before and after states.")
        if queued_plays.queue_outcome(
            before, after, action.player_id, queued_plays.PROMISSORY, action.note_id
        ):
            return settle_labels.reaction_pause_pass(action.player_id)
        return settle_labels.promissory_play(action.player_id, action.note_id)
    if isinstance(action, soc.ReactionPausePass):
        return settle_labels.reaction_pause_pass(action.player_id)
    if isinstance(action, soc.BoostRequest):
        paid = action.trade_goods + action.commodities + action.debt_tokens
        return settle_labels.boost_request(action.player_id, action.boost_id, paid)
    if isinstance(action, soc.BoostWithdraw):
        return settle_labels.boost_withdraw(action.player_id)
    if isinstance(action, (soc.TableOpen, soc.TableSide, soc.TableReady, soc.TableClose)):
        if before is None or after is None:
            raise ValueError("Transaction table label needs before and after states.")
        if isinstance(action, soc.TableOpen):
            table_what = "opened"
        elif isinstance(action, soc.TableSide):
            table_what = "side"
        elif isinstance(action, soc.TableReady):
            table_what = "ready" if action.ready else "unready"
        else:
            table_what = "closed"
        return settle_labels.transaction_table_commit(
            before, after, action.player_id, action.partner_id, table_what
        )
    if isinstance(action, soc.DebtGive):
        return settle_labels.debt_give(action.player_id, action.holder_id)
    if isinstance(action, soc.DebtReturn):
        return settle_labels.debt_return(action.player_id, action.issuer_id)
    return f"bot:{action.kind}"


def apply_and_settle(state: GameState, ctx: EngineContext, action: Action) -> GameState:
    """``apply_action`` + rozliczenie po kroku (``core/step_settle``) — dokładnie jak commit.

    To jest pełny skutek ruchu, który zobaczy serwer: koniec gry, limity, pauza reakcji,
    odblokowania liderów, zegar. Symulacje bota używają TEJ funkcji, nie samego ``apply``.
    """
    before = _before_request(state, ctx, action)
    applied = apply_action(before, ctx, action)
    label = step_label(
        action, before=before, after=applied, registry=ctx.registry
    )
    after = step_settle.settle_step(
        applied, ctx.registry, ctx.now, label, before=before,
    )
    # „I'm back” (54.12 e): the HTTP middleware records presence AFTER the handler commits (a
    # successful action is "doing something in the UI"), so a window the action opened does not
    # leave the actor marked absent. The presence snapshot is settled like a step of its own
    # (``StateService.replace_state``), hence the second ``settle_step``.
    # Release routes are excluded in the middleware too (the clock is not a player action).
    if action.kind in _CLOCK_KINDS:
        return after
    present = reaction_prefs.with_presence(after, action.player_id)
    if present is after:
        return after
    return step_settle.settle_step(
        present, ctx.registry, ctx.now, reaction_prefs.PRESENCE_LABEL, before=after
    )


# Kinds whose HTTP route passes the hold-play gate (``api/app._held_allowed``: action-card/*).
_HELD_ALLOWED_KINDS = frozenset({"held_pass", "held_release", "discard_excess", "action_card_play"})


def _settled(after: GameState, before: GameState, ctx: EngineContext, label: str) -> GameState:
    return step_settle.settle_step(after, ctx.registry, ctx.now, label, before=before)


def _before_request(state: GameState, ctx: EngineContext, action: Action) -> GameState:
    """What the HTTP middleware commits before ANY player POST, in the same order (RULES.md 65.1).

    1. An expired reaction pause is released (54.10-54.11) - except by its own release route;
       unanswered boost requests lapse (54.15).
    2. An expired hold-play window resolves (53.6); while it is still open, only the action-card
       routes go through - any other action is rejected (HTTP 422).
    Each middleware commit is settled like a step of its own (``StateService.replace_state``).
    """
    if action.kind != "reaction_pause_release":
        pause = state.reaction_pause
        if pause is not None and reaction_pause.expired(pause, ctx.now):
            state = _settled(
                reaction_pause.release(state, ctx.now), state, ctx, "reaction-pause:release"
            )
        lapsed = cooperative.expire(state, ctx.now)
        if lapsed is not state:
            state = _settled(lapsed, state, ctx, "boost:expire")
    if action.kind not in _HELD_ALLOWED_KINDS and state.held_play is not None:
        # The rule lives in core (``card_hold``); only the kind -> route allowlist is here.
        state = _settled(
            card_hold.resolve_expired_or_block(state, ctx.registry, ctx.now),
            state, ctx, "action-card:held-release",
        )
    return state
