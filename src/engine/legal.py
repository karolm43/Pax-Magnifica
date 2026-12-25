"""Legalne ruchy gracza w bieżącej chwili (RULES.md 65.4; plan ``docs/bot/PLAN.md`` B1).

``legal_actions(obs, ctx)`` zwraca kandydatów dla gracza z obserwacji (nigdy z pełnego stanu),
uporządkowanych tak, że PIERWSZY jest bezpiecznym ruchem domyślnym: pas w oknie, odmowa „may”,
pominięcie secondary, pas w turze, wstrzymanie się od głosu, minimalny wybór w kroku primary.
Pusta lista = gracz nie ma teraz nic do zrobienia (czeka na innych).

Zakres B1: setup, faza strategii, zagranie karty strategii z krokami primary wszystkich kart,
secondary, pas / koniec tury, okna czasowe, oferty, pokrycie trafień, faza statusu, faza agendy,
ogłoszenia mówcy, limit ręki, okno hold-play. B5 (``legal_tactical``): aktywacja, ruch,
produkcja, walka, Space Cannon, odwrót, pojemność, inwazja, eksploracja, karty akcji.

Generator nie zna reguł: korzysta z enumeratorów ``core/`` (``legal_picks``,
``next_strategy_picker``, ``side_units``, ``current_voter``…) i z monitów obserwacji. Ostateczną
legalność i tak sprawdza ``apply_action`` (Sędzia).
"""

from __future__ import annotations

from typing import Any

from src.core import (
    action_budget,
    agenda_phase,
    battle,
    bot_seat,
    card_amounts,
    economy,
    fleet_pool,
    game_setup,
    hand_limit,
    law_tokens,
    objective_events,
    objectives,
    offer_inputs,
    payment,
    queued_plays,
    reaction_window,
    rules_hooks,
    status_phase,
    strategy_phase,
    turn_flow,
)
from src.core.game_state import (
    AgendaStep,
    GameState,
    HeldPlay,
    Phase,
    ReactionPause,
    SetupStage,
    StatusStep,
    WindowType,
)
from src.core.registry import StaticDataRegistry
from src.engine import actions as act
from src.engine import legal_components as lc
from src.engine import legal_social as lsoc
from src.engine import legal_strategy as ls
from src.engine import legal_tactical as lt
from src.engine.actions import Action, EngineContext
from src.engine.observation import Observation

# Nazwy przeniesione do ``legal_strategy`` zostają importowalne stąd (R65.8, testy).
_step_payloads = ls.step_payloads
_secondary_payloads = ls.secondary_payloads
_MAX_PICK_VARIANTS = 60  # kandydaci fazy strategii (karta × odbiorca) - R65.8
_MAX_SINGLE_VOTE_VALUES = 3  # single-planet votes per distinct influence value (largest first)
_MAX_VOTE_CANDIDATES = 60  # all vote candidates (R65.8 bound); abstain/full/one single always kept


def legal_actions(
    obs: Observation,
    ctx: EngineContext,
    *,
    reactions: bool = False,
    cache: bool = True,
) -> list[Action]:
    """Candidates for ``obs.player_id``; the first one is the safe default move.

    ``reactions=True`` APPENDS reaction card plays (when/after, Sabotage in the hold-play window)
    that ``action_cards.playability`` allows right now (RULES.md 65.8: a plain bot never plays
    them - an option for the fuzzer and future algorithms).

    ``cache=True`` (default) opens the hook memo scope around the whole enumeration with
    ``obs.view`` declared read-only (T-0017): one move list asks ``rules_hooks`` tens of
    thousands of times for the same answers. ``cache=False`` computes everything fresh - the
    benchmark (``src.arena.bench``) and the equality test compare both on the same position;
    the scope is a pure optimisation, so the candidates must be identical.
    """
    if not cache:
        return _enumerate(obs, ctx, reactions=reactions)
    # ``obs.view`` is never mutated by the generator (it is a projection); a copy made inside
    # (``_targets``) is registered with ``rules_hooks.share_hooks``.
    with rules_hooks.memoize_hooks(obs.view):
        return _enumerate(obs, ctx, reactions=reactions)


