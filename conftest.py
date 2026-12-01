"""Shared pytest fixtures for the backend test suite.

The ``registry`` fixture loads the (immutable) static game data once per test session and
binds it to ``rules_hooks``. Test modules request ``registry`` directly; modules that still
define their own module-scoped ``registry`` fixture keep shadowing this one until they are
migrated (see ``docs/ARCHITEKTURA_KODU.md`` §3a for the recipe).
"""

from __future__ import annotations

import pytest

from src.core import rules_hooks
from src.core.registry import StaticDataRegistry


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
