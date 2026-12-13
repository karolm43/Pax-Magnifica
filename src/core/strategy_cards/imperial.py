"""Imperial (inicjatywa 8, base) — RULES.md 30.10, R_imperial.

Primary: natychmiast zdobądź 1 cel publiczny, jeśli spełniasz jego wymagania (opcjonalnie;
trzeba kontrolować wszystkie planety w home system); potem, jeśli kontrolujesz Mecatol Rex,
zdobywasz 1 VP (obowiązkowo - nie można zamiast tego dobrać tajnego celu), w przeciwnym razie
dobierasz 1 tajny cel. Secondary (1 żeton ze strategy pool): dobierz 1 tajny cel.

Limit: po dobraniu tajnego celu gracz ma najwyżej 3 (ręka + zdobyte); nadmiar → zwraca
jeden NIEzdobyty tajny cel do talii i tasuje ją. Zwracany może być także świeżo dobrany
(``"drawn"``) - gracz decyduje, nie widząc go wcześniej, więc to osobna opcja.

PAX Affirmation of Divine Right "Against": the Mecatol Rex victory point is forbidden (hook
FORBID ``imperial.mecatol_vp``), so the primary draws the secret objective exactly as it does
without Mecatol Rex; only the point is blocked (absol-faq, R51 §51.11).
"""

from __future__ import annotations

from typing import Any

from src.core import objective_progress, objectives, rules_hooks, triggers
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState
from src.core.map_string import is_mecatol_system
from src.core.objective_payment import ObjectivePayment, spend_spec
from src.core.secret_objectives import draw as draw_secret
from src.core.secret_objectives import over_limit_after_draw
from src.core.strategy_cards.base import CardContext, CardSpec, Draft

INITIATIVE = 8


def controls_mecatol(state: GameState, player_id: str) -> bool:
    """Czy gracz kontroluje planetę w systemie Mecatol Rex."""
    for system in state.systems.values():
        if is_mecatol_system(system.system_id):
            return player_id in system.planet_owners.values()
    return False


def _give_back(payload: dict[str, Any]) -> str | None:
    value = payload.get("return")
    if value is not None and not isinstance(value, str):
        raise ValueError("'return' must be a secret objective id or 'drawn'.")
    return value


def _mecatol_point_blocked(state: GameState, player_id: str) -> bool:
    """Does a law block the Mecatol Rex victory point (PAX Affirmation of Divine Right)?"""
    return bool(rules_hooks.forbidden(rules_hooks.POINT_IMPERIAL_MECATOL_VP, state, player_id))


def _on_step(
    state: GameState,
    ctx: CardContext,
    owner_id: str,
    step: str,
    draft: Draft,
    payload: dict[str, Any],
) -> None:
    """Jedyny krok „score_and_draw": cel publiczny (opcjonalnie) + VP albo tajny cel.

    Efekty stosujemy od razu na klonie stanu (kroku nie da się przerwać w połowie: błąd
    odrzuca cały klon). Zachowuje kolejność z karty: najpierw cel publiczny, potem VP/tajny.
    A blocked Mecatol Rex point still draws the secret objective (``give_back`` then counts).
    ``relic`` (PAX Minister of Antiquities) replaces the public score with a relic draw.
    """
    if step != "score_and_draw":
        raise ValueError(f"Unknown Imperial step: {step}")
    objective = payload.get("objective")
    give_back = _give_back(payload)
    relic = bool(payload.get("relic"))
    if objective is not None and not isinstance(objective, str):
        raise ValueError("'objective' must be an objective id or null.")
    if relic and objective is not None:
        raise ValueError("Choose either a public objective or a relic, not both.")
    mec = controls_mecatol(state, owner_id)
    blocked = mec and _mecatol_point_blocked(state, owner_id)
    if mec and not blocked and give_back is not None:
        raise ValueError("You control Mecatol Rex - you gain a victory point, nothing to return.")

    if relic:
        from src.core import status_phase  # local: status_phase -> strategy_phase -> this card

        status_phase.draw_relic_instead(state, ctx.registry, owner_id)
        draft["gained"] = "relic"
    elif objective is not None:
        raw_payment = payload.get("payment")
        scored = objectives.score_public(
            state, ctx.registry, ctx.require_grid(), owner_id, objective, ignore_phase=True,
            payment=(
                ObjectivePayment.model_validate(raw_payment) if raw_payment is not None else None
            ),
        )
        _adopt(state, scored)
        draft["scored"] = objective
    if mec:
        if not blocked:
            objectives.award_points(state, owner_id, 1, source=objectives.SOURCE_IMPERIAL)
            draft["gained"] = "victory_point"
            # ``open_window=False``: this runs inside ``on_step``, and ``_finish_primary``
            # opens the Favour offer's REACTION window before the secondary window
            # (custodia-vigilia/8) - opening one here collided with STRATEGY_SECONDARY.
            triggers.fire(
                state, GameEvent.IMPERIAL_VICTORY_POINT, Moment.AFTER, subject=owner_id,
                ctx={"player": owner_id}, open_window=False,
            )
        else:
            # PAX Affirmation of Divine Right "Against": the Mecatol Rex point is blocked, but the
            # primary still draws the secret objective (absol-faq; R51 §51.11).
            draw_secret(state, owner_id, give_back)
            draft["gained"] = "blocked"
    else:
        draw_secret(state, owner_id, give_back)
        if not relic:
            draft["gained"] = "secret_objective"