def _enumerate(obs: Observation, ctx: EngineContext, *, reactions: bool) -> list[Action]:
    """``legal_actions`` body (the hook memo scope, if any, is already open)."""
    scan = lc.Scan(obs, ctx, reactions=reactions)
    s = obs.view
    pid = obs.player_id
    seat = s.players.get(pid)
    auto = bot_seat.autonomous(seat)
    base = _legal_actions(obs, ctx, scan)
    if s.setup is None and s.held_play is None and pid in s.players:
        # Claims are legal off-turn too and always first: a met objective is worth VP now
        # (the HTTP gate for an open hold-play window rejects them, so none are offered then).
        base = [*_claims(s, ctx, pid), *base]
        if auto and s.winner_id is not None:
            # The honor vote after the game ended - as for a person (RULES.md 65.9).
            base = [*lsoc.epilogue_actions(scan), *base]
        if auto and s.reaction_pause is None and s.pending_window is None and not obs.offers:
            # A table this seat sits at asks first; a passive bot's partner is judged by core.
            # A pending window / own offer is answered first (it may change the table's context).
            base = [*lsoc.table_actions(scan), *base]
        # Decyzje bez „pass” (Thunder's Edge, ingress The Fracture): gra stoi na tym graczu.
        blocked = lc.mandatory(scan)
        if blocked:
            base = [*blocked, *base]
        if s.reaction_pause is None:
            # „During X: you may…” - użycie poza akcją tury (okna, zdolności, stacje, jeńcy).
            extra_any_time = [a for a in lc.any_time(scan) if a not in base]
            base = [*base, *extra_any_time]
            # PAX Absol laws (T-0125): a control-token spend / Nexus influence has no window.
            base = [*base, *(_law_token_spends(s, ctx, pid) if pid in s.players else [])]
            if auto:
                # AFTER the safe default: table proposals and available boosts (RULES.md 65.9).
                base = [*base, *(a for a in lsoc.proposals(scan) if a not in base)]
                base = [*base, *(a for a in lsoc.boosts(scan) if a not in base)]
    if bot_seat.engine_decides(seat) or auto:
        # A free window use that only asks another player is offered at most once a round
        # (RULES.md 65.9, ``core.asks``): otherwise a bot asks, the answerer refuses, and the
        # same candidate comes back for ever. Covers ``turn_actions``/``any_time`` alike.
        base = [a for a in base if not lsoc.asked_component(scan, a)]
    # An autonomous seat has reaction AI: its reaction cards and notes are offered even without
    # the explicit ``reactions`` flag. Nothing after it passed, so the table knows it is done.
    # Attempt 5/fix 2: ANY seat already in ``pause.passed`` (manual, auto-pass or queue-as-
    # answer) - and any seat not asked in this pause - gets no reaction plays at all; the
    # core would refuse them (422) anyway.
    if s.reaction_pause is not None and (
        pid in s.reaction_pause.passed or pid not in s.reaction_pause.eligible
    ):
        reacts = False
    else:
        reacts = reactions or auto
    if not reacts or s.setup is not None:
        return base
    plays = lsoc.reaction_plays(scan) if auto else lt.reaction_card_plays(obs, ctx)
    extra = [a for a in plays if a not in base]
    return [*base, *extra]


