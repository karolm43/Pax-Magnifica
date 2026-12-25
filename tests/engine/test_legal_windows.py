"""Bot w oknach czasowych: każde okno rozstrzyga własna decyzja ``core``, nie ogólne „OK”.

Regresja: generator zwracał ogólne ``window_respond`` dla okien bez własnej gałęzi — w oknie
``COMBAT_ASSIGN_HITS`` bot pomijał przypisanie strat, a dopełnione okno zostawało otwarte.
"""

from __future__ import annotations

import pytest

from src.core import battle, economy, rules_hooks, space_cannon, timing, turn_flow
from src.core.components import ComponentCategory
from src.core.game_state import (
    ActiveEffect,
    AgendaPhaseState,
    AgendaStep,
    BonusTurn,
    CombatStep,
    ControlType,
    GameState,
    Phase,
    PlayerState,
    ProductionGrant,
    TacticalStep,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.registry import StaticDataRegistry
from src.engine import actions as act
from src.engine.legal import legal_actions
from src.engine.observation import observe
from tests.test_battle import _grid, _rolled_with_hits, _state
from tests.test_production import _grid as _production_grid
from tests.test_production import _state_with_dock_on_jord
from tests.test_space_cannon import _fire_until_hit
from tests.test_space_cannon import _grid as _cannon_grid
from tests.test_space_cannon import _open as _cannon_open
from tests.test_space_cannon import _state as _cannon_state


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def test_passive_auto_passed_bot_is_offered_no_reaction_play(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 5/fix 2: a passive (non-autonomous) bot already in ``pause.passed`` gets no
    reaction plays even with ``reactions=True`` - the core would refuse them anyway.
    Control: the same seat NOT passed IS offered the rider."""
    from src.core import reaction_pause
    from tests.test_reactions_agenda import DIRECTIVE, LAW, _revealed

    state = _revealed(registry, [LAW, DIRECTIVE], {"p1": ["lead_rider"], "p3": ["salvage"]})
    state.players["p1"].control_type = ControlType.BOT
    state.players["p1"].bot_autonomy = False  # passive bot: enumeration only via reactions=True
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    ctx = act.EngineContext(registry=registry, grid=_grid(), now=101.0)

    def offered_lead_rider(s: GameState) -> bool:
        candidates = legal_actions(observe(s, ctx, "p1"), ctx, reactions=True)
        return any("lead_rider" in a.model_dump_json() for a in candidates)

    # The passive seat was auto-passed at open; undo it for the control.
    state.reaction_pause.passed = [pid for pid in state.reaction_pause.passed if pid != "p1"]
    assert offered_lead_rider(state)  # control: still to answer -> offered
    state.reaction_pause.passed = [*state.reaction_pause.passed, "p1"]  # auto-passed
    assert not offered_lead_rider(state)
    # Not asked in this window at all: playability alone would still offer the rider
    # (its window is open), so only the legal enumeration gate keeps it out.
    state.reaction_pause.passed = [pid for pid in state.reaction_pause.passed if pid != "p1"]
    state.reaction_pause.eligible = ["p3"]
    assert not offered_lead_rider(state)



def test_assign_hits_window_yields_battle_assign(registry: StaticDataRegistry) -> None:
    rolled = _rolled_with_hits(registry, {"p1": {"cruiser": 6}, "p2": {"cruiser": 6}})
    window = rolled.pending_window
    assert window is not None and window.window_type is WindowType.COMBAT_ASSIGN_HITS
    pid = window.current_responder
    assert pid is not None
    ctx = act.EngineContext(registry=registry, grid=_grid())

    candidates = legal_actions(observe(rolled, ctx, pid), ctx)

    assert candidates and all(a.kind == "battle_assign" for a in candidates)
    after = act.apply_action(rolled, ctx, candidates[0])
    assert after.active_combat is not None
    assert after.active_combat.pending_hits[pid] == 0


def test_raid_choice_pending_blocks_battle_assign(registry: StaticDataRegistry) -> None:
    """T-0506 attempt 3: while Argent's Raid Formation choice is pending, the bot must not
    offer the assigner a ``battle_assign`` (core refuses it - the raid damage lands before
    hit assignment); the offer owner's accept is offered instead, and assigning returns
    once the choice is answered."""
    from src.core.state_grid import grid_from_state
    from tests.factions.test_argent import _afb_combat, _afb_roll
    from tests.factions.test_argent import _apply as _raid_apply
    from tests.factions.test_argent import _state as _argent_state

    rules_hooks.bind_registry(registry)
    rules_hooks.ensure_loaded()
    state = _afb_combat(_argent_state(registry), {"destroyer": 1},
                        {"fighter": 1, "dreadnought": 3}, [_afb_roll([9, 9, 1, 1])])
    out = _raid_apply(state, registry)  # 2 hits vs 1 fighter: excess 1, choice deferred
    grid = grid_from_state(out, registry)
    ctx = act.EngineContext(registry=registry, grid=grid)
    # The assigner starts: core surfaces the Raid Formation choice instead of assigning.
    out = battle.assign_combat_hits(out, grid, registry, "p2", sustain={},
                                    destroy={"fighter": 1}, destroy_damaged={})
    offer = next(o for o in out.pending_offers if o.player_id == "p1")

    assigner = legal_actions(observe(out, ctx, "p2"), ctx)
    assert not any(a.kind == "battle_assign" for a in assigner)

    owner = legal_actions(observe(out, ctx, "p1"), ctx)
    assert any(a.kind == "offer_accept" for a in owner)

    answered = act.apply_action(
        out, ctx,
        act.OfferAccept(player_id="p1", offer_id=offer.id, params={"ships": ["dreadnought#0"]}),
    )
    assigner = legal_actions(observe(answered, ctx, "p2"), ctx)
    assert any(a.kind == "battle_assign" for a in assigner)


@pytest.mark.parametrize(
    ("window_type", "kind"),
    [
        (WindowType.SPACE_CANNON, "space_cannon_pass"),
        (WindowType.COMBAT_RETREAT, "battle_announce_retreat"),
        (WindowType.CAPACITY, "capacity_resolve"),
        # FLEET_POOL: test_actions_parity.test_fleet_pool_resolve_matches_http
    ],
)
def test_windows_offer_their_own_decision(
    registry: StaticDataRegistry, window_type: WindowType, kind: str
) -> None:
    """B5: okno ma własną decyzję core (pas Space Cannon / walka dalej / usunięcie nadwyżki)."""
    state = timing.open_window(_state(), window_type, ["p1"])
    ctx = act.EngineContext(registry=registry, grid=_grid())

    candidates = legal_actions(observe(state, ctx, "p1"), ctx)

    assert candidates and candidates[0].kind == kind


def test_minister_of_policy_deal_has_a_legal_answer_and_does_not_stall() -> None:
    """PAX Minister of Policy: the sequential deal gives the owner an answer at every step, so an
    all-bot status phase with 4 players reaches REDISTRIBUTE (T-0198 review)."""
    import random

    from src.core import objectives, rules_hooks, turn_flow, variants
    from src.core.game_state import StatusStep, SystemState
    from src.core.hex_grid import HexGrid
    from tests.pax_kit import bound_registry

    pax = StaticDataRegistry(content_set=variants.PAX)
    state = GameState(
        phase=Phase.ACTION,
        round_number=1,
        seating_order=["p1", "p2", "p3", "p4"],
        speaker_id="p1",
        active_player_id="p1",
        players={
            pid: PlayerState(
                player_id=pid, color=pid,
                strategy_cards=cards,
            )
            for pid, cards in (
                ("p1", [1, 2]), ("p2", [3, 4]), ("p3", [5, 6]), ("p4", [7, 8]),
            )
        },
        systems={"101": SystemState(position="101", system_id="1")},
    )
    with bound_registry(pax):
        rules_hooks.ensure_loaded()
        state = objectives.setup_objectives(state, pax, random.Random(7))
        status = turn_flow.next_phase(state)
        assert status.phase is Phase.STATUS and status.status is not None
        status.decks.content_set = variants.PAX
        status.decks.agenda_laws["minister_policy"] = "p1"
        cards = sorted(pax.catalog.all(ComponentCategory.ACTION_CARD))[:5]
        status.decks.action_card_deck = list(cards)
        ctx = act.EngineContext(registry=pax, grid=HexGrid())

        for _ in range(len(status.players)):  # step 1: every seat finishes scoring
            pid = status.active_player_id
            assert pid is not None
            legal = legal_actions(observe(status, ctx, pid), ctx)
            finish = [a for a in legal if a.kind == "status_finish_scoring"]
            assert finish, f"{pid} has no status action: {[a.kind for a in legal]}"
            status = act.apply_action(status, ctx, finish[0])

        reveal = legal_actions(observe(status, ctx, "p1"), ctx)  # step 2: p1 is the speaker
        assert [a.kind for a in reveal] == ["status_reveal"]
        status = act.apply_action(status, ctx, reveal[0])

        assert status.status is not None
        assert status.status.step == StatusStep.REVEAL_OBJECTIVE  # the deal waits for p1
        for _ in range(len(status.players) + 2):
            phase_state = status.status
            assert phase_state is not None
            if phase_state.step == StatusStep.REDISTRIBUTE:
                break
            legal = legal_actions(observe(status, ctx, "p1"), ctx)
            accepts = [a for a in legal if a.kind == "offer_accept"]
            assert accepts, f"the deal has no legal answer: {[a.kind for a in legal]}"
            status = act.apply_action(status, ctx, accepts[0])

        final = status.status
        assert final is not None and final.step == StatusStep.REDISTRIBUTE, (
            final.log if final is not None else []
        )
        hands = {pid: len(status.players[pid].private.action_cards) for pid in status.players}
        assert hands["p1"] == 2, hands
        assert [hands[pid] for pid in ("p2", "p3", "p4")] == [1, 1, 1], hands


def test_research_offer_gain_mode_picks_available_tech() -> None:
    """Research Grant Reallocation (obowiązkowe „gain any 1 technology”): bot nie może odmówić."""
    from src.engine.legal import _minimal_params

    tree = [{"id": "neural", "status": "owned"}, {"id": "gravity", "status": "available"}]
    gain = [{"key": "research", "kind": "research", "research": {"gain": {}, "tree": tree}}]
    may = [{"key": "research", "kind": "research", "research": {"tree": tree}}]

    assert _minimal_params(gain) == {"research": {"tech": "gravity"}}
    assert _minimal_params(may) == {"research": {"tech": None}}


def test_replaced_research_offer_unpayable_yields_research_decline(
    registry: StaticDataRegistry,
) -> None:
    """A replaced research (Propagation) that cannot pay is a declined research, not an
    attempt without a technology: mandatory and optional offers both answer ``tech: None``."""
    from src.core import research_offer, rules_hooks

    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(registry)
    try:
        rules_hooks.ensure_loaded()
        state = GameState(
            phase=Phase.ACTION,
            active_player_id="p1",
            seating_order=["p1", "p2"],
            players={
                "p1": PlayerState(player_id="p1", color="red", faction="nekro", trade_goods=0),
                "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
            },
        )
        research_offer.begin(state, "p1", "f_researched", 4, trade_goods_only=True)
        ctx = act.EngineContext(registry=registry, grid=_grid())
        accepts = [
            action
            for action in legal_actions(observe(state, ctx, "p1"), ctx)
            if isinstance(action, act.OfferAccept)
        ]
        assert len(accepts) == 1
        assert accepts[0].params == {"research": {"tech": None}}

        optional = state.clone()
        optional.pending_offers = [
            offer.model_copy(update={"mandatory": False}) for offer in optional.pending_offers
        ]
        actions = legal_actions(observe(optional, ctx, "p1"), ctx)
        assert any(isinstance(action, act.OfferDecline) for action in actions)
        optional_accepts = [
            action for action in actions if isinstance(action, act.OfferAccept)
        ]
        assert len(optional_accepts) == 1
        assert optional_accepts[0].params == {"research": {"tech": None}}
    finally:
        rules_hooks.bind_registry(previous)


def test_research_payloads_pay_with_planets_then_trade_goods() -> None:
    """Bot bada technologię kartą Technology: zapłata planetami (centralny ``pick_payment``:
    najmniejsza strata, identyfikatory rosnąco - T-0902), reszta TG."""
    from src.engine.legal import research_payloads

    tree = [{"id": "nm", "status": "available"}, {"id": "gd", "status": "locked"}]
    options = {"tree": tree, "cost": 4, "planets": {"a": 1, "b": 2}, "trade_goods": 2,
               "trade_good_value": 1}
    assert research_payloads(options) == [{"tech": "nm", "planets": ["a", "b"], "trade_goods": 1}]
    assert research_payloads({**options, "trade_goods": 0}) == []  # nie stać
    assert research_payloads({**options, "cost": 0}) == [{"tech": "nm"}]  # primary za darmo


def test_technology_secondary_bot_researches(registry: StaticDataRegistry) -> None:
    """Okno secondary Technology: bot ma pas i warianty badania; wariant faktycznie bada."""
    from src.core.game_state import GameState, Phase, PlayerState, SystemState, TimingWindow
    from src.core.strategy_cards import technology as technology_card

    state = GameState(
        phase=Phase.ACTION, active_player_id="p1", seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol"),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol", trade_goods=8),
        },
        systems={"102": SystemState(position="102", system_id="19")},
        rng_seed=7,
    )
    state.pending_window = TimingWindow(
        window_type=WindowType.STRATEGY_SECONDARY, queue=["p2"],
        context={"initiative": technology_card.INITIATIVE},
    )
    ctx = act.EngineContext(registry=registry, grid=_grid())

    candidates = legal_actions(observe(state, ctx, "p2"), ctx)

    assert candidates[0] == act.StrategySecondary(player_id="p2", execute=False)
    research = [a for a in candidates[1:] if isinstance(a, act.StrategySecondary)]
    assert research and all(a.execute and a.payload["trade_goods"] == 4 for a in research)
    choice = research[0]
    after = act.apply_action(state, ctx, choice)
    assert choice.payload["tech"] in after.players["p2"].technologies
    assert after.players["p2"].trade_goods == 4


def _bots(state: GameState, *pids: str) -> GameState:
    for pid in pids:
        state.players[pid].control_type = ControlType.BOT
    return state


def test_defender_bot_rolls_its_own_side(registry: StaticDataRegistry) -> None:
    """Per-side rolls: a human attacker rolls theirs, the defending bot then rolls its own."""
    grid = _grid()
    ctx = act.EngineContext(registry=registry, grid=grid)
    started = battle.start_combat(
        _bots(_state({"p1": {"cruiser": 2}, "p2": {"cruiser": 2}}), "p2"), grid, registry
    )
    assert started.active_combat is not None and started.active_combat.step is CombatStep.ROLL
    human_rolled = battle.roll_round(started, grid, registry, "p1")

    candidates = legal_actions(observe(human_rolled, ctx, "p2"), ctx)

    assert [a.kind for a in candidates] == ["battle_roll"]
    after = act.apply_action(human_rolled, ctx, candidates[0])
    combat = after.active_combat
    assert combat is not None and combat.step is not CombatStep.ROLL
    # The attacker already rolled: nothing left for it at this step.
    assert legal_actions(observe(human_rolled, ctx, "p1"), ctx) == []


def test_attacker_bot_rolls_only_its_own_side(registry: StaticDataRegistry) -> None:
    grid = _grid()
    ctx = act.EngineContext(registry=registry, grid=grid)
    started = battle.start_combat(
        _bots(_state({"p1": {"cruiser": 2}, "p2": {"cruiser": 2}}), "p1"), grid, registry
    )
    (roll,) = legal_actions(observe(started, ctx, "p1"), ctx)

    after = act.apply_action(started, ctx, roll)

    combat = after.active_combat
    assert combat is not None and combat.step is CombatStep.ROLL
    assert set(combat.side_rolls) == {"p1"}  # the human defender still clicks their own roll


def test_defender_bot_fires_anti_fighter_barrage(registry: StaticDataRegistry) -> None:
    grid = _grid()
    ctx = act.EngineContext(registry=registry, grid=grid)
    started = battle.start_combat(
        _bots(_state({"p1": {"fighter": 2, "carrier": 1}, "p2": {"destroyer": 1}}), "p2"),
        grid,
        registry,
    )
    assert started.active_combat is not None and started.active_combat.step is CombatStep.AFB

    candidates = legal_actions(observe(started, ctx, "p2"), ctx)

    assert [a.kind for a in candidates] == ["battle_afb"]
    after = act.apply_action(started, ctx, candidates[0])
    assert after.active_combat is None or after.active_combat.step is not CombatStep.AFB


def _afb_choice_battle(
    registry: StaticDataRegistry,
    units: dict[str, dict[str, int]] | None = None,
) -> tuple[GameState, HexGrid, act.EngineContext]:
    """A space battle at the AFB step where BOTH seats have an extra-dice source (Ambuscade)."""
    grid = _grid()
    ctx = act.EngineContext(registry=registry, grid=grid)
    state = _state(units or {"p1": {"destroyer": 2}, "p2": {"destroyer": 2}})
    state.active_effects = [
        ActiveEffect(
            id="eff-afb-1", key="promissory_notes:ambuscade:die", scope="game", owner="p1"
        ),
        ActiveEffect(
            id="eff-afb-2", key="promissory_notes:ambuscade:die", scope="game", owner="p2"
        ),
    ]
    started = battle.start_combat(state, grid, registry)
    combat = started.active_combat
    assert combat is not None and combat.step is CombatStep.AFB
    return started, grid, ctx


def _kinds(state: GameState, ctx: act.EngineContext, pid: str) -> list[str]:
    return [a.kind for a in legal_actions(observe(state, ctx, pid), ctx)]


def test_afb_both_sides_pick_and_still_get_a_legal_action(
    registry: StaticDataRegistry,
) -> None:
    """A seat that already stored its AFB extra-die pick is NOT still choosing.

    Regression (T-0190, fuzz mixed seeds 9/16/42, PAX Plasma Scoring): both seats had an
    extra-dice source and both had picked, yet each withheld the other's ``battle_afb`` as if the
    other were still choosing - nobody had a legal action and the AFB step deadlocked.
    """
    started, grid, ctx = _afb_choice_battle(registry)
    for pid in ("p1", "p2"):
        started = battle.set_afb_picks(
            started, grid, registry, pid, {"promissory_notes:ambuscade": "destroyer"}
        )
    combat = started.active_combat
    assert combat is not None and combat.step is CombatStep.AFB
    assert set(combat.afb_picks) == {"p1", "p2"}

    for pid in ("p1", "p2"):
        kinds = _kinds(started, ctx, pid)
        assert "battle_afb" in kinds, f"{pid} has no legal action in the AFB step: {kinds}"

    fired = legal_actions(observe(started, ctx, "p2"), ctx)[0]
    after = act.apply_action(started, ctx, fired)
    assert after.active_combat is None or after.active_combat.step is not CombatStep.AFB


def test_afb_one_pick_missing_blocks_everybodys_fire(
    registry: StaticDataRegistry,
) -> None:
    """While ONE seat still has its extra-dice choice, NOBODY fires (it would skip that choice).

    p1 picked, p2 did not: p1 has no action (its pick is stored, firing is blocked) and p2 is
    offered only ``afb_extra_dice`` - not ``battle_afb`` with the AUTO fallback (T-0190 review).
    """
    started, grid, ctx = _afb_choice_battle(registry)
    started = battle.set_afb_picks(
        started, grid, registry, "p1", {"promissory_notes:ambuscade": "destroyer"}
    )

    assert _kinds(started, ctx, "p1") == []
    assert set(_kinds(started, ctx, "p2")) == {"afb_extra_dice"}


def test_afb_no_pick_yet_nobody_fires(registry: StaticDataRegistry) -> None:
    """Before ANY pick both seats choose first; no ``BattleAfb`` is generated for either side."""
    started, _, ctx = _afb_choice_battle(registry)

    for pid in ("p1", "p2"):
        kinds = _kinds(started, ctx, pid)
        assert set(kinds) == {"afb_extra_dice"}
        assert "battle_afb" not in kinds


def test_afb_source_without_an_afb_unit_is_not_a_choice(
    registry: StaticDataRegistry,
) -> None:
    """A source on a fleet with no AFB unit cannot be assigned - the other side may still fire.

    Fuzz mixed seed 9: the defender had Plasma Scoring but only a carrier/dreadnought, so its
    ``afb_extra_dice`` generator returned nothing; treating it as "still choosing" would deadlock.
    """
    started, grid, ctx = _afb_choice_battle(
        registry, {"p1": {"destroyer": 2}, "p2": {"carrier": 1}}
    )
    started = battle.set_afb_picks(
        started, grid, registry, "p1", {"promissory_notes:ambuscade": "destroyer"}
    )

    assert "battle_afb" in _kinds(started, ctx, "p1")
    # p2 may fire for the pair even though it has no AFB dice of its own.
    assert "battle_afb" in _kinds(started, ctx, "p2")
    assert "afb_extra_dice" not in _kinds(started, ctx, "p2")


# --- Dodatkowa akcja spasowanego gracza (Puppets on a String, Jupiter Brain) -------------------


def _bonus_state(*, not_a_turn: bool, took_action: bool) -> GameState:
    """Faza akcji, p1 aktywny i JUŻ spasowany, z dodatkową akcją (``bonus_turn``).

    ``not_a_turn=True`` = Puppets on a String (akcja poza turą; pas JEST tą akcją),
    ``False`` = Jupiter Brain (dodatkowa akcja na koniec normalnej tury).
    """
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", passed=True,
                took_action_this_turn=took_action,
            ),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems={},
        rng_seed=3,
        bonus_turn=BonusTurn(player="p1", not_a_turn=not_a_turn),
    )


def test_jupiter_brain_passed_player_never_gets_a_second_pass(
    registry: StaticDataRegistry,
) -> None:
    """Spasowany gracz z dodatkową akcją (Jupiter Brain) nie dostaje idempotentnego pasa.

    Drugi ``pass_turn`` nie zmienia stanu, więc bot powtarzałby go w kółko (arena: step_limit).
    Wyjściem jest ``turn_end``: ``end_turn`` przyjmuje go także bez wykonanej akcji, bo dodatkowa
    akcja przyszła PO turze gracza (T-0016, arena seed 1/2).
    """
    state = _bonus_state(not_a_turn=False, took_action=False)
    ctx = act.EngineContext(registry=registry, grid=_grid())

    candidates = legal_actions(observe(state, ctx, "p1"), ctx)

    assert "turn_pass" not in [a.kind for a in candidates]
    # R65.4: the first candidate is the safe default - the bonus action is closed at once.
    assert candidates[0].kind == "turn_end"
    after = act.apply_action(state, ctx, candidates[0])
    assert after.bonus_turn is None
    assert after.active_player_id == "p2"


def test_jupiter_brain_bonus_action_ends_with_turn_end(
    registry: StaticDataRegistry,
) -> None:
    """Po wykonaniu dodatkowej akcji kończy ją ``turn_end`` (pierwszy = bezpieczny domyślny)."""
    state = _bonus_state(not_a_turn=False, took_action=True)
    ctx = act.EngineContext(registry=registry, grid=_grid())

    candidates = legal_actions(observe(state, ctx, "p1"), ctx)

    assert candidates[0] == act.TurnEnd(player_id="p1")
    assert "turn_pass" not in [a.kind for a in candidates]
    after = act.apply_action(state, ctx, candidates[0])
    assert after.bonus_turn is None
    assert after.active_player_id == "p2"


def test_a_seats_own_mandatory_offer_precedes_its_hit_assignment(
    registry: StaticDataRegistry,
) -> None:
    """Courageous to the End's pick is answered before the hit assignment it gates.

    The generator offered ``battle_assign`` for the same seat (core refused it with "the
    destroyed ships must be chosen first") and the game stalled (fuzz siege seed 928).
    """
    from src.core import active_effects, triggers
    from src.core.game_events import Duration, GameEvent, Moment

    state = _rolled_with_hits(registry, {"p1": {"cruiser": 6}, "p2": {"cruiser": 6}})
    window = state.pending_window
    assert window is not None and window.window_type is WindowType.COMBAT_ASSIGN_HITS
    responder = window.current_responder
    assert responder is not None
    attacker = next(p for p in ("p1", "p2") if p != responder)
    active_effects.add_effect(
        state, "action_cards:courageous_pick", Duration.COMBAT, owner=attacker,
        data={"target": responder},
    )
    triggers.fire(
        state, GameEvent.ACTION_CARD_PLAYED, Moment.AFTER, subject=attacker,
        ctx={"player": attacker, "card": battle.COURAGEOUS_PICK, "target": responder,
             "hits": 1},
    )
    ctx = act.EngineContext(registry=registry, grid=_grid())

    candidates = legal_actions(observe(state, ctx, responder), ctx)

    assert candidates and all(a.kind == "offer_accept" for a in candidates)
    after = act.apply_and_settle(state, ctx, candidates[0])
    assert not any(o.ctx.get("card") == battle.COURAGEOUS_PICK for o in after.pending_offers)


def test_no_turn_end_when_every_turn_is_over(registry: StaticDataRegistry) -> None:
    """Everyone passed and the turn went to the speaker: ``turn_end`` is no longer a move.

    In this situation the only expected move is the phase transition; when something still
    blocks it (here p3 is over the action card hand limit) the speaker has no move at all and
    the blocking seat does. The generator used to offer the empty ``turn_end``, which a random
    bot repeated 20 times (arena seed 1).
    """
    from src.core.game_state import TurnEndWindow

    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p1",
        players={p: PlayerState(player_id=p, passed=True) for p in ("p1", "p2", "p3")},
    )
    state.turn_end_window = TurnEndWindow(
        ended_player="p1", ended_passed=True, next_player=None
    )
    state.players["p3"].private.action_cards = ["sabo1"] * 8  # over the hand limit
    ctx = act.EngineContext(registry=registry, grid=_grid())

    assert not turn_flow.can_advance_phase(state)  # p3 still has to discard
    assert "turn_end" not in [a.kind for a in legal_actions(observe(state, ctx, "p1"), ctx)]
    assert "discard_excess" in [
        a.kind for a in legal_actions(observe(state, ctx, "p3"), ctx)
    ]


def test_puppets_bonus_action_still_passes(registry: StaticDataRegistry) -> None:
    """Puppets on a String: pas JEST dodatkową akcją - zachowanie bez zmian (nie idempotentne)."""
    state = _bonus_state(not_a_turn=True, took_action=False)
    ctx = act.EngineContext(registry=registry, grid=_grid())

    candidates = legal_actions(observe(state, ctx, "p1"), ctx)

    assert candidates[0] == act.TurnPass(player_id="p1")
    assert "turn_end" not in [a.kind for a in candidates]
    after = act.apply_action(state, ctx, candidates[0])
    assert after != state  # the pass IS the bonus action (marks it as taken)
    assert after.players["p1"].took_action_this_turn is True
    assert after.players["p1"].passed is True
    # The bonus is then closed with ``turn_end`` (not another pass).
    following = legal_actions(observe(after, ctx, "p1"), ctx)
    assert following[0] == act.TurnEnd(player_id="p1")


# --- T-0028: the three candidates core refused as the default move ----------------------------


def test_space_cannon_neutral_hits_belong_to_the_speaker(
    registry: StaticDataRegistry,
) -> None:
    """The SPEAKER assigns neutral hits (R_neutral_units notes/10.1); the generator asked only
    ``pending.target``, so nobody could answer the window (fuzz agenda seed 4, T-0028)."""
    state = _cannon_state(
        active="p3", pds={"p3": 6}, ships={NEUTRAL_PLAYER_ID: {"destroyer": 1}}
    )
    state.speaker_id = "p1"
    fired = _fire_until_hit(_cannon_open(state, registry), registry, "p3", NEUTRAL_PLAYER_ID)
    pending = space_cannon.pending_hits(fired)
    assert pending is not None and pending.target == NEUTRAL_PLAYER_ID
    ctx = act.EngineContext(registry=registry, grid=_cannon_grid())

    assert legal_actions(observe(fired, ctx, "p3"), ctx) == []  # the shooter, not the target
    assert legal_actions(observe(fired, ctx, "p2"), ctx) == []  # not the speaker
    candidates = legal_actions(observe(fired, ctx, "p1"), ctx)
    assert candidates and all(c.kind == "space_cannon_assign" for c in candidates)
    assert {getattr(c, "target", None) for c in candidates} == {NEUTRAL_PLAYER_ID}

    after = act.apply_action(fired, ctx, candidates[0])
    assert space_cannon.pending_hits(after) is None


def test_a_production_order_takes_a_ship_from_the_board_when_the_pool_is_empty(
    registry: StaticDataRegistry,
) -> None:
    """R_component_limitations: a mandatory Sling Relay grant must be answerable by taking the
    only producible ship (the already deployed flagship) from the board.

    The generator used to reject every order whose reinforcement pool was short - a second
    implementation of the board-source rule - so the card was offered and then had no answer
    (fuzz QA seed 87, T-0040).
    """
    from src.core.game_state import SystemState

    state = _state_with_dock_on_jord(trade_goods=8)
    state.systems["001"] = SystemState(
        position="001", system_id="19", space_units={"p1": {"flagship": 1}}
    )
    state.production_grant = ProductionGrant(
        player_id="p1", position="000", units=1, free=True, ships_only=True,
        source="Sling Relay", mandatory=True,
    )
    ctx = act.EngineContext(registry=registry, grid=_production_grid())

    candidates = legal_actions(observe(state, ctx, "p1"), ctx)

    produces = [c for c in candidates if c.kind == "tactical_produce"]
    assert produces
    flagship = next(
        c for c in produces if any(o.base_type == "flagship" for o in c.orders)
    )
    assert flagship.orders[0].sources == ("001|space",)
    after = act.apply_action(state, ctx, flagship)
    assert after.production_grant is None
    assert after.systems["001"].space_units.get("p1", {}).get("flagship", 0) == 0
    assert after.systems["000"].space_units["p1"]["flagship"] == 1


def test_a_mandatory_production_grant_offers_no_skip(registry: StaticDataRegistry) -> None:
    """Sling Relay production is mandatory: core refuses ``production_skip``, so the generator
    must not hand it a default candidate it always rejects (T-0028)."""
    state = _state_with_dock_on_jord()
    state.production_grant = ProductionGrant(
        player_id="p1", position="000", units=1, free=True, ships_only=True,
        source="Sling Relay", mandatory=True,
    )
    ctx = act.EngineContext(registry=registry, grid=_production_grid())

    candidates = legal_actions(observe(state, ctx, "p1"), ctx)

    assert candidates and "production_skip" not in [c.kind for c in candidates]
    after = act.apply_action(state, ctx, candidates[0])  # the first one is accepted
    assert after.production_grant is None

    optional = _state_with_dock_on_jord()
    optional.production_grant = ProductionGrant(
        player_id="p1", position="000", units=1, free=True, ships_only=True,
        source="Freelancers", mandatory=False,
    )
    optional_candidates = legal_actions(observe(optional, ctx, "p1"), ctx)
    assert optional_candidates[0].kind == "production_skip"  # "you may" - the safe default


def test_a_mandatory_grant_payable_only_with_commodities_stays_answerable(
    registry: StaticDataRegistry,
) -> None:
    """Sling Relay opened thanks to commodities-as-trade-goods must stay answerable in its grant
    window: the legal generator used to check the budget without the opt-in, so a mandatory
    grant with no ready planet and no trade goods had no answer at all (fuzz PAX mixed seed 16,
    RULES.md 43.1a - the same payment rule as the ACTION's own spend form)."""
    rules_hooks.bind_registry(registry)
    state = _state_with_dock_on_jord(exhausted=True)  # nothing ready to pay with
    player = state.players["p1"]
    player.faction = "keleresa"  # Xander Alexin Victori III, a ready agent, lends commodities
    player.commodities = 1
    state.production_grant = ProductionGrant(
        player_id="p1", position="000", units=1, free=True, ships_only=True,
        source="Sling Relay", mandatory=True,
    )
    assert economy.spendable_trade_goods(state, "p1") == 0  # no opt-in: no trade goods
    assert economy.lendable_commodities(state, "p1") == 1
    ctx = act.EngineContext(registry=registry, grid=_production_grid())

    candidates = legal_actions(observe(state, ctx, "p1"), ctx)

    produces = [c for c in candidates if c.kind == "tactical_produce"]
    assert produces  # the mandatory grant has an answer...
    assert all(c.commodities_as_trade_goods for c in produces)  # ...only with the opt-in
    after = act.apply_action(state, ctx, produces[0])
    assert after.production_grant is None
    assert after.players["p1"].commodities == 0  # the commodity paid the ship


def test_agenda_continue_waits_for_a_foreign_discard() -> None:
    """Core refuses Continue while anyone is over the action-card hand limit (the hand count is
    public, so a projection sees it); the speaker waits instead of offering a refused default
    (T-0028)."""
    state = GameState(
        phase=Phase.AGENDA,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        custodians_removed=True,
        players={p: PlayerState(player_id=p, color=p) for p in ("p1", "p2", "p3")},
        agenda=AgendaPhaseState(step=AgendaStep.RESOLVED),
    )
    ctx = act.EngineContext(registry=StaticDataRegistry(), grid=_grid())

    assert [c.kind for c in legal_actions(observe(state, ctx, "p2"), ctx)] == ["agenda_continue"]

    state.players["p1"].private.action_cards = ["x"] * 8
    assert legal_actions(observe(state, ctx, "p2"), ctx) == []
    assert [c.kind for c in legal_actions(observe(state, ctx, "p1"), ctx)][0] == "discard_excess"


# --- T-0196: the three Absol agendas that used to resolve as text only ---------------------


def _pax_agenda_state(pax: StaticDataRegistry, card: str) -> GameState:
    from tests.test_pax_agendas_0 import _agenda_state, _by_planet, _three_planets

    return _agenda_state(
        pax, card=card, owners=_by_planet(_three_planets(pax))
    )


def _answer_agenda_with_bots(
    state: GameState, pax: StaticDataRegistry, ctx: act.EngineContext, limit: int = 12
) -> GameState:
    """Every pending agenda decision is answered by the bot's own legal move (no stall)."""
    for _ in range(limit):
        if not state.pending_offers:
            return state
        offer = state.pending_offers[0]
        legal = legal_actions(observe(state, ctx, offer.player_id), ctx)
        accepts = [action for action in legal if action.kind == "offer_accept"]
        assert accepts, f"{offer.player_id} has no answer: {[a.kind for a in legal]}"
        state = act.apply_action(state, ctx, accepts[0])
    return state


def _vote_for_bot(
    state: GameState, pax: StaticDataRegistry, votes: dict[str, str]
) -> GameState:
    from src.core import agenda_phase
    from tests.test_pax_agendas_0 import _planet_of

    state = agenda_phase.reveal_agenda(state, pax, "p2")
    for pid in agenda_phase.vote_order(state):
        state = agenda_phase.cast_vote(
            state, pax, pid, votes[pid], [_planet_of(state, pid)]
        )
    return agenda_phase.confirm_outcome(state, pax, "p2")


def test_unconventional_measures_windows_have_legal_bot_answers() -> None:
    """T-0196: the pool choice ("For") and the strategy-card choice ("Against") never stall."""
    from src.core import agenda_phase, rules_hooks, variants
    from src.core.game_state import Phase
    from tests.pax_kit import bound_registry

    pax = StaticDataRegistry(content_set=variants.PAX)
    ctx = act.EngineContext(registry=pax, grid=HexGrid())
    with bound_registry(pax):
        rules_hooks.ensure_loaded()
        for_outcome = _vote_for_bot(
            _pax_agenda_state(pax, "unconventional"),
            pax, {"p1": "for", "p2": "against", "p3": "for"},
        )
        for_outcome.players["p2"].cc_reinf = 3
        for_outcome = _answer_agenda_with_bots(for_outcome, pax, ctx)
        assert not for_outcome.pending_offers

        against = _vote_for_bot(
            _pax_agenda_state(pax, "unconventional"),
            pax, {"p1": "against", "p2": "against", "p3": "for"},
        )
        against = _answer_agenda_with_bots(against, pax, ctx)
        assert not against.pending_offers
        assert against.exhausted_pool_strategy_cards  # the bot picked a card
        assert agenda_phase.continue_agenda(against, pax, "p2").phase is Phase.AGENDA


def test_wormhole_reconstruction_against_windows_have_legal_bot_answers() -> None:
    """T-0196: the top "For" voter places each taken token through the bot's legal move."""
    from src.core import agenda_phase, rules_hooks, variants
    from src.core.game_state import Phase, SystemState
    from tests.pax_kit import bound_registry

    pax = StaticDataRegistry(content_set=variants.PAX)
    state = _pax_agenda_state(pax, "wormhole_recon")
    state.systems["101"].system_id = "39"  # alpha
    state.systems["103"] = SystemState(position="103", system_id="40")  # beta
    ctx = act.EngineContext(registry=pax, grid=HexGrid())
    with bound_registry(pax):
        rules_hooks.ensure_loaded()
        state = _vote_for_bot(
            state, pax, {"p1": "against", "p2": "against", "p3": "against"}
        )
        state = _answer_agenda_with_bots(state, pax, ctx)
        assert not state.pending_offers
        placed = [
            token
            for position in ("101", "103")
            for token in state.systems[position].command_tokens
        ]
        assert sorted(placed) == ["p1", "p2", "p3"]  # the speaker placed every token
        assert agenda_phase.continue_agenda(state, pax, "p2").phase is Phase.AGENDA


def test_wormhole_research_windows_have_legal_bot_answers() -> None:
    """T-0196: research, ship losses, token returns and the top voter's gain never stall."""
    from src.core import agenda_phase, rules_hooks, variants
    from src.core.game_state import Phase, SystemState
    from tests.pax_kit import bound_registry

    pax = StaticDataRegistry(content_set=variants.PAX)
    ctx = act.EngineContext(registry=pax, grid=HexGrid())
    with bound_registry(pax):
        rules_hooks.ensure_loaded()
        for_state = _pax_agenda_state(pax, "wormhole_research")
        for_state.systems["103"] = SystemState(
            position="103", system_id="39", space_units={"p1": {"cruiser": 1}}
        )
        for_state.systems["105"] = SystemState(
            position="105", system_id="17", space_units={"p2": {"carrier": 1}}
        )
        for_state = _vote_for_bot(
            for_state, pax, {"p1": "for", "p2": "for", "p3": "for"}
        )
        for_state = _answer_agenda_with_bots(for_state, pax, ctx)
        assert not for_state.pending_offers
        assert agenda_phase.continue_agenda(for_state, pax, "p2").phase is Phase.AGENDA

        from tests.test_pax_agendas_0 import _against_owners, _agenda_state

        against = _agenda_state(
            pax, card="wormhole_research", owners=_against_owners(pax)
        )
        against.systems["101"].system_id = "39"
        against.systems["101"].space_units = {"p1": {"cruiser": 1}}
        against.players["p2"].tactical_cc = 1
        against.players["p3"].tactical_cc = 1
        against = _vote_for_bot(
            against, pax, {"p1": "for", "p2": "against", "p3": "against"}
        )
        against = _answer_agenda_with_bots(against, pax, ctx)
        assert not against.pending_offers
        assert not against.systems["101"].space_units.get("p1")  # the For voter lost a ship
        assert agenda_phase.continue_agenda(against, pax, "p2").phase is Phase.AGENDA


# --- T-0227: "assign exactly N hits" offers get an accepted bot answer ------------------------


def _first_accepted_offer(
    state: GameState, ctx: act.EngineContext, pid: str
) -> tuple[act.OfferAccept, GameState]:
    """The bot's own offer answers, applied in order like the runner: first accepted one wins."""
    accepts = [
        action
        for action in legal_actions(observe(state, ctx, pid), ctx)
        if isinstance(action, act.OfferAccept)
    ]
    assert accepts, f"{pid} has no offer answer"
    for action in accepts:
        try:
            return action, act.apply_action(state, ctx, action)
        except ValueError:
            continue
    raise AssertionError(
        f"none of the bot's answers was accepted: {[a.params for a in accepts]}"
    )


def test_shval_hits_are_spread_over_the_defenders_planets(pax_registry: StaticDataRegistry) -> None:
    """Sh'val (PAX) needs exactly 3 hits over two planets; a single field at its maximum is not
    enough (2 + 1), so the all-minimum or one-field-max answers used to stall an all-bot game."""
    from src.core import board_graph, rules_hooks
    from src.core.game_state import SystemState, TacticalStep
    from src.core.hooks.factions import sardakk
    from tests.pax_kit import bound_registry

    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="102",
        tactical_step=TacticalStep.MOVEMENT,
        tactical_moved=True,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sardakk"),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
        },
        systems={
            "102": SystemState(
                position="102", system_id="27",  # Starpoint/New Albion
                space_units={"p1": {"cruiser": 3}},  # 3 ships returned = 3 hits
                planet_units={
                    "newalbion": {"p2": {"infantry": 2}},
                    "starpoint": {"p2": {"infantry": 1}},
                },
                planet_owners={"newalbion": "p2", "starpoint": "p2"},
            ),
        },
    )
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(None)
    try:
        with bound_registry(pax_registry):
            rules_hooks.ensure_loaded()
            sardakk.tekklar_conditioning_pax(state, pax_registry, "p1", {"defender": "p2"})
            assert [offer.player_id for offer in state.pending_offers] == ["p2"]
            ctx = act.EngineContext(registry=pax_registry, grid=HexGrid())

            action, after = _first_accepted_offer(state, ctx, "p2")
    finally:
        board_graph.bind_grid_provider(previous)

    assert action.params == {"destroy:newalbion:infantry": 2, "destroy:starpoint:infantry": 1}
    assert not after.pending_offers
    units = after.systems["102"].planet_units
    assert units["newalbion"].get("p2", {}).get("infantry", 0) == 0
    assert units["starpoint"].get("p2", {}).get("infantry", 0) == 0


def test_impulse_core_hits_reach_every_non_fighter_ship(pax_registry: StaticDataRegistry) -> None:
    """Impulse Core (PAX) produces 2 hits into a cruiser + destroyer; each field's maximum is 1,
    so only the pair of them covers the hits and the old generator had no accepted answer."""
    from src.core import active_effects, board_graph, faction_components, rules_hooks
    from src.core.game_events import Duration
    from src.core.game_state import SystemState
    from src.core.hooks.factions import yin
    from tests.pax_kit import bound_registry

    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="yin", technologies=["ic"],
            ),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
        },
        systems={
            "102": SystemState(
                position="102", system_id="27",
                space_units={"p2": {"cruiser": 1, "destroyer": 1}},
            ),
        },
    )
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(None)
    try:
        with bound_registry(pax_registry):
            rules_hooks.ensure_loaded()
            active_effects.add_effect(
                state, yin._IC_HITS, Duration.TURN, owner="p1",
                data={"position": "102", "victim": "p2", "actor": "p1", "hits": 2,
                      "infantry": 0, "planet": "", "home": ""},
            )
            faction_components.ability_used(state, "p1", yin._IC_HITS_ABILITY, "p2")
            assert [offer.player_id for offer in state.pending_offers] == ["p2"]
            ctx = act.EngineContext(registry=pax_registry, grid=HexGrid())

            action, after = _first_accepted_offer(state, ctx, "p2")
    finally:
        board_graph.bind_grid_provider(previous)

    assert action.params == {"destroy:cruiser": 1, "destroy:destroyer": 1}
    assert not after.pending_offers
    assert not after.systems["102"].space_units.get("p2")
    assert not active_effects.has_effect(after, "p2", yin._IC_HITS)


