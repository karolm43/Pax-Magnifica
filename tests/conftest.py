"""Fixtures local to ``tests/`` (the session-wide ones live in the root ``conftest.py``)."""

from __future__ import annotations

import pytest

from src.core import variants
from src.core.registry import StaticDataRegistry


@pytest.fixture(scope="session")
def pax_registry() -> StaticDataRegistry:
    """One PAX 1.0 registry per worker (loading the content set is expensive).

    The shared kit (``tests/pax_kit.py``) takes it as ``pax=``; a PAX card ticket passes the
    session ``registry`` fixture as ``official=``. Both are immutable, so session scope is
    safe (and per worker under ``pytest -n auto``).
    """
    return StaticDataRegistry(content_set=variants.PAX)
