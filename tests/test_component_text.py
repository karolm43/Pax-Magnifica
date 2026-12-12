"""Central component name lookup (``component_text.component_name``)."""

from __future__ import annotations

import pytest

from src.core import variants
from src.core.component_text import component_name
from src.core.registry import StaticDataRegistry


@pytest.fixture(scope="module", params=[None, variants.PAX], ids=["official", "pax"])
def registry(request: pytest.FixtureRequest) -> StaticDataRegistry:
    content_set = request.param
    return (
        StaticDataRegistry()
        if content_set is None
        else StaticDataRegistry(content_set=content_set)
    )


def test_breakthrough_resolves_to_its_card_name(registry: StaticDataRegistry) -> None:
    """A breakthrough is not a technology - it still gets its card name, in both content sets."""
    assert component_name(registry, "breakthrough", "ghostbt") == "Particle Synthesis"


def test_technology_resolves_to_its_card_name(registry: StaticDataRegistry) -> None:
    assert component_name(registry, "technology", "mr") == "Magmus Reactor"


def test_unknown_kind_or_component_is_none(registry: StaticDataRegistry) -> None:
    assert component_name(registry, "not-a-kind", "ghostbt") is None
    assert component_name(registry, "breakthrough", "no-such-card") is None