def test_tactical_bombardment_respects_the_per_owner_cap(pax_registry: StaticDataRegistry) -> None:
    """Tactical Bombardment assigns 2 hits but each owner takes only 1: the first two planets
    both belong to the same player, so the "first N options" answer was always refused."""
    from src.core import active_effects, board_graph, rules_hooks, triggers
    from src.core.game_events import Duration, GameEvent, Moment
    from src.core.game_state import SystemState
    from tests.pax_kit import bound_registry

    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol"),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
            "p3": PlayerState(player_id="p3", color="green", faction="hacan"),
        },
        systems={
            "102": SystemState(
                position="102", system_id="76",  # Rigel I/II/III
                planet_owners={"rigeliii": "p2", "rigelii": "p2", "rigeli": "p3"},
            ),
        },
    )
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(None)
    try:
        with bound_registry(pax_registry):
            rules_hooks.ensure_loaded()
            active_effects.add_effect(
                state, "action_cards:tactical_pick", Duration.TURN, owner="p1",
                data={"position": "102", "capacity": {"p2": 1, "p3": 1}},
            )
            triggers.fire(
                state, GameEvent.ACTION_CARD_PLAYED, Moment.AFTER, subject="p1",
                ctx={"player": "p1", "card": "tactical_assign", "target": "p1"},
            )
            assert [offer.player_id for offer in state.pending_offers] == ["p1"]
            ctx = act.EngineContext(registry=pax_registry, grid=HexGrid())

            action, after = _first_accepted_offer(state, ctx, "p1")
    finally:
        board_graph.bind_grid_provider(previous)

    assert action.params == {"planets": ["rigeliii", "rigeli"]}
    assert not after.pending_offers
    assert after.players["p2"].exhausted_planets == ["rigeliii"]
    assert after.players["p3"].exhausted_planets == ["rigeli"]
    assert not active_effects.has_effect(after, "p1", "action_cards:tactical_pick")


