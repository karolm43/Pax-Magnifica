"""API double-submit and concurrency tests (T-0734).

A move sent twice (sequentially or concurrently) or posted after the state moved on must never
corrupt the game: the second copy is refused cleanly (4xx) or is an explicit no-op, the move is
never applied twice, no request answers 5xx, and history / the Activity feed shows the move once.

Six representative moves are covered: activate a system, end turn, pick a strategy card, play an
action card from hand, cast votes, and resolve a pending reaction window (pass the protective
pause). Each is built through the API on a seeded two-player game and checked in three ways:

(a) sequential duplicate - second identical POST is 4xx or an explicit no-op, state and history
    size equal to after the first;
(b) concurrent duplicate via ``asyncio.gather`` - exactly one applied, no 5xx, invariants hold;
(c) stale move after the state moved on (another player's move in between) - 4xx, no change.

Real failures are reported with ``pytest.xfail(..., strict=True)`` and the exact observed
behaviour; ``src/`` is never changed by this ticket.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, cast

import httpx2 as httpx
from fastapi import FastAPI

from src.api.app import create_app
from src.core.event_store import EventStore
from src.core.game_state import GameState
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from tests.engine.fuzz import Invariants, check_invariants

SEED = 2026
NOW = 1_000_000.0
FACTIONS = ["sol", "letnev"]

Json = dict[str, Any]
Request = tuple[str, Json, str]
BetweenMove = Callable[[httpx.AsyncClient], Awaitable[None]]


@dataclass
class Scenario:
    """A staged state plus one move that is legal there and a later move by the other player."""

    state0: GameState
    grid0: HexGrid
    clock: list[float]
    request: Request
    move_label: str
    between: BetweenMove


def _headers(actor: str) -> dict[str, str]:
    return {"X-Actor-Id": actor}


def _make_app(
    registry: StaticDataRegistry, clock: list[float], initial_state: GameState | None = None
) -> FastAPI:
    return create_app(
        registry=registry,
        store=EventStore(":memory:"),
        initial_state=initial_state,
        now=lambda: clock[0],
    )


def _clone_app(registry: StaticDataRegistry, scenario: Scenario) -> FastAPI:
    """A fresh app holding the scenario's starting state, on the same clock and map."""
    app = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        initial_state=scenario.state0.model_copy(deep=True),
        now=lambda: scenario.clock[0],
    )
    app.state.ctx.current_grid = scenario.grid0.copy()
    return app


@asynccontextmanager
async def _client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def _post(client: httpx.AsyncClient, request: Request) -> httpx.Response:
    path, body, actor = request
    return await client.post(path, json=body, headers=_headers(actor))


async def _envelope(client: httpx.AsyncClient) -> Json:
    resp = await client.get("/state")
    assert resp.status_code == 200, resp.text
    return cast(Json, resp.json())


async def _state(client: httpx.AsyncClient) -> Json:
    return cast(Json, (await _envelope(client))["state"])


async def _history_size(client: httpx.AsyncClient) -> int:
    return int((await _envelope(client))["history"]["history_size"])


async def _labels(client: httpx.AsyncClient) -> list[str]:
    resp = await client.get("/history")
    assert resp.status_code == 200, resp.text
    body = cast(Json, resp.json())
    return [str(entry["label"]) for entry in cast(list[Json], body["entries"])]


async def _activity_entries(client: httpx.AsyncClient) -> list[Json]:
    resp = await client.get("/history/activity")
    assert resp.status_code == 200, resp.text
    body = cast(Json, resp.json())
    return cast(list[Json], body["entries"])


def _activity_content(entries: list[Json]) -> list[Json]:
    """Activity feed entries without the wall-clock ``created_at``.

    Two app clones can stamp ``created_at`` one wall-clock tick apart.
    """
    return [
        {"seq": entry["seq"], "is_current": entry["is_current"], "activity": entry["activity"]}
        for entry in entries
    ]


def _current_placement(state: Json, player_id: str) -> dict[str, dict[str, int]]:
    controlled = set(state["players"][player_id].get("controlled_planets") or [])
    placement: dict[str, dict[str, int]] = {}
    for system in state["systems"].values():
        for planet, by_player in (system.get("planet_units") or {}).items():
            if planet not in controlled:
                continue
            units = by_player.get(player_id)
            if units:
                placement[planet] = dict(units)
    return placement


