"""Legalne ruchy gracza w bieżącej chwili (RULES.md 65.4; plan ``docs/bot/PLAN.md`` B1).

``legal_actions(obs, ctx)`` zwraca kandydatów dla gracza z obserwacji (nigdy z pełnego stanu),
uporządkowanych tak, że PIERWSZY jest bezpiecznym ruchem domyślnym: pas w oknie, odmowa „may”,
pominięcie secondary, pas w turze, wstrzymanie się od głosu, minimalny wybór w kroku primary.
Pusta lista = gracz nie ma teraz nic do zrobienia (czeka na innych).

Zakres B1: setup, faza strategii, zagranie karty strategii z krokami primary wszystkich kart,
secondary, pas / koniec tury, okna czasowe, oferty, pokrycie trafień, faza statusu, faza agendy,
ogłoszenia mówcy, limit ręki, okno hold-play. B5 (``legal_tactical``): aktywacja, ruch,
produkcja, walka, Space Cannon, odwrót, pojemność, inwazja, eksploracja, karty akcji.

Generator nie zna reguł: korzysta z enumeratorów ``core/`` (``available_initiatives``,
``next_strategy_picker``, ``side_units``, ``current_voter``…) i z monitów obserwacji. Ostateczną
legalność i tak sprawdza ``apply_action`` (Sędzia).
"""

from __future__ import annotations

from typing import Any

from src.core import (
    action_budget,
    agenda_phase,
    battle,
    card_hold,
    fleet_pool,
    hand_limit,
    objective_events,
    objectives,
    offer_inputs,
    reaction_pause,
    strategy_phase,
    turn_flow,
)
from src.core.game_state import (
    AgendaStep,
    GameState,
    Phase,
    SetupStage,
    StatusStep,
    WindowType,
)
from src.engine import actions as act
from src.engine import legal_tactical as lt
from src.engine.actions import Action, EngineContext
from src.engine.observation import Observation


def legal_actions(
    obs: Observation, ctx: EngineContext, *, reactions: bool = False
) -> list[Action]:
    """Candidates for ``obs.player_id``; the first one is the safe default move.

    ``reactions=True`` APPENDS reaction card plays (when/after, Sabotage in the hold-play window)
    that ``action_cards.playability`` allows right now (RULES.md 65.8: a plain bot never plays
    them - an option for the fuzzer and future algorithms).
    """
    base = _legal_actions(obs, ctx)
    s = obs.view
    if s.setup is None and s.held_play is None and obs.player_id in s.players:
        # Claims are legal off-turn too and always first: a met objective is worth VP now
        # (the HTTP gate for an open hold-play window rejects them, so none are offered then).
        base = [*_claims(s, ctx, obs.player_id), *base]
    if not reactions or s.setup is not None:
        return base
    extra = [a for a in lt.reaction_card_plays(obs, ctx) if a not in base]
    return [*base, *extra]