def test_preservation_of_historical_sites_paid_exploration_has_a_bot_answer() -> None:
    """PAX Preservation of Historical Sites: exploring a costed planet is the player's decision.

    The bot answers the offer (explore and pay first, so its default answer really explores),
    and the planet is then queued instead of being skipped as it was before the user decision.
    """
    from src.core import board_graph, exploration, rules_hooks, variants
    from src.core.game_state import SystemState
    from src.core.registry import StaticDataRegistry
    from tests.pax_kit import bound_registry

    pax = StaticDataRegistry(content_set=variants.PAX)
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol"),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
        },
        systems={
            # "accoen": industrial, influence 3 - the law charges 1 influence to explore it.
            "113": SystemState(
                position="113", system_id="113", planet_owners={"accoen": "p1"}
            )
        },
    )
    state.decks.agenda_laws["absol_sites"] = "for"
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(None)
    try:
        with bound_registry(pax):
            rules_hooks.ensure_loaded()
            exploration.start_exploration(state, pax, "p1", "113", ["accoen"])
            assert [offer.player_id for offer in state.pending_offers] == ["p1"]
            ctx = act.EngineContext(registry=pax, grid=HexGrid())

            action, after = _first_accepted_offer(state, ctx, "p1")
    finally:
        board_graph.bind_grid_provider(previous)

    assert action.params == {"explore": "yes"}
    assert not after.pending_offers
    assert "accoen" in after.players["p1"].exhausted_planets  # the influence was paid
    # The bot's answer really explores the planet (T-0906: a no-choice card may already
    # have resolved and finished the window - its outcome entry proves the exploration).
    assert after.exploration is not None or any(
        e["planet"] == "accoen" for e in after.exploration_outcomes
    )