def _adopt(dst: GameState, src: GameState) -> None:
    """Przenosi zawartość ``src`` do ``dst`` w miejscu (efekt zwrócony jako nowy stan)."""
    for name in type(dst).model_fields:
        if name == "pending_strategy":
            continue  # szkic kroku jest współdzielony z wywołującym - nie podmieniamy
        setattr(dst, name, getattr(src, name))


def _secondary(
    state: GameState, _ctx: CardContext, player_id: str, payload: dict[str, Any]
) -> None:
    draw_secret(state, player_id, _give_back(payload))


def _options(
    state: GameState,
    ctx: CardContext,
    player_id: str,
    step: str | None,
    _draft: Draft,
) -> dict[str, Any]:
    player = state.players[player_id]
    mec = step is not None and controls_mecatol(state, player_id)
    blocked = mec and _mecatol_point_blocked(state, player_id)
    result: dict[str, Any] = {
        # The primary draws a secret objective whenever the Mecatol Rex point is not gained -
        # also when a law blocks that point (PAX Affirmation of Divine Right "Against").
        "will_draw": not mec or blocked,
        "over_limit": over_limit_after_draw(state, player_id),
        "unscored": list(player.private.secret_objectives),
        "secret_deck": len(state.decks.secret_objective_deck),
        "needs_input": over_limit_after_draw(state, player_id),
    }
    if step is not None:
        from src.core import status_phase  # local: status_phase -> strategy_phase -> this card

        result["mecatol"] = mec
        result["mecatolVPBlocked"] = blocked
        result["relic_instead"] = rules_hooks.permits(
            status_phase.SCORE_RELIC_INSTEAD, state, player_id
        )
        result["home_controlled"] = objectives.controls_home_planets(
            state, ctx.registry, player_id
        )
        result["objectives"] = (
            objectives.scoreable_public_objectives(
                state, ctx.registry, ctx.require_grid(), player_id, ignore_phase=True
            )
            if ctx.grid is not None
            else []
        )
        # Pełna lista odkrytych, niezdobytych celów z postępem - ten sam kształt co
        # ``status.publicOptions`` (panel punktowania fazy statusu), dla spójnego UI.
        result["public_options"] = (
            _public_options(state, ctx, player_id) if ctx.grid is not None else []
        )
    return result


def _public_options(state: GameState, ctx: CardContext, player_id: str) -> list[dict[str, Any]]:
    home = objectives.controls_home_planets(state, ctx.registry, player_id)
    options: list[dict[str, Any]] = []
    for objective_id in state.objectives.revealed:
        if objectives.has_scored_public(state, player_id, objective_id) or objectives.is_retired(
            state, objective_id
        ):
            continue
        value, goal, ok = objective_progress.evaluate(
            state, ctx.registry, ctx.require_grid(), player_id, objective_id
        )
        options.append(
            {
                "key": objective_id,
                "progress": value,
                "threshold": goal,
                "ready": ok and home,
                # "confirm manually" only for an official unmodelled condition; an objective
                # not coded for the content set is inert (R67 §67.8 point 7).
                "manual": value is None and objective_progress.is_coded(ctx.registry, objective_id),
                "spend": spend_spec(
                    state, ctx.registry, ctx.require_grid(), player_id, objective_id
                ),
            }
        )
    return options


SPEC = CardSpec(
    primary_steps=("score_and_draw",),
    on_step=_on_step,
    secondary=_secondary,
    secondary_costs_token=True,
    options=_options,
)