def _legal_actions(obs: Observation, ctx: EngineContext) -> list[Action]:
    s = obs.view
    pid = obs.player_id
    if pid not in s.players:
        return []
    if s.setup is not None:
        return _setup(s, pid)
    # Okna o stałej długości (RULES.md 54.11): po czasie każdy może je zamknąć; przed - pas
    # (boty i tak pasuje silnik przy otwarciu), poza tym czekamy.
    if s.held_play is not None:
        if card_hold.expired(s.held_play, obs.now):
            return [act.HeldRelease(player_id=pid)]
        return [act.HeldPass(player_id=pid)] if card_hold.can_respond(s.held_play, pid) else []
    if s.reaction_pause is not None:
        if reaction_pause.expired(s.reaction_pause, obs.now):
            return [act.ReactionPauseRelease(player_id=pid)]
        return []
    if hand_limit.action_card_excess(s, pid) > 0:
        hand = s.players[pid].private.action_cards
        return [act.DiscardExcess(player_id=pid, card_id=card) for card in hand]
    grant = s.production_grant
    if grant is not None and grant.player_id == pid:
        # Produkcja z karty (Construction / Warfare TE): koniec albo jedna pozycja produkcji.
        return [act.ProductionSkip(player_id=pid), *lt.production_orders(s, ctx, pid)]
    window = s.pending_window
    if window is not None and window.window_type is WindowType.SPACE_CANNON:
        # Straty przypisuje cel, nie bieżący strzelec (respondent okna).
        return lt.space_cannon_window(obs, ctx)
    if window is not None:
        if window.current_responder != pid:
            return []
        if window.window_type is WindowType.REACTION:
            # Okno REACTION niesie oferty: przesuwa się po przyjęciu/odmowie (core/triggers).
            return _offers(obs, pid)
        return _window(obs, ctx, pid)
    if obs.offers:
        return _offers(obs, pid)
    if s.pending_offers:
        return []  # czekamy na cudze decyzje
    combat = s.active_combat
    if combat is not None:
        if combat.pending_hits.get(pid, 0) > 0:
            return _assign_hits(s, ctx, pid)
        if any(n > 0 for n in combat.pending_hits.values()):
            return []  # czekamy na pokrycie trafień przez drugą stronę
        return lt.combat(obs, ctx)
    if s.exploration is not None:
        return lt.exploration_step(obs, ctx)
    if s.invasion is not None:
        return lt.invasion_step(obs, ctx)
    pending = s.pending_strategy
    if pending is not None:
        return _primary_step(obs, ctx, pid) if pending.owner_id == pid else []
    if agenda_phase.is_executive(s):  # Executive Order, in the action phase (RULES.md 62.25)
        return _agenda_phase(s, ctx, pid)
    if s.phase is Phase.STRATEGY:
        return _strategy_phase(s, ctx, pid)
    if s.phase is Phase.ACTION:
        return _action_phase(obs, ctx)
    if s.phase is Phase.STATUS:
        return _status_phase(s, ctx, pid)
    if s.phase is Phase.AGENDA:
        return _agenda_phase(s, ctx, pid)
    return []


# --- Setup ------------------------------------------------------------------------------------


def _setup(s: GameState, pid: str) -> list[Action]:
    setup = s.setup
    assert setup is not None
    if setup.stage is SetupStage.SECRETS:
        if pid in setup.secrets_chosen:
            return []
        candidates = s.players[pid].private.secret_candidates
        return [act.SetupSecret(player_id=pid, objective_id=c) for c in candidates]
    if pid != s.speaker_id:
        return []
    if setup.stage is SetupStage.CUSTODIANS:
        return [act.SetupCustodians(player_id=pid)]
    return [act.SetupReveal(player_id=pid)]


# --- Okna, oferty, walka ----------------------------------------------------------------------


def _window(obs: Observation, ctx: EngineContext, pid: str) -> list[Action]:
    window = obs.view.pending_window
    assert window is not None
    if window.window_type is WindowType.STRATEGY_SECONDARY:
        # Pas pierwszy; gracz „free” (Trade) i Strategize (must resolve) nie mogą spasować.
        prompt = obs.strategy_prompt or {}
        options = prompt.get("options", {})
        passes: list[Action] = (
            [] if prompt.get("pass_forbidden")
            else [act.StrategySecondary(player_id=pid, execute=False)]
        )
        if "tree" in options:
            # Technology: secondary = zbadaj 1 technologię za 4 zasoby (warianty z zapłatą).
            variants: list[Action] = list(passes)
            variants.extend(
                act.StrategySecondary(player_id=pid, execute=True, payload=p)
                for p in research_payloads(options)
            )
            return variants
        # Construction: the secondary places a structure, so it needs a planet + structure -
        # without them "follow" is always rejected (the fuzzer stalled on a Strategize window).
        placeable = options.get("placeable") or {}
        placements = [
            {"planet": planet, "structure": structure}
            for planet, structures in placeable.items()
            for structure in structures
        ]
        if placements:
            return [
                *passes,
                *(
                    act.StrategySecondary(player_id=pid, execute=True, payload=p)
                    for p in placements
                ),
            ]
        return [*passes, act.StrategySecondary(player_id=pid, execute=True)]
    if window.window_type is WindowType.COMBAT_ASSIGN_HITS:
        return _assign_hits(obs.view, ctx, pid)
    if window.window_type is WindowType.FLEET_POOL:
        # Nadwyżka floty (np. po agendzie): podpowiedź core - najtańsze statki najpierw.
        position = str(window.context.get("position", ""))
        report = fleet_pool.fleet_report(obs.view, position, pid, ctx.registry)
        remove = fleet_pool.auto_removal(obs.view, ctx.registry, pid, report)
        return [act.FleetPoolResolve(player_id=pid, remove=remove)]
    if window.window_type is WindowType.COMBAT_RETREAT:
        return lt.retreat_window(obs)
    if window.window_type is WindowType.CAPACITY:
        return lt.capacity_window(obs, ctx)
    # Inne okna mają własne decyzje w core; ogólnej odpowiedzi w oknie nie ma.
    return []