def test_pax_speaker_planet_tie_offer_has_a_bot_answer() -> None:
    """PAX Conventions/Conscription tie: the bot sees the speaker's forced tie choice."""
    from src.core import agenda_phase, board_graph, rules_hooks, variants
    from src.core.registry import StaticDataRegistry
    from tests.pax_kit import bound_registry
    from tests.test_pax_agendas_1 import _setup_conscription_tie, _votes

    pax = StaticDataRegistry(content_set=variants.PAX)
    state = _setup_conscription_tie(pax)
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(None)
    try:
        with bound_registry(pax):
            rules_hooks.ensure_loaded()
            state = agenda_phase.reveal_agenda(state, pax, "p2")
            for pid, outcome, planets in _votes(state, "against"):
                state = agenda_phase.cast_vote(state, pax, pid, outcome, planets)
            state = agenda_phase.confirm_outcome(state, pax, "p2")
            ties = [
                offer for offer in state.pending_offers
                if offer.label == "Speaker breaks the tie for the most planets"
            ]
            assert len(ties) == 1
            ctx = act.EngineContext(registry=pax, grid=HexGrid())

            action, after = _first_accepted_offer(state, ctx, ties[0].player_id)
    finally:
        board_graph.bind_grid_provider(previous)

    receiver = action.params["player"]
    assert receiver in {"p1", "p3"}  # one of the tied players, picked by the speaker
    assert after.players[receiver].private.promissory_notes == ["grn_an"]
    other = "p3" if receiver == "p1" else "p1"
    assert after.players[other].private.promissory_notes == []


