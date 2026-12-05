"""Shared pytest fixtures for the backend test suite.

The ``registry`` fixture loads the (immutable) static game data once per test session and
binds it to ``rules_hooks``. Test modules request ``registry`` directly; modules that still
define their own module-scoped ``registry`` fixture keep shadowing this one until they are
migrated (see ``docs/ARCHITEKTURA_KODU.md`` §3a for the recipe).

``api_client`` keeps one portal per test (T-0090): a ``TestClient`` used without a context
manager starts a thread, an event loop and a socket pair for *every* request, occasionally
deadlocking the whole xdist run in Windows' Proactor loop.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import ExitStack

import pytest
from fastapi.testclient import TestClient
from starlette.types import ASGIApp

from src.core import rules_hooks
from src.core.registry import StaticDataRegistry
from tests.setup_helpers import ApiClientFactory, close_client, enter_client


@pytest.fixture(scope="session")
def registry() -> StaticDataRegistry:
    """One shared ``StaticDataRegistry`` per session (loading assets is expensive).

    Static data (factions, leaders, breakthroughs, systems, planets, …) is immutable and
    identical across instances, so a single shared instance is safe and replaces the ~200
    copy-pasted module-scoped fixtures. Under ``pytest -n auto`` the scope is per worker.
    """
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


@pytest.fixture
def api_client() -> Iterator[ApiClientFactory]:
    """Factory yielding a ``TestClient`` that keeps one portal for the whole test.

    Enter the client once (its lifespan runs; the test defaults keep bots and UDP discovery
    off) and reuse it for every request of the test. The fixture closes every client it made
    after the test, so tests do not need their own teardown.
    """
    with ExitStack() as stack:

        def make(app: ASGIApp) -> TestClient:
            client = enter_client(app)
            stack.callback(close_client, client)
            return client

        yield make


@pytest.fixture(autouse=True)
def _close_flow_clients() -> Iterator[None]:
    """Close every test-client portal a test left open (``Flow``, inline clients; T-0090)."""
    yield
    from tests.setup_helpers import close_open_clients

    close_open_clients()
