"""Strażnik RULES.md 44.1a: każdy endpoint zmieniający stan jest sklasyfikowany.

Dokładnie jedna z zależności: ``get_actor`` (akcja gracza/stołu, z parametrem ``actor``,
który router RZECZYWIŚCIE używa) albo ``require_host`` (God-Mode / operator).
"""

from __future__ import annotations

import ast
import inspect
import textwrap
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from src.api.actor import ACTOR_HEADER, get_actor, public_join, require_host, require_lobby_party
from src.api.app import create_app
from src.core.event_store import EventStore
from src.core.game_state import GameState, Phase, PlayerState
from src.core.registry import StaticDataRegistry

_MUTATING = {"POST", "PUT", "PATCH", "DELETE"}


def _calls(dependant: Dependant) -> Iterator[Callable[..., Any]]:
    for dep in dependant.dependencies:
        if dep.call is not None:
            yield dep.call
        yield from _calls(dep)


def _flatten(routes: list[Any]) -> Iterator[APIRoute]:
    """Trasy aplikacji, także z dołączonych routerów (FastAPI >=0.145 opakowuje je)."""
    for r in routes:
        if isinstance(r, APIRoute):
            yield r
        inner = getattr(r, "original_router", None)
        if inner is not None:
            yield from _flatten(list(inner.routes))


def _mutating_routes() -> list[APIRoute]:
    app = create_app()
    return [r for r in _flatten(list(app.routes)) if set(r.methods or ()) & _MUTATING]


def _route_id(r: APIRoute) -> str:
    return f"{sorted(r.methods or ())[0]} {r.endpoint.__module__.rsplit('.', 1)[-1]}:{r.path}"


_ROUTES = _mutating_routes()


@pytest.mark.parametrize("route", _ROUTES, ids=[_route_id(r) for r in _ROUTES])
def test_route_has_exactly_one_actor_class(route: APIRoute) -> None:
    calls = list(_calls(route.dependant))
    if public_join in calls:  # trasy publiczne: lobby join + spectator watch (T-0471)
        assert route.path in ("/lobby/join", "/lobby/watch"), route.path
        return
    if require_lobby_party in calls:  # szkic kreatora na żywo — host lub gość lobby (44.5a)
        assert route.path in (
            "/lobby/draft",
            "/lobby/leave",
            "/lobby/chat",
            "/lobby/milty/ban",
            "/lobby/milty/pick",
        ), route.path
        return
    kinds = [c for c in calls if c in (get_actor, require_host)]
    assert len(kinds) == 1, f"{route.path}: wymagane jedno z ActorId/HostOnly: {kinds}"


@pytest.mark.parametrize("route", _ROUTES, ids=[_route_id(r) for r in _ROUTES])
def test_actor_parameter_is_used(route: APIRoute) -> None:
    """Parametr ``actor`` nie może wisieć martwo — router przekazuje go do ``core/actor``."""
    if get_actor not in list(_calls(route.dependant)):
        return
    fn = route.endpoint
    params = inspect.signature(fn).parameters
    assert "actor" in params, f"{route.path}: parametr ActorId musi nazywać się 'actor'"
    tree = ast.parse(textwrap.dedent(inspect.getsource(fn)))
    func = tree.body[0]
    assert isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef))
    used = any(
        isinstance(n, ast.Name) and n.id == "actor" and isinstance(n.ctx, ast.Load)
        for stmt in func.body
        for n in ast.walk(stmt)
    )
    assert used, f"{route.path}: parametr 'actor' nie jest używany"


def test_guard_sees_many_routes() -> None:
    assert len(_ROUTES) >= 157


def test_no_route_lets_an_outsider_mutate(registry: StaticDataRegistry) -> None:
    """Black-box sweep: a non-seated actor never succeeds nor crashes a mutating route.

    Every mutating route guarded by ``get_actor`` is hit once with ``X-Actor-Id: intruder``
    (a player id that has no seat) and an empty JSON body, on a real two-player game. The
    actor check must reject the outsider (403); a route may also 422 on the empty body
    before it reaches the check. What it may NEVER do is return a 2xx success (an
    unguarded mutation) or a 500 (a crash) — those are the holes this test exists to catch.
    """
    state = GameState(
        round_number=2,
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p2",
        players={
            "p1": PlayerState(player_id="p1", faction="arborec", color="green"),
            "p2": PlayerState(player_id="p2", faction="sol", color="blue"),
        },
    )
    app = create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    client = TestClient(app)
    offenders: list[str] = []
    for route in _ROUTES:
        if get_actor not in list(_calls(route.dependant)):
            continue
        method = sorted(route.methods or ())[0]
        # Path params become a literal segment (e.g. "/lobby/kick/{member_id}" ->
        # "/lobby/kick/X_member_id"), so the request still matches the route.
        path = route.path.replace("{", "X_").replace("}", "")
        response = client.request(method, path, headers={ACTOR_HEADER: "intruder"}, json={})
        if 200 <= response.status_code < 300 or response.status_code == 500:
            offenders.append(f"{method} {route.path} -> {response.status_code}")
    assert not offenders, (
        "Outsider (non-seated actor) reached a mutating route:\n" + "\n".join(offenders)
    )
