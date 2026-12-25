"""Akcja z katalogu bota → to samo żądanie HTTP, które wysyła UI.

Używa go runner bota (``api/bot_runner``: bot gra tą samą trasą co człowiek - etykiety historii,
Activity, middleware i broadcast są identyczne) i test zgodności katalog ↔ HTTP. Leży w ``api/``,
bo warstwa bota nie zna ``api/`` (RULES.md 65.1). Każdy rodzaj z ``ACTION_KINDS`` MUSI mieć tu
wpis (strażnik w ``tests/engine/test_actions_parity.py``).

Promises and proposals (``/promises/*``, ``/proposals/*``, RULES.md 47.9) have no entry on purpose:
bots write neither, and ``core.proposals`` answers a proposal for a bot seat in the same step.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from src.engine import actions as act

Body = dict[str, Any] | None


def _pid(a: Any) -> Body:
    return {"player_id": a.player_id}


def _losses(items: dict[str, int]) -> list[dict[str, Any]]:
    return [{"baseType": base, "count": n} for base, n in items.items()]


def _planet_losses(a: Any) -> Body:
    return {
        "planet": a.planet,
        # ``target`` (InvasionBombardAssign/SpaceCannonAssign) names whose units take the hits
        # ("neutral" when the speaker decides); the actor header names the decider.
        "faction": getattr(a, "target", None) or a.player_id,
        "sustain": _losses(a.sustain),
        "destroy": _losses(a.destroy),
        "destroyDamaged": _losses(a.destroy_damaged),
    }


HTTP: dict[str, tuple[str, Callable[[Any], Body]]] = {
    "setup_secret": (
        "/setup/secret", lambda a: {"player_id": a.player_id, "objective_id": a.objective_id}
    ),
    "setup_home": (
        "/setup/home",
        lambda a: {
            "player_id": a.player_id,
            "placement": a.placement,
            "starting_tech": a.starting_tech,
        },
    ),
    "strategy_pick": (
        "/strategy/pick",
        lambda a: {"player_id": a.player_id, "initiative": a.initiative, "recipient": a.recipient},
    ),
    "strategy_play": (
        "/strategy/play", lambda a: {"player_id": a.player_id, "initiative": a.initiative}
    ),
    "strategy_primary_step": (
        "/strategy/primary-step", lambda a: {"player_id": a.player_id, "payload": a.payload}
    ),
    "strategy_secondary": (
        "/strategy/secondary",
        lambda a: {"player_id": a.player_id, "execute": a.execute, "payload": a.payload},
    ),
    "turn_pass": ("/turn/pass", _pid),
    "turn_end": ("/turn/end", _pid),
    "tactical_end": ("/tactical/end", lambda a: None),
    "production_skip": ("/tactical/production/skip-grant", lambda a: None),
    "phase_step": ("/turn/phase-step", _pid),
    "phase_next": ("/phase/next", _pid),
    "round_next": ("/round/next", lambda a: None),
    "offer_accept": (
        "/offers/accept",
        lambda a: {"actor_id": a.player_id, "offer_id": a.offer_id, "params": a.params},
    ),
    "offer_decline": (
        "/offers/decline", lambda a: {"actor_id": a.player_id, "offer_id": a.offer_id}
    ),
    "held_pass": ("/action-card/held/pass", lambda a: {"actor_id": a.player_id}),
    "held_release": ("/action-card/held/release", lambda a: {"actor_id": a.player_id}),
    "reaction_pause_release": ("/reaction-pause/release", lambda a: {"actor_id": a.player_id}),
    "discard_excess": (
        "/action-card/discard-excess", lambda a: {"actor_id": a.player_id, "card_id": a.card_id}
    ),
    "battle_assign": (
        "/tactical/battle/assign",
        lambda a: {
            "faction": a.player_id,
            "sustain": _losses(a.sustain),
            "destroy": _losses(a.destroy),
            "destroyDamaged": _losses(a.destroy_damaged),
        },
    ),
    "fleet_pool_resolve": (
        "/tactical/fleet-pool/resolve",
        lambda a: {"faction": a.player_id, "remove": _losses(a.remove)},
    ),
    "status_finish_scoring": ("/status/finish-scoring", _pid),
    "status_reveal": ("/status/reveal", _pid),
    "status_redistribute": (
        "/status/redistribute",
        lambda a: {
            "player_id": a.player_id, "tactical": a.tactical, "fleet": a.fleet,
            "strategic": a.strategic,
        },
    ),
    "status_score": (
        "/status/score",
        lambda a: {
            "player_id": a.player_id, "kind": a.objective_kind, "objective_id": a.objective_id,
            "payment": a.payment.model_dump() if a.payment is not None else None,
        },
    ),
    "objective_claim": (
        "/objectives/claim", lambda a: {"player_id": a.player_id, "objective_id": a.objective_id}
    ),
    "agenda_reveal": ("/agenda/reveal", _pid),
    "agenda_vote": (
        "/agenda/vote",
        lambda a: {
            "player_id": a.player_id, "outcome": a.outcome, "planets": a.planets,
            "use_predictive": a.use_predictive, "trade_goods": a.trade_goods,
        },
    ),
    "agenda_abstain": ("/agenda/abstain", _pid),
    "agenda_decide": ("/agenda/decide", lambda a: {"player_id": a.player_id, "outcome": a.outcome}),
    "agenda_confirm": ("/agenda/confirm", _pid),
    "agenda_rider": ("/agenda/rider", lambda a: {"player_id": a.player_id, "card": a.card}),
    "agenda_discard": ("/agenda/discard", _pid),
    "agenda_continue": ("/agenda/continue", _pid),
    "law_token_spend": (
        "/agenda/law-token/spend",
        lambda a: {
            "player_id": a.player_id, "law": a.law,
            "planets": list(a.planets), "trade_goods": a.trade_goods,
        },
    ),
    # --- B5: akcja taktyczna, walka, Space Cannon, inwazja, eksploracja, karty akcji ---
    "tactical_activate": ("/tactical/activate", lambda a: {"position": a.position}),
    "tactical_move": (
        "/tactical/move",
        lambda a: {
            "fromPosition": a.from_position,
            "faction": a.player_id,
            "ships": [{"baseType": bt, "count": n} for bt, n in a.ships.items()],
            "cargo": [
                {
                    "baseType": c.base_type,
                    "count": c.count,
                    "fromZone": c.from_zone,
                    "galvanized": c.galvanized,
                }
                for c in a.cargo
            ],
            "gravityDrive": a.gravity_drive,
            "tempesta": a.tempesta,
            "imperator": a.imperator,
            "route": list(a.route) if a.route is not None else None,
            "ionStormToken": a.ion_storm_token,
        },
    ),
    "tactical_next": ("/tactical/step/next", lambda a: None),
    "tactical_produce": (
        "/tactical/produce",
        lambda a: {
            "faction": a.player_id,
            "orders": [
                {
                    "baseType": o.base_type,
                    "count": o.count,
                    "zone": o.zone,
                    "sources": list(o.sources),
                }
                for o in a.orders
            ],
            "spend": (
                {
                    "planets": list(a.spend_planets),
                    "tradeGoods": a.spend_trade_goods,
                    "commoditiesAsTradeGoods": a.commodities_as_trade_goods,
                }
                if a.spend_planets or a.spend_trade_goods
                else None
            ),
        },
    ),
    "capacity_resolve": (
        "/tactical/capacity/resolve",
        lambda a: {"faction": a.player_id, "remove": _losses(a.remove)},
    ),
    "battle_start": ("/tactical/battle/start", lambda a: {"planet": a.planet}),
    "battle_afb": ("/tactical/battle/afb", lambda a: None),
    "battle_roll": ("/tactical/battle/roll", lambda a: {"faction": a.player_id}),
    "battle_close": ("/tactical/battle/close", lambda a: None),
    "battle_announce_retreat": (
        "/tactical/battle/announce-retreat",
        lambda a: {"faction": a.player_id, "announce": a.announce},
    ),
    "battle_retreat": (
        "/tactical/battle/retreat",
        lambda a: {
            "faction": a.player_id,
            "destination": a.destination,
            "cargo": (
                [
                    {
                        "baseType": item.base_type,
                        "count": item.count,
                        "fromZone": item.from_zone,
                        "galvanized": item.galvanized,
                    }
                    for item in a.cargo
                ]
                if a.cargo is not None
                else None
            ),
            "tokenPool": a.token_pool,
            "ionStormToken": a.ion_storm_token,
        },
    ),
    "space_cannon_fire": (
        "/tactical/space-cannon/fire",
        lambda a: {
            "faction": a.player_id,
            "target": a.target,
            "exhaust_gls": a.exhaust_gls,
            "plasma_unit": a.plasma_unit,
            "extraDice": dict(a.extra_picks) or None,
        },
    ),
    "space_cannon_pass": ("/tactical/space-cannon/pass", lambda a: {"faction": a.player_id}),
    "space_cannon_assign": (
        "/tactical/space-cannon/assign",
        lambda a: {
            # ``faction`` = whose units take the hits ("neutral" for neutral units, decided by
            # the speaker); the actor header names the decider (T-0028).
            "faction": a.target or a.player_id,
            "losses": _losses(a.destroy),
            "sustain": _losses(a.sustain),
            "destroyDamaged": _losses(a.destroy_damaged),
        },
    ),
    "invasion_begin": ("/tactical/invasion/begin", lambda a: None),
    "invasion_bombard": (
        "/tactical/invasion/bombard",
        lambda a: {
            "assignments": [
                {"baseType": bt, "planet": planet, "count": n, "target": target}
                for bt, planet, n, target in a.assignments
            ],
            "plasmaUnit": a.plasma_unit,
            "extraDice": dict(a.extra_dice) or None,
        },
    ),
    "invasion_bombard_assign": (
        "/tactical/invasion/bombard/assign", lambda a: _planet_losses(a)
    ),
    "invasion_commit": (
        "/tactical/invasion/commit",
        lambda a: {
            "commits": [
                {"planet": planet, "baseType": bt, "count": n}
                for planet, units in a.commits.items()
                for bt, n in units.items()
            ]
        },
    ),
    "invasion_custodians": (
        "/tactical/invasion/custodians",
        lambda a: {"planets": list(a.planets), "trade_goods": a.trade_goods},
    ),
    "invasion_defense_fire": (
        "/tactical/invasion/defense/fire",
        lambda a: {
            "planet": a.planet,
            "plasmaUnit": a.plasma_unit,
            "extraDice": dict(a.extra_dice) or None,
        },
    ),
    "invasion_defense_pass": ("/tactical/invasion/defense/pass", lambda a: {"planet": a.planet}),
    "invasion_defense_assign": (
        "/tactical/invasion/defense/assign", lambda a: _planet_losses(a)
    ),
    "invasion_next": ("/tactical/invasion/next", lambda a: None),
    "exploration_draw": (
        "/exploration/draw", lambda a: {"planet": a.planet, "deck": a.deck, "extra": a.extra}
    ),
    "exploration_choose": ("/exploration/choose", lambda a: {"card": a.card}),
    "exploration_resolve": (
        "/exploration/resolve", lambda a: {"option": a.option, "param": a.param}
    ),
    "exploration_finish": ("/exploration/finish", lambda a: None),
    "action_card_play": (
        "/action-card/play",
        lambda a: {
            "player_id": a.player_id, "actor_id": a.player_id, "card_id": a.card_id,
            "params": a.params,
        },
    ),
    # --- B9: komponenty, których używa człowiek (relics, leaders, notes, techs, stations...) ---
    "relic_play": (
        "/relic/play",
        lambda a: {
            "player_id": a.player_id, "relic_id": a.relic_id, "params": a.params,
            "actor_id": a.player_id,
        },
    ),
    "relic_use": (
        "/relic/use",
        lambda a: {
            "player_id": a.player_id, "relic_id": a.relic_id, "params": a.params,
            "actor_id": a.player_id,
        },
    ),
    "relic_forge": (
        "/relic/forge",
        lambda a: {
            "player_id": a.player_id, "fragments": list(a.fragments),
            "actor_id": a.player_id,
        },
    ),
    "frontier_card_play": (
        "/frontier-card/play",
        lambda a: {
            "player_id": a.player_id, "relic_id": a.card_id, "params": a.params,
            "actor_id": a.player_id,
        },
    ),
    "faction_component_play": (
        "/faction-component/play",
        lambda a: {
            "player_id": a.player_id, "kind": a.component_kind,
            "component_id": a.component_id, "params": a.params, "actor_id": a.player_id,
        },
    ),
    "promissory_play": (
        "/promissory/play",
        lambda a: {
            "player_id": a.player_id, "note_id": a.note_id, "params": a.params,
            "actor_id": a.player_id,
        },
    ),
    "technology_ability": (
        "/technology/ability",
        lambda a: {
            "actor_id": a.player_id, "tech_id": a.tech_id, "params": a.params,
        },
    ),
    "component_action": (
        "/tactical/component-action",
        lambda a: {
            "player_id": a.player_id, "component_id": a.component_id, "params": a.params,
        },
    ),
    "station_convert": (
        "/stations/convert-commodities",
        lambda a: {"faction": a.player_id, "station": a.station},
    ),
    "expedition_perform": (
        "/expeditions/perform",
        lambda a: {
            "actor_id": a.player_id,
            "slice": a.slice,
            "payment": {
                "planets": list(a.planets),
                "trade_goods": a.trade_goods,
                "commodities_as_trade_goods": a.commodities_as_trade_goods,
                "action_cards": list(a.action_cards),
                "secret": a.secret,
                "tech_planet": a.tech_planet,
            },
        },
    ),
    "thunders_edge_place": (
        "/thunders-edge/place",
        lambda a: {
            "actor_id": a.player_id, "position": a.position,
            "infantry_player_id": a.infantry_player_id,
        },
    ),
    "fracture_ingress": (
        "/fracture/ingress",
        lambda a: {"actor_id": a.player_id, "color": a.color, "position": a.position},
    ),
    "capture_return_own": (
        "/capture/return-own",
        lambda a: {
            "faction": a.player_id, "baseType": a.base_type, "count": a.count,
        },
    ),
    "afb_extra_dice": (
        "/tactical/battle/afb/extra-dice",
        lambda a: {"playerId": a.player_id, "picks": dict(a.picks)},
    ),
    "relic_reroll": (
        "/tactical/battle/relic-reroll",
        lambda a: {
            "faction": a.player_id,
            "picks": [
                {"entry": pick.entry, "dice": list(pick.dice)} for pick in a.picks
            ],
        },
    ),
    "relic_adjust": (
        "/tactical/battle/relic-adjust",
        lambda a: {
            "faction": a.player_id, "target": a.target, "entry": a.entry, "die": a.die,
            "delta": a.delta,
        },
    ),
    # --- Social decisions of an autonomous seat (RULES.md 65.9) ---
    "table_open": (
        "/transactions/table/open",
        lambda a: {"player_id": a.player_id, "partner_id": a.partner_id},
    ),
    "table_side": (
        "/transactions/table/side",
        lambda a: {
            "player_id": a.player_id, "partner_id": a.partner_id, "side": a.side.body(),
            "target_player_id": a.target_player_id,
        },
    ),
    "table_ready": (
        "/transactions/table/ready",
        lambda a: {
            "player_id": a.player_id, "partner_id": a.partner_id, "ready": a.ready,
            "stamp": a.stamp,
        },
    ),
    "table_close": (
        "/transactions/table/close",
        lambda a: {"player_id": a.player_id, "partner_id": a.partner_id},
    ),
    "debt_give": (
        "/debt/give",
        lambda a: {
            "issuer_id": a.player_id, "holder_id": a.holder_id, "count": a.count,
            "kind": a.debt_kind,
        },
    ),
    "debt_return": (
        "/debt/return",
        lambda a: {
            "issuer_id": a.issuer_id, "holder_id": a.player_id, "count": a.count,
            "kind": a.debt_kind,
        },
    ),
    "boost_request": (
        "/boosts/request",
        lambda a: {
            "player_id": a.player_id, "boost_id": a.boost_id, "trade_goods": a.trade_goods,
            "commodities": a.commodities, "debt_tokens": a.debt_tokens,
        },
    ),
    "boost_withdraw": (
        "/boosts/withdraw",
        lambda a: {"player_id": a.player_id, "offer_id": a.offer_id},
    ),
    "reaction_pause_pass": (
        "/reaction-pause/pass", lambda a: {"actor_id": a.player_id}
    ),
    "epilogue_vote": (
        "/epilogue/vote", lambda a: {"player_id": a.player_id, "choice": a.choice}
    ),
}


def request_for(action: act.Action) -> tuple[str, Body]:
    """Ścieżka i treść żądania HTTP odpowiadającego akcji."""
    path, body = HTTP[action.kind]
    return path, body(action)
