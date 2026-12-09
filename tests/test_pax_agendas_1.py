"""PAX (Absol) agenda batch 1 (T-0123): directives and revotes, each through the real path.

One ``PaxCardCase`` per card (R67 §67.8 point 6): the same setup, vote and resolution run once in
an official game and once in a PAX game; the case asserts the official result, the Absol result
and that the two differ. The remaining outcomes (dirs / laws that change later state) are proven
by direct tests below, each through the same ``core`` functions the server calls.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from src.core import (
    agenda_phase,
    command_tokens,
    control,
    exploration,
    objectives,
    offer_inputs,
    rules_hooks,
    technology,
    triggers,
)
from src.core.components import ComponentCategory
from src.core.game_events import GameEvent, Moment
from src.core.game_state import AgendaStep, GameState, SystemState
from src.core.registry import StaticDataRegistry
from src.core.unit_ops import UnitCause
from tests.pax_kit import PaxCardCase, PaxRun, run_pax_case, web_data
from tests.test_pax_agendas_0 import (
    BoundRegistry,
    _agenda_state,
    _answer_all_single,
    _by_planet,
    _planet_by_influence,
    _planet_of,
    _three_planets,
)
from tests.test_pax_ruling_coverage import pax_ruling

MECATOL_POSITION = "mecatol"
MECATOL_PLANET = "mr"
MECATOL_SYSTEM_ID = "18"


# --- Scenario helpers -------------------------------------------------------------------------


def _answer_first(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Answer every pending offer with its first legal option (``multi``: at least one)."""
    for _ in range(16):
        if not state.pending_offers:
            return state
        offer = state.pending_offers[0]
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        inputs = (
            hook.inputs(state, registry, offer.player_id, offer.ctx)
            if hook is not None and hook.inputs is not None
            else []
        )
        params: dict[str, Any] = {}
        for item in inputs:
            options = item.get("options") or []
            if item.get("kind") == "choice" and options:
                params[item["key"]] = options[0]["value"]
            elif item.get("kind") == "multi" and options:
                count = max(1, int(item.get("min", 0)))
                params[item["key"]] = [o["value"] for o in options[:count]]
        state = triggers.accept_offer(state, offer.player_id, offer.id, params)
    return state


def _votes(
    state: GameState, outcome: str, *, system: str = "101"
) -> list[tuple[str, str, list[str]]]:
    """Every player votes ``outcome`` with their planet in ``system``."""
    owners = state.systems[system].planet_owners
    by_player = {pid: planet for planet, pid in owners.items()}
    assert state.agenda is not None
    return [(pid, outcome, [by_player[pid]]) for pid in state.agenda.vote_order]


def _resolve(
    votes: Callable[[GameState], list[tuple[str, str, list[str]]]],
    answers: Callable[[GameState, StaticDataRegistry], GameState] | None = None,
    *,
    system: str = "101",
) -> Callable[[Any], GameState]:
    """Act: reveal, cast the given votes, confirm the outcome, answer card decisions."""

    def act(game: Any) -> GameState:
        registry = game.registry
        state = agenda_phase.reveal_agenda(game.state, registry, "p2")
        for pid, outcome, planets in votes(state):
            state = agenda_phase.cast_vote(state, registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, registry, "p2")
        if answers is not None:
            state = answers(state, registry)
        return state

    return act


def _case(
    component_key: str,
    *,
    setup: Callable[[GameState, StaticDataRegistry], GameState],
    act: Callable[[Any], GameState],
    expect_official: Callable[[PaxRun], None],
    expect_pax: Callable[[PaxRun], None],
    outcome: Callable[[PaxRun], Any],
    partial: bool = False,
) -> PaxCardCase:
    def seeded(state: GameState, registry: StaticDataRegistry) -> GameState:
        """The setup's own state, carrying the scenario RNG (same dice in both halves)."""
        out = setup(state, registry)
        out.rng_seed = state.rng_seed or out.rng_seed
        out.rng_counter = state.rng_counter
        return out

    return PaxCardCase(
        component_key=component_key,
        setup=seeded,
        act=act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=outcome,
        label="agenda:confirm",
        mechanisms=("windows-offers",),
        partial=partial,
    )


def _run(case: PaxCardCase, registry: StaticDataRegistry, pax: StaticDataRegistry) -> None:
    run_pax_case(case, official=registry, pax=pax)


def _trait_planets(
    registry: StaticDataRegistry, trait: str, count: int, used: set[str]
) -> list[str]:
    found: list[str] = []
    for planet in sorted(registry.planets):
        if planet in used or planet == MECATOL_PLANET:
            continue
        if trait in exploration.planet_traits(registry, planet):
            used.add(planet)
            found.append(planet)
            if len(found) == count:
                return found
    raise AssertionError(f"no {count} free {trait} planets")


def _free_planet(registry: StaticDataRegistry, influence: int, used: set[str]) -> str:
    return _planet_by_influence(registry, influence, used)


def _planet_without_trait(
    registry: StaticDataRegistry, influence: int, trait: str, used: set[str]
) -> str:
    """A planet of ``influence`` without ``trait`` (never joins the trait count)."""
    from src.core.planet_stats import influence_of

    empty = GameState()
    for planet in sorted(registry.planets):
        if planet in used or trait in exploration.planet_traits(registry, planet):
            continue
        if influence_of(empty, registry, planet) == influence:
            used.add(planet)
            return planet
    raise AssertionError(f"no free {influence}-influence planet without {trait}")


def _ship_units(run: PaxRun, player: str, base_type: str, position: str = "101") -> int:
    system = run.after.systems[position]
    return int(system.space_units.get(player, {}).get(base_type, 0))


# =========================================================================================
# Arms Reduction
# =========================================================================================