async def _finish_setup(client: httpx.AsyncClient) -> None:
    """Async twin of ``tests.setup_helpers.finish_setup`` (one event loop with the client)."""
    faction_options: dict[str, list[str]] | None = None
    for _ in range(256):
        state = await _state(client)
        setup = state["setup"]
        if setup is None:
            return
        stage = setup["stage"]
        if stage == "HOME":
            player_id = next(
                pid for pid in state["seating_order"] if pid not in setup["home_ready"]
            )
            if player_id not in setup.get("home_placed", []):
                placement = _current_placement(state, player_id)
                pending = int((setup.get("tech_pending") or {}).get(player_id, 0))
                starting_tech: list[str] | None = None
                if pending > 0:
                    if faction_options is None:
                        resp = await client.get("/factions")
                        assert resp.status_code == 200, resp.text
                        faction_options = {
                            faction["id"]: list(faction.get("starting_tech_options") or [])
                            for faction in cast(list[Json], resp.json())
                        }
                    faction = state["players"][player_id]["faction"]
                    starting_tech = (faction_options.get(faction) or [])[:pending]
                resp = await client.post(
                    "/setup/home",
                    json={
                        "player_id": player_id,
                        "placement": placement,
                        "starting_tech": starting_tech,
                    },
                )
            else:
                candidate = state["players"][player_id]["private"]["secret_candidates"][0]
                resp = await client.post(
                    "/setup/secret",
                    json={"player_id": player_id, "objective_id": candidate},
                )
        elif stage == "SECRETS":
            chooser = next(
                pid
                for pid in state["seating_order"]
                if pid not in setup["secrets_chosen"]
                and state["players"][pid]["private"]["secret_candidates"]
            )
            candidate = state["players"][chooser]["private"]["secret_candidates"][0]
            resp = await client.post(
                "/setup/secret", json={"player_id": chooser, "objective_id": candidate}
            )
        else:
            resp = await client.post("/setup/skip")
        assert resp.status_code == 200, resp.text
    raise AssertionError("Setup did not finish.")


async def _new_game(registry: StaticDataRegistry, clock: list[float]) -> FastAPI:
    app = _make_app(registry, clock)
    async with _client(app) as client:
        resp = await client.post(
            "/game/new",
            json={"players": [{"faction_id": f} for f in FACTIONS], "seed": SEED},
        )
        assert resp.status_code == 200, resp.text
        await _finish_setup(client)
    return app


async def _put_state(client: httpx.AsyncClient, state: Json) -> None:
    resp = await client.put("/state", json=state)
    assert resp.status_code == 200, resp.text


