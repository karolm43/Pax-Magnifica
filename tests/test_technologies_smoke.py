"""Smoke test EVERY official technology (RULES.md 49/57): own it and use what it offers.

For each card of the active technology deck, on one rich action state (four players, home and
non-home planets of every trait, ships, structures, ground forces, trade goods, command tokens,
action cards, scored secrets) the test checks the deepest implemented path:

- ``ACTION`` technologies: build the form (``technology_abilities.form``) and execute the effect
  through ``technology_abilities.run_action_effect`` with the first and last valid answers;
- free abilities (``register_ability``): execute through ``technology_abilities.use_free_ability``;
- unit upgrades: the upgrade resolves to the unit variant (``combat.resolve_unit_variant``);
- every other technology: it must have a registered hook (``rules_hooks.covered_components``).

An ``ACTION`` technology that needs another phase (Genetic Recombination needs an open agenda)
is retried on a rich agenda state before it is reported as not applicable.

Per technology result: OK (effect/variant exercised), OK_PASSIVE (hook registered, not triggered
at this step), NOT_APPLICABLE (no legal target/phase in the test state), NO_DIRECT_EFFECT (no
action, free ability, hook or unit upgrade), FAIL, CRASH. Only FAIL/CRASH fail the test.
The summary is written to ``.pytest_cache/technologie_smoke.md``.

Run: ``uv run pytest tests/test_technologies_smoke.py -q -rs``.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from src.api.demo_map import build_demo_grid
from src.core import (
    agenda_phase,
    board_graph,
    combat,
    offer_inputs,
    planet_stats,
    rules_hooks,
    technology,
    technology_abilities,
)
from src.core.component_loader import excluded_key
from src.core.components import ComponentCategory
from src.core.game_state import (
    AgendaPhaseState,
    GameState,
    HeldPlay,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
)
from src.core.models import TechnologyDef
from src.core.objectives import deck_card_ids, objective_def
from src.core.registry import StaticDataRegistry
from tests.engine import fuzz as fuzzmod

ROOT = Path(__file__).resolve().parent.parent
REPORT_PATH = ROOT / ".pytest_cache" / "technologie_smoke.md"

OK = "OK"
OK_PASSIVE = "OK_PASSIVE"
NOT_APPLICABLE = "NOT_APPLICABLE"
NO_DIRECT_EFFECT = "NO_DIRECT_EFFECT"
FAIL = "FAIL"
CRASH = "CRASH"

HOME = {
    "p1": ("sol", "jord", "103"),
    "p2": ("mentak", "mollprimus", "104"),
    "p3": ("yin", "darien", "105"),
    "p4": ("muaat", "muaat", "106"),
}
COLORS = ("red", "blue", "green", "yellow")
EXTRA_SYSTEMS = {"901": "110", "902": "75", "903": "58", "904": "16"}
LAWS_IN_PLAY = {"revolution": "for", "conscription": "for"}


@dataclass
class Row:
    """One technology result."""

    tech_id: str
    name: str
    faction: str
    kind: str  # ACTION / FREE / UNIT_UPGRADE / PASSIVE
    status: str
    hooks: int = 0
    detail: str = ""


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True, scope="module")
def _grid(registry: StaticDataRegistry) -> Iterator[None]:
    """Bind the demo grid (Vortex / Wormhole Generator ask for adjacency)."""
    grid = build_demo_grid(registry)
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(lambda: grid)
    yield
    board_graph.bind_grid_provider(previous)


@pytest.fixture(autouse=True, scope="module")
def _usage() -> Iterator[None]:
    """Count executed technology hooks/effects (test-only instrumentation, as in the fuzzer).

    The counters patch ``rules_hooks.effect_for`` globally, so the module restore it for the next
    test file in the same process (test order under xdist is not fixed).
    """
    fuzzmod.install_usage_counters()
    yield
    fuzzmod.remove_usage_counters()


_ROWS: dict[str, Row] = {}


@pytest.fixture(autouse=True, scope="module")
def _report(request: pytest.FixtureRequest) -> Iterator[None]:
    yield
    if not _ROWS:
        return
    text = _render_report(sorted(_ROWS.values(), key=lambda r: r.tech_id))
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(text, encoding="utf-8")
    reporter = request.config.pluginmanager.get_plugin("terminalreporter")
    if reporter is not None:
        reporter.write_line("")
        reporter.write_line(text.split("\n\n", 1)[0])
        reporter.write_line(f"Full report: {REPORT_PATH}")


def _render_report(rows: list[Row]) -> str:
    counts = Counter(row.status for row in rows)
    args = " ".join(f"{key}={value}" for key, value in sorted(counts.items()))
    lines = [f"Technologies (smoke): {args}", "",
             "| Status | Technology | Faction | Kind | Hooks | Details |",
             "|---|---|---|---|---:|---|"]
    for row in rows:
        detail = row.detail.replace("|", "/").replace("\n", " ")
        lines.append(
            f"| {row.status} | {row.name} (`{row.tech_id}`) | {row.faction} | {row.kind} | "
            f"{row.hooks} | {detail} |"
        )
    return "\n".join(lines) + "\n"


def _all_ids() -> list[str]:
    """Technology deck ids, minus the components the user excluded from the game (T-0260).

    The deck is data and may still list an old card (``assets/data/decks/pok.json``); the
    exclusion list decides what is in play, so the smoke run cannot demand a missing card.
    """
    registry = StaticDataRegistry()
    return [
        tech_id
        for tech_id in deck_card_ids(registry, "technology")
        if not excluded_key(
            f"{ComponentCategory.TECHNOLOGY.value}:{tech_id}", registry.exclusions
        )
    ]


def _action_state(registry: StaticDataRegistry, tech: TechnologyDef) -> GameState:
    """Rich action-phase state: p1 owns the technology and has everything its effect may need."""
    grid = build_demo_grid(registry)
    systems = {
        position: SystemState(position=position, system_id=grid.system_id_at(position))
        for position in sorted(grid.positions)
    }
    for position, system_id in EXTRA_SYSTEMS.items():
        systems[position] = SystemState(position=position, system_id=system_id)

    secrets = deck_card_ids(registry, "secret_objective")
    cards = deck_card_ids(registry, "action_card")
    public = deck_card_ids(registry, "public_stage_1_objective")
    techs = list(technology.generic_pool(registry))
    players: dict[str, PlayerState] = {}
    for index, (pid, (faction, home_planet, home_position)) in enumerate(HOME.items()):
        secret = secrets[index]
        definition = objective_def(registry, secret)
        players[pid] = PlayerState(
            player_id=pid, color=COLORS[index], faction=faction, home_position=home_position,
            trade_goods=20, commodities=2, commodity_value=4,
            tactical_cc=3, fleet_cc=5, strategic_cc=3, cc_reinf=5,
            technologies=list(techs[index * 3:(index + 1) * 3]),
            scored_secrets=[secret],
            victory_points=(definition.points if definition is not None else 0) or 1,
        )
        players[pid].private.action_cards = cards[index * 3:(index + 1) * 3]
        players[pid].controlled_planets = [home_planet]
        home = systems[home_position]
        home.planet_owners[home_planet] = pid
        home.planet_units[home_planet] = {pid: {"infantry": 2, "pds": 1, "spacedock": 1}}
        home.space_units[pid] = {
            "dreadnought": 1, "cruiser": 1, "destroyer": 1, "fighter": 2,
        }

    for index, (position, system_id) in enumerate(EXTRA_SYSTEMS.items()):
        owner = f"p{index + 1}"
        for planet in registry.systems[system_id].planets:
            if planet_stats.is_space_station(registry, planet):
                continue
            systems[position].planet_owners[planet] = owner
            systems[position].planet_units[planet] = {owner: {"infantry": 1}}
            players[owner].controlled_planets.append(planet)
        # Another player's ship in every extra system: Vortex needs an adjacent target.
        systems[position].space_units["p2"] = {"cruiser": 1}
    systems["102"].planet_owners["industrex"] = "p1"
    systems["102"].planet_units["industrex"] = {"p1": {"infantry": 1}}
    players["p1"].controlled_planets.append("industrex")
    # A planet with a technology specialty (Psychoarchaeology needs one).
    systems["901"].planet_owners["andeara"] = "p1"
    systems["901"].planet_units["andeara"] = {"p1": {"infantry": 1}}
    players["p1"].controlled_planets.append("andeara")
    systems["000"].planet_owners["mrte"] = "p2"
    players["p2"].controlled_planets.append("mrte")

    p1 = players["p1"]
    p1.faction = tech.faction or "sol"
    p1.technologies = [tech.id]
    p1.took_action_this_turn = False
    p1.passed = False
    state = GameState(
        phase=Phase.ACTION,
        round_number=3,
        seating_order=list(HOME),
        speaker_id="p2",
        active_player_id="p1",
        custodians_removed=True,
        players=players,
        systems=systems,
        rng_seed=1234,
        # A card waiting for a reaction: Instinct Training cancels another player's action card.
        held_play=HeldPlay(
            player_id="p2", card_id=cards[20], opened_at=0.0, eligible=["p1", "p3", "p4"],
        ),
    )
    state.decks.agenda_deck = ["revolution", "conscription"]
    state.decks.agenda_deck_seeded = True
    state.decks.agenda_laws = dict(LAWS_IN_PLAY)
    state.decks.action_card_deck = cards[21:]
    scored = {p.scored_secrets[0] for p in players.values()}
    state.decks.secret_objective_deck = [secret for secret in secrets if secret not in scored]
    state.objectives.revealed = public[:1]
    return state


def _agenda_state(registry: StaticDataRegistry, tech: TechnologyDef) -> GameState:
    """Fallback for technologies used while voting (Genetic Recombination)."""
    state = _action_state(registry, tech)
    state.phase = Phase.AGENDA
    state.agenda = AgendaPhaseState()
    state.active_player_id = "p2"
    state.decks.agenda_deck = ["revolution"]
    revealed = agenda_phase.reveal_agenda(state, registry, "p2")
    return revealed


def _production_state(registry: StaticDataRegistry, tech: TechnologyDef) -> GameState:
    """Fallback for free abilities used while producing (Hegemonic Trade Policy)."""
    state = _action_state(registry, tech)
    state.tactical_step = TacticalStep.PRODUCTION
    state.active_system = "103"
    state.production_used = 0
    return state


def _params_from_inputs(inputs: list[dict[str, Any]], *, last: bool) -> dict[str, Any]:
    params: dict[str, Any] = {}
    for item in inputs:
        kind = item["kind"]
        key = str(item["key"])
        if kind == "number":
            params[key] = item["max"] if last else item["min"]
        elif kind == "choice":
            options = item.get("options") or []
            if not options:
                continue
            value = options[-1]["value"] if last else options[0]["value"]
            if item.get("merge") and isinstance(value, dict):
                params.update(value)
            else:
                params[key] = value
        elif kind == "multi":
            options = item.get("options") or []
            size = max(int(item["max"]), int(item["min"]))
            chosen = options[-size:] if last else options[:size]
            params[key] = [option["value"] for option in chosen]
    return params


def _answer_variants(inputs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not offer_inputs.has_legal_answer(inputs):
        return []
    variants: list[dict[str, Any]] = []
    for last in (False, True):
        params = _params_from_inputs(inputs, last=last)
        if params not in variants:
            variants.append(params)
    minimal = offer_inputs.minimal_params(inputs)
    if minimal not in variants:
        variants.append(minimal)
    return variants


def _hooks_fired(before: Counter[str], tech_id: str) -> int:
    total = 0
    for key, count in fuzzmod._USAGE.items():
        delta = count - before.get(key, 0)
        if delta <= 0:
            continue
        if key.startswith(("hook:technologies:", "effect:technologies:")) and tech_id in key:
            total += delta
    return total


def _check_state(
    state: GameState, base: GameState, registry: StaticDataRegistry, row: Row,
) -> str | None:
    problems = fuzzmod.check_invariants(state)
    problems += fuzzmod.vp_problems(state, registry)
    problems += fuzzmod.supply_problems(state)
    base_tokens = fuzzmod.command_token_totals(base)
    for pid, total in fuzzmod.command_token_totals(state).items():
        if total != base_tokens[pid]:
            problems.append(f"{pid} command tokens {total} != {base_tokens[pid]} at start")
    if problems:
        row.status = FAIL
        row.detail = "; ".join(problems[:6])
        return row.detail
    return None


def _try_action(
    base: GameState, registry: StaticDataRegistry, tech: TechnologyDef, row: Row,
) -> bool:
    """Run the ACTION effect on one state; True when at least one answer was accepted."""
    form = technology_abilities.form(base, registry, "p1", tech.id)
    if not form["implemented"]:
        return False
    inputs = form["inputs"]
    variants = _answer_variants(inputs)
    if not variants:
        row.detail = "no legal answer in this state"
        return False
    before = Counter(fuzzmod._USAGE)
    for params in variants:
        state = base.clone()
        try:
            applied = technology_abilities.run_action_effect(state, registry, "p1", tech.id, params)
        except ValueError as exc:
            row.detail = f"answer rejected: {exc}"
            continue
        if not applied:
            return False
        problem = _check_state(state, base, registry, row)
        if problem is not None:
            return False
        row.hooks = _hooks_fired(before, tech.id)
        row.status = OK
        row.detail = f"ACTION executed (params={params})"
        return True
    return False


def _try_free(
    base: GameState, registry: StaticDataRegistry, tech: TechnologyDef, row: Row,
) -> bool:
    form = technology_abilities.form(base, registry, "p1", tech.id)
    inputs = form["inputs"]
    variants = _answer_variants(inputs)
    if not variants:
        row.detail = "no legal answer in this state"
        return False
    before = Counter(fuzzmod._USAGE)
    for params in variants:
        try:
            state = technology_abilities.use_free_ability(base, registry, "p1", tech.id, params)
        except ValueError as exc:
            row.detail = f"answer rejected: {exc}"
            continue
        problem = _check_state(state, base, registry, row)
        if problem is not None:
            return False
        row.hooks = _hooks_fired(before, tech.id)
        row.status = OK
        row.detail = f"free ability used (params={params})"
        return True
    return False


def _check_tech(registry: StaticDataRegistry, tech_id: str) -> Row:
    tech = registry.technologies.get(tech_id)
    if tech is None:
        return Row(tech_id, tech_id, "", "", CRASH, detail="not in the registry")
    row = Row(tech_id, tech.name or tech_id, tech.faction or "", "", OK)
    base = _action_state(registry, tech)
    base_dump = base.model_dump(mode="json")
    try:
        form = technology_abilities.form(base, registry, "p1", tech_id)
    except Exception as exc:  # noqa: BLE001
        row.status = CRASH
        row.detail = f"form: {type(exc).__name__}: {exc}"
        return row

    if form["kind"] == "action" and form["implemented"]:
        row.kind = "ACTION"
        ok = _try_action(base, registry, tech, row)
        if not ok:
            # Retry on the agenda state: Genetic Recombination is used while voting.
            agenda_base = _agenda_state(registry, tech)
            if _try_action(agenda_base, registry, tech, row):
                ok = True
        if not ok:
            row.status = NOT_APPLICABLE
        return row
    if form["kind"] == "free":
        row.kind = "FREE"
        ok = _try_free(base, registry, tech, row)
        if not ok:
            # Retry while producing: Hegemonic Trade Policy is used during PRODUCTION.
            production_base = _production_state(registry, tech)
            ok = _try_free(production_base, registry, tech, row)
        if not ok:
            row.status = NOT_APPLICABLE
        return row

    base_type = technology.upgraded_base_type(tech)
    if base_type is not None:
        row.kind = "UNIT_UPGRADE"
        variant = combat.resolve_unit_variant(
            registry, base.players["p1"].faction, [tech_id], base_type
        )
        if variant is None or variant.required_tech_id != tech_id:
            row.status = FAIL
            row.detail = f"no upgraded variant for {base_type}"
        else:
            row.detail = f"{base_type} -> {variant.id}"
        return row

    row.kind = "PASSIVE"
    if f"technologies:{tech_id}" in rules_hooks.covered_components():
        row.status = OK_PASSIVE
        row.detail = "passive hook registered (not triggered at this step)"
    else:
        # Some technologies exist only to grant the identically named breakthrough (Keleres);
        # the effect lives on the breakthrough card, so this is not a missing implementation.
        breakthrough = next(
            (
                card
                for card in registry.breakthroughs.values()
                if card.faction == tech.faction
                and (card.name or "").strip().lower() == (tech.name or "").strip().lower()
            ),
            None,
        )
        if breakthrough is not None:
            row.status = OK_PASSIVE
            row.detail = f"grants breakthrough `{breakthrough.id}` (effect on that card)"
        else:
            row.status = NO_DIRECT_EFFECT
            row.detail = "no action, free ability, hook or unit upgrade"
    if base.model_dump(mode="json") != base_dump:
        row.status = FAIL
        row.detail = "the test state changed before use"
    return row


@pytest.mark.parametrize("tech_id", _all_ids())
def test_technology_smoke(registry: StaticDataRegistry, tech_id: str) -> None:
    row = _check_tech(registry, tech_id)
    _ROWS[tech_id] = row
    if row.status in {FAIL, CRASH}:
        pytest.fail(f"{row.name} ({tech_id}): {row.status} - {row.detail}")
    if row.status in {NOT_APPLICABLE, NO_DIRECT_EFFECT}:
        pytest.skip(f"{row.name} ({tech_id}): {row.status} - {row.detail}")


def test_technology_deck_is_complete() -> None:
    # The pok technology deck lists 86 cards; one is excluded from the game (T-0260) and
    # ``_all_ids`` drops it, so the in-play deck is one short.
    ids = _all_ids()
    assert len(ids) == 85
    assert len(set(ids)) == len(ids)
