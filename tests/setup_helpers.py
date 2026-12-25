"""Pomocnik testów: domyka setup startowy gry przez API (RULES.md 45, §45.4).

``/game/new`` zostawia grę w setupie (rozstawienie domu + technologie + tajne cele, potem
automatyczne położenie żetonu Custodians i odkrycie celów). Testy sprawdzające fazy gry wołają
``finish_setup(client)`` zaraz po ``/game/new``.

``enter_client``/``close_client`` (T-0090) trzymają JEDEN portal ``TestClient`` na test:
``TestClient`` bez menedżera kontekstu otwiera wątek, pętlę i parę socketów na KAŻDE żądanie,
co przy xdist potrafi zawiesić cały przebieg. ``close_client`` zamyka portal i zostawia
``board_graph`` siatkę, którą zamknięta gra podpinała (inaczej kolejny test czyta zamkniętą
bazę).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

from fastapi.dependencies.models import Dependant
from fastapi.testclient import TestClient
from starlette.types import ASGIApp


def _current_placement(state: dict[str, Any], player_id: str) -> dict[str, dict[str, int]]:
    """The player's current starting placement from the game state (default after /game/new)."""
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


def dependency_calls(dependant: Dependant) -> Iterator[Callable[..., Any]]:
    """Every dependency of a route, nested ones too: which guard stands in front of it."""
    for dep in dependant.dependencies:
        if dep.call is not None:
            yield dep.call
        yield from dependency_calls(dep)


def finish_setup(client: TestClient) -> None:
    """Places each player's default home setup, keeps a secret objective, and lets setup end."""
    faction_options: dict[str, list[str]] | None = None
    for _ in range(256):  # bezpiecznik przed pętlą nieskończoną
        state: dict[str, Any] = client.get("/state").json()["state"]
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
                        faction_options = {
                            faction["id"]: list(faction.get("starting_tech_options") or [])
                            for faction in client.get("/factions").json()
                        }
                    faction = state["players"][player_id]["faction"]
                    starting_tech = (faction_options.get(faction) or [])[:pending]
                resp = client.post(
                    "/setup/home",
                    json={
                        "player_id": player_id,
                        "placement": placement,
                        "starting_tech": starting_tech,
                    },
                )
            else:
                candidate = state["players"][player_id]["private"]["secret_candidates"][0]
                resp = client.post(
                    "/setup/secret",
                    json={"player_id": player_id, "objective_id": candidate},
                )
        elif stage == "SECRETS":  # legacy save stage
            chooser = next(
                pid
                for pid in state["seating_order"]
                if pid not in setup["secrets_chosen"]
                and state["players"][pid]["private"]["secret_candidates"]
            )
            candidate = state["players"][chooser]["private"]["secret_candidates"][0]
            resp = client.post(
                "/setup/secret", json={"player_id": chooser, "objective_id": candidate}
            )
        else:  # legacy CUSTODIANS / OBJECTIVES stages: host skip finishes the old sequence
            resp = client.post("/setup/skip")
        assert resp.status_code == 200, resp.text
    raise AssertionError("Setup did not finish.")


class Clock:
    """Injectable test clock (T-0832): callable returning a manually advanced time."""

    def __init__(self, start: float = 1_000_000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


ApiClientFactory = Callable[[ASGIApp], TestClient]

# Clients whose portal is still open; the root conftest closes whatever a test leaves open.
_OPEN_CLIENTS: list[TestClient] = []


def enter_client(app: ASGIApp) -> TestClient:
    """Otwiera jeden portal ``TestClient`` na cały test (lifespan bez botów i discovery)."""
    client = TestClient(app)
    client.__enter__()
    _OPEN_CLIENTS.append(client)
    return client


def close_client(client: TestClient) -> None:
    """Closes the client's portal; the app unbinds its grid provider on shutdown.

    It must NOT leave the app's own grid bound: the next test would inherit a board it never
    bound (T-0242 review - the Armaments bot test saw a 13-system demo grid this way). The
    per-test ``tests/conftest.py`` fixture restores whatever grid the test itself had.
    """
    if client in _OPEN_CLIENTS:
        _OPEN_CLIENTS.remove(client)
    client.__exit__(None, None, None)


def close_open_clients() -> None:
    """Zamyka wszystkie portale, których test nie zamknął sam (root ``conftest.py``)."""
    while _OPEN_CLIENTS:
        close_client(_OPEN_CLIENTS[0])
