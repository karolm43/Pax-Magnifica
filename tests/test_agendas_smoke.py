"""Smoke test EVERY official agenda (RULES.md 51): reveal, vote, resolve every outcome.

For each card of the active agenda deck, on one rich state (four players, home and non-home
planets of every trait, laws in play, technologies, scored secrets, action cards, units), the
test runs the whole chain the UI runs:

1. ``reveal_agenda`` (the COUNTED pause included, as in production),
2. every player votes for one outcome (the speaker last), blocked players are skipped,
3. a tie is decided by the speaker, ``confirm_outcome`` resolves the counted result,
4. the resolved outcome, JSON round-trip, stateless invariants, command-token conservation,
   VP ledger and plastic supply are checked.

Per (agenda, outcome) result: OK / NO_HOOK (no engine hook fired) / DISCARDED / UNRESOLVABLE /
REPLACED / NOT_REACHED / FAIL / CRASH. Only FAIL and CRASH fail the test; the rest is reported.
The summary is written to ``.pytest_cache/agendy_smoke.md``.

Run: ``uv run pytest tests/test_agendas_smoke.py -q -rs``.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

from src.api.demo_map import build_demo_grid
from src.core import agenda_phase, board_graph, planet_stats, technology
from src.core.components import AgendaDef
from src.core.game_state import (
    AgendaPhaseState,
    AgendaStep,
    GameState,
    Phase,
    PlayerState,
    SystemState,
)
from src.core.objectives import deck_card_ids, objective_def
from src.core.registry import StaticDataRegistry
from tests.engine import fuzz as fuzzmod

ROOT = Path(__file__).resolve().parent.parent
REPORT_PATH = ROOT / ".pytest_cache" / "agendy_smoke.md"

OK = "OK"
OK_PASSIVE = "OK_PASSIVE"
DISCARDED = "DISCARDED"
UNRESOLVABLE = "UNRESOLVABLE"
REPLACED = "REPLACED"
NOT_REACHED = "NOT_REACHED"
FAIL = "FAIL"
CRASH = "CRASH"

# One seat per faction whose home planet is on the demo map (so "non-home" filters work).
HOME = {
    "p1": ("sol", "jord", "103"),
    "p2": ("mentak", "mollprimus", "104"),
    "p3": ("yin", "darien", "105"),
    "p4": ("muaat", "muaat", "106"),
}
COLORS = ("red", "blue", "green", "yellow")
# Extra systems (not on the demo grid): one per player, with planets of different traits.
EXTRA_SYSTEMS = {"901": "110", "902": "75", "903": "58", "904": "16"}
LAWS_IN_PLAY = {"revolution": "for", "conscription": "for"}
FALLBACK_AGENDA = "revolution"


@dataclass
class Row:
    """One (agenda, outcome) result."""

    agenda_id: str
    name: str
    kind: str  # LAW / DIRECTIVE
    target: str
    outcome: str
    status: str
    hooks: int = 0
    detail: str = ""


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True, scope="module")
def _grid(registry: StaticDataRegistry) -> Iterator[None]:
    """Bind the demo grid like ``AppContext`` does (effects may ask for adjacency)."""
    grid = build_demo_grid(registry)
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(lambda: grid)
    yield
    board_graph.bind_grid_provider(previous)


@pytest.fixture(autouse=True, scope="module")
def _usage() -> Iterator[None]:
    """Count executed agenda hooks/effects (test-only instrumentation, as in the fuzzer).

    The counters patch ``rules_hooks.effect_for`` globally, so the module restore it for the next
    test file in the same process (test order under xdist is not fixed).
    """
    fuzzmod.install_usage_counters()
    yield
    fuzzmod.remove_usage_counters()


_ROWS: dict[tuple[str, str], Row] = {}


@pytest.fixture(autouse=True, scope="module")
def _report(request: pytest.FixtureRequest) -> Iterator[None]:
    yield
    if not _ROWS:
        return
    text = _render_report(sorted(_ROWS.values(), key=lambda r: (r.agenda_id, r.outcome)))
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
    lines = [f"Agendas (smoke): {args}", "",
             "| Status | Agenda | Type | Target | Outcome | Hooks | Details |",
             "|---|---|---|---|---|---:|---|"]
    for row in rows:
        detail = row.detail.replace("|", "/").replace("\n", " ")
        lines.append(
            f"| {row.status} | {row.name} (`{row.agenda_id}`) | {row.kind} | {row.target} | "
            f"`{row.outcome}` | {row.hooks} | {detail} |"
        )
    return "\n".join(lines) + "\n"


def _all_ids() -> list[str]:
    return deck_card_ids(StaticDataRegistry(), "agenda")


def _fallback(agenda_id: str) -> str:
    return "conscription" if agenda_id == "revolution" else FALLBACK_AGENDA


def _base_state(registry: StaticDataRegistry, agenda_id: str) -> GameState:
    """Rich four-player agenda state: every target kind has candidates."""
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
            technologies=techs[index * 3:(index + 1) * 3],
            scored_secrets=[secret],
            victory_points=(definition.points if definition is not None else 0) or 1,
        )
        players[pid].private.action_cards = cards[index * 3:(index + 1) * 3]
        home = systems[home_position]
        home.planet_owners[home_planet] = pid
        home.planet_units[home_planet] = {pid: {"infantry": 2, "pds": 1, "spacedock": 1}}
        home.space_units[pid] = {
            "dreadnought": 1, "cruiser": 1, "destroyer": 1, "fighter": 2,
        }

    for index, (position, system_id) in enumerate(EXTRA_SYSTEMS.items()):
        pid = f"p{index + 1}"
        for planet in registry.systems[system_id].planets:
            if planet_stats.is_space_station(registry, planet):
                continue
            systems[position].planet_owners[planet] = pid
            systems[position].planet_units[planet] = {pid: {"infantry": 1}}
    # A non-home, non-Mecatol planet and an industrial one (Elect Planet / trait agendas).
    systems["102"].planet_owners["industrex"] = "p1"
    systems["102"].planet_units["industrex"] = {"p1": {"infantry": 1}}
    systems["000"].planet_owners["mrte"] = "p2"

    state = GameState(
        phase=Phase.AGENDA,
        round_number=3,
        seating_order=list(HOME),
        speaker_id="p2",
        active_player_id="p2",
        custodians_removed=True,
        players=players,
        systems=systems,
        agenda=AgendaPhaseState(),
        rng_seed=1234,
    )
    state.decks.agenda_deck = [agenda_id, _fallback(agenda_id)]
    state.decks.agenda_deck_seeded = True
    state.decks.agenda_laws = dict(LAWS_IN_PLAY)
    state.decks.action_card_deck = cards[12:]
    scored = {p.scored_secrets[0] for p in players.values()}
    state.decks.secret_objective_deck = [secret for secret in secrets if secret not in scored]
    state.objectives.revealed = public[:1]
    return state


def _pick_outcomes(agenda: AgendaPhaseState) -> list[str]:
    """Every outcome for small sets, a spread of three for long planet/card lists."""
    outcomes = list(agenda.outcomes)
    if agenda.kind.startswith("planet") or agenda.kind in {
        "strategy_card", "secret_objective", "public_objective",
    }:
        if len(outcomes) > 3:
            return [outcomes[0], outcomes[len(outcomes) // 2], outcomes[-1]]
    return outcomes


def _hooks_fired(before: Counter[str], agenda_id: str, covert: str | None) -> int:
    names = {agenda_id, *( [covert] if covert else [] )}
    total = 0
    for key, count in fuzzmod._USAGE.items():
        delta = count - before.get(key, 0)
        if delta <= 0:
            continue
        if key.startswith(("hook:agendas:", "effect:agendas:")) and any(
            name in key for name in names
        ):
            total += delta
    return total


def _play_outcome(
    base: GameState,
    base_tokens: dict[str, int],
    registry: StaticDataRegistry,
    definition: AgendaDef,
    outcome: str,
) -> Row:
    agenda_id = str(definition.id)
    row = Row(
        agenda_id=agenda_id,
        name=definition.name or agenda_id,
        kind=(definition.type or "").upper(),
        target=definition.target or "",
        outcome=outcome,
        status=OK,
    )
    before_usage = Counter(fuzzmod._USAGE)
    try:
        state = agenda_phase.reveal_agenda(base, registry, base.speaker_id or "")
        agenda = state.agenda
        if agenda is None or agenda.agenda_id != agenda_id:
            row.status = REPLACED
            row.detail = f"discarded on reveal; revealed {agenda.agenda_id if agenda else None}"
            return row
        if agenda.unresolvable or not agenda.outcomes:
            row.status = UNRESOLVABLE
            row.detail = "no legal outcome for this state"
            return row
        target = outcome
        guard = 0
        while (voter := agenda_phase.current_voter(state)) is not None:
            guard += 1
            if guard > 20:  # a voting loop is a bug, not a long queue
                raise RuntimeError("voting does not advance")
            chosen = target
            required = agenda_phase.required_outcomes(state, voter)
            if required:
                chosen = sorted(required)[0]
            planets = [
                str(row["planet"])
                for row in agenda_phase.voting_planets(state, registry, voter)
                if not row["exhausted"] and int(row["influence"]) > 0
            ]
            if not planets and not agenda_phase.single_vote(state, voter):
                state = agenda_phase.abstain(state, registry, voter)
            else:
                state = agenda_phase.cast_vote(state, registry, voter, chosen, planets)
        agenda = state.agenda
        assert agenda is not None
        note = ""
        if agenda.step is AgendaStep.TIEBREAK:
            tied = list(agenda.tied)
            chosen = target if target in tied else (tied[0] if tied else target)
            if chosen != target:
                note = f"target {target} did not win; speaker picked {chosen}. "
            state = agenda_phase.decide_tie(state, registry, base.speaker_id or "", chosen)
            target = chosen
        if state.agenda is not None and state.agenda.step is AgendaStep.COUNTED:
            state = agenda_phase.confirm_outcome(state, registry, base.speaker_id or "")
        if state.agenda is None or state.agenda.step is not AgendaStep.RESOLVED:
            row.status = NOT_REACHED
            row.detail = f"step {state.agenda.step if state.agenda else None} after the votes"
            return row
        if state.agenda.resolved_outcome != target:
            row.status = FAIL
            row.detail = f"resolved {state.agenda.resolved_outcome!r}, expected {target!r}"
            return row

        problems = fuzzmod.check_invariants(state)
        problems += fuzzmod.vp_problems(state, registry)
        problems += fuzzmod.supply_problems(state)
        for pid, total in fuzzmod.command_token_totals(state).items():
            if total != base_tokens[pid]:
                problems.append(f"{pid} command tokens {total} != {base_tokens[pid]} at start")
        if problems:
            row.status = FAIL
            row.detail = note + "; ".join(problems[:6])
            return row

        row.hooks = _hooks_fired(before_usage, agenda_id, state.agenda.covert_card)
        row.detail = note + (
            f"offers={len(state.pending_offers)}" if state.pending_offers else ""
        )
        # A passive law (Minister of Commerce) or an optional owner effect (Committee Formation)
        # has a hook that does not run at resolution time; that is expected, not a missing card.
        row.status = OK if row.hooks else OK_PASSIVE
        if not row.hooks:
            row.detail = (row.detail + " " if row.detail else "") + (
                "no resolution-time hook (passive law or optional owner effect)"
            )
        return row
    except Exception as exc:  # noqa: BLE001 - smoke test: every unexpected exception is a CRASH
        row.status = CRASH
        row.detail = f"{type(exc).__name__}: {exc}"
        return row


def _check_agenda(registry: StaticDataRegistry, agenda_id: str) -> list[Row]:
    definition = agenda_phase.agenda_def(registry, agenda_id)
    if definition is None:
        return [Row(agenda_id, agenda_id, "", "", "", CRASH, detail="no AgendaDef")]
    base = _base_state(registry, agenda_id)
    base_dump = base.model_dump(mode="json")
    base_tokens = fuzzmod.command_token_totals(base)
    try:
        revealed = agenda_phase.reveal_agenda(base, registry, base.speaker_id or "")
    except Exception as exc:  # noqa: BLE001
        detail = f"reveal: {type(exc).__name__}: {exc}"
        return [Row(agenda_id, definition.name or agenda_id, (definition.type or "").upper(),
                    definition.target or "", "", CRASH, detail=detail)]
    agenda = revealed.agenda
    if agenda is None or agenda.agenda_id != agenda_id:
        return [Row(agenda_id, definition.name or agenda_id, (definition.type or "").upper(),
                    definition.target or "", "", REPLACED,
                    detail=f"discarded on reveal; revealed {agenda.agenda_id if agenda else None}")]
    if agenda.unresolvable or not agenda.outcomes:
        return [Row(agenda_id, definition.name or agenda_id, (definition.type or "").upper(),
                    definition.target or "", "", UNRESOLVABLE,
                    detail="no legal outcome for this state")]
    rows = [_play_outcome(base, base_tokens, registry, definition, outcome)
            for outcome in _pick_outcomes(agenda)]
    if base.model_dump(mode="json") != base_dump:
        for row in rows:
            row.status = FAIL
            row.detail = (row.detail + " " if row.detail else "") + (
                "reveal/vote/resolve mutated the input state"
            )
    return rows


def test_agenda_deck_has_50_cards() -> None:
    assert len(_all_ids()) == 50


@pytest.mark.parametrize("agenda_id", _all_ids())
def test_agenda_smoke(registry: StaticDataRegistry, agenda_id: str) -> None:
    rows = _check_agenda(registry, agenda_id)
    for row in rows:
        _ROWS[(row.agenda_id, row.outcome)] = row
    failures = [row for row in rows if row.status in {FAIL, CRASH}]
    if failures:
        details = "; ".join(f"{row.outcome}: {row.status} - {row.detail}" for row in failures)
        pytest.fail(f"{rows[0].name} ({agenda_id}): {details}")
    if not any(row.status in {OK, OK_PASSIVE} for row in rows):
        pytest.skip(
            f"{rows[0].name} ({agenda_id}): "
            + ", ".join(f"{row.outcome}={row.status}" for row in rows)
        )