def _pax_landing_state() -> GameState:
    """Sol with PAX Claire Gibson unlocked; a carrier + 1 infantry just arrived at 102 (Lodor)."""
    from src.core.game_state import SystemState

    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="sol",
                leader_states={"solcommander": "unlocked"},
            ),
            "p2": PlayerState(player_id="p2", color="blue", faction="letnev"),
        },
        systems={
            "101": SystemState(position="101", system_id="18"),
            "102": SystemState(
                position="102", system_id="26",  # Lodor
                space_units={"p1": {"carrier": 1, "infantry": 1}},
                planet_owners={"lodor": "p1"},
            ),
        },
    )


def _fire_moved_to_lodor(state: GameState, registry: StaticDataRegistry) -> None:
    """Fire ``SHIPS_MOVED``/AFTER for the real 101 -> 102 move (with the grid unbound)."""
    from src.core import board_graph, rules_hooks, triggers
    from src.core.game_events import GameEvent, Moment
    from tests.pax_kit import bound_registry

    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(None)
    try:
        with bound_registry(registry):
            rules_hooks.ensure_loaded()
            triggers.fire(
                state, GameEvent.SHIPS_MOVED, Moment.AFTER, subject="p1",
                ctx={"player": "p1", "from": "101", "position": "102", "kind": "tactical",
                     "mover": "p1", "route": ["101", "102"], "ships": {"carrier": 1}},
                open_window=False,
            )
    finally:
        board_graph.bind_grid_provider(previous)