def _law_token_spends(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    """PAX Absol law spends the bot may make right now (control token / Nexus influence).

    The route and this list share ``core.law_tokens`` conditions, so every candidate is accepted
    by the referee. Nexus influence is the central least-loss pick (``payment.pick_payment``,
    T-0910 attempt 2), never every ready planet.
    """
    result: list[Action] = [
        act.LawTokenSpend(player_id=pid, law=law) for law in law_tokens.spendable(s, pid)
    ]
    if law_tokens.can_spend_nexus(s, pid):
        registry = ctx.registry
        cost = card_amounts.law_influence_cost(registry, "nexus")
        ready = payment.ready_planet_values(s, registry, pid, "influence")
        planets, trade_goods = payment.pick_payment(
            ready, cost,
            economy.spendable_trade_goods(s, pid),
            payment.trade_good_value(s, pid),
        )
        result.append(
            act.LawTokenSpend(
                player_id=pid,
                law="nexus",
                planets=tuple(planets),
                trade_goods=trade_goods,
            )
        )
    return result


def _release_due(state: GameState, window: HeldPlay | ReactionPause, now: float) -> bool:
    """True when core would accept a release of ``window`` at ``now`` (attempt 9/fix 3).

    The projected view hides the secret close moment of a network window, so only its public
    lower bound is known: the shortest time any window lasts. Core remains the arbiter.
    """
    if reaction_window.expired(state, window, now):
        return True
    if reaction_window.unlimited(state):
        return False
    return now >= window.opened_at + reaction_window.COMBAT_MIN_SECONDS


def _legal_actions(obs: Observation, ctx: EngineContext, scan: lc.Scan) -> list[Action]:
    s = obs.view
    pid = obs.player_id
    if pid not in s.players:
        return []
    if s.setup is not None:
        return _setup(s, pid, ctx)
    # Okna reakcji (RULES.md 54.11): po czasie każdy może je zamknąć; przed - pas, poza tym
    # czekamy.
    if s.held_play is not None:
        if reaction_window.expired(s, s.held_play, obs.now):
            return [act.HeldRelease(player_id=pid)]
        if lsoc.may_pass(s, s.held_play, pid):
            return [act.HeldPass(player_id=pid)]
        # Attempt 9/fix 3: release only when core would accept it (see ``_release_due``)
        # and only to a seat that already answered (eligible + passed) - never the holder.
        if (
            pid in s.held_play.eligible
            and pid in s.held_play.passed
            and _release_due(s, s.held_play, obs.now)
        ):
            return [act.HeldRelease(player_id=pid)]
        return []
    if s.reaction_pause is not None:
        if reaction_window.expired(s, s.reaction_pause, obs.now):
            return [act.ReactionPauseRelease(player_id=pid)]
        # Attempt 7/fix 1, narrowed attempt 8/fix 1: a pending REACTION window whose
        # responder is THIS seat must still be answerable while a protective pause stands
        # (e.g. a Slumberstate ask opened alongside a commodities pause): fall through to
        # the offer handling below. ONLY WindowType.REACTION falls through - mandatory
        # non-reaction windows (battle_assign etc.) stay blocked by the pause, exactly as
        # core refuses them there. This answers a legitimately offered window - it does
        # not offer PLAYS in the pause (``_enumerate`` still gates those).
        window = s.pending_window
        if (
            window is None
            or window.current_responder != pid
            or window.window_type is not WindowType.REACTION
        ):
            # An autonomous seat answers the window itself: pass first, then its reaction
            # cards and notes (appended by ``_enumerate``); a passive bot was auto-passed
            # when it opened (RULES.md 54.11, 65.9).
            if not bot_seat.autonomous(s.players[pid]):
                return []
            # Attempt 9/fix 3: release only when core would accept it (see
            # ``_release_due``), and only to an eligible seat that already answered.
            acts = lsoc.reaction_actions(scan)
            if (
                not acts
                and pid in s.reaction_pause.eligible
                and pid in s.reaction_pause.passed
                and _release_due(s, s.reaction_pause, obs.now)
            ):
                return [act.ReactionPauseRelease(player_id=pid)]
            return acts
    if hand_limit.action_card_excess(s, pid) > 0:
        if not any(o.mandatory and o.player_id == pid for o in s.pending_offers):
            hand = s.players[pid].private.action_cards
            reserved = queued_plays.reserved_ids(s, pid, queued_plays.ACTION_CARD)
            return [
                act.DiscardExcess(player_id=pid, card_id=card)
                for card in hand
                if card not in reserved
            ]
        # A required choice comes first and may use the very cards (Kan Kip Rel gives 1 of the 2
        # it just drew): fall through to the offer branch below.
    grant = s.production_grant
    if grant is not None and grant.player_id == pid:
        # Produkcja z karty (Construction / Warfare TE / Sling Relay): koniec albo jedna pozycja
        # produkcji. Grant obowiązkowy (Sling Relay) nie da się pominąć - core odrzuca
        # ``production_skip`` i czeka na jednostkę, więc generator go nie oferuje (T-0028).
        orders = lt.production_orders(s, ctx, pid)
        if grant.mandatory:
            return orders
        return [act.ProductionSkip(player_id=pid), *orders]
    window = s.pending_window
    limit_window = window is not None and window.window_type in (
        WindowType.FLEET_POOL, WindowType.CAPACITY
    )
    if obs.offers and not limit_window and (
        window is None
        or window.window_type is not WindowType.REACTION
        or window.current_responder == pid
    ):
        # A seat's own pending decision is answered before the step it would block: the
        # Courageous to the End pick must precede the combat hit assignment it gates (fuzz siege
        # seed 928). A REACTION window only asks its current responder, so others keep waiting;
        # a limit window (fleet pool / capacity) still comes first - core refuses any offer answer
        # until the excess is removed (``timing.require_no_limit_window``, fuzz mixed seed 1604).
        return _offers(obs, pid)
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
        return [*lt.combat(obs, ctx), *lc.afb_extra_dice(scan)]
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
        return _action_phase(obs, ctx, scan)
    if s.phase is Phase.STATUS:
        return _status_phase(s, ctx, pid)
    if s.phase is Phase.AGENDA:
        return _agenda_phase(s, ctx, pid)
    return []


# --- Setup ------------------------------------------------------------------------------------


def _setup(s: GameState, pid: str, ctx: EngineContext) -> list[Action]:
    setup = s.setup
    assert setup is not None
    if setup.stage is SetupStage.SECRETS:  # legacy save stage
        if pid in setup.secrets_chosen:
            return []
        candidates = s.players[pid].private.secret_candidates
        return [act.SetupSecret(player_id=pid, objective_id=c) for c in candidates]
    if setup.stage is not SetupStage.HOME:
        return []
    actions: list[Action] = []
    if pid not in setup.secrets_chosen and s.players[pid].private.secret_candidates:
        actions.extend(
            act.SetupSecret(player_id=pid, objective_id=c)
            for c in s.players[pid].private.secret_candidates
        )
    if pid not in setup.home_placed and pid not in setup.home_ready:
        actions.append(
            act.SetupHome(
                player_id=pid,
                placement=game_setup.default_home_placement(s, ctx.registry, pid),
                starting_tech=game_setup.default_starting_tech(s, ctx.registry, pid),
            )
        )
    return actions


# --- Okna, oferty, walka ----------------------------------------------------------------------


def _window(obs: Observation, ctx: EngineContext, pid: str) -> list[Action]:
    window = obs.view.pending_window
    assert window is not None
    if window.window_type is WindowType.STRATEGY_SECONDARY:
        # Pas pierwszy; gracz „free” (Trade) i Strategize (must resolve) nie mogą spasować.
        prompt = obs.strategy_prompt or {}
        passes: list[Action] = (
            [] if prompt.get("pass_forbidden")
            else [act.StrategySecondary(player_id=pid, execute=False)]
        )
        # Warianty „follow" per karta (Leadership: płatność + pule, Technology: badanie, por.
        # Construction: struktura, Diplomacy: gotowe planety, Imperial: zwrot tajnego celu) i per
        # sposób zapłaty żetonu (``token_alt``: Jae Mir Kan i inne źródła z ``core``).
        # ``secondary_payloads`` already carries only follows ``core`` accepts (the token
        # payment options come from ``strategic_action.secondary_payment_options``); with no
        # way to pay, the pass above is the only answer - never a refused "follow".
        payloads = _secondary_payloads(obs, ctx, pid)
        return [
            *passes,
            *(
                act.StrategySecondary(player_id=pid, execute=True, payload=payload)
                for payload in payloads
            ),
        ]
    if window.window_type is WindowType.COMBAT_ASSIGN_HITS:
        return _assign_hits(obs.view, ctx, pid)
    if window.window_type is WindowType.FLEET_POOL:
        # Nadwyżka floty (np. po agendzie): podpowiedź core - najtańsze statki najpierw - oraz
        # po jednym wariancie na każdy usuwalny typ (``fleet_pool.removal_options``).
        position = str(window.context.get("position", ""))
        report = fleet_pool.fleet_report(obs.view, position, pid, ctx.registry)
        removals = fleet_pool.removal_options(obs.view, ctx.registry, pid, report)
        if not removals:
            removals = [fleet_pool.auto_removal(obs.view, ctx.registry, pid, report)]
        return [act.FleetPoolResolve(player_id=pid, remove=remove) for remove in removals]
    if window.window_type is WindowType.COMBAT_RETREAT:
        return lt.retreat_window(obs)
    if window.window_type is WindowType.CAPACITY:
        return lt.capacity_window(obs, ctx)
    # Inne okna mają własne decyzje w core; ogólnej odpowiedzi w oknie nie ma.
    return []


def _offers(obs: Observation, pid: str) -> list[Action]:
    """Per offer: decline first (unless mandatory), then the minimal answer, then variants."""
    result: list[Action] = []
    registry = rules_hooks.bound_registry()
    for offer in obs.offers:
        answers = offer_param_variants(
            offer["inputs"], state=obs.view, registry=registry, pid=pid
        )
        if not offer.get("mandatory"):
            result.append(act.OfferDecline(player_id=pid, offer_id=offer["id"]))
        elif not answers:
            # Nothing to decline and nothing payable: the minimal answer stays, core decides.
            answers = [_minimal_params(offer["inputs"])]
        result.extend(
            act.OfferAccept(player_id=pid, offer_id=offer["id"], params=params)
            for params in answers
        )
    return result


def offer_param_variants(
    inputs: list[dict[str, Any]],
    *,
    state: GameState | None = None,
    registry: StaticDataRegistry | None = None,
    pid: str | None = None,
) -> list[dict[str, Any]]:
    """Answers of an offer form: the minimal one first, then variants of every choice input
    (``legal_tactical.param_variants``); ``research`` inputs as in ``_minimal_params``. An answer
    that does not pay its own cost is left out, so the list can be empty (T-0913).

    With ``state``/``registry`` a ``research`` input also gets the technologies that need
    prerequisite skips (``legal_strategy.research_payloads``, no Specialist Compounds payment -
    ``core/research_offer.resolve`` has none). Gains (``view["gain"]``) bring the technology
    without prerequisites, so they keep only the minimal answer.
    """
    minimal = _minimal_params(inputs)
    result = [minimal] if offer_inputs.covers_payments(inputs, minimal) else []
    research = {k: v for k, v in minimal.items() if _is_research(inputs, k)}
    for params in lt.param_variants(inputs):
        variant = {**params, **research}
        if variant not in result:
            result.append(variant)
    if not result:
        return []
    paid = result[0]
    for spec in inputs:
        if spec.get("kind") != "research":
            continue
        view = spec.get("research") or {}
        if view.get("gain") is not None:
            continue
        key = str(spec.get("key", ""))
        for payload in ls.research_payloads(
            view, registry=registry, s=state, player_id=pid, compound=False
        ):
            variant = {**paid, key: payload}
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
            # Okno badania: „can research” = rezygnacja; przebadanie bez technologii (replaced,
            # Propagation) = jej payment; tryb GAIN (Research Grant Reallocation) nie ma
            # rezygnacji - pierwsza dostępna technologia z drzewa.
            view = spec.get("research") or {}
            if view.get("replaced") is not None:
                payloads = ls.research_payloads(view)
                params[key] = payloads[0] if payloads else {"tech": None}
            elif view.get("gain") is not None:
                params[key] = {
                    "tech": next(
                        (r["id"] for r in view.get("tree", []) if r.get("status") == "available"),
                        None,
                    )
                }
            else:
                params[key] = {"tech": None}
    return params


def research_payloads(
    options: dict[str, Any],
    *,
    registry: StaticDataRegistry | None = None,
    s: GameState | None = None,
    player_id: str | None = None,
) -> list[dict[str, Any]]:
    """Warianty badania z okna ``research_view`` (``legal_strategy.research_payloads``)."""
    return ls.research_payloads(options, registry=registry, s=s, player_id=player_id)


def _assign_hits(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    """Pokrycie trafień: najpierw Sustain Damage, potem najsłabsze jednostki (⚠️ ZAŁOŻENIE)."""
    combat = s.active_combat
    if combat is not None:
        roller = combat.defender if pid == combat.attacker else combat.attacker
        if battle._raid_choice_pending(s, roller):
            # Raid Formation's ship choice is still open: core refuses the assignment until
            # the roller answers it (the damage lands before hit assignment, RULES.md 62.11).
            return []
    # Hit shields (Quantum Manipulator, RULES.md 62.21) only cancel - they are used first.
    units = battle.assign_units(s, ctx.grid, ctx.registry, pid)
    required = battle.required_hits(s, ctx.grid, ctx.registry, pid)
    cancels = battle.sustain_cancels(s, pid)
    # Directed hits (Impulse Core, Devotion, AFB - RULES.md 62.10): ONE planner shared with Space
    # Cannon, bombardment and planet defense (``legal_tactical.loss_plans``).
    combat = s.active_combat
    target = (combat.hit_targets.get(pid) or {}) if combat else {}
    count = target.get("count")
    player = s.players[pid]
    plans = lt.loss_plans(
        units, required, cancels, set(target.get("types", [])),
        int(count) if count is not None else None,
        registry=ctx.registry, faction=player.faction,
        technologies=list(player.technologies), state=s, player_id=pid,
    )
    return [
        act.BattleAssign(
            player_id=pid, sustain=sustain, destroy=destroy, destroy_damaged=destroy_damaged
        )
        for sustain, destroy, destroy_damaged in plans
    ]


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
    payloads = _step_payloads(s, ctx, pid, pending.step, options)
    return [act.StrategyPrimaryStep(player_id=pid, payload=p) for p in payloads]


# --- Fazy ------------------------------------------------------------------------------------


def _strategy_phase(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    if strategy_phase.next_strategy_picker(s) == pid:
        # The cards this player may choose now come from ONE core predicate (``legal_picks``:
        # the PAX "only unchosen" exception and Public Disgrace "if able"); no rule is copied
        # here (R65.4 - fuzz PAX seed 4 stalled on a pick this branch never offered).
        free = strategy_phase.legal_picks(s, ctx.registry, pid)
        recipients: list[str | None] = [None]
        if strategy_phase.gives_chosen_cards(s):
            # Checks and Balances: the chosen card goes to another player - EVERY legal
            # recipient, first one unchanged (the default move).
            recipients = list(strategy_phase.card_recipients(s, pid)) or [None]
        picks: list[Action] = [
            act.StrategyPick(player_id=pid, initiative=i, recipient=recipient)
            for i in free
            for recipient in recipients
        ]
        return picks[:_MAX_PICK_VARIANTS]
    # No PhaseNext: the phase advances by itself once nothing is pending (T-0276). A bot only
    # has a move when it can pick a card; otherwise it waits.
    return []


def _action_phase(obs: Observation, ctx: EngineContext, scan: lc.Scan) -> list[Action]:
    s = obs.view
    pid = obs.player_id
    if s.active_player_id != pid:
        return []
    # T-0863: the held end-of-turn window, computed once. While its REACTION window is open
    # the branches above (window/offers, earlier in ``_enumerate``) answer it - this function
    # is only reached with the window closed, where ``TurnEnd`` is the expedition decline.
    held = turn_flow.held_turn_end_window(s)
    if s.turn_ended_early:
        # An effect ended this turn (``action_budget.mark_turn_ended``): no action is left, the
        # player only closes the turn (fuzz combat seed 1720). Inside the held window the
        # expedition is still this player's decision - ``TurnEnd`` declines it (the safe
        # default, first), the expedition actions compete with it. Outside the held window a
        # bare ended turn offers only the close.
        return [
            act.TurnEnd(player_id=pid),
            *(lc.end_of_turn(scan) if held is not None else []),
        ]
    player = s.players[pid]
    if s.tactical_step is not None:
        return lt.tactical_step(obs, ctx)
    if action_budget.blocked_by_pass(s, pid) or player.took_action_this_turn:
        # Po wykonanej akcji: koniec tury (domyślnie) i ekspedycja na koniec tury (RULES.md 50).
        # Every turn is over once the last player passed and the turn went to the speaker: a
        # second ``TurnEnd`` only does nothing and would loop a bot (arena seed 1, random).
        ends = [] if turn_flow.turn_is_over(s) else [act.TurnEnd(player_id=pid)]
        return [*ends, *lc.end_of_turn(scan)]
    bonus = s.bonus_turn
    if player.passed and bonus is not None and bonus.player == pid and not bonus.not_a_turn:
        # Jupiter Brain: gracz JUŻ spasował, a dostaje dodatkową akcję (RULES.md 53.10). Drugi
        # ``pass_turn`` jest w core idempotentny - oferowany w kółko zawieszałby bota. Koniec tej
        # akcji oddaje ``turn_end``: core przyjmuje go także BEZ akcji (dodatkowa akcja przyszła po
        # turze gracza), więc gracz bez żadnego legalnego ruchu zawsze ma wyjście (puste
        # ``candidates`` blokowało grę - arena seed 1/2). Pierwszy = bezpieczny ruch domyślny
        # (R65.4): pasywny bot i awaryjne wyjście zawsze kończą dodatkową akcję.
        return [
            act.TurnEnd(player_id=pid),
            *lt.action_phase_extras(obs, ctx),
            *lc.turn_actions(scan),
            *lc.end_of_turn(scan),
        ]
    # Pierwszy = ruch domyślny (karta strategii, potem pas); dalej aktywacje i karty akcji (B5)
    # oraz komponenty zagrywane jako akcja tury (B9).
    unplayed = [i for i in player.strategy_cards if i not in player.exhausted_strategy_cards]
    first: list[Action] = (
        [act.StrategyPlay(player_id=pid, initiative=i) for i in unplayed]
        if unplayed
        else [act.TurnPass(player_id=pid)]
    )
    return [
        *first,
        *lt.action_phase_extras(obs, ctx),
        *lc.turn_actions(scan),
    ]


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
        return [act.PhaseStep(player_id=pid)] if s.active_player_id == pid else []
    if status.step is StatusStep.SCORE_OBJECTIVES:
        if s.active_player_id == pid and pid not in status.done:
            return [*_status_scores(s, ctx, pid), act.StatusFinishScoring(player_id=pid)]
        return []
    if status_phase.reveal_due(s):
        return [act.StatusReveal(player_id=pid)] if status_phase.revealer(s) == pid else []
    if status.step is StatusStep.REDISTRIBUTE:
        if pid in status.done:
            return []
        player = s.players[pid]
        gained = status.unassigned_cc.get(pid, 0)
        fleet_min = max(fleet_pool.ships_by_system(s, pid).values(), default=0)
        return [
            act.StatusRedistribute(
                player_id=pid,
                tactical=int(pools["tactical"]),
                fleet=int(pools["fleet"]),
                strategic=int(pools["strategic"]),
            )
            for pools in ls.status_redistributions(
                player.tactical_cc, player.fleet_cc, player.strategic_cc, gained, fleet_min
            )
        ]
    # A finished status phase advances by itself (T-0276): nothing left to offer the speaker.
    return []


def _votes(s: GameState, ctx: EngineContext, pid: str) -> list[Action]:
    """Abstain first, then votes for EVERY outcome with each spend variant (all ready voting
    planets, the single strongest one, Predictive Intelligence on top, Executive Order trade
    goods; ``agenda_phase.voting_planets`` / ``single_vote`` / ``predictive_ready`` /
    ``trade_goods_as_votes``). Never a candidate core always refuses: no abstaining when an
    effect forces a vote (Genetic Recombination), no spend that adds up to zero votes. The
    referee still checks the rest (hook-added votes are not modelled)."""
    agenda = s.agenda
    assert agenda is not None
    required = agenda_phase.required_outcomes(s, pid)
    outcomes = [o for o in agenda.outcomes if not required or o in required]
    rows = [
        row
        for row in agenda_phase.voting_planets(s, ctx.registry, pid)
        if not row["exhausted"]
    ]
    own = [str(row["planet"]) for row in rows if not row.get("owner")]
    foreign: dict[str, list[str]] = {}
    for row in rows:
        owner = row.get("owner")
        if owner:
            foreign.setdefault(str(owner), []).append(str(row["planet"]))
    # Absol's Political Secret: at most ``cap`` planets of EACH other player (card text); a
    # "vote with everything" candidate must stay legal for the referee.
    cap = agenda_phase.pax_political_secret_cap(ctx.registry) if foreign else 0
    capped_foreign = [planet for planets in foreign.values() for planet in planets[:cap]]
    every_legal = [*own, *capped_foreign]
    tg = agenda_phase.trade_goods_as_votes(s, pid)
    influence_by_planet = {str(row["planet"]): int(row["influence"]) for row in rows}
    planet_votes = sum(influence_by_planet[planet] for planet in every_legal)
    spends: list[tuple[list[str], bool, int]]
    if agenda_phase.single_vote(s, pid):  # Representative Government: exactly 1 vote
        spends = [([], False, 0)]
    else:
        spends = []
        if every_legal and planet_votes > 0:
            spends.append((every_legal, False, 0))
            if len(every_legal) > 1:
                # One single planet per distinct influence value (largest first, capped):
                # spending exactly one 4 must be reachable, not only the first planet.
                by_value: dict[int, str] = {}
                for planet in every_legal:
                    value = influence_by_planet[planet]
                    if value > 0:
                        by_value.setdefault(value, planet)
                for value in sorted(by_value, reverse=True)[:_MAX_SINGLE_VOTE_VALUES]:
                    spends.append(([by_value[value]], False, 0))
        if capped_foreign:
            # The secret's planets alone (the holder keeps their own planets unexhausted).
            spends.append((capped_foreign, False, 0))
        if (
            agenda_phase.predictive_ready(s, pid)
            and not agenda_phase.no_additional_votes(s, pid)
            and agenda_phase.predictive_votes_allowed(planet_votes + tg)
        ):
            # Predictive Intelligence adds votes only on top of ordinary votes (R57); when the
            # planets add up to 0 votes (e.g. a 0-influence ocean card) it rides on trade goods.
            spends.append((every_legal, True, 0 if planet_votes > 0 else tg))
        if tg > 0:
            # Executive Order (RULES.md 62.25): trade goods count as votes, alone or on top.
            spends.append(([], False, tg))
            if every_legal:
                spends.append((every_legal, False, tg))
    def vote(outcome: str, spend: tuple[list[str], bool, int]) -> act.AgendaVote:
        planets, pi, goods = spend
        return act.AgendaVote(
            player_id=pid, outcome=outcome, planets=list(planets),
            use_predictive=pi, trade_goods=goods,
        )

    abstain: list[Action] = [] if required else [act.AgendaAbstain(player_id=pid)]
    votes: list[Action] = [
        vote(outcome, spend) for outcome in outcomes for spend in spends
    ]
    if len(abstain) + len(votes) <= _MAX_VOTE_CANDIDATES:
        return [*abstain, *votes]
    # Over the bound (many outcomes x many spends): keep the abstain, every full vote and
    # one single-planet vote per outcome, then fill round-robin by spend until the cap.
    # The full votes (round 0) come before the singles (round 1), so with so many outcomes
    # that both do not fit, every outcome still keeps one vote; duplicates never appear.
    kept: list[Action] = list(abstain)
    for index in (0, 1):
        if index >= len(spends):
            continue
        for outcome in outcomes:
            candidate = vote(outcome, spends[index])
            if candidate not in kept and len(kept) < _MAX_VOTE_CANDIDATES:
                kept.append(candidate)
    index = 2
    while len(kept) < _MAX_VOTE_CANDIDATES and index < len(spends):
        for outcome in outcomes:
            candidate = vote(outcome, spends[index])
            if candidate not in kept:
                kept.append(candidate)
            if len(kept) >= _MAX_VOTE_CANDIDATES:
                break
        index += 1
    return kept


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
    chooser = agenda_phase.rider_chooser(s)
    if chooser is not None:
        # R_agenda_phase notes/9: only the chooser orders their own successful riders; the
        # candidates keep the played order, so the default move (first candidate) is that order.
        # The agenda's own decisions come first (T-0780): no rider move while core would refuse
        # choose_rider (``turn_flow.agenda_decisions_reason``).
        if chooser != pid or turn_flow.agenda_decisions_reason(s) is not None:
            return []
        return [
            act.AgendaRider(player_id=pid, card=rider.card)
            for rider in agenda_phase.rider_options(s)
        ]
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
        # Core refuses Continue while anyone is over the action-card hand limit
        # (``turn_flow.require_no_open_decisions``): that player discards first, so the speaker
        # waits instead of offering a candidate core always refuses (T-0028).
        if hand_limit.players_over_limit(s):
            return []
        return [act.AgendaContinue(player_id=pid)]
    # A finished agenda phase advances by itself (T-0276).
    return []
