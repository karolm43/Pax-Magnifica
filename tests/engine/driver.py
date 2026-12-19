"""Sterownik testowy: partia samych botów „pasywnych” przez PRAWDZIWE API (plan B1).

W każdym kroku: dla graczy po kolei obserwacja → ``legal_actions`` → pierwsza akcja, którą
Sędzia przyjmie. Przyjętą akcję stosujemy DWA razy: przez katalog (``apply_action`` na kopii
stanu serwera) i przez HTTP (to samo żądanie co UI, nagłówek ``X-Actor-Id``) — i porównujemy
stany. Zapisujemy też, ile razy pierwszy kandydat był odrzucony (jakość generatora).

To NIE jest jeszcze runner bota (B3) ani arena (B4): sterownik żyje w testach.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.bot_http import request_for
from src.core import card_draw, relics
from src.core.actor import ActorError
from src.core.event_store import EventStore
from src.core.game_state import GameState
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.engine.actions import Action, EngineContext, apply_and_settle
from src.engine.legal import legal_actions
from src.engine.legal_social import recorded_ask
from src.engine.observation import observe

# Pola zmieniane przez commit serwera (zegar szachowy itp.), a nie przez regułę akcji.
_COMMIT_ONLY_FIELDS: frozenset[str] = frozenset()
# Przeskok zegara, gdy wszyscy czekają na koniec okna o stałej długości (RULES.md 54.11).
# Musi przekroczyć reaction_window_seconds (domyślnie 5 s) - 10 s z marginesem wystarczy.
_WAIT_SECONDS = 10.0

Policy = Callable[[list[Action]], list[Action]]
"""Kolejność prób kandydatów (domyślnie bez zmian = bot pasywny; fuzzer: losowo)."""
SeatPolicy = Callable[[GameState, str, list[Action]], list[Action]]
"""Per-seat try order: ``(state, player_id, candidates) -> reordered candidates``.

