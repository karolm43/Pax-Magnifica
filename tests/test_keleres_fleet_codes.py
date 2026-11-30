"""Regression: Keleres ``startingFleet`` cruiser code ``ca`` is normalized to ``cr``.

AsyncTI4 data for the three Keleres variants writes the cruiser as ``ca`` (its asyncId)
instead of the fleet code ``cr``. ``FactionDef`` normalizes it at load time, so the rest
of the engine never sees ``ca`` (docs/rules/R02.md, RULES.md 2c).
"""

from __future__ import annotations

import re

import pytest

from src.core.faction_setup import parse_starting_fleet
from src.core.models import FactionDef, normalize_starting_fleet
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import FLEET_CODE_TO_BASE_TYPE

KELERES_VARIANTS = ("keleresa", "keleresm", "keleresx")


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.mark.parametrize("faction_id", KELERES_VARIANTS)
def test_keleres_fleet_has_no_ca_code(registry: StaticDataRegistry, faction_id: str) -> None:
    faction = registry.factions[faction_id]
    assert faction.starting_fleet is not None
    codes = {
        tok.split()[1] if tok.split()[0].isdigit() else tok.split()[0]
        for tok in re.split(r"\s*,\s*", faction.starting_fleet.strip())
    }
    assert "ca" not in codes
    assert "cr" in codes
    entries = parse_starting_fleet(faction.starting_fleet, faction.home_planets)
    cruisers = [e for e in entries if e.base_type == "cruiser"]
    assert sum(e.count for e in cruisers) == 1


def test_ca_is_not_a_fleet_code() -> None:
    assert "ca" not in FLEET_CODE_TO_BASE_TYPE
    with pytest.raises(ValueError):
        parse_starting_fleet("1 ca", [])


def test_normalize_only_rewrites_whole_ca_token() -> None:
    assert normalize_starting_fleet("2 inf, 1 ca, sd valkk") == "2 inf, 1 cr, sd valkk"
    assert normalize_starting_fleet("ca") == "cr"
    # Planet suffixes containing "ca" stay untouched.
    assert normalize_starting_fleet("sd cal, inf acab") == "sd cal, inf acab"
    assert normalize_starting_fleet(None) is None


def test_validator_runs_on_model_load() -> None:
    faction = FactionDef.model_validate(
        {"alias": "x", "factionName": "X", "source": "pok", "startingFleet": "ca, 2 ff"}
    )
    assert faction.starting_fleet == "cr, 2 ff"