def test_pax_claire_gibson_landing_offer_has_a_landing_answer(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Claire Gibson: the bot sees the post-move landing offer and an answer that really
    lands the transported infantry on a planet along the route (not only the no-op minimum).

    The move record comes from the production ``build_move_record``, so a builder that stops
    filling ``cargo`` leaves nothing to land and fails this test.
    """
    from src.core.movement_paths import build_move_record

    state = _pax_landing_state()
    state.last_move = build_move_record(
        HexGrid(), ["101", "102"], "p1", {"carrier": 1},
        [("infantry", 1, "space", "101")],
    )
    assert [entry.base_type for entry in state.last_move.cargo] == ["infantry"]
    _fire_moved_to_lodor(state, pax_registry)
    assert [offer.player_id for offer in state.pending_offers] == ["p1"]
    from src.core import board_graph
    from tests.pax_kit import bound_registry

    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(None)
    try:
        with bound_registry(pax_registry):
            context = act.EngineContext(registry=pax_registry, grid=HexGrid())
            accepts = [
                action
                for action in legal_actions(observe(state, context, "p1"), context)
                if isinstance(action, act.OfferAccept)
                and any(str(value).endswith("|lodor") for value in action.params.values())
            ]
            assert accepts, "the bot has no answer that lands the infantry"
            # The bot's one-input variants only vary the first choice, so only one infantry
            # lands (T-0224 follow-up: a second transported infantry gets no landing answer).
            after = act.apply_action(state, context, accepts[0])
    finally:
        board_graph.bind_grid_provider(previous)

    assert not after.pending_offers
    assert after.systems["102"].planet_units["lodor"]["p1"]["infantry"] == 1
    assert "infantry" not in after.systems["102"].space_units["p1"]


@pytest.mark.parametrize(
    ("cargo", "route"),
    [
        ([], ["101", "102"]),  # the builder records no carried infantry
        ([("infantry", 1, "space", "101")], ["101", "103"]),  # another (later) move's record
        # The cargo says 2 infantry but the space area holds 1: some carried infantry were
        # removed, so the pool no longer proves they are the carried ones - nothing lands.
        ([("infantry", 2, "space", "101")], ["101", "102"]),
    ],
)
def test_pax_claire_gibson_no_offer_without_carried_infantry(
    pax_registry: StaticDataRegistry,
    cargo: list[tuple[str, int, str, str]],
    route: list[str],
) -> None:
    """The landing count is the move's own cargo: empty, mismatched, or partially removed cargo
    means no offer - the destination space area alone never creates one."""
    from src.core.movement_paths import build_move_record

    state = _pax_landing_state()
    state.last_move = build_move_record(HexGrid(), route, "p1", {"carrier": 1}, cargo)
    _fire_moved_to_lodor(state, pax_registry)
    assert not state.pending_offers


def test_pax_x89_prevention_offer_has_a_bot_answer(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0226a: the one destruction point's offer has a legal bot answer (no form - it exhausts).

    The bot accepts, the card exhausts and the hits it still has to assign shrink by ceil(3 / 2)
    - the normal combat offer, now created by ``core/destruction`` instead of ``COMBAT_STEP``.
    """
    from src.core import rules_hooks
    from tests.pax_kit import bound_registry
    from tests.test_pax_tech_generic_b import _grid as _pax_grid
    from tests.test_pax_tech_generic_b import _x89_ground_combat_state

    state = _x89_ground_combat_state(1)
    grid = _pax_grid()
    context = act.EngineContext(registry=pax_registry, grid=grid)
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        state = battle._open_assign(state, grid, pax_registry)
        assert any("X-89" in offer.label for offer in state.pending_offers)
        accepts = [
            action
            for action in legal_actions(observe(state, context, "p1"), context)
            if isinstance(action, act.OfferAccept)
        ]
        assert accepts, "the bot has no answer to the X-89 offer"
        after = act.apply_action(state, context, accepts[0])

    assert not after.pending_offers
    assert after.active_combat is not None
    assert after.active_combat.pending_hits["p1"] == 1  # 3 hits - ceil(3 / 2) kept
    assert "x89c4" in after.players["p1"].exhausted_technologies


def test_pax_x89_deferred_offer_has_a_bot_answer(pax_registry: StaticDataRegistry) -> None:
    """T-0238: the deferred site's offer has a legal bot answer (the ``multi`` survivors form).

    Plague destroys p2's infantry; p2 owns X-89 and may keep ceil(hits / 2) of them. The bot
    fills the form, the chosen half stays.
    """
    from src.core import rules_hooks
    from tests.pax_kit import bound_registry
    from tests.test_pax_tech_generic_b import _X89_PLAGUE_INFANTRY, _x89_plague_state

    for seed in range(1, 40):
        state, destroyed = _x89_plague_state(seed)
        if 2 <= destroyed < _X89_PLAGUE_INFANTRY:
            break
    else:  # pragma: no cover - the dice pool is wide enough
        pytest.fail("no seed gives Plague a meaningful number of hits")
    context = act.EngineContext(registry=pax_registry, grid=HexGrid())
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        effect = rules_hooks.effect_for("action_cards:plague")
        assert effect is not None
        effect(state, pax_registry, "p1", {"planet": "wellon"})
        assert any("X-89" in offer.label for offer in state.pending_offers)
        accepts = [
            action
            for action in legal_actions(observe(state, context, "p2"), context)
            if isinstance(action, act.OfferAccept)
        ]
        assert accepts, "the bot has no answer to the deferred X-89 offer"
        after = act.apply_action(state, context, accepts[0])

    saved = -(-destroyed // 2)
    assert not after.pending_offers
    assert after.pending_destruction is None
    assert (
        after.systems["000"].planet_units["wellon"]["p2"]["infantry"]
        == _X89_PLAGUE_INFANTRY - destroyed + saved
    )
    assert "x89c4" in after.players["p2"].exhausted_technologies


# --- PAX Magen Defense Grid: one target per hit is the owner's own decision -------------------


def _pax_magen_combat_state(pax: StaticDataRegistry) -> GameState:
    """p1 (PAX Magen ``md``) defends its planet with 2 PDS; p2 attacks with ground forces."""
    from src.core.game_state import SystemState, TacticalStep

    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p2",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="sol", technologies=["md"]
            ),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
        },
        systems={
            "000": SystemState(
                position="000", system_id="18",
                planet_units={
                    "pl": {"p1": {"pds": 2, "infantry": 1}, "p2": {"infantry": 2}},
                },
                planet_owners={"pl": "p1"},
            ),
        },
        rng_seed=3,
    )
    state.tactical_step = TacticalStep.INVASION
    state.active_system = "000"
    return state