Test-side policy (fuzzer): it receives the current server state and the candidates already
filtered by ``without_repeated_asks``; a seat standing for a bot algorithm builds its decision
from ``observe(state, ctx, player_id)`` only. Seats without an entry use the table-wide ``policy``
(catalog behaviour).
"""
SeatOrder = Callable[[list[str]], list[str]]
"""Kolejność pytanych graczy (domyślnie kolejność miejsc; fuzzer: losowo, jak w sieci)."""
AfterStep = Callable[[Action], None]
"""Wywoływane po każdej przyjętej akcji (fuzzer: niezmienniki, web-data)."""


def without_repeated_asks(
    state: GameState, player_id: str, candidates: list[Action]
) -> list[Action]:
    """Drops the free requests ``player_id`` already made this round (``core.asks``).

    A component use that only asks ANOTHER player to decide (Slumberstate Computing) may be
    repeated forever by the rules; this driver also plays HUMAN seats, which the generator does
    not bound, so random play would spend its whole step budget asking (fuzz mixed seed 6).
    """
    return [a for a in candidates if not recorded_ask(state, player_id, a)]


class _Missing:
    """Sentinel for a key that exists on one side of a diff only (never equal to a real value)."""

    def __repr__(self) -> str:
        return "<missing>"


_MISSING = _Missing()


def _leaf_diffs(
    actual: Any, wanted: Any, path: str, out: list[str], limit: int = 4
) -> None:
    """Adds the first few leaf differences to ``out`` (test diagnostics, never raises).

    A top-level field like ``players`` is a big nested dict; a message that only says
    "players differ" sends the next session hunting. The diff stops at ``limit`` entries so a
    failure stays readable.
    """
    if len(out) >= limit:
        return
    if type(actual) is not type(wanted):
        out.append(f"{path}: {actual!r:.80} != {wanted!r:.80}")
        return
    if isinstance(actual, dict):
        for key in sorted(set(actual) | set(wanted), key=str):
            _leaf_diffs(
                actual.get(key, _MISSING), wanted.get(key, _MISSING), f"{path}.{key}", out, limit
            )
            if len(out) >= limit:
                return
        return
    if isinstance(actual, list):
        if len(actual) != len(wanted):
            out.append(f"{path}.len: {len(actual)} != {len(wanted)}")
            return
        for index, (left, right) in enumerate(zip(actual, wanted, strict=True)):
            _leaf_diffs(left, right, f"{path}[{index}]", out, limit)
            if len(out) >= limit:
                return
        return
    if actual != wanted:
        out.append(f"{path}: {actual!r:.80} != {wanted!r:.80}")


@dataclass
class Report:
    """Wynik przebiegu: kroki, rodzaje akcji, odrzucenia pierwszego kandydata, rozjazdy."""

    steps: int = 0
    kinds: Counter[str] = field(default_factory=Counter)
    first_rejected: Counter[str] = field(default_factory=Counter)
    first_rejected_examples: list[str] = field(default_factory=list)  # first few, with the reason
    rejections: list[str] = field(default_factory=list)
    mismatches: list[str] = field(default_factory=list)
    stalled: str | None = None
    waits: int = 0


class BotTable:
    """Gra przez ``TestClient`` z samymi botami i sterowanym zegarem serwera."""

    def __init__(
        self,
        registry: StaticDataRegistry,
        factions: list[str],
        seed: int = 7,
        patch: dict[str, Any] | None = None,
        control: str = "BOT",
        policy: Policy | None = None,
        policies: dict[str, SeatPolicy] | None = None,
        seat_order: SeatOrder | None = None,
        after_step: AfterStep | None = None,
        map_string: str | None = None,
        agenda_top: tuple[str, ...] = (),
        controls: list[str] | None = None,
        reactions: bool = False,
        pax: bool = False,
    ) -> None:
        self.registry = registry
        # Reaction cards in the generator (``legal_actions(reactions=True)``) - the fuzzer.
        self.reactions = reactions
        self.policy: Policy = policy or (lambda candidates: candidates)
        # Per-seat policies keyed by player id (``p1``...); a seat without an entry uses
        # ``self.policy`` (catalog behaviour). The driver validates the ids against the seats.
        self.policies: dict[str, SeatPolicy] = dict(policies or {})
        seat_ids = {f"p{index + 1}" for index in range(len(factions))}
        unknown_seats = sorted(set(self.policies) - seat_ids)
        if unknown_seats:
            raise ValueError(f"policies has seats not in the table: {unknown_seats}")
        self.seat_order: SeatOrder = seat_order or (lambda seats: seats)
        self.after_step = after_step
        self.pre_state: GameState | None = None
        self.attempt: Action | None = None
        self.clock = [1_000_000.0]
        self.app = create_app(
            registry=registry, store=EventStore(":memory:"), now=lambda: self.clock[0]
        )
        self.client = TestClient(self.app)
        # ``control="HUMAN"``: miejsca ludzi, za których gra sterownik (silnik nie decyduje za nich,
        # np. tajne cele w setupie) - pokrywa akcje, które za boty dziś rozstrzyga core.
        # ``controls`` = per-seat control (mixed BOT / HUMAN); defaults to ``control``.
        seat_controls = controls or [control] * len(factions)
        if len(seat_controls) != len(factions):
            raise ValueError(
                f"controls has {len(seat_controls)} seats for {len(factions)} factions"
            )
        players = [
            {"faction_id": f, "control_type": c}
            | ({"difficulty": "EASY"} if c == "BOT" else {})
            for f, c in zip(factions, seat_controls, strict=True)
        ]
        # The seed also drives setup (objectives, decks, secret deal), so a seed reproduces a game.
        body: dict[str, Any] = {"players": players, "seed": seed}
        if map_string is not None:
            body["map_string"] = map_string
        if pax:
            # PAX 1.0 content set; the Shard of the Throne copies stay at the manifest default
            # (``assets/config/pax.json`` is the single source, so the request omits the field).
            body["pax"] = True
        resp = self.client.post("/game/new", json=body)
        assert resp.status_code == 200, resp.text
        created = self.state
        # The game must run on the registry the caller passed: an official registry with a PAX
        # request (or the reverse) would make every rule check compare two different card sets.
        assert created.decks.content_set == registry.content_set, (
            f"/game/new created a {created.decks.content_set} game for a "
            f"{registry.content_set} registry"
        )
        # Sytuacja startowa z God-Mode (np. zdjęty żeton Custodians => faza agendy).
        resp = self.client.post("/god-mode/patch", json={"rng_seed": seed, **(patch or {})})
        assert resp.status_code == 200, resp.text
        # ``/game/new`` shuffles every deck before the test seed exists (RULES.md 46.4): shuffle the
        # agenda and relic decks again from ``seed``; ``agenda_top`` cards go on top, in order.
        state = self.state
        state.decks.agenda_deck_seeded = False
        state.decks.relic_deck_seeded = False
        card_draw.ensure_agenda_deck(state, registry, random.Random(seed))
        relics.ensure_relic_deck(state, registry, random.Random(seed))
        rest = [c for c in state.decks.agenda_deck if c not in agenda_top]
        state.decks.agenda_deck = [*agenda_top, *rest]
        self.app.state.ctx.service.replace_state(state, label="test deck seed")

    @property
    def state(self) -> GameState:
        return self.app.state.ctx.service.current_state()  # type: ignore[no-any-return]

    def ctx(self) -> EngineContext:
        app_ctx = self.app.state.ctx
        return EngineContext(
            registry=app_ctx.registry, grid=app_ctx.current_grid, now=self.clock[0]
        )

    def _post(self, action: Action) -> Any:
        path, body = request_for(action)
        headers = {"X-Actor-Id": action.player_id}
        if body is None:
            return self.client.post(path, headers=headers)
        return self.client.post(path, json=body, headers=headers)

    def step(self, report: Report) -> bool:
        """Jeden ruch pierwszego gracza (kolejność miejsc), który ma coś do zrobienia."""
        state = self.state
        ctx = self.ctx()
        # The state this step starts from and the action under attempt: when a step raises or an
        # invariant fails afterwards, the failure bundle holds a one-step repro (H9).
        self.pre_state = state
        self.attempt = None
        for pid in self.seat_order(list(state.seating_order)):
            candidates = legal_actions(observe(state, ctx, pid), ctx, reactions=self.reactions)
            # A HUMAN seat in this driver is a SIMULATED person, not a griefing one: a free
            # component use that only asks another player (Slumberstate Computing) may be repeated
            # forever by the rules, so random play otherwise spends the whole step budget asking
            # (fuzz mixed seed 6). The generator skips the same ask for engine seats already
            # (``core.asks``, RULES.md 65.9); here the bound covers every seat the fuzzer drives.
            candidates = without_repeated_asks(state, pid, candidates)
            # Index 0 = the generator's default move (first_rejected statistic). It is recorded
            # BEFORE the policy reorders the list, and reset per seat so a policy that drops or
            # rebuilds actions cannot inherit another player's default. A generator default that
            # core refuses is counted for EVERY seat: an algorithm may reorder it, but the
            # candidate itself is still a move the generator offered.
            seat_policy = self.policies.get(pid)
            default = candidates[0] if candidates else None
            if candidates:
                candidates = (
                    seat_policy(state, pid, candidates)
                    if seat_policy is not None
                    else self.policy(candidates)
                )
            for action in candidates:
                self.attempt = action
                # The input state must stay untouched: the HTTP request below is applied to the
                # SERVER state, so a handler that mutates while validating would make the two
                # paths diverge (and only in the game that happens to reach that action).
                snapshot = self.state.model_dump(mode="json")
                try:
                    expected = apply_and_settle(state, ctx, action)
                except (ValueError, ActorError) as exc:
                    if self.state.model_dump(mode="json") != snapshot:
                        report.mismatches.append(
                            f"{action.kind}: catalog mutated the server state on a rejected action"
                        )
                        return False
                    if action is default:
                        report.first_rejected[action.kind] += 1
                        if len(report.first_rejected_examples) < 10:
                            report.first_rejected_examples.append(
                                f"round {state.round_number} {state.phase.value}: "
                                f"{action.model_dump(mode='json')} -> {exc}"
                            )
                    report.rejections.append(f"{action.kind}: {exc}")
                    continue
                if self.state.model_dump(mode="json") != snapshot:
                    report.mismatches.append(
                        f"{action.kind}: catalog mutated the server state"
                    )
                    return False
                resp = self._post(action)
                if resp.status_code != 200:
                    report.mismatches.append(
                        f"{action.kind}: core OK, HTTP {resp.status_code} {resp.text[:200]}"
                    )
                    return False
                self._compare(action, expected, report)
                report.steps += 1
                report.kinds[action.kind] += 1
                if self.after_step is not None:
                    self.after_step(action)
                return True
        return False

    def _compare(self, action: Action, expected: GameState, report: Report) -> None:
        actual = self.state.model_dump(mode="json")
        wanted = expected.model_dump(mode="json")
        diff = sorted(
            key for key in set(actual) | set(wanted)
            if key not in _COMMIT_ONLY_FIELDS and actual.get(key) != wanted.get(key)
        )
        if diff:
            details: list[str] = []
            for key in diff:
                _leaf_diffs(actual.get(key), wanted.get(key), key, details)
                if len(details) >= 4:
                    break
            suffix = f" :: {'; '.join(details)}" if details else ""
            report.mismatches.append(f"{action.kind}: fields differ {diff}{suffix}")

    def inject(self, state: GameState, *, grid: HexGrid | None = None) -> None:
        """Podmienia stan serwera (sytuacja testowa ułożona w ``core``, jak God-Mode).

        ``grid`` replaces the live map (a loaded save has its own board). The registry is the one
        the caller passed to ``BotTable`` - it is not derived here; a snapshot game resolves the
        save's content set before constructing the table, so the saved state and the registry
        already belong together.
        """
        ctx = self.app.state.ctx
        if grid is not None:
            ctx.current_grid = grid
        ctx.service.replace_state(state, label="replace")

    def check(self, action: Action) -> list[str]:
        """Jedna akcja: katalog vs HTTP na bieżącym stanie; zwraca rozjazdy (pusta = zgodnie)."""
        report = Report()
        expected = apply_and_settle(self.state, self.ctx(), action)
        resp = self._post(action)
        if resp.status_code != 200:
            return [f"{action.kind}: core OK, HTTP {resp.status_code} {resp.text[:200]}"]
        self._compare(action, expected, report)
        return report.mismatches

    def run(
        self,
        *,
        until_round: int,
        max_steps: int = 2000,
        stop: Callable[[GameState], bool] | None = None,
        report: Report | None = None,
    ) -> Report:
        """Gra do początku rundy ``until_round`` / warunku ``stop`` (albo końca, zawieszenia).

        ``report`` lets the caller keep the statistics when a step raises (fuzzer)."""
        report = report if report is not None else Report()
        for _ in range(max_steps):
            state = self.state
            if state.round_number >= until_round or state.winner_id is not None:
                return report
            if stop is not None and stop(state):
                return report
            if not self.step(report):
                if report.mismatches:
                    return report
                if state.reaction_pause is not None or state.held_play is not None:
                    # Okno o stałej długości: nikt nic nie robi - mija czas serwera.
                    self.clock[0] += _WAIT_SECONDS
                    report.waits += 1
                    continue
                report.stalled = (
                    f"round {state.round_number}, phase {state.phase}, "
                    f"active {state.active_player_id}, window {state.pending_window}, "
                    f"strategy {state.pending_strategy}, status {state.status}, "
                    f"agenda {state.agenda}, held {state.held_play}, "
                    f"last rejections {report.rejections[-5:]}"
                )
                return report
        report.stalled = f"max_steps {max_steps} reached"
        return report