def _offers(obs: Observation, pid: str) -> list[Action]:
    """Per offer: decline first (unless mandatory), then the minimal answer, then variants."""
    result: list[Action] = []
    for offer in obs.offers:
        accepts = [
            act.OfferAccept(player_id=pid, offer_id=offer["id"], params=params)
            for params in offer_param_variants(offer["inputs"])
        ]
        if not offer.get("mandatory"):
            result.append(act.OfferDecline(player_id=pid, offer_id=offer["id"]))
        result.extend(accepts)
    return result


def offer_param_variants(inputs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Answers of an offer form: the minimal one first, then every option of the first choice
    (``legal_tactical.param_variants``); ``research`` inputs as in ``_minimal_params``."""
    minimal = _minimal_params(inputs)
    result = [minimal]
    research = {k: v for k, v in minimal.items() if _is_research(inputs, k)}
    for params in lt.param_variants(inputs):
        variant = {**params, **research}
        if variant not in result:
            result.append(variant)
    return result


def _is_research(inputs: list[dict[str, Any]], key: str) -> bool:
    return any(spec.get("kind") == "research" and spec.get("key") == key for spec in inputs)


def _minimal_params(inputs: list[dict[str, Any]]) -> dict[str, Any]:
    """Najprostsza poprawna odpowiedź formularza (``core/offer_inputs.minimal_params``)."""
    params = offer_inputs.minimal_params(inputs)
    for spec in inputs:
        kind = spec.get("kind")
        key = str(spec.get("key", ""))
        if kind == "research":
            # Okno badania: „can research” = rezygnacja; tryb GAIN (Research Grant
            # Reallocation) nie ma rezygnacji - pierwsza dostępna technologia z drzewa.
            view = spec.get("research") or {}
            tech = None
            if view.get("gain") is not None:
                tech = next(
                    (r["id"] for r in view.get("tree", []) if r.get("status") == "available"),
                    None,
                )
            params[key] = {"tech": tech}
    return params


def research_payloads(options: dict[str, Any]) -> list[dict[str, Any]]:
    """Warianty badania z okna ``research_view``: każda dostępna technologia (bez pomijania
    prerekwizytów) z zapłatą ``cost`` - planety od najcenniejszej, reszta TG. Pusto, gdy gracza
    nie stać albo nie ma czego badać (⚠️ ZAŁOŻENIE bota losowego: bez specjalności i reliktów).
    """
    techs = [r["id"] for r in options.get("tree", []) if r.get("status") == "available"]
    if not techs:
        return []
    cost = int(options.get("cost", 0) or 0)
    planets: list[str] = []
    paid = 0
    values: dict[str, int] = options.get("planets", {}) or {}
    for planet, value in sorted(values.items(), key=lambda kv: (-kv[1], kv[0])):
        if paid >= cost:
            break
        if value > 0:
            planets.append(planet)
            paid += value
    trade_goods = 0
    if paid < cost:
        tg_value = max(1, int(options.get("trade_good_value", 1) or 1))
        trade_goods = -(-(cost - paid) // tg_value)
        if trade_goods > int(options.get("trade_goods", 0) or 0):
            return []
    payment = {"planets": planets, "trade_goods": trade_goods} if cost > 0 else {}
    return [{"tech": tech, **payment} for tech in techs]


def _assign_hits(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    """Pokrycie trafień: najpierw Sustain Damage, potem najsłabsze jednostki (⚠️ ZAŁOŻENIE)."""
    # Hit shields (Quantum Manipulator, RULES.md 62.21) only cancel - they are used first.
    units = battle.assign_units(s, ctx.grid, ctx.registry, pid)
    required = battle.required_hits(s, ctx.grid, ctx.registry, pid)
    cancels = battle.sustain_cancels(s, pid)
    # Wymagany cel trafień (Impulse Core, Devotion - RULES.md 62.10): te typy przyjmują pierwsze.
    combat = s.active_combat
    targets = set((combat.hit_targets.get(pid) or {}).get("types", [])) if combat else set()
    units = sorted(units, key=lambda u: (not u.shield, u.base_type not in targets))
    candidates: list[Action] = []
    for use_sustain in (True, False):
        left = required
        sustain: dict[str, int] = {}
        destroy: dict[str, int] = {}
        destroy_damaged: dict[str, int] = {}
        for unit in units:
            if left <= 0:
                break
            if (use_sustain or unit.shield) and unit.sustainable > 0 and (
                unit.sustain or unit.champion_sustain
            ):
                uses = min(unit.sustainable, -(-left // cancels))
                sustain[unit.base_type] = uses
                left -= uses * cancels
        # Najgorszy próg trafienia (wyższa liczba) ginie pierwszy.
        for unit in sorted(units, key=lambda u: (u.base_type not in targets, -u.hits_on)):
            if left <= 0:
                break
            if unit.shield:
                continue
            damaged = unit.damaged + sustain.get(unit.base_type, 0)
            healthy = unit.count - damaged
            take = min(healthy, left)
            if take:
                destroy[unit.base_type] = take
                left -= take
            take = min(damaged, left)
            if take:
                destroy_damaged[unit.base_type] = take
                left -= take
        candidates.append(
            act.BattleAssign(
                player_id=pid, sustain=sustain, destroy=destroy, destroy_damaged=destroy_damaged
            )
        )
    return candidates


# --- Karta strategii: kroki primary (minimalny wybór) -----------------------------------------


def _primary_step(obs: Observation, ctx: EngineContext, pid: str) -> list[Action]:
    s = obs.view
    pending = s.pending_strategy
    assert pending is not None
    if pending.step == "tactical_action":
        # Warfare TE: akcja taktyczna w trakcie primary - prowadzona jak zwykła.
        if s.tactical_step is not None:
            return lt.tactical_step(obs, ctx)
        return [act.TacticalEnd(player_id=pid)]
    if pending.step == "production":
        return []  # Construction z produkcją - bot wybiera strukturę, więc tu nie trafia
    options = (obs.strategy_prompt or {}).get("options", {})
    payloads = _step_payloads(s, pid, pending.step, options)
    return [act.StrategyPrimaryStep(player_id=pid, payload=p) for p in payloads]


def _step_payloads(
    s: GameState, pid: str, step: str, options: dict[str, Any]
) -> list[dict[str, Any]]:
    """Minimalne odpowiedzi kroków kart (formaty z ``core/strategy_cards/*._on_step``)."""
    player = s.players[pid]
    if step == "spend_influence":  # Leadership
        return [{"planets": [], "trade_goods": 0}]
    if step == "distribute":
        return [{"tactical": int(options.get("gain", 0)), "fleet": 0, "strategic": 0}]
    if step == "choose_system":  # Diplomacy
        systems = list(options.get("systems", []))
        return [{"system": systems[0] if systems else None}]
    if step == "ready_planets":
        return [{"planets": []}]
    if step == "choose_speaker":  # Politics
        return [{"player": p} for p in options.get("players", [])]
    if step == "agenda_order":
        return [{"top": list(options.get("cards", [])), "bottom": []}]
    if step == "choose_free_players":  # Trade
        return [{"players": []}]
    if step == "choose_option":  # Construction: struktura albo PRODUCTION doku
        docks = options.get("docks") or []
        return [{"option": "structure"}] + ([{"option": "production"}] if docks else [])
    if step == "choose_dock":  # Construction: dok, którego PRODUCTION użyć
        return [{"planet": d["planet"]} for d in options.get("docks", [])]
    if step in ("place_structure", "place_structure_2"):
        placeable: dict[str, list[str]] = options.get("placeable", {})
        result = [
            {"planet": planet, "structure": structure}
            for planet, structures in placeable.items()
            for structure in structures
        ]
        return result or [{"planet": None}]
    if step in ("redistribute_before", "redistribute_after"):  # Warfare: bez zmian
        return [{}]
    if step == "activate_system":
        home = player.home_position
        systems = list(options.get("systems", []))
        ordered = ([home] if home in systems else []) + [p for p in systems if p != home]
        return [{"system": p} for p in ordered[:1]]
    if step in ("research", "research_paid"):  # Technology: „can research” - wolno zrezygnować
        return [{"tech": None}, *research_payloads(options)]
    if step == "score_and_draw":  # Imperial
        payload: dict[str, Any] = {"objective": None}
        if options.get("over_limit") and not options.get("mecatol"):
            payload["return"] = "drawn"
        return [payload]
    return []


# --- Fazy ------------------------------------------------------------------------------------


def _strategy_phase(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    if strategy_phase.next_strategy_picker(s) == pid:
        taken = strategy_phase.picked_initiatives(s) | strategy_phase.forbidden_picks(s, pid)
        free = [i for i in strategy_phase.available_initiatives(ctx.registry) if i not in taken]
        recipient = None
        if strategy_phase.gives_chosen_cards(s):
            recipients = strategy_phase.card_recipients(s, pid)
            recipient = recipients[0] if recipients else None
        return [act.StrategyPick(player_id=pid, initiative=i, recipient=recipient) for i in free]
    if pid == s.speaker_id and turn_flow.can_advance_phase(s):
        return [act.PhaseNext(player_id=pid)]
    return []


def _action_phase(obs: Observation, ctx: EngineContext) -> list[Action]:
    s = obs.view
    pid = obs.player_id
    if pid == s.speaker_id and turn_flow.can_advance_phase(s):
        return [act.PhaseNext(player_id=pid)]
    if s.active_player_id != pid:
        return []
    player = s.players[pid]
    if s.tactical_step is not None:
        return lt.tactical_step(obs, ctx)
    if action_budget.blocked_by_pass(s, pid) or player.took_action_this_turn:
        return [act.TurnEnd(player_id=pid)]
    # Pierwszy = ruch domyślny (karta strategii, potem pas); dalej aktywacje i karty akcji (B5).
    unplayed = [i for i in player.strategy_cards if i not in player.exhausted_strategy_cards]
    first: list[Action] = (
        [act.StrategyPlay(player_id=pid, initiative=i) for i in unplayed]
        if unplayed
        else [act.TurnPass(player_id=pid)]
    )
    return [*first, *lt.action_phase_extras(obs, ctx)]


def _status_scores(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    """Step 1 scoring candidates: public, then secret, then foreign secrets (Plots Within Plots).

    The per-phase limits (one public, one secret) are mirrored from ``StatusPhaseState`` so the
    generator never offers a second one; requirements come from ``core/objectives`` and the
    referee still has the last word (⚠️ ASSUMPTION: the bot scores everything it can, with
    engine-chosen payment)."""
    status = s.status
    assert status is not None
    result: list[Action] = []
    if pid not in status.scored_public:
        result.extend(
            act.StatusScore(player_id=pid, objective_kind="public", objective_id=o)
            for o in objectives.scoreable_public_objectives(s, ctx.registry, ctx.grid, pid)
        )
    if pid not in status.scored_secret:
        result.extend(
            act.StatusScore(player_id=pid, objective_kind="secret", objective_id=o)
            for o in objectives.scoreable_secret_objectives(s, ctx.registry, ctx.grid, pid)
        )
    result.extend(
        act.StatusScore(player_id=pid, objective_kind="plot", objective_id=o)
        for o in objectives.scoreable_foreign_secrets(s, ctx.registry, ctx.grid, pid)
    )
    return result


def _claims(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    """Action/agenda-phase objectives the player may score right now (any time, RULES.md 41.5)."""
    return [
        act.ObjectiveClaim(player_id=pid, objective_id=o)
        for o in objective_events.claimable(s, ctx.registry, pid)
    ]


def _status_phase(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    status = s.status
    if status is None:  # faza statusu bez kroków (stan z God-Mode)
        if pid == s.speaker_id and turn_flow.can_advance_phase(s):
            return [act.PhaseNext(player_id=pid)]
        return [act.PhaseStep(player_id=pid)] if s.active_player_id == pid else []
    if status.step is StatusStep.SCORE_OBJECTIVES:
        if s.active_player_id == pid and pid not in status.done:
            return [*_status_scores(s, ctx, pid), act.StatusFinishScoring(player_id=pid)]
        return []
    if status.step is StatusStep.REDISTRIBUTE:
        if pid in status.done:
            return []
        player = s.players[pid]
        gained = status.unassigned_cc.get(pid, 0)
        return [
            act.StatusRedistribute(
                player_id=pid,
                tactical=player.tactical_cc + gained,
                fleet=player.fleet_cc,
                strategic=player.strategic_cc,
            )
        ]
    if pid == s.speaker_id and turn_flow.can_advance_phase(s):
        return [act.PhaseNext(player_id=pid)]
    return []


_MAX_VOTE_OUTCOMES = 8


def _votes(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    """Abstain first (unless an effect forces a vote), then votes for up to ``_MAX_VOTE_OUTCOMES``
    outcomes: all ready voting planets, the single strongest one, Predictive Intelligence on top
    (``agenda_phase.voting_planets`` / ``single_vote`` / ``predictive_ready``; the referee checks
    the rest - e.g. zero votes)."""
    agenda = s.agenda
    assert agenda is not None
    required = agenda_phase.required_outcomes(s, pid)
    outcomes = [o for o in agenda.outcomes if not required or o in required]
    ready = [
        str(row["planet"])
        for row in agenda_phase.voting_planets(s, ctx.registry, pid)
        if not row["exhausted"]
    ]
    if agenda_phase.single_vote(s, pid):  # Representative Government: exactly 1 vote
        spends: list[tuple[list[str], bool]] = [([], False)]
    else:
        spends = []
        if ready:
            spends.append((ready, False))
            if len(ready) > 1:
                spends.append((ready[:1], False))
        if agenda_phase.predictive_ready(s, pid):
            # Predictive Intelligence adds 3 votes, so this one is legal without planets.
            spends.append((ready, True))
    votes: list[Action] = [
        act.AgendaVote(player_id=pid, outcome=o, planets=list(planets), use_predictive=pi)
        for o in outcomes[:_MAX_VOTE_OUTCOMES]
        for planets, pi in spends
    ]
    abstain: list[Action] = [act.AgendaAbstain(player_id=pid)]
    return [*votes, *abstain] if required else [*abstain, *votes]


def _agenda_phase(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    agenda = s.agenda
    speaker = pid == agenda_phase.agenda_speaker(s)
    if agenda is None:  # agenda bez kroków (God-Mode): UI ogłasza nową rundę
        return [act.RoundNext(player_id=pid)] if speaker else []
    step = agenda.step
    if step is AgendaStep.VOTE:
        if speaker and agenda.unresolvable:
            return [act.AgendaDiscard(player_id=pid)]
        if agenda_phase.current_voter(s) != pid:
            return []
        return _votes(s, ctx, pid)
    if not speaker:
        return []
    if step is AgendaStep.REVEAL:
        return [act.AgendaReveal(player_id=pid), act.AgendaDiscard(player_id=pid)]
    if step is AgendaStep.TIEBREAK:
        outcomes = agenda.tied or agenda.outcomes
        return [act.AgendaDecide(player_id=pid, outcome=o) for o in outcomes]
    if step is AgendaStep.COUNTED:
        return [act.AgendaConfirm(player_id=pid)]
    if step is AgendaStep.RESOLVED:
        return [act.AgendaContinue(player_id=pid)]
    if turn_flow.can_advance_phase(s):
        return [act.PhaseNext(player_id=pid)]
    return []