def test_pax_magen_decides_a_target_for_each_hit(
    pax_registry: StaticDataRegistry,
) -> None:
    """The bot answers the Magen form with one target per hit and the battle then assigns them.

    The decision used to be an automatic untyped hit, so an all-bot game could not show the
    assignment choice the card gives its owner (K10). The minimal answer takes the first option
    for every field: both hits go to an undamaged infantry.
    """
    from src.core import rules_hooks
    from tests.pax_kit import bound_registry

    state = _pax_magen_combat_state(pax_registry)
    grid = _grid()
    context = act.EngineContext(registry=pax_registry, grid=grid)
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        started = battle.start_combat(state, grid, pax_registry, "pl")
        assert [offer.player_id for offer in started.pending_offers] == ["p1"]

        action, after = _first_accepted_offer(started, context, "p1")

    assert action.params == {"target_1": "infantry", "target_2": "infantry"}
    assert not after.pending_offers
    combat = after.active_combat
    assert combat is not None and combat.step is CombatStep.ASSIGN
    assert combat.hit_targets["p2"]["per_type"] == {"infantry:undamaged": 2}
    assert combat.hit_targets["p2"]["chooser"] == "p1"


# --- T-0241: the PAX round-start relics are generic offers the bot can answer -------------------


def _armaments_round_state() -> GameState:
    """Space combat in 101 (Beta Rift, real tile, no planets); p1 owns the PAX relic."""
    from src.core.game_state import SystemState

    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="101",
        tactical_step=TacticalStep.SPACE_COMBAT,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol"),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
        },
        systems={
            "101": SystemState(
                position="101", system_id="113",
                space_units={"p1": {"carrier": 2}, "p2": {"destroyer": 1}},
            ),
        },
    )
    state.players["p1"].relics = ["metalivoidarmaments"]
    return state


def _armaments_grid() -> HexGrid:
    grid = HexGrid()
    grid.place_system("101", "113")
    grid.build_edges()
    return grid


