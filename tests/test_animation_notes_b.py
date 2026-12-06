"""Engine notes for the next faction animations, gap batch B (T-0140): one test per item."""

from __future__ import annotations

import pytest

from src.core import rules_hooks, triggers
from src.core.game_events import GameEvent, Moment
from src.core.game_state import ActiveCombat, GameState
from src.core.hooks import relics_actions
from src.core.hooks.factions import titans, winnu, yin
from src.core.registry import StaticDataRegistry
from tests.factions.test_yin import _state as _yin_state
from tests.test_relics import _grid as _grid  # noqa: F401 - autouse demo grid
from tests.test_relics import _state as _relic_state
from tests.test_relics import registry as registry  # noqa: F401 - module fixture


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(registry)


def _notes(state: GameState, component: str) -> list[dict[str, object]]:
    return [n for n in state.ability_notes if n["component"] == component]


def test_terraform_note_has_position_and_planet(registry: StaticDataRegistry) -> None:
    state = _relic_state(registry, [])
    planet = titans.terraform_targets(state, "p1")[0]
    titans.terraform(state, registry, "p1", {"planet": planet})
    (note,) = _notes(state, "promissory_notes:terraform")
    assert note["planet"] == planet
    owner_system = next(s for s in state.systems.values() if planet in s.planet_owners)
    assert note["position"] == owner_system.position


def test_lazax_gate_folding_note_marks_mecatol(registry: StaticDataRegistry) -> None:
    state = _yin_state(registry)  # "000" is Mecatol Rex, p1 does not control it
    state.players["p1"].technologies = [winnu.LGF]
    # The passive part (system activation) writes no note: no feed spam every tactical action.
    triggers.fire(
        state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "position": "102"},
    )
    assert _notes(state, "technologies:lgf") == []
    # No Mecatol control: the ACTION exhausts the card without effect, so no note.
    winnu.lazax_gate_folding_action(state, registry, "p1", {})
    assert _notes(state, "technologies:lgf") == []
    # Mecatol control: the infantry is placed and the note names the system and planet.
    controlled = _yin_state(registry)
    controlled.players["p1"].technologies = [winnu.LGF]
    position, planet = winnu._mecatol(controlled) or ("", "")
    controlled.systems[position].planet_owners[planet] = "p1"
    winnu.lazax_gate_folding_action(controlled, registry, "p1", {})
    (note,) = _notes(controlled, "technologies:lgf")
    assert note["position"] == "000" and note["planet"] == planet
    assert note["units"] == {"infantry": 1}


def test_devotion_note_names_the_target_ship(registry: StaticDataRegistry) -> None:
    state = _yin_state(registry)
    state.systems["102"].space_units = {"p1": {"cruiser": 1}, "p2": {"dreadnought": 1}}
    state.active_combat = ActiveCombat(
        kind="space", position="102", attacker="p1", defender="p2"
    )
    yin.devotion(state, "p1", {"params": {"ship": "cruiser", "target": "dreadnought"}})
    (note,) = _notes(state, "abilities:devotion")
    assert note["detail"] == "1 hit on dreadnought"
    assert "lost" not in note  # SUSTAIN DAMAGE may cancel the hit


def test_yin_ascendant_note_keeps_the_display_name(registry: StaticDataRegistry) -> None:
    state = _yin_state(registry)
    faction_id = yin.gain_alliance(state, "p1")
    assert faction_id is not None
    (note,) = _notes(state, "breakthroughs:yinbt")
    assert str(note["detail"]).startswith(f"alliance: {registry.factions[faction_id].name}")


def test_shard_gain_writes_a_note(registry: StaticDataRegistry) -> None:
    state = _relic_state(registry, [])
    state.players["p1"].relics = ["shard"]
    triggers.fire(
        state, GameEvent.COMPONENT_GAINED, Moment.WHEN, subject="p1",
        ctx={"player": "p1", "component": "relics:shard"},
    )
    assert state.players["p1"].victory_points == 1
    assert len(_notes(state, "relics:shard")) == 1


def test_silver_flame_note_after_the_roll(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _Fixed:
        def randint(self, _a: int, _b: int) -> int:
            return 10

    state = _relic_state(registry, ["thesilverflame"])
    monkeypatch.setattr(relics_actions, "next_rng", lambda _s: _Fixed())
    relics_actions.the_silver_flame(state, registry, "p1", {})
    (note,) = _notes(state, "relics:thesilverflame")
    assert note["detail"] == "rolled 10"
    assert note["position"] == state.players["p1"].home_position
