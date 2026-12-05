"""Pomocnik testów: domyka setup startowy gry przez API (RULES.md 45).

``/game/new`` zostawia grę w setupie (wybór tajnych celów, żeton Custodians, odkrycie
celów). Testy sprawdzające fazy gry wołają ``finish_setup(client)`` zaraz po ``/game/new``.

``enter_client``/``close_client`` (T-0090) trzymają JEDEN portal ``TestClient`` na test:
``TestClient`` bez menedżera kontekstu otwiera wątek, pętlę i parę socketów na KAŻDE żądanie,
co przy xdist potrafi zawiesić cały przebieg. ``close_client`` zamyka portal i zostawia
``board_graph`` siatkę, którą zamknięta gra podpinała (inaczej kolejny test czyta zamkniętą
bazę).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient
from starlette.types import ASGIApp

from src.core import board_graph
from src.core.hex_grid import HexGrid


def finish_setup(client: TestClient) -> None:
    """Wybiera pierwszy kandydujący tajny cel za każdego gracza, kładzie żeton, odkrywa cele."""
    for _ in range(64):  # bezpiecznik przed pętlą nieskończoną
        state: dict[str, Any] = client.get("/state").json()["state"]
        setup = state["setup"]
        if setup is None:
            return
        speaker = state["speaker_id"]
        if setup["stage"] == "SECRETS":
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
        elif setup["stage"] == "CUSTODIANS":
            resp = client.post("/setup/custodians", json={"player_id": speaker})
        else:
            resp = client.post("/setup/reveal-objectives", json={"player_id": speaker})
        assert resp.status_code == 200, resp.text
    raise AssertionError("Setup did not finish.")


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
    """Zamyka portal klienta, oddając ``board_graph`` siatkę, którą widział zamknięty app."""
    if client in _OPEN_CLIENTS:
        _OPEN_CLIENTS.remove(client)
    ctx = getattr(getattr(client.app, "state", None), "ctx", None)
    grid = ctx.current_grid.copy() if ctx is not None else None
    try:
        client.__exit__(None, None, None)
    finally:
        if isinstance(grid, HexGrid):
            snapshot: HexGrid = grid
            board_graph.bind_grid_provider(lambda: snapshot.copy())


def close_open_clients() -> None:
    """Zamyka wszystkie portale, których test nie zamknął sam (root ``conftest.py``)."""
    while _OPEN_CLIENTS:
        close_client(_OPEN_CLIENTS[0])