def test_metali_void_armaments_round_one_offer_has_a_bot_answer(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0241: the start-of-combat offer (round 1, before AFB) has an accepted bot answer."""
    from src.core import board_graph, rules_hooks
    from tests.pax_kit import bound_registry

    state = _armaments_round_state()
    grid = _armaments_grid()
    previous_grid = board_graph.grid_provider()
    board_graph.bind_grid_provider(lambda: grid.copy())
    try:
        with bound_registry(pax_registry):
            rules_hooks.ensure_loaded()
            started = battle.start_combat(state, grid, pax_registry)
            assert started.active_combat is not None
            assert started.active_combat.step is CombatStep.TRIGGERS  # before AFB
            purge = next(o for o in started.pending_offers if "purge" in o.label)
            ctx = act.EngineContext(registry=pax_registry, grid=grid)
            accepts = [
                action
                for action in legal_actions(observe(started, ctx, "p1"), ctx)
                if isinstance(action, act.OfferAccept) and action.offer_id == purge.id
            ]
            assert accepts, "the bot has no answer to the Armaments offer"
            action = accepts[0]
            after = act.apply_action(started, ctx, action)
    finally:
        board_graph.bind_grid_provider(previous_grid)

    assert action.kind == "offer_accept"
    assert "metalivoidarmaments" in after.decks.purged
    assert after.table_roll is not None and len(after.table_roll["dice"]) == 1


def test_pax_shielding_combat_offer_has_a_bot_answer(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0242: the paused ship destruction's offer has a legal bot answer (multi, 1 ship)."""
    from src.core import rules_hooks
    from tests.pax_kit import bound_registry
    from tests.test_relics import _combat_pause

    state, grid = _combat_pause(pax_registry)
    ctx = act.EngineContext(registry=pax_registry, grid=grid)
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        assert any("Metali Void Shielding" in o.label for o in state.pending_offers)
        accepts = [
            action
            for action in legal_actions(observe(state, ctx, "p1"), ctx)
            if isinstance(action, act.OfferAccept)
        ]
        assert accepts, "the bot has no answer to the Shielding offer"
        after = act.apply_action(state, ctx, accepts[0])

    assert after.pending_destruction is None
    assert after.systems["101"].space_units["p1"] == {"destroyer": 2}
    assert "metalivoidshielding" in after.decks.purged


def test_pax_shielding_relic_offer_has_a_bot_answer(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0242: a non-combat relic destruction (Lightrail) has a legal bot answer."""
    from src.core import rules_hooks
    from src.core.hooks import relics_pax_b
    from tests.pax_kit import bound_registry
    from tests.test_relics import _first_planet, _pax_state

    state = _pax_state(pax_registry, [])
    position, planet = _first_planet(state)
    state.systems[position].planet_units[planet]["p1"] = {"spacedock": 1}
    state.systems[position].space_units = {"p2": {"destroyer": 1}}
    state.players["p1"].relics = ["lightrailordnance"]
    state.players["p2"].relics = ["metalivoidshielding"]
    grid = HexGrid()
    context = act.EngineContext(registry=pax_registry, grid=grid)
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        relics_pax_b.lightrail_purge(
            state, pax_registry, "p1", {"dock": f"{position}|{planet}|spacedock"}
        )
        assert any("Metali Void Shielding" in o.label for o in state.pending_offers)
        accepts = [
            action
            for action in legal_actions(observe(state, context, "p2"), context)
            if isinstance(action, act.OfferAccept)
        ]
        assert accepts, "the bot has no answer to the Shielding relic offer"
        after = act.apply_action(state, context, accepts[0])

    assert after.systems[position].space_units["p2"] == {"destroyer": 1}
    assert "metalivoidshielding" in after.decks.purged


def test_pax_x89_agenda_offer_has_a_bot_answer(pax_registry: StaticDataRegistry) -> None:
    """T-0239: the agenda destruction's X-89 offer has a legal bot answer (the ``multi`` form).

    Compensated Disarmament destroys p2's ground forces; p2 owns X-89 and may keep ceil(5 / 2)
    of them. The bot fills the form, the chosen half stays and the agenda tail (trade goods)
    reads the reduced board.
    """
    from src.core import rules_hooks
    from src.core.hooks import agendas_pax
    from tests.pax_kit import bound_registry
    from tests.test_pax_agendas_0 import _x89_agenda_state

    state, position, planet = _x89_agenda_state(
        pax_registry, card="disarmament", units={"infantry": 4, "mech": 1}
    )
    context = act.EngineContext(registry=pax_registry, grid=HexGrid())
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        agendas_pax.disarmament(state, "p1", {"outcome": planet})
        assert any("X-89" in offer.label for offer in state.pending_offers)
        accepts = [
            action
            for action in legal_actions(observe(state, context, "p2"), context)
            if isinstance(action, act.OfferAccept)
        ]
        assert accepts, "the bot has no answer to the agenda X-89 offer"
        after = act.apply_action(state, context, accepts[0])

    assert not after.pending_offers
    assert after.pending_destruction is None
    units = after.systems[position].planet_units[planet]["p2"]
    assert sum(units.values()) == 3  # ceil(5 / 2) survive the card
    assert "x89c4" in after.players["p2"].exhausted_technologies
    destroyed = (4 - units.get("infantry", 0)) + (1 - units.get("mech", 0))
    assert destroyed == 2  # the plan was 5 units, the card keeps 3
    tgs = (4 - units.get("infantry", 0)) + 2 * (1 - units.get("mech", 0))
    assert after.players["p2"].trade_goods == tgs  # only the destroyed units pay


# --- T-0246: The Forgotten (Sigma) - the bot can play it and finish its production --------------


def test_pax_forgotten_relic_and_its_production_have_bot_answers(
    pax_registry: StaticDataRegistry,
) -> None:
    """The ACTION and the production window it opens are generic decisions with legal answers."""
    from src.core import variants
    from src.core.game_state import SystemState
    from src.engine import actions_components as cmp
    from tests.pax_kit import bound_registry

    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol"),
            "p2": PlayerState(player_id="p2", color="blue", faction="arborec"),
        },
        systems={
            "000": SystemState(
                position="000",
                system_id="18",
                planet_owners={"jord": "p1"},
                planet_units={"jord": {"p1": {"spacedock": 1}}},
            )
        },
    )
    state.players["p1"].relics = ["sigma_forgotten"]
    state.decks.content_set = variants.PAX
    ctx = act.EngineContext(registry=pax_registry, grid=_production_grid())

    with bound_registry(pax_registry):
        plays = [
            action
            for action in legal_actions(observe(state, ctx, "p1"), ctx)
            if isinstance(action, cmp.RelicPlay) and action.relic_id == "sigma_forgotten"
        ]
        assert plays, "the bot has no answer to The Forgotten's ACTION"
        opened = act.apply_action(state, ctx, plays[0])
        assert opened.production_grant is not None
        assert opened.players["p1"].relics == ["sigma_forgotten"]  # "Then, give" is later
        produces = [
            action
            for action in legal_actions(observe(opened, ctx, "p1"), ctx)
            if action.kind == "tactical_produce"
        ]
        assert produces, "the bot has no answer to The Forgotten's production window"
        after = act.apply_action(opened, ctx, produces[0])

    assert after.production_grant is None
    assert after.players["p2"].relics == ["sigma_forgotten"]
    assert after.players["p2"].exhausted_relics == ["sigma_forgotten"]


# --- T-0896: retreat offers every token pool and a second cargo --------------------------------

def test_retreat_offers_every_pool_and_a_second_cargo(
    registry: StaticDataRegistry,
) -> None:
    """p2 retreats a carrier (capacity 4) with 3 fighters and 3 infantry in space, no
    replacement token in reserve, tokens in the tactic and fleet pools: both pools and at
    least two different cargoes are offered, every one passes the route's own check
    (``require_choices`` + the retreat itself), and the first candidate is the previous
    default (default load, first pool)."""
    from src.core import movement, retreat
    from src.engine import actions_tactical as tac
    from tests.test_retreat import _announced_and_rolled
    from tests.test_retreat import _grid as retreat_grid
    from tests.test_retreat import _state as retreat_state

    grid = retreat_grid()
    state = _announced_and_rolled(
        registry,
        retreat_state(
            {"p1": {"cruiser": 2}, "p2": {"carrier": 1, "fighter": 3, "infantry": 3}},
            presence={"101": {"p2": {"destroyer": 1}}},
        ),
        grid,
        "p2",
    )
    combat = state.active_combat
    assert combat is not None and combat.step is CombatStep.RETREAT
    player = state.players["p2"]
    player.cc_reinf = 0
    player.tactical_cc, player.fleet_cc, player.strategic_cc = 1, 1, 0
    assert retreat.token_pool_choices(state, "101", "p2") == ["tactic", "fleet"]
    ctx = act.EngineContext(registry=registry, grid=grid, now=1_000_000.0)

    candidates = legal_actions(observe(state, ctx, "p2"), ctx)

    retreats = [a for a in candidates if isinstance(a, tac.BattleRetreat)]
    assert retreats and all(a.destination == "101" for a in retreats)
    assert {a.token_pool for a in retreats} == {"tactic", "fleet"}
    cargoes = {
        tuple(sorted((item.base_type, item.count) for item in (a.cargo or ())))
        for a in retreats
    }
    assert len(cargoes) >= 2, cargoes
    assert (("fighter", 3), ("infantry", 1)) in cargoes or (
        ("fighter", 1), ("infantry", 3)
    ) in cargoes
    first_cargo = {
        (item.base_type, item.count) for item in (retreats[0].cargo or ())
    }
    assert first_cargo == {("infantry", 3), ("fighter", 1)}  # the engine default load
    assert retreats[0].token_pool == "tactic"  # the previous default pool stays first
    for action in retreats:
        pickups = [
            movement.CargoPickup(
                base_type=item.base_type, count=item.count, from_zone=item.from_zone
            )
            for item in (action.cargo or ())
        ]
        retreat.require_choices(
            state, registry, "000", "p2", action.destination, pickups, action.token_pool
        )
        act.apply_action(state, ctx, action)  # core accepts every offered retreat


def test_retreat_through_an_ion_storm_system_stays_offered(
    registry: StaticDataRegistry,
) -> None:
    """The combat system holds an Ion Storm token (ALPHA) and its own printed ALPHA
    wormhole, and the only retreat destination is reached through that wormhole: the
    wormhole choice (``ion_storm.note_move``) is an execution-time step, not a cargo /
    pool / destination refusal, so the destination must stay on the bot's list (and the
    seat must never be left without a retreat move)."""
    from src.core import ion_storm, retreat
    from src.core.game_state import SystemState
    from src.core.hex_grid import Hex
    from src.engine import actions_tactical as tac

    alpha_tiles = [
        system.id
        for system in registry.systems.values()
        if "ALPHA" in [w.upper() for w in system.wormholes]
    ]
    assert len(alpha_tiles) >= 2
    grid = HexGrid()
    grid.place_system("a", alpha_tiles[0], wormholes=["ALPHA"], hex_override=Hex(0, 0, 0))
    grid.place_system("b", alpha_tiles[1], wormholes=["ALPHA"], hex_override=Hex(3, -3, 0))
    grid.build_edges()
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="a",
        tactical_step=TacticalStep.SPACE_COMBAT,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol"),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
        },
        systems={
            "a": SystemState(
                position="a", system_id=alpha_tiles[0], ion_storm="ALPHA",
                space_units={"p1": {"cruiser": 2}, "p2": {"cruiser": 1}},
            ),
            "b": SystemState(
                position="b", system_id=alpha_tiles[1],
                space_units={"p2": {"destroyer": 1}},
            ),
        },
        rng_seed=1,
    )
    started = battle.start_combat(state, grid, registry)
    current = started
    while current.pending_window is not None:
        responder = current.pending_window.current_responder
        assert responder is not None
        current = battle.announce_retreat(current, grid, responder, announce=responder == "p2")
    rolled = None
    for seed in range(1, 600):
        candidate = current.clone()
        candidate.rng_seed = seed
        attempt = battle.roll_round(candidate, grid, registry)
        if attempt.pending_window is None:
            rolled = attempt
            break
    assert rolled is not None, "no no-hit seed for the storm combat"
    combat = rolled.active_combat
    assert combat is not None and combat.step is CombatStep.RETREAT
    # The storm case really is the choice case (reachable, not theoretical):
    assert ion_storm.choice_needed(rolled, grid, registry, "a", "b") == "a"
    assert retreat.retreat_destinations(rolled, grid, "a", "p2") == ["b"]
    ctx = act.EngineContext(registry=registry, grid=grid, now=1_000_000.0)

    candidates = legal_actions(observe(rolled, ctx, "p2"), ctx)

    retreats = [a for a in candidates if isinstance(a, tac.BattleRetreat)]
    assert retreats, "the only retreat destination vanished behind the Ion Storm choice"
    assert all(a.destination == "b" for a in retreats)
    assert {a.ion_storm_token for a in retreats} == {False, True}
    from src.core import movement

    for action in retreats:  # the route's own check passes for every offered retreat
        pickups = [
            movement.CargoPickup(
                base_type=item.base_type, count=item.count, from_zone=item.from_zone
            )
            for item in (action.cargo or ())
        ]
        retreat.require_choices(
            rolled, registry, "a", "p2", action.destination, pickups, action.token_pool
        )
        retreat.validate_retreat(
            rolled, grid, registry, "a", "p2", action.destination,
            cargo=pickups, token_pool=action.token_pool,
        )
        act.apply_action(rolled, ctx, action)  # core accepts every offered retreat
    # Generation was read-only: the storm token and the fleets are untouched.
    assert rolled.systems["a"].ion_storm == "ALPHA"
    assert rolled.systems["a"].space_units["p2"] == {"cruiser": 1}