def _setup_arms(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(
        registry, card="arms_reduction", owners=_by_planet(_three_planets(registry))
    )
    system = out.systems["101"]
    unit_ops = __import__("src.core.unit_ops", fromlist=["place_units"])
    unit_ops.place_units(out, system, "space", "p1", "dreadnought", 2, UnitCause.PLACED)
    unit_ops.place_units(out, system, "space", "p1", "cruiser", 3, UnitCause.PLACED)
    return out


def test_arms_reduction_for(registry: StaticDataRegistry, pax_registry: StaticDataRegistry) -> None:
    """Absol: every dreadnought + half the cruisers die for TG; official keeps all but 2 / 4."""

    def ships(run: PaxRun) -> tuple[int, int]:
        return (_ship_units(run, "p1", "dreadnought"), _ship_units(run, "p1", "cruiser"))

    def expect_official(run: PaxRun) -> None:
        assert ships(run) == (2, 3)
        assert run.after.players["p1"].trade_goods == 0
        assert command_tokens.pool_count(run.after, "p1", "strategic") == 2

    def expect_pax(run: PaxRun) -> None:
        assert ships(run) == (0, 1)  # 2 dreadnoughts, ceil(3 / 2) = 2 cruisers
        assert run.after.players["p1"].trade_goods == 6  # 2 * 2 + 2 * 1
        assert command_tokens.pool_count(run.after, "p1", "strategic") == 3
        assert run.after.players["p1"].cc_reinf == 7

    _run(
        _case(
            "agendas:arms_reduction",
            setup=_setup_arms,
            act=_resolve(lambda state: _votes(state, "for")),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=ships,
        ),
        registry,
        pax_registry,
    )


def _setup_arms_against(state: GameState, registry: StaticDataRegistry) -> GameState:
    used: set[str] = set()
    owners = {
        _free_planet(registry, 2, used): "p1",
        _free_planet(registry, 3, used): "p2",
        _free_planet(registry, 1, used): "p3",
    }
    out = _agenda_state(registry, card="arms_reduction", owners=owners)
    out.players["p2"].technologies = ["amd", "gd"]  # two blue: Carrier II is researchable
    out.players["p2"].cc_reinf = 8
    quiet = SystemState(position="102", system_id="115")
    out.systems["102"] = quiet
    unit_ops = __import__("src.core.unit_ops", fromlist=["place_units"])
    unit_ops.place_units(out, quiet, "space", "p2", "cruiser", 1, UnitCause.PLACED)
    return out


def _resolve_against_pax(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = agenda_phase.reveal_agenda(state, registry, "p2")
    for pid, outcome, planets in _votes(state, "against"):
        state = agenda_phase.cast_vote(state, registry, pid, outcome, planets)
    return agenda_phase.confirm_outcome(state, registry, "p2")


def test_arms_reduction_places_ships_without_a_unit_upgrade_to_research(
    pax_registry: StaticDataRegistry,
) -> None:
    """No unit upgrade left to research: the placement is still offered (user 2026-12-07)."""
    out = _setup_arms_against(GameState(rng_seed=2026), pax_registry)
    with BoundRegistry(pax_registry):
        upgrades = [
            tech.id
            for tech in technology.tech_pool(out, pax_registry, "p2").values()
            if technology.UNIT_UPGRADE in tech.types
        ]
        out.players["p2"].technologies = [*out.players["p2"].technologies, *upgrades]
        state = _resolve_against_pax(out, pax_registry)
        offers = [o for o in state.pending_offers if o.player_id == "p2"]
        assert len(offers) == 1 and "place" in offers[0].label.lower()
        state = triggers.accept_offer(
            state, "p2", offers[0].id, {"position": "102", "units": "dreadnought"}
        )
    assert state.systems["102"].space_units.get("p2", {}).get("dreadnought", 0) == 1


def test_arms_reduction_research_offers_only_legal_upgrades(
    pax_registry: StaticDataRegistry,
) -> None:
    """The research form lists only unit upgrades the voter can research with its free skips.

    Every offered technology is a legal answer (so picking one never fails), and an upgrade that
    needs a prerequisite the voter cannot meet is not offered at all.
    """
    out = _setup_arms_against(GameState(rng_seed=2026), pax_registry)
    with BoundRegistry(pax_registry):
        state = _resolve_against_pax(out, pax_registry)
        offer = next(o for o in state.pending_offers if o.player_id == "p2")
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        assert hook is not None and hook.inputs is not None
        inputs = hook.inputs(state, pax_registry, "p2", offer.ctx)
        offered = [option["value"] for option in inputs[0]["options"]]
        assert "cv2" in offered  # p2 owns the 2 blue prerequisites
        owned = state.players["p2"].technologies
        pool = [
            tech.id
            for tech in technology.tech_pool(state, pax_registry, "p2").values()
            if technology.UNIT_UPGRADE in tech.types and tech.id not in owned
        ]
        skips = [value for value, _label in technology.skip_choices(
            state, pax_registry, "p2"
        )]
        illegal = [
            tech for tech in pool
            if technology.plan_with_skips(state, pax_registry, "p2", tech, skips) is None
        ]
        assert illegal, "the scenario has an unresearchable upgrade"
        assert not set(offered) & set(illegal)
        for tech in offered:  # every offered technology is answerable
            plan = technology.plan_with_skips(state, pax_registry, "p2", tech, skips)
            assert plan is not None
            used = [
                *plan.exhaust_planets,
                *([technology.AIDA_SKIP] if plan.exhaust_aida else []),
            ]
            answered = triggers.accept_offer(
                state, "p2", offer.id, {"techs": [tech], "skips": used}
            )
            assert tech in answered.players["p2"].technologies


def test_arms_reduction_places_ships_when_the_research_is_skipped(
    pax_registry: StaticDataRegistry,
) -> None:
    """The placement is its own step after the optional research: skipping it still places."""
    out = _setup_arms_against(GameState(rng_seed=2026), pax_registry)
    with BoundRegistry(pax_registry):
        state = _resolve_against_pax(out, pax_registry)
        research = [o for o in state.pending_offers if o.player_id == "p2"]
        assert len(research) == 1 and "research" in research[0].label
        state = triggers.accept_offer(state, "p2", research[0].id, {"techs": []})
        offers = [o for o in state.pending_offers if o.player_id == "p2"]
        assert len(offers) == 1 and "place" in offers[0].label.lower()
        state = triggers.accept_offer(
            state, "p2", offers[0].id, {"position": "102", "units": "dreadnought"}
        )
    assert "cv2" not in state.players["p2"].technologies  # the research was skipped
    assert state.systems["102"].space_units.get("p2", {}).get("dreadnought") == 1


def test_arms_reduction_place_offer_needs_a_system_of_their_units(
    pax_registry: StaticDataRegistry,
) -> None:
    """Research happens, but with no system holding only their units the place offer is skipped."""
    out = _setup_arms_against(GameState(rng_seed=2026), pax_registry)
    out.systems["102"].space_units = {}
    with BoundRegistry(pax_registry):
        state = _resolve_against_pax(out, pax_registry)
        research = [o for o in state.pending_offers if o.player_id == "p2"]
        assert len(research) == 1 and "research" in research[0].label
        state = triggers.accept_offer(state, "p2", research[0].id, {"techs": ["cv2"]})
    assert "cv2" in state.players["p2"].technologies
    assert [o for o in state.pending_offers if o.player_id == "p2"] == []


def test_arms_reduction_against(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol: the top "Against" voter researches a unit upgrade and places a dreadnought."""

    def techs(run: PaxRun) -> int:
        return len(run.after.players["p2"].technologies)

    def expect_official(run: PaxRun) -> None:
        assert techs(run) == 2
        assert _ship_units(run, "p2", "dreadnought") == 0

    def expect_pax(run: PaxRun) -> None:
        assert "cv2" in run.after.players["p2"].technologies  # 2 blue prereqs owned
        assert _ship_units(run, "p2", "dreadnought", "102") == 1

    def answers(state: GameState, reg: StaticDataRegistry) -> GameState:
        # The research is optional (the form's empty answer skips it): take the upgrade here.
        research = [o for o in state.pending_offers if "research" in o.label]
        if research:
            state = triggers.accept_offer(
                state, research[0].player_id, research[0].id, {"techs": ["cv2"]}
            )
        return _answer_all_single(state, reg)

    _run(
        _case(
            "agendas:arms_reduction",
            setup=_setup_arms_against,
            act=_resolve(lambda state: _votes(state, "against"), answers),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=techs,
        ),
        registry,
        pax_registry,
    )


# =========================================================================================
# Clandestine Operations
# =========================================================================================


def _setup_clandestine(state: GameState, registry: StaticDataRegistry) -> GameState:
    return _agenda_state(
        registry, card="cladenstine", owners=_by_planet(_three_planets(registry))
    )


def test_clandestine_operations_for(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol: the top "For" voter gains 2 tokens and the speaker token; everyone loses 1 left."""

    def sheet(run: PaxRun) -> int:
        return command_tokens.sheet_total(run.after, "p1")

    def expect_official(run: PaxRun) -> None:
        assert sheet(run) == 6  # 8 - 2 from their own sheet
        assert run.after.speaker_id == "p2"

    def expect_pax(run: PaxRun) -> None:
        # +2 tokens, then p3 takes 1 from p1 (the seat on p3's left).
        assert sheet(run) == 9
        assert run.after.speaker_id == "p1"
        assert run.after.players["p1"].cc_reinf == 7
        assert command_tokens.sheet_total(run.after, "p2") == 7
        assert command_tokens.sheet_total(run.after, "p3") == 7

    _run(
        _case(
            "agendas:cladenstine",
            setup=_setup_clandestine,
            act=_resolve(lambda state: _votes(state, "for"), _answer_all_single),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: (run.after.speaker_id, sheet(run)),
        ),
        registry,
        pax_registry,
    )


def _setup_clandestine_politics(
    state: GameState, registry: StaticDataRegistry
) -> GameState:
    out = _setup_clandestine(state, registry)
    out.players["p2"].strategy_cards = [3]  # Politics
    out.strategy_card_tg[3] = 2  # trade goods waiting on the held card
    return out


def test_clandestine_operations_against(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol Against: every fleet pool loses 1 token and the Politics card is exhausted."""

    def fleets(run: PaxRun) -> tuple[int, ...]:
        return tuple(
            command_tokens.pool_count(run.after, pid, "fleet") for pid in ("p1", "p2", "p3")
        )

    def expect_official(run: PaxRun) -> None:
        assert fleets(run) == (2, 2, 2)
        assert run.after.players["p2"].exhausted_strategy_cards == []
        assert run.after.strategy_card_tg[3] == 2  # official: the card keeps its trade goods

    def expect_pax(run: PaxRun) -> None:
        assert fleets(run) == (2, 2, 2)
        assert run.after.players["p2"].exhausted_strategy_cards == [3]
        assert run.after.strategy_card_tg[3] == 0  # 8.23: returned to the supply first

    _run(
        _case(
            "agendas:cladenstine",
            setup=_setup_clandestine_politics,
            act=_resolve(lambda state: _votes(state, "against")),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: run.after.players["p2"].exhausted_strategy_cards,
        ),
        registry,
        pax_registry,
    )


def _setup_clandestine_pool(
    state: GameState, registry: StaticDataRegistry
) -> GameState:
    """Nobody holds Politics: the card waits in the common play area with 2 trade goods."""
    out = _setup_clandestine(state, registry)
    out.strategy_card_tg[3] = 2
    return out


def test_clandestine_operations_against_exhausts_the_pool_card(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX 8.23/84.1d: an unchosen Politics card is exhausted in the pool, its TG go to supply."""

    def expect_official(run: PaxRun) -> None:
        assert run.after.exhausted_pool_strategy_cards == []
        assert run.after.strategy_card_tg[3] == 2

    def expect_pax(run: PaxRun) -> None:
        assert run.after.exhausted_pool_strategy_cards == [3]
        assert run.after.strategy_card_tg[3] == 0
        assert run.after.players["p2"].exhausted_strategy_cards == []
        # web-data shows the exhausted pool card (frontend look is a later ticket); "played"
        # keeps meaning "the owner played it", so an unowned card reports it as False.
        data = web_data(run.game)
        politics = next(c for c in data["strategyCards"] if c["initiative"] == 3)
        assert politics["picked"] is False
        assert politics["played"] is False
        assert politics["exhausted"] is True

    _run(
        _case(
            "agendas:cladenstine",
            setup=_setup_clandestine_pool,
            act=_resolve(lambda state: _votes(state, "against")),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: run.after.exhausted_pool_strategy_cards,
        ),
        registry,
        pax_registry,
    )


def _vote_all(flow: Any, outcome: str) -> None:
    """Every voter in the agenda's vote order casts ``outcome`` with one usable planet.

    The planets come from the same public payload the voting panel renders
    (``gameState.agendaPhase.voters``), so the test drives the real ballot.
    """
    state = flow.state()
    payload = flow.client.get("/api/public/game/test/web-data").json()
    voters = payload["gameState"]["agendaPhase"]["voters"]
    for pid in state["agenda"]["vote_order"]:
        usable = [
            row["planet"]
            for row in voters[pid]["planets"]
            if not row["exhausted"] and int(row["influence"]) > 0
        ]
        if usable:
            flow.post(
                "/agenda/vote",
                {"player_id": pid, "outcome": outcome, "planets": [usable[0]]},
            )
        else:
            flow.post("/agenda/abstain", {"player_id": pid})


def test_pool_exhaustion_through_the_api_blocks_the_strategic_action(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0189: agenda exhausts Politics in the pool -> /round/next -> pick it -> play is 422."""
    from tests.factions.flow_harness import Flow

    with Flow(pax_registry, "hacan", third="letnev", pax=True) as flow:
        flow.post("/god-mode/patch", {"custodians_removed": True})
        flow.to_status()
        flow.finish_status()
        state = flow.state()
        assert state["phase"] == "AGENDA"
        speaker = state["speaker_id"]
        # The two agendas this phase votes on (the same ids the PAX cards register under).
        service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
        work = service.current_state().clone()
        work.decks.agenda_deck = ["cladenstine", "economic_equality"]
        work.decks.agenda_deck_seeded = True
        service.replace_state(work, label="test")
        for _ in range(2):
            flow.post("/agenda/reveal", {"player_id": speaker})
            _vote_all(flow, "against")
            flow.post("/agenda/confirm", {"player_id": speaker})
            # Clandestine Operations removes a fleet-pool token: resolve any fleet excess first.
            while flow.resolve_fleet_pool():
                pass
            flow.post("/agenda/continue", {"player_id": speaker})
        # T-0276: the last /agenda/continue ends the phase by itself - the new round begins.
        state = flow.state()
        assert state["phase"] == "STRATEGY" and state["round_number"] == 2
        # The "Against" of Clandestine Operations exhausted Politics (initiative 3) in the pool.
        assert state["exhausted_pool_strategy_cards"] == [3]
        # First pick: the exhausted card, which the strategy phase may still choose (84.1d).
        for initiative in (3, 8, 4, 5, 6, 7):
            picker = flow.state()["active_player_id"]
            flow.post("/strategy/pick", {"player_id": picker, "initiative": initiative})
        # The last pick auto-advances to the action phase (T-0276).
        assert flow.state()["phase"] == "ACTION"
        holder = flow.state()["active_player_id"]
        resp = flow.post("/strategy/play", {"player_id": holder, "initiative": 3}, ok=False)
        assert resp.status_code == 422
        assert "already played this round" in resp.json()["detail"]


# =========================================================================================
# Classified Document Leak
# =========================================================================================


def _setup_leak(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(registry, card="classified", owners=_by_planet(_three_planets(registry)))
    out.players["p2"].scored_secrets = ["amass_wealth"]
    out.players["p1"].trade_goods = 20  # Amass Wealth: 4 res + 4 inf + 4 TG
    return out


def _elect_objective(state: GameState) -> list[tuple[str, str, list[str]]]:
    return _votes(state, "amass_wealth")


def test_classified_document_leak_scores(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol: the objective's top voter (not its owner) scores it; official only reveals."""

    def points(run: PaxRun) -> int:
        return run.after.players["p1"].victory_points

    def expect_official(run: PaxRun) -> None:
        assert points(run) == 0
        assert "amass_wealth" in run.after.objectives.revealed

    def expect_pax(run: PaxRun) -> None:
        assert points(run) == 1
        assert "amass_wealth" in run.after.objectives.scored
        assert run.after.players["p1"].trade_goods == 8  # payment taken

    _run(
        _case(
            "agendas:classified",
            setup=_setup_leak,
            act=_resolve(_elect_objective),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=points,
        ),
        registry,
        pax_registry,
    )


def _setup_leak_owner_votes(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(registry, card="classified", owners=_by_planet(_three_planets(registry)))
    out.players["p1"].scored_secrets = ["amass_wealth"]  # the owner is also the top voter
    out.decks.action_card_deck = ["bribery", "hack", "salvage", "veto", "overrule"]
    return out


def test_classified_document_leak_draws(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol: a top voter who cannot score the objective (its first owner) draws 2 cards."""

    def cards(run: PaxRun) -> int:
        return len(run.after.players["p1"].private.action_cards)

    def expect_official(run: PaxRun) -> None:
        assert cards(run) == 0

    def expect_pax(run: PaxRun) -> None:
        assert cards(run) == 2
        assert run.after.players["p1"].victory_points == 0

    _run(
        _case(
            "agendas:classified",
            setup=_setup_leak_owner_votes,
            act=_resolve(_elect_objective),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=cards,
        ),
        registry,
        pax_registry,
    )


# =========================================================================================
# Ixthian Artifact
# =========================================================================================


def _setup_artifact(state: GameState, registry: StaticDataRegistry) -> GameState:
    return _agenda_state(registry, card="artifact", owners=_by_planet(_three_planets(registry)))


def test_ixthian_artifact_roll(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """The seed gives a 6: official researches (6-10), Absol wipes Mecatol's system (1-6)."""

    def techs(run: PaxRun) -> int:
        return len(run.after.players["p1"].technologies)

    def expect_official(run: PaxRun) -> None:
        roll = run.after.table_roll or {}
        assert roll["dice"] == [6]
        assert roll["hitsOn"] == 6
        assert techs(run) == 1

    def expect_pax(run: PaxRun) -> None:
        roll = run.after.table_roll or {}
        assert roll["dice"] == [6]
        assert roll["hitsOn"] == 7
        assert techs(run) == 0

    _run(
        _case(
            "agendas:artifact",
            setup=_setup_artifact,
            act=_resolve(lambda state: _votes(state, "for"), _answer_first),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=techs,
        ),
        registry,
        pax_registry,
    )


def _mecatol_state(registry: StaticDataRegistry, card: str = "artifact") -> GameState:
    used: set[str] = set()
    owners = {
        _free_planet(registry, 2, used): "p1",
        _free_planet(registry, 3, used): "p2",
        _free_planet(registry, 1, used): "p3",
    }
    out = _agenda_state(registry, card=card, owners=owners)
    out.systems[MECATOL_POSITION] = SystemState(
        position=MECATOL_POSITION,
        system_id=MECATOL_SYSTEM_ID,
        planet_owners={MECATOL_PLANET: "p1"},
    )
    return out


def test_ixthian_artifact_pax_disaster(pax_registry: StaticDataRegistry) -> None:
    """Absol 1-6: every unit in the Mecatol Rex system is destroyed (official 6: research)."""
    out = _mecatol_state(pax_registry)
    out.rng_seed = 2026  # the first d10 roll is a 6: Absol wipes the Mecatol system
    system = out.systems[MECATOL_POSITION]
    unit_ops = __import__("src.core.unit_ops", fromlist=["place_units"])
    unit_ops.place_units(out, system, "space", "p2", "cruiser", 2, UnitCause.PLACED)
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, outcome, planets in _votes(out, "for"):
            out = agenda_phase.cast_vote(out, pax_registry, pid, outcome, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
    assert out.systems[MECATOL_POSITION].space_units.get("p2") in (None, {})
    assert out.table_rolls[-1]["hitsOn"] == 7


def test_ixthian_artifact_pax_research(pax_registry: StaticDataRegistry) -> None:
    """Absol 7-10: every player may research 2 technologies (seed 1 rolls a 7)."""
    out = _mecatol_state(pax_registry)
    from src.core.game_state import GameState as _GameState  # noqa: F401 (typing only)

    out.rng_seed = 1
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, o, planets in _votes(out, "for"):
            out = agenda_phase.cast_vote(out, pax_registry, pid, o, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
    assert out.table_rolls[-1]["dice"] == [7]
    assert out.table_rolls[-1]["hitsOn"] == 7
    research = [e for e in out.active_effects if e.key == "agendas:artifact:research"]
    assert len(research) == 3  # one effect per player
    # The Mecatol system is untouched by a good roll.
    assert out.systems[MECATOL_POSITION].space_units == {}


@pax_ruling("C_agendas/ixthian-artifact/8")
def test_ixthian_artifact_pax_rolls_zero_as_ten(pax_registry: StaticDataRegistry) -> None:
    """The 0 on the d10 reads as 10: seed 3 rolls a 10, which is the 7-10 research result."""
    out = _mecatol_state(pax_registry)
    out.rng_seed = 3  # the first d10 roll is a 10 (the physical die's 0)
    unit_ops = __import__("src.core.unit_ops", fromlist=["place_units"])
    unit_ops.place_units(
        out, out.systems[MECATOL_POSITION], "space", "p2", "cruiser", 2, UnitCause.PLACED
    )
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, o, planets in _votes(out, "for"):
            out = agenda_phase.cast_vote(out, pax_registry, pid, o, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
    assert out.table_rolls[-1]["dice"] == [10]
    assert out.table_rolls[-1]["hitsOn"] == 7
    # 10 >= 7: research, not the Mecatol disaster.
    assert out.systems[MECATOL_POSITION].space_units.get("p2")
    research = [e for e in out.active_effects if e.key == "agendas:artifact:research"]
    assert len(research) == 3  # one effect per player


@pax_ruling("C_agendas/ixthian-artifact/9")
def test_ixthian_artifact_against(pax_registry: StaticDataRegistry) -> None:
    """Absol Against: the card attaches to Mecatol Rex; its controller gains and loses 1 VP."""
    out = _mecatol_state(pax_registry)
    unit_ops = __import__("src.core.unit_ops", fromlist=["place_units"])
    unit_ops.place_units(
        out, out.systems[MECATOL_POSITION], MECATOL_PLANET, "p1", "infantry", 1, UnitCause.PLACED
    )
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, o, planets in _votes(out, "against"):
            out = agenda_phase.cast_vote(out, pax_registry, pid, o, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
        assert out.planet_attachments.get(MECATOL_PLANET) == ["artifact"]
        assert out.players["p1"].victory_points == 1
        control.set_planet_control(out, MECATOL_POSITION, MECATOL_PLANET, "p2", pax_registry)
        assert out.players["p1"].victory_points == 0
        assert out.players["p2"].victory_points == 1
        control.set_planet_control(out, MECATOL_POSITION, MECATOL_PLANET, None, pax_registry)
        assert out.players["p2"].victory_points == 0


# =========================================================================================
# Judicial Abolishment
# =========================================================================================


def _setup_abolishment(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(
        registry,
        card="abolishment",
        owners=_by_planet(_three_planets(registry)),
    )
    out.decks.agenda_laws = {"checks": "for"}
    out.decks.agenda_deck = ["abolishment", "regulations"]  # bottom: the revealed law
    return out


def _abolish_votes(state: GameState) -> list[tuple[str, str, list[str]]]:
    if "against" in state.agenda.outcomes:  # type: ignore[union-attr]
        return _votes(state, "against")
    return _votes(state, sorted(state.decks.agenda_laws)[0])


def test_judicial_abolishment_against(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Official discards the elected law; Absol Against reveals a law and puts it in play."""

    def laws(run: PaxRun) -> dict[str, str]:
        return dict(run.after.decks.agenda_laws)

    def expect_official(run: PaxRun) -> None:
        assert laws(run) == {}

    def expect_pax(run: PaxRun) -> None:
        # "checks" stays (the elected outcome is now "for" by the top Against voter's choice).
        assert laws(run) == {"checks": "for", "regulations": "for"}

    _run(
        _case(
            "agendas:abolishment",
            setup=_setup_abolishment,
            act=_resolve(_abolish_votes, _answer_all_single),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=laws,
        ),
        registry,
        pax_registry,
    )


def test_judicial_abolishment_for(pax_registry: StaticDataRegistry) -> None:
    """Absol For: at the start of the agenda phase the speaker may spend 6 influence for a law."""
    used: set[str] = set()
    rich = _free_planet(pax_registry, 3, used)
    filler = _free_planet(pax_registry, 1, used)
    out = _agenda_state(
        pax_registry, card="abolishment", owners={rich: "p1", filler: "p2"}
    )
    out.decks.agenda_laws = {"abolishment": "for", "regulations": "for"}
    out.systems["101"].planet_owners = {rich: "p2", filler: "p1"}  # the speaker holds 3 influence
    out.players["p2"].trade_goods = 5
    with BoundRegistry(pax_registry):
        triggers.fire(out, GameEvent.PHASE, Moment.START, ctx={"phase": "agenda"})
        offers = [o for o in out.pending_offers if o.player_id == "p2"]
        assert offers, "the speaker must be offered the repeal"
        hook = rules_hooks.hook_by_seq(offers[0].hook_seq)
        assert hook is not None and hook.inputs is not None
        inputs = hook.inputs(out, pax_registry, "p2", offers[0].ctx)
        params = offer_inputs.single_params(inputs)
        params.update({"law": "regulations", "planets": [rich], "trade_goods": 3})
        out = triggers.accept_offer(out, "p2", offers[0].id, params)
    assert "regulations" not in out.decks.agenda_laws
    assert rich in out.players["p2"].exhausted_planets
    assert out.players["p2"].trade_goods == 2


# =========================================================================================
# Mutiny
# =========================================================================================


def _setup_mutiny(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(registry, card="mutiny", owners=_by_planet(_three_planets(registry)))
    out.players["p2"].strategy_cards = [3]  # Politics
    return out


def test_mutiny_for(registry: StaticDataRegistry, pax_registry: StaticDataRegistry) -> None:
    """Absol For: exhaust Politics, top "For" takes the speaker, unanimous "For" pays +1 VP."""

    def points(run: PaxRun) -> tuple[str, int]:
        return (run.after.speaker_id or "", run.after.players["p1"].victory_points)

    def expect_official(run: PaxRun) -> None:
        assert points(run) == ("p2", 1)

    def expect_pax(run: PaxRun) -> None:
        assert points(run) == ("p1", 2)
        assert run.after.players["p2"].exhausted_strategy_cards == [3]
        assert run.after.players["p2"].victory_points == 1

    _run(
        _case(
            "agendas:mutiny",
            setup=_setup_mutiny,
            act=_resolve(lambda state: _votes(state, "for")),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=points,
        ),
        registry,
        pax_registry,
    )


def _setup_mutiny_against(state: GameState, registry: StaticDataRegistry) -> GameState:
    used: set[str] = set()
    owners = {
        _free_planet(registry, 2, used): "p1",
        _free_planet(registry, 3, used): "p2",
        _free_planet(registry, 1, used): "p3",
    }
    out = _agenda_state(registry, card="mutiny", owners=owners)
    out.players["p1"].private.promissory_notes = ["grn_an"]
    out.players["p1"].victory_points = 2
    return out


def test_mutiny_against_notes(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol Against: a "For" voter loses 1 VP and gives the speaker a note."""

    def act(game: Any) -> GameState:
        registry_ = game.registry
        state = agenda_phase.reveal_agenda(game.state, registry_, "p2")
        state = agenda_phase.cast_vote(state, registry_, "p3", "against", [_planet_of(state, "p3")])
        state = agenda_phase.cast_vote(state, registry_, "p1", "for", [_planet_of(state, "p1")])
        state = agenda_phase.cast_vote(state, registry_, "p2", "against", [_planet_of(state, "p2")])
        state = agenda_phase.confirm_outcome(state, registry_, "p2")
        return _answer_all_single(state, registry_)

    def points(run: PaxRun) -> int:
        return run.after.players["p1"].victory_points

    def expect_official(run: PaxRun) -> None:
        assert points(run) == 1
        assert run.after.players["p2"].private.promissory_notes == []

    def expect_pax(run: PaxRun) -> None:
        assert points(run) == 1
        assert run.after.players["p2"].private.promissory_notes == ["grn_an"]
        assert run.after.players["p1"].private.promissory_notes == []

    _run(
        _case(
            "agendas:mutiny",
            setup=_setup_mutiny_against,
            act=act,
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: len(run.after.players["p2"].private.promissory_notes),
        ),
        registry,
        pax_registry,
    )


def test_mutiny_against_all_against(pax_registry: StaticDataRegistry) -> None:
    """Absol Against with no "For" voter: the speaker and the other top "Against" gain 1 VP."""
    used: set[str] = set()
    owners = {
        _free_planet(pax_registry, 2, used): "p1",
        _free_planet(pax_registry, 3, used): "p2",
        _free_planet(pax_registry, 1, used): "p3",
    }
    out = _agenda_state(pax_registry, card="mutiny", owners=owners)
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, o, planets in _votes(out, "against"):
            out = agenda_phase.cast_vote(out, pax_registry, pid, o, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
    assert out.players["p1"].victory_points == 1  # top "Against" (3 votes)
    assert out.players["p2"].victory_points == 1  # the speaker


def test_mutiny_for_unanimity_ignores_a_player_who_could_not_vote(
    pax_registry: StaticDataRegistry,
) -> None:
    """absol-faq Mutiny: only players who voted or abstained count for "all players voted For".

    p3 owns no planet, so it has no votes and abstains; that must not block the speaker's extra
    point when p1 and p2 both voted "For".
    """
    by_player = _three_planets(pax_registry)
    del by_player["p3"]
    out = _agenda_state(
        pax_registry, card="mutiny", owners=_by_planet(by_player)
    )
    out.players["p2"].strategy_cards = [3]  # Politics, exhausted by the "For"
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        assert agenda_phase.current_voter(out) == "p3"  # it is p3's turn, with nothing to vote
        out = agenda_phase.abstain(out, pax_registry, "p3")
        out = agenda_phase.cast_vote(out, pax_registry, "p1", "for", [_planet_of(out, "p1")])
        out = agenda_phase.cast_vote(out, pax_registry, "p2", "for", [_planet_of(out, "p2")])
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
    assert out.agenda is not None and out.agenda.resolved_outcome == "for"
    # p1 (the top "For" voter) took the speaker token: 1 VP for voting "For" + 1 unanimous.
    assert out.speaker_id == "p1"
    assert out.players["p1"].victory_points == 2
    assert out.players["p2"].victory_points == 1
    assert out.players["p3"].victory_points == 0
    assert out.players["p2"].exhausted_strategy_cards == [3]


def test_mutiny_for_unanimity_counts_an_abstainer_who_could_vote_trade_goods(
    pax_registry: StaticDataRegistry,
) -> None:
    """An Executive Order player with no ready planet votes with trade goods (RULES.md 62.25).

    p3 owns nothing but, as the Executive Order player, had 2 trade-good votes: its abstention is
    voluntary, so it counts for "all players voted For" and the speaker gains no extra point.
    """
    by_player = _three_planets(pax_registry)
    del by_player["p3"]
    out = _agenda_state(pax_registry, card="mutiny", owners=_by_planet(by_player))
    assert out.agenda is not None
    out.agenda.executive = "p3"  # Executive Order: its player spends trade goods as votes
    out.players["p3"].trade_goods = 2
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p3")
        # The shared base-vote model (used by cast_vote) sees the trade-good votes.
        assert agenda_phase.max_votes(out, pax_registry, "p3") == 2
        out = agenda_phase.cast_vote(out, pax_registry, "p1", "for", [_planet_of(out, "p1")])
        out = agenda_phase.cast_vote(out, pax_registry, "p2", "for", [_planet_of(out, "p2")])
        out = agenda_phase.abstain(out, pax_registry, "p3")
        out = agenda_phase.confirm_outcome(out, pax_registry, "p3")
    assert out.players["p1"].victory_points == 1  # 1 for voting "For", no unanimous point
    assert out.players["p2"].victory_points == 1
    assert out.players["p3"].victory_points == 0


# =========================================================================================
# New Constitution
# =========================================================================================


def _setup_constitution(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(
        registry, card="constitution", owners=_by_planet(_three_planets(registry))
    )
    out.decks.agenda_laws = {"checks": "for", "regulations": "for"}
    out.decks.agenda_deck = ["constitution", "regulations", "checks"]
    return out


def test_new_constitution_for(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol For: discards every law, the top "For" takes the speaker and re-votes a fresh law."""

    def after(run: PaxRun) -> tuple[str | None, str | None]:
        agenda = run.after.agenda
        return (run.after.speaker_id, agenda.revote_law if agenda is not None else None)

    def expect_official(run: PaxRun) -> None:
        assert run.after.decks.agenda_laws == {}
        assert after(run) == ("p2", None)

    def expect_pax(run: PaxRun) -> None:
        assert run.after.decks.agenda_laws == {}
        assert after(run) == ("p1", "checks")

    _run(
        _case(
            "agendas:constitution",
            setup=_setup_constitution,
            act=_resolve(lambda state: _votes(state, "for")),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=after,
        ),
        registry,
        pax_registry,
    )


def test_new_constitution_revote_puts_the_law_in_play(
    pax_registry: StaticDataRegistry,
) -> None:
    """The revealed law is voted on "as if just revealed": For puts it into play."""
    out = _setup_constitution(GameState(), pax_registry)
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, o, planets in _votes(out, "for"):
            out = agenda_phase.cast_vote(out, pax_registry, pid, o, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
        assert "checks" not in out.decks.agenda_laws
        out = agenda_phase.continue_agenda(out, pax_registry, "p1")  # the new speaker
        assert out.agenda is not None and out.agenda.agenda_id == "checks"
        assert out.agenda.step is AgendaStep.VOTE
        for pid in list(out.agenda.vote_order):
            out = agenda_phase.abstain(out, pax_registry, pid)
        out = agenda_phase.decide_tie(out, pax_registry, "p1", "for")
        out = agenda_phase.confirm_outcome(out, pax_registry, "p1")
    assert out.decks.agenda_laws == {"checks": "for"}


def test_new_constitution_shuffles_the_other_agendas_back(
    pax_registry: StaticDataRegistry,
) -> None:
    """Non-law agendas revealed on the way are shuffled INTO the deck and peeks are forgotten."""
    out = _agenda_state(
        pax_registry, card="constitution", owners=_by_planet(_three_planets(pax_registry))
    )
    out.decks.agenda_laws = {"checks": "for"}
    # From the bottom: "mutiny" (a directive), then the law "checks"; "regulations" stays.
    out.decks.agenda_deck = ["constitution", "regulations", "checks", "mutiny"]
    out.players["p2"].private.agenda_peek = ["regulations"]
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, o, planets in _votes(out, "for"):
            out = agenda_phase.cast_vote(out, pax_registry, pid, o, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
    assert out.agenda is not None and out.agenda.revote_law == "checks"
    assert "mutiny" in out.decks.agenda_deck
    assert out.players["p2"].private.agenda_peek == []


def test_every_law_elects_a_modelled_outcome(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Judicial Abolishment's "if applicable": every law in either deck has a modelled election.

    The fallback (a law with a free-text outcome enters play "For") stays defensive: this test
    proves it is unreachable with the shipped cards.
    """
    state = _agenda_state(registry, card="constitution", owners={})
    state.seating_order = ["p1", "p2", "p3"]
    for reg in (registry, pax_registry):
        for agenda_id in reg.catalog.all(ComponentCategory.AGENDA):
            definition = agenda_phase.agenda_def(reg, agenda_id)
            if definition is None or str(definition.type or "").strip().lower() != "law":
                continue
            kind = agenda_phase.classify_target(definition.target)
            assert kind != "manual", f"{agenda_id}: no modelled election kind"
            if kind in ("for_against", "player", "player_techs", "law"):
                assert agenda_phase.candidate_outcomes(state, reg, kind), agenda_id


def test_judicial_abolishment_resolves_the_law_in_its_own_tally(
    pax_registry: StaticDataRegistry,
) -> None:
    """The revealed law reads its own tally: its clauses see the top "Against" voter."""
    used: set[str] = set()
    owners = {
        _free_planet(pax_registry, 2, used): "p1",
        _free_planet(pax_registry, 3, used): "p2",
        _free_planet(pax_registry, 1, used): "p3",
    }
    out = _agenda_state(pax_registry, card="abolishment", owners=owners)
    out.decks.agenda_laws = {"checks": "for"}
    out.decks.agenda_deck = ["abolishment", "conventions"]  # bottom: the revealed law
    p1_culture = _trait_planets(pax_registry, "cultural", 3, used)
    p2_culture = _trait_planets(pax_registry, "cultural", 2, used)
    out.systems["102"] = SystemState(
        position="102",
        system_id="115",
        planet_owners={
            **{planet: "p1" for planet in p1_culture},
            **{planet: "p2" for planet in p2_culture},
        },
    )
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        out = agenda_phase.cast_vote(out, pax_registry, "p3", "against", [_planet_of(out, "p3")])
        out = agenda_phase.cast_vote(out, pax_registry, "p1", "for", [_planet_of(out, "p1")])
        out = agenda_phase.cast_vote(out, pax_registry, "p2", "against", [_planet_of(out, "p2")])
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
        offer = next(o for o in out.pending_offers if o.player_id == "p2")
        out = triggers.accept_offer(out, "p2", offer.id, {"outcome": "for"})
    assert out.decks.agenda_laws.get("conventions") == "for"
    # Conventions of War For: 1 TG per cultural planet of ITS top voter - p2 (3 "Against" votes),
    # never p1, who was the Abolishment's "For" leader.
    assert out.players["p2"].trade_goods == len(p2_culture)
    assert out.players["p1"].trade_goods == 0


def test_judicial_abolishment_gives_up_with_a_note(pax_registry: StaticDataRegistry) -> None:
    """No law left in the deck: the search stops and leaves a public note (no silent no-op)."""
    out = _agenda_state(
        pax_registry, card="abolishment", owners=_by_planet(_three_planets(pax_registry))
    )
    out.decks.agenda_laws = {"checks": "for"}
    out.decks.agenda_deck = ["abolishment", "mutiny"]  # bottom: a directive, no law behind it
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, o, planets in _votes(out, "against"):
            out = agenda_phase.cast_vote(out, pax_registry, pid, o, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
    notes = [
        note for note in out.ability_notes
        if note.get("component") == "agendas:abolishment"
    ]
    assert notes, "the give-up must be visible in the Activity feed"
    assert "mutiny" in out.decks.agenda_deck  # the non-law card came back
    assert not [o for o in out.pending_offers if o.player_id == "p2"]


def _setup_constitution_against(
    state: GameState, registry: StaticDataRegistry
) -> GameState:
    used: set[str] = set()
    owners = {
        _free_planet(registry, 2, used): "p1",
        _free_planet(registry, 3, used): "p2",
        _free_planet(registry, 1, used): "p3",
    }
    out = _agenda_state(registry, card="constitution", owners=owners)
    out.players["p2"].private.promissory_notes = ["grn_an"]
    out.players["p3"].private.promissory_notes = ["red_pc"]
    return out


def test_new_constitution_against(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol Against: every "Against" / abstaining player gives a note to a "For" voter."""

    def notes(run: PaxRun) -> tuple[int, int]:
        return (
            len(run.after.players["p1"].private.promissory_notes),
            len(run.after.players["p2"].private.promissory_notes),
        )

    def expect_official(run: PaxRun) -> None:
        assert notes(run) == (0, 1)

    def expect_pax(run: PaxRun) -> None:
        # p1 voted For; p2 and p3 voted Against and each give p1 a note.
        assert notes(run) == (2, 0)

    _run(
        _case(
            "agendas:constitution",
            setup=_setup_constitution_against,
            act=_resolve(
                lambda state: [
                    ("p3", "against", [_planet_of(state, "p3")]),
                    ("p1", "for", [_planet_of(state, "p1")]),
                    ("p2", "against", [_planet_of(state, "p2")]),
                ],
                _answer_all_single,
            ),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=notes,
        ),
        registry,
        pax_registry,
    )


# =========================================================================================
# Miscount Disclosed
# =========================================================================================


def _miscount_state(registry: StaticDataRegistry) -> GameState:
    used: set[str] = set()
    first = {
        _free_planet(registry, 3, used): "p1",
        _free_planet(registry, 2, used): "p2",
        _free_planet(registry, 1, used): "p3",
    }
    out = _agenda_state(registry, card="miscount", owners=first)
    second = {
        _free_planet(registry, 2, used): "p1",  # the revote: against, 2 votes
        _free_planet(registry, 3, used): "p2",  # the revote: for, 3 votes
        _free_planet(registry, 1, used): "p3",  # abstains
    }
    out.systems["102"] = SystemState(position="102", system_id="115", planet_owners=second)
    out.decks.agenda_laws = {"conscription": "for"}
    return out


def _setup_miscount(state: GameState, registry: StaticDataRegistry) -> GameState:
    return _miscount_state(registry)


def _miscount_act(game: Any) -> GameState:
    registry = game.registry
    state = game.state
    state = agenda_phase.reveal_agenda(state, registry, "p2")
    for pid, o, planets in _votes(state, "conscription"):
        state = agenda_phase.cast_vote(state, registry, pid, o, planets)
    state = agenda_phase.confirm_outcome(state, registry, "p2")
    state = agenda_phase.continue_agenda(state, registry, "p2")
    assert state.agenda is not None and state.agenda.agenda_id == "conscription"
    owners = state.systems["102"].planet_owners
    by_player = {pid: planet for planet, pid in owners.items()}
    for pid in state.agenda.vote_order:
        if pid == "p3":
            state = agenda_phase.abstain(state, registry, pid)
            continue
        outcome = "against" if pid == "p1" else "for"
        state = agenda_phase.cast_vote(state, registry, pid, outcome, [by_player[pid]])
    return agenda_phase.confirm_outcome(state, registry, "p2")


def test_miscount_disclosed(registry: StaticDataRegistry, pax_registry: StaticDataRegistry) -> None:
    """Absol: the elected law's top voter casts 1 extra vote per player in the revote."""

    def law(run: PaxRun) -> str | None:
        return run.after.decks.agenda_laws.get("conscription")

    def expect_official(run: PaxRun) -> None:
        assert law(run) == "for"  # 3 for vs 2 against

    def expect_pax(run: PaxRun) -> None:
        assert law(run) is None  # p1 casts 2 + 3 extra = 5 against votes

    _run(
        _case(
            "agendas:miscount",
            setup=_setup_miscount,
            act=_miscount_act,
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=law,
        ),
        registry,
        pax_registry,
    )


# =========================================================================================
# Regulated Conscription
# =========================================================================================


def _setup_conscription(state: GameState, registry: StaticDataRegistry) -> GameState:
    planets = _three_planets(registry)
    out = _agenda_state(registry, card="conscription", owners=_by_planet(planets))
    factories = _trait_planets(registry, "industrial", 2, set(planets.values()))
    out.systems["102"] = SystemState(
        position="102", system_id="115", planet_owners={p: "p1" for p in factories}
    )
    return out


def test_regulated_conscription_for(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol For: the top "For" voter gains 1 TG per industrial planet (official: none)."""

    def tgs(run: PaxRun) -> int:
        return run.after.players["p1"].trade_goods

    def expect_official(run: PaxRun) -> None:
        assert tgs(run) == 0

    def expect_pax(run: PaxRun) -> None:
        # 1 TG for every industrial planet the top "For" voter controls.
        owned = [
            p for p, owner in objectives.planet_owners(run.after).items() if owner == "p1"
        ]
        industrial = [
            p for p in owned if "industrial" in exploration.planet_traits(run.registry, p)
        ]
        assert industrial
        assert tgs(run) == len(industrial)
        with BoundRegistry(pax_registry):
            assert rules_hooks.modify(
                rules_hooks.POINT_PRODUCTION_UNITS_PER_COST, run.after, "p2", 0
            ) == -1

    _run(
        _case(
            "agendas:conscription",
            setup=_setup_conscription,
            act=_resolve(lambda state: _votes(state, "for")),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=tgs,
        ),
        registry,
        pax_registry,
    )


def _setup_conscription_against(
    state: GameState, registry: StaticDataRegistry
) -> GameState:
    used: set[str] = set()
    owners = {
        _free_planet(registry, 2, used): "p1",
        _free_planet(registry, 3, used): "p2",
        _free_planet(registry, 1, used): "p3",
    }
    out = _agenda_state(registry, card="conscription", owners=owners)
    out.players["p2"].private.promissory_notes = ["grn_an"]
    factories = _trait_planets(registry, "industrial", 2, used)
    out.systems["102"] = SystemState(
        position="102", system_id="115", planet_owners={p: "p3" for p in factories}
    )
    return out


def test_regulated_conscription_against(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol Against: top "Against" gives the industrial leader a note; voters exhaust later."""

    def notes(run: PaxRun) -> int:
        return len(run.after.players["p3"].private.promissory_notes)

    def expect_official(run: PaxRun) -> None:
        assert notes(run) == 0

    def expect_pax(run: PaxRun) -> None:
        assert notes(run) == 1
        deferred = [
            e for e in run.after.active_effects if e.key == "agendas:conscription:pax"
        ]
        assert len(deferred) == 3  # every "Against" voter exhausts industrial planets later

    _run(
        _case(
            "agendas:conscription",
            setup=_setup_conscription_against,
            act=_resolve(
                lambda state: _votes(state, "against"), _answer_all_single
            ),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=notes,
        ),
        registry,
        pax_registry,
    )


@pax_ruling("C_agendas/regulated-conscription/1")
def test_regulated_conscription_single_leader_asks_nothing(
    pax_registry: StaticDataRegistry,
) -> None:
    """No tie for the most industrial planets: the note goes straight to the one leader."""
    out = _setup_conscription_against(GameState(), pax_registry)
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, o, planets in _votes(out, "against"):
            out = agenda_phase.cast_vote(out, pax_registry, pid, o, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
    assert not [
        offer for offer in out.pending_offers
        if offer.label == "Speaker breaks the tie for the most planets"
    ]
    # With one note in hand there is no note choice: it goes straight to the single leader.
    assert out.players["p3"].private.promissory_notes == ["grn_an"]


def _setup_conscription_tie(registry: StaticDataRegistry) -> GameState:
    """p1 and p3 tie for the most industrial planets; p2 is the speaker and the note giver."""
    used: set[str] = set()
    owners = {
        _planet_without_trait(registry, 2, "industrial", used): "p1",
        _free_planet(registry, 3, used): "p2",
        _planet_without_trait(registry, 1, "industrial", used): "p3",
    }
    out = _agenda_state(registry, card="conscription", owners=owners)
    out.players["p2"].private.promissory_notes = ["grn_an"]
    first, second = _trait_planets(registry, "industrial", 2, used)
    out.systems["102"] = SystemState(
        position="102", system_id="115", planet_owners={first: "p1", second: "p3"}
    )
    return out


@pax_ruling("C_agendas/regulated-conscription/1")
def test_regulated_conscription_tie_goes_to_the_speaker(
    pax_registry: StaticDataRegistry,
) -> None:
    """Two tied industrial leaders: the SPEAKER picks the receiver, not speaker order."""
    out = _setup_conscription_tie(pax_registry)
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, o, planets in _votes(out, "against"):
            out = agenda_phase.cast_vote(out, pax_registry, pid, o, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
        tie = [o for o in out.pending_offers if o.mandatory]
        assert len(tie) == 1, [(o.player_id, o.label) for o in out.pending_offers]
        hook = rules_hooks.hook_by_seq(tie[0].hook_seq)
        assert hook is not None and hook.inputs is not None
        inputs = hook.inputs(out, pax_registry, tie[0].player_id, tie[0].ctx)
        offered = sorted(o["value"] for o in inputs[0]["options"])
        assert offered == ["p1", "p3"]  # both tied players, the speaker decides
        # Answer p1: speaker order would pick p3, so this proves the speaker's choice wins.
        out = triggers.accept_offer(out, tie[0].player_id, tie[0].id, {"player": "p1"})
        out = _answer_all_single(out, pax_registry)
    assert out.players["p1"].private.promissory_notes == ["grn_an"]
    assert out.players["p3"].private.promissory_notes == []
    assert any(
        entry.get("component") == "agendas:conscription"
        and entry.get("detail")
        == "the speaker settles the tie for the player with the most planets"
        and entry.get("victim") == "p1"
        and entry.get("player") == "p2"  # the speaker's decision is visible in the feed
        for entry in out.ability_notes
    )
    # The deferred exhaust of the voters is unaffected by the speaker's tie decision.
    deferred = [e for e in out.active_effects if e.key == "agendas:conscription:pax"]
    assert len(deferred) == 3


def test_regulated_conscription_against_exhausts(
    pax_registry: StaticDataRegistry,
) -> None:
    """The deferred clause: at the start of the next strategy phase the voters exhaust factories."""
    out = _setup_conscription_against(GameState(), pax_registry)
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, o, planets in _votes(out, "against"):
            out = agenda_phase.cast_vote(out, pax_registry, pid, o, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
        out = _answer_all_single(out, pax_registry)
        triggers.fire(out, GameEvent.PHASE, Moment.START, ctx={"phase": "strategy"})
    factories = sorted(out.systems["102"].planet_owners)
    assert all(p in out.players["p3"].exhausted_planets for p in factories)
    assert not [e for e in out.active_effects if e.key == "agendas:conscription:pax"]


# =========================================================================================
# Prophecy of Ixth
# =========================================================================================


def _setup_prophecy(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(registry, card="prophecy", owners=_by_planet(_three_planets(registry)))
    system = out.systems["101"]
    unit_ops = __import__("src.core.unit_ops", fromlist=["place_units"])
    unit_ops.place_units(out, system, "space", "p1", "fighter", 1, UnitCause.PLACED)
    return out


def _prophecy_production(fighters: int) -> Callable[[Any], GameState]:
    def act(game: Any) -> GameState:
        registry = game.registry
        state = agenda_phase.reveal_agenda(game.state, registry, "p2")
        for pid, o, planets in _votes(state, "p1"):
            state = agenda_phase.cast_vote(state, registry, pid, o, planets)
        state = agenda_phase.confirm_outcome(state, registry, "p2")
        triggers.fire(
            state,
            GameEvent.PRODUCTION_USED,
            Moment.AFTER,
            subject="p1",
            ctx={"player": "p1", "position": "101", "units": {"fighter": fighters}},
        )
        return state

    return act


def test_prophecy_of_ixth(registry: StaticDataRegistry, pax_registry: StaticDataRegistry) -> None:
    """Absol returns the card to the common area with 1 fighter (official discards it)."""

    def value(run: PaxRun) -> str | None:
        return run.after.decks.agenda_laws.get("prophecy")

    def expect_official(run: PaxRun) -> None:
        assert value(run) is None  # official: discarded on any PRODUCTION

    def expect_pax(run: PaxRun) -> None:
        assert value(run) == "for"  # 1 fighter < 2: back to the common play area, still a law

    _run(
        _case(
            "agendas:prophecy",
            setup=_setup_prophecy,
            act=_prophecy_production(1),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=value,
        ),
        registry,
        pax_registry,
    )


def test_prophecy_of_ixth_benefits(pax_registry: StaticDataRegistry) -> None:
    """Absol: the owner ignores fighter-upgrade prerequisites, hits non-fighters and may keep it."""
    out = _setup_prophecy(GameState(), pax_registry)
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, o, planets in _votes(out, "p1"):
            out = agenda_phase.cast_vote(out, pax_registry, pid, o, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
        assert out.decks.agenda_laws["prophecy"] == "p1"
        fighter_ii = pax_registry.technologies["ff2"]
        assert technology.free_prerequisite_ignores(out, "p1", fighter_ii) == 2
        assert technology.free_prerequisite_ignores(out, "p2", fighter_ii) == 0
        assert rules_hooks.forbidden(
            rules_hooks.POINT_COMBAT_HITS_TO_NON_FIGHTERS, out, "p1", {"position": "101"}
        ) == {"fighter"}
        assert rules_hooks.forbidden(
            rules_hooks.POINT_COMBAT_HITS_TO_NON_FIGHTERS, out, "p2", {"position": "101"}
        ) == set()
        # 2+ fighters keep the card; 1 returns it to the common play area.
        triggers.fire(
            out, GameEvent.PRODUCTION_USED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "units": {"fighter": 2}},
        )
        assert out.decks.agenda_laws["prophecy"] == "p1"


def test_prophecy_of_ixth_common_area(pax_registry: StaticDataRegistry) -> None:
    """A player who produces 4+ fighters takes the card from the common play area."""
    out = _setup_prophecy(GameState(), pax_registry)
    out.decks.agenda_laws = {"prophecy": "for"}  # common play area
    with BoundRegistry(pax_registry):
        triggers.fire(
            out, GameEvent.PRODUCTION_USED, Moment.AFTER, subject="p2",
            ctx={"player": "p2", "units": {"fighter": 4}},
        )
        offers = [o for o in out.pending_offers if o.player_id == "p2"]
        assert offers
        out = triggers.accept_offer(out, "p2", offers[0].id, {})
    assert out.decks.agenda_laws["prophecy"] == "p2"


# =========================================================================================
# Publicize Weapon Schematics
# =========================================================================================


def _setup_schematics(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(registry, card="schematics", owners=_by_planet(_three_planets(registry)))
    out.players["p2"].technologies = ["cr2"]
    return out


def _schematics_votes(state: GameState) -> list[tuple[str, str, list[str]]]:
    outcome = state.agenda.outcomes[0] if state.agenda is not None else "for"
    return _votes(state, outcome)


def test_publicize_weapon_schematics(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol elects a unit upgrade; its type loses SUSTAIN DAMAGE and the top voter gains one."""

    def gained(run: PaxRun) -> tuple[str | None, bool]:
        return (
            run.after.decks.agenda_laws.get("schematics"),
            "cr2" in run.after.players["p1"].technologies,
        )

    def expect_official(run: PaxRun) -> None:
        assert gained(run) == ("for", False)
        with BoundRegistry(registry):
            assert rules_hooks.forbidden(
                rules_hooks.POINT_UNIT_SUSTAIN_LOST, run.after, "p1", {}
            ) == {"warsun"}

    def expect_pax(run: PaxRun) -> None:
        assert gained(run) == ("cr2", True)
        with BoundRegistry(pax_registry):
            assert rules_hooks.forbidden(
                rules_hooks.POINT_UNIT_SUSTAIN_LOST, run.after, "p1", {}
            ) == {"cruiser"}
            cruiser_ii = pax_registry.technologies["cr2"]
            assert technology.free_prerequisite_ignores(run.after, "p3", cruiser_ii) == 3

    _run(
        _case(
            "agendas:schematics",
            setup=_setup_schematics,
            act=_resolve(_schematics_votes, _answer_all_single),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=gained,
        ),
        registry,
        pax_registry,
    )


# =========================================================================================
# Conventions of War
# =========================================================================================


def _setup_conventions(state: GameState, registry: StaticDataRegistry) -> GameState:
    planets = _three_planets(registry)
    out = _agenda_state(registry, card="conventions", owners=_by_planet(planets))
    culture = _trait_planets(registry, "cultural", 3, set(planets.values()))
    out.systems["102"] = SystemState(
        position="102", system_id="115", planet_owners={p: "p1" for p in culture}
    )
    return out


def test_conventions_of_war_for(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol For: the top "For" voter gains 1 TG per cultural planet (official: no TG)."""

    def tgs(run: PaxRun) -> int:
        return run.after.players["p1"].trade_goods

    def expect_official(run: PaxRun) -> None:
        assert tgs(run) == 0

    def expect_pax(run: PaxRun) -> None:
        assert tgs(run) == 3
        with BoundRegistry(pax_registry):
            assert rules_hooks.forbidden(
                rules_hooks.POINT_BOMBARDMENT_FORBIDDEN_TRAITS, run.after, "p1", {}
            ) == {"cultural"}

    _run(
        _case(
            "agendas:conventions",
            setup=_setup_conventions,
            act=_resolve(lambda state: _votes(state, "for")),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=tgs,
        ),
        registry,
        pax_registry,
    )


def test_conventions_of_war_against(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol Against: the voters discard their cards; the top one pays the cultural leader."""

    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        used: set[str] = set()
        owners = {
            _free_planet(reg, 2, used): "p1",
            _free_planet(reg, 3, used): "p2",
            _free_planet(reg, 1, used): "p3",
        }
        out = _agenda_state(reg, card="conventions", owners=owners)
        out.decks.action_card_deck = ["bribery", "hack", "salvage", "veto", "overrule"]
        out.players["p2"].private.promissory_notes = ["grn_an"]
        culture = _trait_planets(reg, "cultural", 2, used)
        out.systems["102"] = SystemState(
            position="102", system_id="115", planet_owners={p: "p1" for p in culture}
        )
        for pid in ("p1", "p2", "p3"):
            out.players[pid].private.action_cards = ["bribery"]
        return out

    def act(game: Any) -> GameState:
        registry_ = game.registry
        state = agenda_phase.reveal_agenda(game.state, registry_, "p2")
        state = agenda_phase.cast_vote(state, registry_, "p3", "against", [_planet_of(state, "p3")])
        state = agenda_phase.cast_vote(state, registry_, "p1", "for", [_planet_of(state, "p1")])
        state = agenda_phase.cast_vote(state, registry_, "p2", "against", [_planet_of(state, "p2")])
        state = agenda_phase.confirm_outcome(state, registry_, "p2")
        return _answer_all_single(state, registry_)

    def state_after(run: PaxRun) -> tuple[int, int, int]:
        players = run.after.players
        return (
            len(players["p1"].private.action_cards),
            len(players["p2"].private.action_cards),
            len(players["p1"].private.promissory_notes),
        )

    def expect_official(run: PaxRun) -> None:
        assert state_after(run) == (1, 0, 0)

    def expect_pax(run: PaxRun) -> None:
        assert state_after(run) == (1, 0, 1)
        assert run.after.players["p2"].private.promissory_notes == []

    _run(
        _case(
            "agendas:conventions",
            setup=setup,
            act=act,
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=state_after,
        ),
        registry,
        pax_registry,
    )


@pax_ruling("C_agendas/conventions-of-war/2")
def test_conventions_of_war_tie_goes_to_the_speaker(
    pax_registry: StaticDataRegistry,
) -> None:
    """Two tied cultural leaders: the SPEAKER picks the receiver, not speaker order."""
    used: set[str] = set()
    owners = {
        _planet_without_trait(pax_registry, 2, "cultural", used): "p1",
        _free_planet(pax_registry, 3, used): "p2",
        _planet_without_trait(pax_registry, 1, "cultural", used): "p3",
    }
    out = _agenda_state(pax_registry, card="conventions", owners=owners)
    out.decks.action_card_deck = ["bribery", "hack", "salvage", "veto", "overrule"]
    out.players["p2"].private.promissory_notes = ["grn_an"]
    first, second = _trait_planets(pax_registry, "cultural", 2, used)
    out.systems["102"] = SystemState(
        position="102", system_id="115", planet_owners={first: "p1", second: "p3"}
    )
    for pid in ("p1", "p2", "p3"):
        out.players[pid].private.action_cards = ["bribery"]
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, o, planets in _votes(out, "against"):
            out = agenda_phase.cast_vote(out, pax_registry, pid, o, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
        tie = [o for o in out.pending_offers if o.mandatory]
        assert len(tie) == 1, [(o.player_id, o.label) for o in out.pending_offers]
        hook = rules_hooks.hook_by_seq(tie[0].hook_seq)
        assert hook is not None and hook.inputs is not None
        inputs = hook.inputs(out, pax_registry, tie[0].player_id, tie[0].ctx)
        offered = sorted(o["value"] for o in inputs[0]["options"])
        assert offered == ["p1", "p3"]  # both tied players, the speaker decides
        # Answer p1: speaker order would pick p3, so this proves the speaker's choice wins.
        out = triggers.accept_offer(out, tie[0].player_id, tie[0].id, {"player": "p1"})
        out = _answer_all_single(out, pax_registry)
    assert out.players["p1"].private.promissory_notes == ["grn_an"]
    assert out.players["p3"].private.promissory_notes == []
    assert any(
        entry.get("component") == "agendas:conventions"
        and entry.get("detail")
        == "the speaker settles the tie for the player with the most planets"
        and entry.get("victim") == "p1"
        and entry.get("player") == "p2"  # the speaker's decision is visible in the feed
        for entry in out.ability_notes
    )

# --- T-0239: X-89 on the Ixthian Artifact destructions --------------------------------------


def _artifact_map_state(registry: StaticDataRegistry) -> tuple[GameState, Any]:
    """A PAX agenda state on the demo map: Mecatol Rex at "000" (system 112), seed 2026 = a 6."""
    from src.api.demo_map import build_demo_grid

    grid = build_demo_grid(registry)
    state = _agenda_state(registry, card="artifact", owners=_by_planet(_three_planets(registry)))
    state.systems["000"] = SystemState(position="000", system_id=grid.system_id_at("000"))
    state.rng_seed = 2026  # the first d10 is a 6: the Absol 1-6 disaster
    return state, grid


def _run_artifact(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Reveal, vote "for" everywhere, confirm: the Absol disaster branch of Ixthian Artifact."""
    state = agenda_phase.reveal_agenda(state, registry, "p2")
    for pid, outcome, planets in _votes(state, "for"):
        state = agenda_phase.cast_vote(state, registry, pid, outcome, planets)
    return agenda_phase.confirm_outcome(state, registry, "p2")


def test_pax_x89_ixthian_artifact_disaster_saves_half(pax_registry: StaticDataRegistry) -> None:
    """The Mecatol disaster asks X-89 for the ground forces there; the tail waits for the answer."""
    from src.core import offers
    from tests.pax_kit import bound_map_grid

    state, grid = _artifact_map_state(pax_registry)
    planet = pax_registry.systems[grid.system_id_at("000")].planets[0]
    system = state.systems["000"]
    system.planet_units = {planet: {"p2": {"infantry": 4}}}
    system.space_units = {"p1": {"cruiser": 1}}  # ships go at once, next to the paused ground
    state.players["p2"].technologies = ["x89c4"]
    state.systems["101"].space_units = {"p3": {"cruiser": 1}}  # unit neighbour: losses scheduled
    with BoundRegistry(pax_registry), bound_map_grid(grid):
        state = _run_artifact(state, pax_registry)
        assert state.pending_destruction is not None
        assert state.systems["000"].space_units.get("p1") in (None, {})  # direct removal ran
        offer = next(o for o in state.pending_offers if "X-89" in o.label)
        (form,) = offers.offer_view(state, pax_registry, offer)["inputs"]
        assert (form["min"], form["max"]) == (2, 2)  # ceil(4 / 2) survive
        picks = [option["value"] for option in form["options"]][:2]
        after = offers.accept(state, grid, pax_registry, "p2", offer.id, {"survivors": picks})
        losses = [e for e in after.active_effects if e.key == "agendas:artifact:losses"]
    assert after.systems["000"].planet_units[planet]["p2"] == {"infantry": 2}
    assert "x89c4" in after.players["p2"].exhausted_technologies
    # The tail (the neighbour losses) ran only after the choice.
    assert any(effect.owner == "p3" for effect in losses)


def test_pax_x89_ixthian_artifact_neighbour_losses_ask_two_owners(
    pax_registry: StaticDataRegistry,
) -> None:
    """Two X-89 owners next to Mecatol are asked one after another; both answers are applied."""
    from src.core import offers, unit_ops
    from tests.pax_kit import bound_map_grid

    state, grid = _artifact_map_state(pax_registry)
    planet_1 = next(p for p, o in state.systems["101"].planet_owners.items() if o == "p1")
    unit_ops.place_units(
        state, state.systems["101"], planet_1, "p1", "infantry", 3, UnitCause.PLACED
    )
    unit_ops.place_units(
        state, state.systems["101"], planet_1, "p1", "mech", 1, UnitCause.PLACED
    )
    planet_2 = pax_registry.systems[grid.system_id_at("102")].planets[0]
    state.systems["102"] = SystemState(
        position="102", system_id=grid.system_id_at("102"),
        planet_units={planet_2: {"p2": {"infantry": 3, "mech": 1}}},
    )
    state.players["p1"].technologies = ["x89c4"]
    state.players["p2"].technologies = ["x89c4"]
    answered: list[tuple[str, str]] = []
    with BoundRegistry(pax_registry), bound_map_grid(grid):
        state = _run_artifact(state, pax_registry)
        for _ in range(8):
            pending = [
                o for o in state.pending_offers
                if "X-89" in o.label or "Mecatol" in o.label
            ]
            if not pending:
                break
            window = state.pending_window
            responder = getattr(window, "current_responder", None) if window is not None else None
            offer = next(
                (o for o in pending if responder in (None, o.player_id)), pending[0]
            )
            (form,) = offers.offer_view(state, pax_registry, offer)["inputs"]
            if "X-89" in offer.label:
                params = {"survivors": [o["value"] for o in form["options"]][: form["min"]]}
                answered.append((offer.player_id, "x89"))
            else:
                params = {form["key"]: [o["value"] for o in form["options"]][:3]}
                answered.append((offer.player_id, "losses"))
            state = offers.accept(
                state, grid, pax_registry, offer.player_id, offer.id, params
            )
    # Both owners were asked and both answers were applied (the decision window's order first,
    # then each X-89 card: p2's pause waits while p1's decision is still answerable).
    assert sorted(answered) == [
        ("p1", "losses"), ("p1", "x89"), ("p2", "losses"), ("p2", "x89")
    ]
    assert state.systems["101"].planet_units[planet_1]["p1"] == {"infantry": 2, "mech": 1}
    assert state.systems["102"].planet_units[planet_2]["p2"] == {"infantry": 2, "mech": 1}
    assert "x89c4" in state.players["p1"].exhausted_technologies
    assert "x89c4" in state.players["p2"].exhausted_technologies