async def _clear_pauses(client: httpx.AsyncClient, clock: list[float], actor: str) -> None:
    """Lets any protective pause opened by staging elapse (fixed server window)."""
    for _ in range(16):
        state = await _state(client)
        pause = state.get("reaction_pause")
        if pause is None:
            return
        clock[0] += float(pause["seconds"]) + 1
        resp = await client.post(
            "/reaction-pause/release",
            json={"actor_id": actor, "key": pause.get("key")},
            headers=_headers(actor),
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["released"] is True, resp.text
    raise AssertionError("Reaction pauses did not clear.")


async def _staged_action_app(registry: StaticDataRegistry, clock: list[float]) -> FastAPI:
    """Two-player game in the ACTION phase, seat 0 to act, with strategy cards assigned."""
    app = await _new_game(registry, clock)
    async with _client(app) as client:
        state = await _state(client)
        order = state["seating_order"]
        for index, pid in enumerate(order):
            state["players"][pid]["strategy_cards"] = [2 * index + 1, 2 * index + 2]
        state["phase"] = "ACTION"
        state["active_player_id"] = order[0]
        await _put_state(client, state)
        await _clear_pauses(client, clock, order[0])
    return app


def _free_system(
    state: Json, registry: StaticDataRegistry, *, exclude: set[str] | None = None
) -> str:
    """A non-home, anomaly-free system with no command token."""
    excluded = exclude or set()
    homes = {str(player["home_position"]) for player in state["players"].values()}
    for raw_position in sorted(state["systems"], key=str):
        position = str(raw_position)
        if position in homes or position in excluded:
            continue
        system = state["systems"][position]
        if system.get("command_tokens"):
            continue
        definition = registry.systems.get(system["system_id"])
        if definition is not None and definition.anomalies:
            continue
        return position
    raise AssertionError("No free plain system on the map.")


def _capture(app: FastAPI, state: Json) -> tuple[GameState, HexGrid]:
    return GameState.model_validate(state), app.state.ctx.current_grid.copy()


def _vote_planets(state: Json, registry: StaticDataRegistry, player_id: str) -> list[str]:
    home = str(state["players"][player_id]["home_position"])
    system_id = state["systems"][home]["system_id"]
    planets = list(registry.systems[system_id].planets)
    exhausted = set(state["players"][player_id].get("exhausted_planets") or [])
    for planet in planets:
        if planet not in exhausted and (registry.planets[planet].influence or 0) > 0:
            return [planet]
    return [planets[0]]


def _refused_cleanly(resp: httpx.Response) -> bool:
    """4xx refusal, or the existing explicit no-op shape (200 ``released: false``)."""
    if 400 <= resp.status_code < 500:
        return True
    if resp.status_code == 200:
        body = resp.json()
        return isinstance(body, dict) and body.get("released") is False
    return False


def _assert_invariants(
    registry: StaticDataRegistry, start_state: GameState, state_json: Json
) -> None:
    model = GameState.model_validate(state_json)
    problems = check_invariants(model)
    assert problems == [], f"check_invariants: {problems[:5]}"
    problems = Invariants(start_state, registry).check(model)
    assert problems == [], f"Invariants: {problems[:5]}"


async def _check_sequential(registry: StaticDataRegistry, scenario: Scenario) -> None:
    app = _clone_app(registry, scenario)
    async with _client(app) as client:
        start_state = await _state(client)
        assert start_state == scenario.state0.model_dump(mode="json")
        first = await _post(client, scenario.request)
        assert first.status_code == 200, first.text
        after_first_state = await _state(client)
        assert after_first_state != start_state, "first move did not change the state"
        after_first_history = await _history_size(client)
        after_first_labels = await _labels(client)
        after_first_activity = await _activity_entries(client)
        assert after_first_labels.count(scenario.move_label) == 1, (
            f"move {scenario.move_label!r} should appear once after first apply: "
            f"{after_first_labels[-8:]}"
        )
        second = await _post(client, scenario.request)
        assert second.status_code < 500, second.text
        assert _refused_cleanly(second), (
            f"sequential duplicate answered {second.status_code}: {second.text[:200]}"
        )
        assert await _state(client) == after_first_state, (
            "sequential duplicate changed the state"
        )
        assert await _history_size(client) == after_first_history, (
            "sequential duplicate added a history snapshot"
        )
        assert await _labels(client) == after_first_labels, (
            "sequential duplicate changed the history labels"
        )
        assert await _activity_entries(client) == after_first_activity, (
            "sequential duplicate added an Activity feed entry"
        )
        _assert_invariants(registry, scenario.state0, after_first_state)


async def _check_concurrent(registry: StaticDataRegistry, scenario: Scenario) -> None:
    ref_app = _clone_app(registry, scenario)
    async with _client(ref_app) as ref_client:
        ref = await _post(ref_client, scenario.request)
        assert ref.status_code == 200, ref.text
        ref_state = await _state(ref_client)
        ref_labels = await _labels(ref_client)
        ref_activity = _activity_content(await _activity_entries(ref_client))
        assert ref_labels.count(scenario.move_label) == 1, ref_labels[-8:]

    app = _clone_app(registry, scenario)
    async with _client(app) as client:
        start_state = await _state(client)
        assert start_state == scenario.state0.model_dump(mode="json")
        first, second = await asyncio.gather(
            _post(client, scenario.request),
            _post(client, scenario.request),
        )
        statuses = (first.status_code, second.status_code)
        texts = [first.text[:200], second.text[:200]]
        assert all(status < 500 for status in statuses), (
            f"concurrent duplicate produced a 5xx: {statuses}: {texts}"
        )
        assert all(status == 200 or 400 <= status < 500 for status in statuses), (
            f"unexpected concurrent duplicate statuses: {statuses}: {texts}"
        )
        assert any(status == 200 for status in statuses), (
            f"neither concurrent request succeeded: {statuses}: {texts}"
        )
        final_state = await _state(client)
        if final_state != ref_state:
            changed = sorted(
                key
                for key in set(final_state) | set(ref_state)
                if final_state.get(key) != ref_state.get(key)
            )
            raise AssertionError(
                f"concurrent duplicate diverged from a single apply: fields {changed}; "
                f"statuses {statuses}: {texts}"
            )
        final_labels = await _labels(client)
        assert final_labels == ref_labels, (
            f"concurrent duplicate history differs from a single apply: statuses {statuses}; "
            f"labels {final_labels[-6:]} != {ref_labels[-6:]}"
        )
        assert final_labels.count(scenario.move_label) == 1, (
            f"move {scenario.move_label!r} appears "
            f"{final_labels.count(scenario.move_label)} times in history: {final_labels}"
        )
        final_activity = _activity_content(await _activity_entries(client))
        assert final_activity == ref_activity, (
            "concurrent duplicate changed the Activity feed relative to a single apply"
        )
        _assert_invariants(registry, scenario.state0, final_state)


async def _check_stale(registry: StaticDataRegistry, scenario: Scenario) -> None:
    # The prepared request must really be legal at the starting state - otherwise a stale 4xx
    # would prove nothing.
    ref_app = _clone_app(registry, scenario)
    async with _client(ref_app) as ref_client:
        ref = await _post(ref_client, scenario.request)
        assert ref.status_code == 200, (
            f"prepared stale move was not legal at S0: {ref.status_code} {ref.text[:200]}"
        )

    app = _clone_app(registry, scenario)
    async with _client(app) as client:
        first = await _post(client, scenario.request)
        assert first.status_code == 200, first.text
        await scenario.between(client)
        before_state = await _state(client)
        before_history = await _history_size(client)
        before_labels = await _labels(client)
        before_activity = await _activity_entries(client)
        stale = await _post(client, scenario.request)
        assert stale.status_code < 500, stale.text
        assert 400 <= stale.status_code < 500, (
            f"stale {scenario.request[0]} answered {stale.status_code}: {stale.text[:200]}"
        )
        assert await _state(client) == before_state, "stale move changed the state"
        assert await _history_size(client) == before_history, (
            "stale move added a history snapshot"
        )
        assert await _labels(client) == before_labels, "stale move changed the history labels"
        assert await _activity_entries(client) == before_activity, (
            "stale move added an Activity feed entry"
        )


ScenarioBuilder = Callable[[StaticDataRegistry, list[float]], Awaitable[Scenario]]


async def _run_move(registry: StaticDataRegistry, build: ScenarioBuilder) -> None:
    scenario = await build(registry, [NOW])
    await _check_sequential(registry, scenario)
    await _check_concurrent(registry, scenario)
    await _check_stale(registry, scenario)


async def _scenario_strategy_pick(
    registry: StaticDataRegistry, clock: list[float]
) -> Scenario:
    app = await _new_game(registry, clock)
    async with _client(app) as client:
        state = await _state(client)
        assert state["phase"] == "STRATEGY"
        actor = state["active_player_id"]
        assert actor is not None
        initiative = 1
        state0, grid0 = _capture(app, state)
        request: Request = (
            "/strategy/pick",
            {"player_id": actor, "initiative": initiative},
            actor,
        )

        async def between(c: httpx.AsyncClient) -> None:
            current = await _state(c)
            other = current["active_player_id"]
            assert other is not None and other != actor
            taken = {
                int(choice)
                for player in current["players"].values()
                for choice in player["strategy_cards"]
            }
            choice = next(i for i in range(1, 10) if i not in taken)
            resp = await c.post(
                "/strategy/pick",
                json={"player_id": other, "initiative": choice},
                headers=_headers(other),
            )
            assert resp.status_code == 200, resp.text

        return Scenario(
            state0=state0,
            grid0=grid0,
            clock=clock,
            request=request,
            move_label=f"strategy:pick:{actor}:{initiative}",
            between=between,
        )


async def _scenario_activate(registry: StaticDataRegistry, clock: list[float]) -> Scenario:
    app = await _staged_action_app(registry, clock)
    async with _client(app) as client:
        state = await _state(client)
        actor, other = state["seating_order"][0], state["seating_order"][1]
        position = _free_system(state, registry)
        state0, grid0 = _capture(app, state)
        request: Request = ("/tactical/activate", {"position": position}, actor)

        async def between(c: httpx.AsyncClient) -> None:
            current = await _state(c)
            assert current["active_player_id"] == actor
            resp = await c.post(
                "/turn/end", json={"player_id": actor}, headers=_headers(actor)
            )
            assert resp.status_code == 200, resp.text
            await _clear_pauses(c, clock, other)
            current = await _state(c)
            assert current["active_player_id"] == other
            position2 = _free_system(current, registry, exclude={position})
            resp = await c.post(
                "/tactical/activate",
                json={"position": position2},
                headers=_headers(other),
            )
            assert resp.status_code == 200, resp.text

        return Scenario(
            state0=state0,
            grid0=grid0,
            clock=clock,
            request=request,
            move_label=f"tactical:activate:{position}",
            between=between,
        )


async def _scenario_end_turn(registry: StaticDataRegistry, clock: list[float]) -> Scenario:
    app = await _staged_action_app(registry, clock)
    async with _client(app) as client:
        state = await _state(client)
        actor, other = state["seating_order"][0], state["seating_order"][1]
        position = _free_system(state, registry)
        # Take one action so ending the turn is legal.
        resp = await client.post(
            "/tactical/activate", json={"position": position}, headers=_headers(actor)
        )
        assert resp.status_code == 200, resp.text
        state = await _state(client)
        state0, grid0 = _capture(app, state)
        request: Request = ("/turn/end", {"player_id": actor}, actor)

        async def between(c: httpx.AsyncClient) -> None:
            current = await _state(c)
            assert current["active_player_id"] == other
            await _clear_pauses(c, clock, other)
            position2 = _free_system(current, registry, exclude={position})
            resp = await c.post(
                "/tactical/activate",
                json={"position": position2},
                headers=_headers(other),
            )
            assert resp.status_code == 200, resp.text

        return Scenario(
            state0=state0,
            grid0=grid0,
            clock=clock,
            request=request,
            move_label="turn:end",
            between=between,
        )


async def _scenario_action_card(registry: StaticDataRegistry, clock: list[float]) -> Scenario:
    app = await _staged_action_app(registry, clock)
    async with _client(app) as client:
        state = await _state(client)
        actor, other = state["seating_order"][0], state["seating_order"][1]
        position = _free_system(state, registry)
        state["systems"][position].setdefault("space_units", {}).setdefault(actor, {})[
            "carrier"
        ] = 1
        await _put_state(client, state)
        resp = await client.post(
            "/tactical/activate", json={"position": position}, headers=_headers(actor)
        )
        assert resp.status_code == 200, resp.text
        state = await _state(client)
        state["players"][actor]["private"]["action_cards"].append("fs1")
        await _put_state(client, state)
        await _clear_pauses(client, clock, actor)
        state = await _state(client)
        state0, grid0 = _capture(app, state)
        request: Request = (
            "/action-card/play",
            {"player_id": actor, "card_id": "fs1", "actor_id": actor, "params": {}},
            actor,
        )

        async def between(c: httpx.AsyncClient) -> None:
            resp = await c.post(
                "/turn/end", json={"player_id": actor}, headers=_headers(actor)
            )
            assert resp.status_code == 200, resp.text
            await _clear_pauses(c, clock, other)
            current = await _state(c)
            assert current["active_player_id"] == other
            position2 = _free_system(current, registry, exclude={position})
            resp = await c.post(
                "/tactical/activate",
                json={"position": position2},
                headers=_headers(other),
            )
            assert resp.status_code == 200, resp.text

        return Scenario(
            state0=state0,
            grid0=grid0,
            clock=clock,
            request=request,
            move_label="action-card:fs1",
            between=between,
        )


async def _scenario_agenda_vote(registry: StaticDataRegistry, clock: list[float]) -> Scenario:
    app = await _new_game(registry, clock)
    async with _client(app) as client:
        state = await _state(client)
        speaker = state["seating_order"][0]
        state["phase"] = "AGENDA"
        state["agenda"] = {"step": "REVEAL"}
        state["decks"]["agenda_deck"] = ["conscription"]
        state["decks"]["agenda_deck_seeded"] = True
        state["speaker_id"] = speaker
        state["active_player_id"] = speaker
        await _put_state(client, state)
        resp = await client.post(
            "/agenda/reveal", json={"player_id": speaker}, headers=_headers(speaker)
        )
        assert resp.status_code == 200, resp.text
        await _clear_pauses(client, clock, speaker)
        state = await _state(client)
        agenda = state["agenda"]
        assert agenda["step"] == "VOTE"
        voter = agenda["vote_order"][0]
        outcome = agenda["outcomes"][0]
        planets = _vote_planets(state, registry, voter)
        state0, grid0 = _capture(app, state)
        request: Request = (
            "/agenda/vote",
            {"player_id": voter, "outcome": outcome, "planets": planets},
            voter,
        )

        async def between(c: httpx.AsyncClient) -> None:
            current = await _state(c)
            other = next(pid for pid in current["seating_order"] if pid != voter)
            current_agenda = current["agenda"]
            assert current_agenda["step"] == "VOTE"
            resp = await c.post(
                "/agenda/vote",
                json={
                    "player_id": other,
                    "outcome": current_agenda["outcomes"][0],
                    "planets": _vote_planets(current, registry, other),
                },
                headers=_headers(other),
            )
            assert resp.status_code == 200, resp.text

        return Scenario(
            state0=state0,
            grid0=grid0,
            clock=clock,
            request=request,
            move_label=f"agenda:vote:{voter}",
            between=between,
        )


async def _scenario_reaction_pause(
    registry: StaticDataRegistry, clock: list[float]
) -> Scenario:
    app = await _staged_action_app(registry, clock)
    async with _client(app) as client:
        state = await _state(client)
        actor, other = state["seating_order"][0], state["seating_order"][1]
        position = _free_system(state, registry)
        state["players"][actor]["private"]["action_cards"].append("mb1")
        state["players"][other]["private"]["action_cards"].append("s_retreat1")
        state["systems"][position].setdefault("space_units", {})[actor] = {"destroyer": 2}
        state["systems"][position].setdefault("space_units", {})[other] = {"cruiser": 1}
        await _put_state(client, state)
        await _clear_pauses(client, clock, actor)
        resp = await client.post(
            "/tactical/activate", json={"position": position}, headers=_headers(actor)
        )
        assert resp.status_code == 200, resp.text
        for _ in range(8):
            state = await _state(client)
            if state.get("tactical_step") == "SPACE_COMBAT":
                break
            await _clear_pauses(client, clock, actor)
            resp = await client.post(
                "/tactical/step/next", json={}, headers=_headers(actor)
            )
            assert resp.status_code == 200, resp.text
        else:
            raise AssertionError("Did not reach SPACE_COMBAT.")
        state = await _state(client)
        if state.get("active_combat") is None:
            await _clear_pauses(client, clock, actor)
            resp = await client.post(
                "/tactical/battle/start", json={}, headers=_headers(actor)
            )
            assert resp.status_code == 200, resp.text
        state = await _state(client)
        pause = state.get("reaction_pause")
        assert pause is not None, "Staging did not open a reaction pause."
        assert actor in pause["eligible"] and other in pause["eligible"], pause
        state0, grid0 = _capture(app, state)
        request: Request = ("/reaction-pause/pass", {"actor_id": actor}, actor)

        async def between(c: httpx.AsyncClient) -> None:
            current = await _state(c)
            assert current.get("reaction_pause") is not None
            resp = await c.post(
                "/reaction-pause/pass",
                json={"actor_id": other},
                headers=_headers(other),
            )
            assert resp.status_code == 200, resp.text
            after = await _state(c)
            assert after.get("reaction_pause") is None

        return Scenario(
            state0=state0,
            grid0=grid0,
            clock=clock,
            request=request,
            move_label="reaction-pause:pass",  # public history: no player (T-0885)
            between=between,
        )


def test_double_submit_strategy_pick(registry: StaticDataRegistry) -> None:
    asyncio.run(_run_move(registry, _scenario_strategy_pick))


def test_double_submit_activate_system(registry: StaticDataRegistry) -> None:
    asyncio.run(_run_move(registry, _scenario_activate))


def test_double_submit_end_turn(registry: StaticDataRegistry) -> None:
    asyncio.run(_run_move(registry, _scenario_end_turn))


def test_double_submit_action_card_play(registry: StaticDataRegistry) -> None:
    asyncio.run(_run_move(registry, _scenario_action_card))


def test_double_submit_agenda_vote(registry: StaticDataRegistry) -> None:
    asyncio.run(_run_move(registry, _scenario_agenda_vote))


def test_double_submit_reaction_pause_pass(registry: StaticDataRegistry) -> None:
    asyncio.run(_run_move(registry, _scenario_reaction_pause))
