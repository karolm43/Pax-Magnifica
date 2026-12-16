"""Fixtures local to ``tests/`` (the session-wide ones live in the root ``conftest.py``)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from src.core import board_graph, rules_hooks, variants
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry


@pytest.fixture(autouse=True)
def _restore_global_grid_provider() -> Iterator[None]:
    """No test inherits another test's globally bound board graph (T-0242 review).

    ``AppContext`` binds the app's grid provider for the whole process; a test client that is
    not closed (or a module-level fixture) used to leave it behind and break a later test's
    board. Each test starts from the provider that was bound before it and leaves the same one.

    An app provider reads ``AppContext.current_grid`` -> ``AppContext.registry``, which rebinds
    ``rules_hooks``. Evaluating a leaked provider while a test has bound its own registry must
    not undo that binding (T-0629), so the inherited provider is wrapped to preserve it.
    """
    previous = board_graph.grid_provider()
    if previous is not None:
        inherited = previous

        def _isolated() -> HexGrid:
            bound = rules_hooks.bound_registry()
            try:
                return inherited()
            finally:
                rules_hooks.bind_registry(bound)

        board_graph.bind_grid_provider(_isolated)
    yield
    board_graph.bind_grid_provider(previous)


@pytest.fixture(autouse=True)
def _restore_bound_registry() -> Iterator[None]:
    """No test inherits another test's bound static-data registry (T-0450).

    ``rules_hooks`` holds one process-wide registry; a test that binds the PAX registry
    (``tests/factions/test_flows_pax_notes.py`` used to bind it bare) leaked it into the next
    test on the same xdist worker, where hook routing then read PAX data instead of the
    registry that test's own fixtures had bound. Each test starts from the registry bound
    before it and leaves exactly that one behind, mirroring ``_restore_global_grid_provider``.
    """
    previous = rules_hooks.bound_registry()
    yield
    rules_hooks.bind_registry(previous)


@pytest.fixture(scope="session")
def pax_registry() -> StaticDataRegistry:
    """One PAX 1.0 registry per worker (loading the content set is expensive).

    The shared kit (``tests/pax_kit.py``) takes it as ``pax=``; a PAX card ticket passes the
    session ``registry`` fixture as ``official=``. Both are immutable, so session scope is
    safe (and per worker under ``pytest -n auto``).
    """
    return StaticDataRegistry(content_set=variants.PAX)
