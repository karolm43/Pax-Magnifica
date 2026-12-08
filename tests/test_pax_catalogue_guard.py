"""Catalogue-wide PAX guard (T-0098, R67 §67.8 point 7 and the interim state).

Every component the PAX manifest replaces in place (``registry.variant_replaced``) must be
served by PAX logic ONLY: no official hook, effect, inputs form, side registry, core table or
objective evaluator may run under the PAX text. This module re-tests that contract for every
replaced key, not just the examples of the foundation tickets (T-0095..T-0100).

Each :class:`GatedRegistry` probes the REAL lookup the game uses with the PAX registry (leader
unlocks through ``leaders.unlock_predicate``, the relic agent through
``relic_actions.is_agent_relic``, Covert through ``agenda_phase.reveal_agenda``, Predictive
Intelligence through ``agenda_phase.predictive_ready``, GLS through
``space_cannon.gls_exhaust_available``, DMZ through ``exploration._apply_attach``, declarations
through ``rules_hooks.covered_components(registry)``). A probe that only called
``variants.official_active`` could never disagree with the gate and was removed (T-0098 review).

The registries are enumerated in :data:`GATED_REGISTRIES`. A module that adds an official,
id-keyed registry must add an entry here - ``test_every_gate_caller_is_listed`` scans ``src/core``
with ``ast`` for both import styles of ``variants.official_active`` / ``entry_active`` /
``active_entries`` and fails for a module that is not named by an entry. The remaining hole is
documented: a table keyed by component id that never calls the gate at all cannot be detected
without heuristics; the written list is the contract for that case.

The list lives in this test (not in ``variants``) because half of the tables are module-private
(``faction_components._BLOCKERS``, ``relic_actions._AGENT_RELICS``, ...) and the owning modules
are outside this ticket's files; a test may read them, production code should not.
"""

from __future__ import annotations

import ast
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from src.core import (
    agenda_phase,
    agenda_riders,
    cooperative,
    exploration,
    faction_components,
    leaders,
    objective_progress,
    promissory_play,
    relic_actions,
    relic_planets,
    relics,
    rules_hooks,
    space_cannon,
    tech_effects,
    variants,
)
from src.core.components import ComponentCategory, ExplorationDef
from src.core.game_state import (
    AgendaPhaseState,
    ExplorationState,
    ExploreCurrent,
    GameState,
    Phase,
    PlayerState,
    SystemState,
)
from src.core.registry import StaticDataRegistry

Gate = Callable[[StaticDataRegistry, str], bool]

# ``src/core`` modules that ask the PAX gate (both ``variants.x`` and ``from ... import x``).
_GATE_FUNCTIONS = frozenset({"official_active", "entry_active", "active_entries"})
_CORE_DIR = Path(__file__).resolve().parent.parent / "src" / "core"
_REPO_ROOT = _CORE_DIR.parent.parent

# Official declarations that are allowed for a replaced component: the value names the registry
# whose real probe must confirm the official mechanism is off in PAX, or ``DATA_ONLY`` when the
# mechanism is the content set's own data (unit/tech stats read from the overlaid entry - same
# rule as the T-0092 numbers-only family). A new official ``declare_*`` for a replaced key must
# be added here (or carry ``variant=``), otherwise the declarations guard fails - that is the
# "add a replaced key to ``_DATA_DRIVEN``" experiment.
DATA_ONLY = "data"
_DECLARATION_GATES: Mapping[str, str] = {
    "agendas:covert": "agenda_phase.branches",
    # Exploration handlers live in the core tables, not in hooks (T-0097): the declaration only
    # records the coverage, the real gate is the handler lookup / the DMZ attach branch.
    "explores:aw1": "exploration.handlers",
    "explores:aw2": "exploration.handlers",
    "explores:aw3": "exploration.handlers",
    "explores:aw4": "exploration.handlers",
    "explores:dmz": "exploration.handlers",
    "explores:frln1": "exploration.handlers",
    "explores:frln2": "exploration.handlers",
    "explores:frln3": "exploration.handlers",
    "technologies:ac2": DATA_ONLY,
    "technologies:gls": "space_cannon.gls",
    "technologies:htp": DATA_ONLY,
    "technologies:pa": "rules_hooks.abilities",
    "technologies:pws2": DATA_ONLY,
    "technologies:sd2": "tech_effects.contexts",
    "technologies:sdn2": DATA_ONLY,
    "units:arborec_mech": DATA_ONLY,
    "units:l1z1x_dreadnought2": DATA_ONLY,
    "units:muaat_warsun2": DATA_ONLY,
    "units:yin_mech": DATA_ONLY,
}

LAW = "revolution"  # For/Against, Law (base id, also in the PAX agenda deck)


@dataclass(frozen=True)
class GatedRegistry:
    """One registry keyed by component keys that must not serve an OFFICIAL entry in PAX."""

    name: str
    modules: tuple[str, ...]
    serves_official: Gate


# --- Probes: the real lookups, never ``variants.official_active`` alone ---------------------------


def _official_hooks(key: str) -> list[rules_hooks.Hook]:
    """Official hooks whose gate-normalised component key is ``key``."""
    found: list[rules_hooks.Hook] = []
    for hook in rules_hooks.all_hooks():
        if hook.variant is not None:
            continue
        component_key = rules_hooks.hook_component_key(hook)
        if component_key is not None and rules_hooks.gate_key(component_key) == key:
            found.append(hook)
    return found


def _hooks_serve(registry: StaticDataRegistry, key: str) -> bool:
    return any(rules_hooks.variant_active_for(hook, registry) for hook in _official_hooks(key))


def _table_serves(
    registry: StaticDataRegistry,
    key: str,
    official: Mapping[str, Any],
    by_variant: Mapping[tuple[str, str], Any],
    lookup: Callable[[str], Any],
) -> bool:
    """Does ``lookup`` return the OFFICIAL registration (identity) rather than the PAX delta?"""
    entry = lookup(key)
    official_entry = official.get(key)
    if entry is None or official_entry is None:
        return False
    source = registry.variant_replaced.get(key)
    variant_entry = by_variant.get((source, key)) if source else None
    return entry is official_entry and entry is not variant_entry


def _effects_serve(registry: StaticDataRegistry, key: str) -> bool:
    return _table_serves(
        registry,
        key,
        rules_hooks._EFFECTS,  # noqa: SLF001
        rules_hooks._VARIANT_EFFECTS,  # noqa: SLF001
        rules_hooks.effect_for,
    )


def _inputs_serve(registry: StaticDataRegistry, key: str) -> bool:
    return _table_serves(
        registry,
        key,
        rules_hooks._INPUTS,  # noqa: SLF001
        rules_hooks._VARIANT_INPUTS,  # noqa: SLF001
        rules_hooks.inputs_for,
    )


def _abilities_serve(registry: StaticDataRegistry, key: str) -> bool:
    if not key.startswith("technologies:"):
        return False
    alias = key.partition(":")[2]
    result = rules_hooks.ability_for(alias)
    if result is None:
        return False
    fn, _inputs = result
    official = rules_hooks._ABILITIES.get(alias)  # noqa: SLF001
    source = registry.variant_replaced.get(key)
    variant = (
        rules_hooks._VARIANT_ABILITIES.get((source, alias))  # noqa: SLF001
        if source
        else None
    )
    return official is not None and fn is official and fn is not variant


def _declarations_serve(registry: StaticDataRegistry, key: str) -> bool:
    """An official ``declare_data_driven``/``player_option``/``core_rule`` claim in play.

    The real consumer is ``rules_hooks.covered_components(registry)`` (UI ``implemented``/report).
    A replaced key must name its gating registry in :data:`_DECLARATION_GATES` (or be
    ``DATA_ONLY``); a new official declaration with no such entry leaks and the guard fails.
    """
    if key not in rules_hooks._DATA_DRIVEN:  # noqa: SLF001
        return False
    if rules_hooks.variant_registered(key, registry.variant_replaced.get(key)):
        return False  # a PAX registration supersedes the official claim
    gate_name = _DECLARATION_GATES.get(key)
    if gate_name is None:
        return True  # a new official declaration for a replaced component: no proven gate
    if gate_name == DATA_ONLY:
        return False  # the content set's data is the implementation (R67 §67.8)
    gate = _REGISTRY_BY_NAME[gate_name]
    if key in rules_hooks.covered_components(registry):
        return True  # the real lookup would serve it
    return gate.serves_official(registry, key)


def _official_leader_predicate(
    registry: StaticDataRegistry, leader_id: str
) -> leaders.UnlockFn | None:
    predicate = leaders._BY_LEADER.get(leader_id)  # noqa: SLF001
    if predicate is not None:
        return predicate
    leader = registry.leaders.get(leader_id)
    if leader is None or not leader.unlock_condition:
        return None
    return leaders._BY_CONDITION.get(leaders._norm(leader.unlock_condition))  # noqa: SLF001


def _leader_unlocks_serve(registry: StaticDataRegistry, key: str) -> bool:
    if not key.startswith("leaders:"):
        return False
    leader_id = key.partition(":")[2]
    current = registry.variant_replaced.get(key)
    official = _official_leader_predicate(registry, leader_id)
    active = leaders.unlock_predicate(registry, leader_id)
    leader = registry.leaders.get(leader_id)
    # T-0117: a replaced leader with the SAME condition text unlocks through the condition-text
    # registration (the PAX printed condition), never through the official id-keyed predicate.
    by_text = (
        leaders._BY_CONDITION.get(leaders._norm(leader.unlock_condition))  # noqa: SLF001
        if leader is not None and leader.unlock_condition
        else None
    )
    if active is by_text and by_text is not None and current is not None:
        return False
    if official is not None and active is official:
        return True
    official_hook = rules_hooks.unlock_hook_registered(leader_id, None)
    variant_hook = current is not None and rules_hooks.unlock_hook_registered(leader_id, current)
    return official_hook and not variant_hook and leaders.has_event_unlock(leader_id, registry)


def _faction_components_serve(registry: StaticDataRegistry, key: str) -> bool:
    fc = faction_components
    for official, by_variant in (
        (fc._BLOCKERS, fc._VARIANT_BLOCKERS),  # noqa: SLF001
        (fc._WINDOW_USES, fc._VARIANT_WINDOW_USES),  # noqa: SLF001
    ):
        if key in official and fc._active(official, by_variant, registry, key) is official[key]:  # noqa: SLF001
            return True
    current_source = registry.variant_replaced.get(key)
    for official_flags, variant_flags in (
        (fc._STANDING_WINDOWS, fc._VARIANT_STANDING_WINDOWS),  # noqa: SLF001
        (fc._HOLD_RESPONSES, fc._VARIANT_HOLD_RESPONSES),  # noqa: SLF001
        (fc._DEFERRED_COST, fc._VARIANT_DEFERRED_COST),  # noqa: SLF001
        (fc._RESERVE_UNITS, fc._VARIANT_RESERVE_UNITS),  # noqa: SLF001
    ):
        if key not in official_flags:
            continue
        if (current_source, key) in variant_flags:
            continue  # the variant flag is the one in play; the official one is not served
        if fc._flag(official_flags, variant_flags, registry, key):  # noqa: SLF001
            return True
    return False


def _cooperative_serve(registry: StaticDataRegistry, key: str) -> bool:
    for official, component in (
        (cooperative._PULL_HOOKS, False),  # noqa: SLF001
        (cooperative._PULL_COMPONENTS, True),  # noqa: SLF001
    ):
        entry = official.get(key)
        if entry is None:
            continue
        if cooperative.spec_for(key, component=component, registry=registry) is entry:
            return True
    return False


def _promissory_serve(registry: StaticDataRegistry, key: str) -> bool:
    if not key.startswith("promissory_notes:"):
        return False
    template = key.partition(":")[2]
    condition = promissory_play._CONDITIONS.get(template)  # noqa: SLF001
    if condition is not None and condition in promissory_play.conditions_for(registry, template):
        return True
    blocker = promissory_play._ACTION_BLOCKERS.get(template)  # noqa: SLF001
    return blocker is not None and blocker in promissory_play.action_blockers_for(
        registry, template
    )


def _relic_blockers_serve(registry: StaticDataRegistry, key: str) -> bool:
    if not key.startswith("relics:"):
        return False
    relic_id = key.partition(":")[2]
    official = relic_actions._BLOCKERS.get(relic_id)  # noqa: SLF001
    return official is not None and official in relic_actions.blockers_for(registry, relic_id)


def _relic_agents_serve(registry: StaticDataRegistry, key: str) -> bool:
    """The real lookup: ``relic_actions.is_agent_relic`` (reads the bound registry)."""
    if not key.startswith("relics:"):
        return False
    relic_id = key.partition(":")[2]
    if not relic_actions.is_agent_relic(relic_id):
        return False
    current = registry.variant_replaced.get(key)
    if current is not None:
        # A PAX agent registration is not the OFFICIAL entry (T-0120, JR-XS455-O).
        return (current, relic_id) not in relic_actions._VARIANT_AGENT_RELICS  # noqa: SLF001
    return relic_id in relic_actions._AGENT_RELICS  # noqa: SLF001


def _relic_lost_serve(registry: StaticDataRegistry, key: str) -> bool:
    if not key.startswith("relics:"):
        return False
    relic_id = key.partition(":")[2]
    official = relics._ON_LOST.get(relic_id)  # noqa: SLF001
    return official is not None and official in relics.lost_effects_for(registry, relic_id)


def _relic_planets_serve(registry: StaticDataRegistry, key: str) -> bool:
    if not key.startswith("relics:"):
        return False
    relic_id = key.partition(":")[2]
    official = relic_planets._VALUES.get(relic_id)  # noqa: SLF001
    return official is not None and relic_planets.value_for(registry, relic_id) is official


def _agenda_riders_serve(registry: StaticDataRegistry, key: str) -> bool:
    """Does the OFFICIAL rider settlement run? (Identity of the registered callback.)

    Compared by identity, not by card id: a variant may legitimately keep the same card id
    (Construction Rider, T-0115), so the public id says nothing about which callback settles.
    """
    official = agenda_riders._SETTLERS.get(key)  # noqa: SLF001
    if official is None:
        return False
    active = agenda_riders._active(  # noqa: SLF001
        agenda_riders._SETTLERS,  # noqa: SLF001
        agenda_riders._VARIANT_SETTLERS,  # noqa: SLF001
        registry,
        key,
    )
    return official in active


def _agenda_state(deck: list[str]) -> GameState:
    state = GameState(
        phase=Phase.AGENDA,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        custodians_removed=True,
        players={
            "p1": PlayerState(player_id="p1", color="red"),
            "p2": PlayerState(player_id="p2", color="blue"),
            "p3": PlayerState(player_id="p3", color="green"),
        },
        agenda=AgendaPhaseState(),
    )
    state.decks.agenda_deck = list(deck)
    state.decks.agenda_deck_seeded = True
    return state


def _covert_serves(registry: StaticDataRegistry) -> bool:
    """Does revealing Covert Legislation hide the next agenda (the official branch)?"""
    out = agenda_phase.reveal_agenda(
        _agenda_state([agenda_phase.COVERT_LEGISLATION, LAW]), registry, "p2"
    )
    return out.agenda is not None and out.agenda.covert_card is not None


def _predictive_serves(registry: StaticDataRegistry) -> bool:
    state = GameState(
        phase=Phase.AGENDA,
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1", color="red", technologies=["pi"]),
        },
    )
    return agenda_phase.predictive_ready(state, "p1", registry)


def _agenda_branches_serve(registry: StaticDataRegistry, key: str) -> bool:
    if key == agenda_phase.COVERT_LEGISLATION_KEY:
        return _covert_serves(registry)
    if key == agenda_phase.PREDICTIVE_INTELLIGENCE_KEY:
        return _predictive_serves(registry)
    return False


def _agenda_tally_serve(_registry: StaticDataRegistry, _key: str) -> bool:
    """``agenda_tally`` declares "most votes" reads only for PAX versions: no official entry."""
    return False


def _dmz_state() -> GameState:
    state = GameState(
        players={"p1": PlayerState(player_id="p1", color="red")},
        systems={
            "000": SystemState(
                position="000",
                system_id="18",
                planet_units={"cult": {"p1": {"infantry": 1}}},
            ),
            "001": SystemState(
                position="001",
                system_id="19",
                planet_owners={"dest": "p1"},
            ),
        },
        exploration=ExplorationState(
            player_id="p1",
            position="000",
            current=ExploreCurrent(planet="cult", deck="cultural", card_id="dmz"),
        ),
    )
    return state


def _dmz_serves(registry: StaticDataRegistry) -> bool:
    """Runs the attach resolution: the PAX branch moves the unit to another controlled planet."""
    card = registry.catalog.get(ComponentCategory.EXPLORATION, "dmz")
    if not isinstance(card, ExplorationDef):
        return False
    state = _dmz_state()
    ex = state.exploration
    assert ex is not None and ex.current is not None
    exploration._apply_attach(  # noqa: SLF001
        state, registry, ex, ex.current, card, "attach", "dest"
    )
    moved = state.systems["001"].planet_units.get("dest", {})
    # The official branch ignores the destination; only the PAX branch places a unit there.
    return not any(units for units in moved.values())


def _exploration_serve(registry: StaticDataRegistry, key: str) -> bool:
    if not key.startswith("explores:"):
        return False
    card_id = key.partition(":")[2]
    if card_id == "dmz":
        return _dmz_serves(registry)
    card = registry.catalog.get(ComponentCategory.EXPLORATION, card_id)
    if not isinstance(card, ExplorationDef):
        return False
    name = (card.name or "").lower()
    options, apply = exploration._instant_handler(registry, card)  # noqa: SLF001
    if name in exploration._INSTANT_OPTIONS:  # noqa: SLF001
        return options is exploration._INSTANT_OPTIONS[name]  # noqa: SLF001
    if name in exploration._INSTANT_APPLY:  # noqa: SLF001
        return apply is exploration._INSTANT_APPLY[name]  # noqa: SLF001
    return False


def _tech_contexts_serve(registry: StaticDataRegistry, key: str) -> bool:
    if not key.startswith("technologies:"):
        return False
    alias = key.partition(":")[2]
    official = tech_effects.TECH_CONTEXTS.get(alias)
    if official is None:
        return False
    return tech_effects._contexts_for(registry, alias) is official  # noqa: SLF001


def _gls_serve(registry: StaticDataRegistry, key: str) -> bool:
    """The real lookup: the Space Cannon panel offers the OFFICIAL GLS rule."""
    if key != f"technologies:{space_cannon.GLS}":
        return False
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="jolnar", technologies=["gls"]),
        },
    )
    return (
        space_cannon._gls_official(registry)  # noqa: SLF001 - the official rule, not the PAX one
        and space_cannon.gls_exhaust_available(state, registry, "p1")
    )


def _objectives_serve(registry: StaticDataRegistry, key: str) -> bool:
    category, _, objective_id = key.partition(":")
    if category not in (
        ComponentCategory.PUBLIC_OBJECTIVE.value,
        ComponentCategory.SECRET_OBJECTIVE.value,
    ):
        return False
    logic = objective_progress.logic_for(registry, objective_id)
    if logic is None:
        return False
    source = registry.variant_replaced.get(key)
    declared = (source, key) in objective_progress._VARIANT_OBJECTIVES  # noqa: SLF001
    derived = objective_progress.numbers_only_logic_for(registry, key) is not None
    return not declared and not derived


GATED_REGISTRIES: tuple[GatedRegistry, ...] = (
    GatedRegistry(
        "rules_hooks.hooks",
        (
            "src/core/rules_hooks.py",
            # A faction hook body asks the gate directly before serving the official clause.
            "src/core/hooks/factions/arborec.py",
            # T-0116: Indoctrination / Reclaimer pick the official or the PAX clause of their mech.
            "src/core/hooks/factions/winnu.py",
            "src/core/hooks/factions/yin.py",
        ),
        _hooks_serve,
    ),
    GatedRegistry(
        "rules_hooks.effects",
        (
            "src/core/rules_hooks.py",
            # Direct Hit records a ground force's SUSTAIN DAMAGE only for the PAX version
            # (the card's text covers "ship or ground force", T-0115).
            "src/core/battle.py",
            # T-0204: the PAX Salvage effect is the only card that needs a zero-hit Assign Hits
            # step (the official card has a different window).
            "src/core/hooks/reactions_combat.py",
        ),
        _effects_serve,
    ),
    GatedRegistry(
        "rules_hooks.inputs",
        ("src/core/rules_hooks.py",),
        _inputs_serve,
    ),
    GatedRegistry(
        "rules_hooks.abilities",
        ("src/core/rules_hooks.py",),
        _abilities_serve,
    ),
    GatedRegistry(
        "rules_hooks.declarations",
        ("src/core/rules_hooks.py",),
        _declarations_serve,
    ),
    GatedRegistry(
        "leaders.unlock",
        ("src/core/leaders.py",),
        _leader_unlocks_serve,
    ),
    GatedRegistry(
        "faction_components",
        ("src/core/faction_components.py",),
        _faction_components_serve,
    ),
    GatedRegistry(
        "cooperative.pulls",
        ("src/core/cooperative.py",),
        _cooperative_serve,
    ),
    GatedRegistry(
        "promissory_play",
        (
            "src/core/promissory_play.py",
            # Hook bodies that ask the gate before serving the official note clause.
            "src/core/hooks/factions/mentak.py",
            "src/core/hooks/factions/nekro.py",
        ),
        _promissory_serve,
    ),
    GatedRegistry(
        "relic_actions.blockers",
        ("src/core/relic_actions.py",),
        _relic_blockers_serve,
    ),
    GatedRegistry(
        "relic_actions.agent_relics",
        ("src/core/relic_actions.py",),
        _relic_agents_serve,
    ),
    GatedRegistry(
        "relics.on_lost",
        ("src/core/relics.py",),
        _relic_lost_serve,
    ),
    GatedRegistry(
        "relic_planets",
        ("src/core/relic_planets.py",),
        _relic_planets_serve,
    ),
    GatedRegistry(
        "agenda_riders",
        ("src/core/agenda_riders.py",),
        _agenda_riders_serve,
    ),
    GatedRegistry(
        "agenda_phase.branches",
        ("src/core/agenda_phase.py",),
        _agenda_branches_serve,
    ),
    GatedRegistry(
        "agenda_tally.declarations",
        ("src/core/agenda_tally.py",),
        _agenda_tally_serve,
    ),
    GatedRegistry(
        "exploration.handlers",
        ("src/core/exploration.py",),
        _exploration_serve,
    ),
    GatedRegistry(
        "tech_effects.contexts",
        ("src/core/tech_effects.py",),
        _tech_contexts_serve,
    ),
    GatedRegistry(
        "space_cannon.gls",
        ("src/core/space_cannon.py",),
        _gls_serve,
    ),
    GatedRegistry(
        "objective_progress",
        (
            "src/core/objective_progress.py",
            # Event secrets ask the same objective gate before choosing the official offer.
            "src/core/objective_events.py",
        ),
        _objectives_serve,
    ),
)

_REGISTRY_BY_NAME: Mapping[str, GatedRegistry] = {entry.name: entry for entry in GATED_REGISTRIES}

# Plot cards (T-0099) are hook effects: every plot hook declares ``covers="genericcards:<id>"``,
# so ``rules_hooks.hooks`` above gates them and there is no separate plot registry. Obsidian's
# The Blade's Orchestra fires Seethe/Extract events, but the reveal hooks that settle them are
# the gated ``covers="genericcards:..."`` hooks - no second table to enumerate.

# Built once: parametrisation needs the keys at collection time and the PAX registry does not
# bind itself (only the official content set does), so this is side-effect free.
PAX_KEYS: tuple[str, ...] = tuple(
    sorted(StaticDataRegistry(content_set=variants.PAX).variant_replaced)
)


@pytest.fixture(scope="module")
def pax() -> Iterator[StaticDataRegistry]:
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    try:
        yield registry
    finally:
        rules_hooks.bind_registry(StaticDataRegistry())


def _leaks(registry: StaticDataRegistry, key: str) -> list[str]:
    """Registries serving an official entry for ``key`` (empty under ``inherit_official``)."""
    if key in registry.variant_plan.inherit_official:
        return []  # the official version stays in play by design (R67 §67.8)
    return [entry.name for entry in GATED_REGISTRIES if entry.serves_official(registry, key)]


# --- 1. Official hooks -------------------------------------------------------------------------


@pytest.mark.parametrize("key", PAX_KEYS)
def test_no_official_hook_runs_under_a_replaced_key(
    pax: StaticDataRegistry, key: str
) -> None:
    if key in pax.variant_plan.inherit_official:
        return  # ``inherit_official`` keeps the official hook in play by design (R67 §67.8)
    for hook in _official_hooks(key):
        assert not rules_hooks.variant_active_for(hook, pax), (
            f"{key}: official hook {hook.point} ({hook.source.kind}:{hook.source.component_id})"
        )


# --- 2. Effects, inputs, abilities ----------------------------------------------------------------


@pytest.mark.parametrize("key", PAX_KEYS)
def test_effects_inputs_and_abilities_are_variant_only(
    pax: StaticDataRegistry, key: str
) -> None:
    """Returns the VARIANT registration (identity) or ``None``; official only under inherit."""
    if key in pax.variant_plan.inherit_official:
        return
    source = pax.variant_replaced[key]
    effect = rules_hooks.effect_for(key)
    if effect is not None:
        assert effect is rules_hooks._VARIANT_EFFECTS.get((source, key)), (  # noqa: SLF001
            f"{key}: effect_for did not return the PAX registration"
        )
    inputs = rules_hooks.inputs_for(key)
    if inputs is not None:
        assert inputs is rules_hooks._VARIANT_INPUTS.get((source, key)), (  # noqa: SLF001
            f"{key}: inputs_for did not return the PAX registration"
        )
    if key.startswith("technologies:"):
        alias = key.partition(":")[2]
        ability = rules_hooks.ability_for(alias)
        if ability is not None:
            fn, ability_inputs = ability
            assert fn is rules_hooks._VARIANT_ABILITIES.get((source, alias)), (  # noqa: SLF001
                f"{key}: ability_for did not return the PAX registration"
            )
            assert ability_inputs is None or ability_inputs is (
                rules_hooks._VARIANT_ABILITY_INPUTS.get((source, alias))  # noqa: SLF001
            ), f"{key}: ability inputs are not the PAX registration"


# --- 3. Side registries ---------------------------------------------------------------------------


@pytest.mark.parametrize("key", PAX_KEYS)
def test_side_registries_do_not_serve_an_official_entry(
    pax: StaticDataRegistry, key: str
) -> None:
    leaks = _leaks(pax, key)
    assert leaks == [], f"{key}: official entry reachable through {', '.join(leaks)}"


# --- 4. Objective tables --------------------------------------------------------------------------


@pytest.mark.parametrize("key", PAX_KEYS)
def test_objective_tables_are_variant_only(pax: StaticDataRegistry, key: str) -> None:
    category, _, objective_id = key.partition(":")
    if category not in (
        ComponentCategory.PUBLIC_OBJECTIVE.value,
        ComponentCategory.SECRET_OBJECTIVE.value,
    ):
        return
    if key in pax.variant_plan.inherit_official:
        return
    source = pax.variant_replaced[key]
    logic = objective_progress.logic_for(pax, objective_id)
    if logic is None:
        return  # inert: no evaluator, threshold, payment or event offer (R67 §67.8)
    declared = (source, key) in objective_progress._VARIANT_OBJECTIVES  # noqa: SLF001
    derived = objective_progress.numbers_only_logic_for(pax, key) is not None
    assert declared or derived, f"{key}: official evaluator/threshold/payment reachable"


# --- 5. Truthful status ---------------------------------------------------------------------------


def _pax_registered(registry: StaticDataRegistry, key: str) -> bool:
    """Shared predicate: does the source own a PAX registration of any kind for ``key``?

    Delegates to ``variants.pax_registered`` so the guard asks the same registries as
    ``pax_component_status`` (T-0101; before it was a second, hooks-only list here).
    """
    return variants.pax_registered(registry, key)


@pytest.mark.parametrize("key", PAX_KEYS)
def test_pax_status_is_truthful(pax: StaticDataRegistry, key: str) -> None:
    """``coded`` iff a PAX registration exists; computed independently of the status function."""
    source = pax.variant_replaced[key]
    status = variants.pax_component_status(pax, key)
    declared = (source, key) in objective_progress._VARIANT_OBJECTIVES  # noqa: SLF001
    derived = objective_progress.numbers_only_logic_for(pax, key) is not None
    registered = _pax_registered(pax, key) or declared
    if key in pax.variant_plan.inherit_official:
        assert status != variants.PAX_STATUS_CODED or registered
        return
    leaks = _leaks(pax, key)
    partial = rules_hooks.is_partial(key, pax.variant_replaced.get(key))
    if status in (variants.PAX_STATUS_CODED, variants.PAX_STATUS_PARTIAL):
        assert registered or derived, f"{key}: coded without a PAX registration"
        if status == variants.PAX_STATUS_PARTIAL:
            assert partial, f"{key}: partial without a declare_partial declaration"
        else:
            assert not partial, f"{key}: coded although declared partial"
        assert leaks == [], f"{key}: coded although official logic leaks via {leaks}"
    if (registered or derived) and not leaks and not partial:
        assert status == variants.PAX_STATUS_CODED, f"{key}: a PAX registration exists"
    if registered and not leaks and partial:
        assert status == variants.PAX_STATUS_PARTIAL, f"{key}: a partial declaration exists"


# --- The list itself ------------------------------------------------------------------------------


def _gate_imports(tree: ast.AST) -> tuple[set[str], set[str]]:
    """``(variants module aliases, gate function names)`` imported by a module."""
    modules: set[str] = set()
    functions: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.module == "src.core.variants":
                for alias in node.names:
                    if alias.name in _GATE_FUNCTIONS:
                        functions.add(alias.asname or alias.name)
            elif node.module == "src.core":
                for alias in node.names:
                    if alias.name == "variants":
                        modules.add(alias.asname or alias.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "src.core.variants":
                    modules.add(alias.asname or "variants")
    return modules, functions


def _gate_callers() -> set[str]:
    """``src/core`` modules that call the PAX gate (AST, both import styles)."""
    found: set[str] = set()
    for path in sorted(_CORE_DIR.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        modules, functions = _gate_imports(tree)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if (
                isinstance(func, ast.Attribute)
                and func.attr in _GATE_FUNCTIONS
                and isinstance(func.value, ast.Name)
                and func.value.id in modules
            ) or (isinstance(func, ast.Name) and func.id in functions):
                found.add(path.relative_to(_REPO_ROOT).as_posix())
                break
    return found


def test_every_gate_caller_is_listed() -> None:
    listed = {module for entry in GATED_REGISTRIES for module in entry.modules}
    missing = _gate_callers() - listed
    assert missing == set(), (
        "A module asks the PAX gate but is not enumerated in GATED_REGISTRIES: "
        f"{sorted(missing)}. Add its official registries to the list (T-0098)."
    )


def test_every_registry_has_a_real_probe() -> None:
    """Every entry must probe a real lookup; the declaration whitelist must name live entries."""
    names = [entry.name for entry in GATED_REGISTRIES]
    assert len(names) == len(set(names))
    for entry in GATED_REGISTRIES:
        assert entry.modules, entry.name
        assert callable(entry.serves_official), entry.name
        for module in entry.modules:
            assert (_REPO_ROOT / module).is_file(), f"{entry.name}: {module} is missing"
    for key, gate_name in _DECLARATION_GATES.items():
        assert key in PAX_KEYS, f"{key}: declaration gate for a key PAX does not replace"
        assert gate_name == DATA_ONLY or gate_name in _REGISTRY_BY_NAME, (
            f"{key}: unknown gate registry {gate_name}"
        )


# --- Known instances from the foundation tickets ------------------------------------------------


def test_pax_status_is_read_only(pax: StaticDataRegistry) -> None:
    """``pax_component_status`` never seeds the objective declaration table on read."""
    before = dict(objective_progress._VARIANT_OBJECTIVES)  # noqa: SLF001
    for key in PAX_KEYS:
        variants.pax_component_status(pax, key)
    assert dict(objective_progress._VARIANT_OBJECTIVES) == before  # noqa: SLF001


def test_covered_components_keeps_raw_unlock_keys(pax: StaticDataRegistry) -> None:
    """Finding 8: a registry-bound set keeps ``unlocks:<leader>`` and adds ``leaders:<leader>``."""
    official = StaticDataRegistry()
    rules_hooks.bind_registry(official)
    try:
        covered = rules_hooks.covered_components(official)
        assert "unlocks:muaatcommander" in covered
        assert "leaders:muaatcommander" in covered
    finally:
        rules_hooks.bind_registry(pax)


def test_official_declarations_do_not_count_for_a_replaced_key(
    pax: StaticDataRegistry,
) -> None:
    """T-0097 review: ``declare_data_driven("explores:dmz")`` / ``declare_player_option`` GLS."""
    known = ("explores:dmz",)
    for key in known:
        assert key not in rules_hooks.covered_components(pax), key
    # T-0110: the PAX Graviton Laser System has its own declaration + Space Cannon path.
    assert "technologies:gls" in rules_hooks.covered_components(pax)
    official = StaticDataRegistry()
    rules_hooks.bind_registry(official)
    try:
        for key in (*known, "technologies:gls"):
            assert key in rules_hooks.covered_components(official), key
    finally:
        rules_hooks.bind_registry(pax)


def test_a_variant_declaration_counts_only_in_pax(pax: StaticDataRegistry) -> None:
    """Public ``declare_*(variant=)``: active in PAX, absent from the official game."""
    key = "units:infantry2"  # replaced by PAX and not covered officially
    with rules_hooks.temporary_hooks():
        rules_hooks.declare_data_driven(key, variant="black_spectrum")
        assert key in rules_hooks.covered_components(pax)
        official = StaticDataRegistry()
        assert key not in rules_hooks.covered_components(official)


def test_a_passive_pax_leader_is_implemented_by_its_pax_hook(
    pax: StaticDataRegistry,
) -> None:
    """A passive leader (no ACTION, no window) is ``implemented`` through its PAX hook."""
    state = _leader_state("ghost")
    info = faction_components.form(state, pax, "p1", "leader", "ghostcommander")
    assert info["mode"] == "passive"
    assert info["implemented"] is True  # T-0118 codes the PAX commander
    official = StaticDataRegistry()
    rules_hooks.bind_registry(official)
    try:
        info = faction_components.form(state, official, "p1", "leader", "ghostcommander")
        assert info["implemented"] is True
    finally:
        rules_hooks.bind_registry(pax)


def test_a_pax_hook_marks_a_passive_component_implemented(
    pax: StaticDataRegistry,
) -> None:
    state = _leader_state("ghost")

    def permit(_state: GameState, _player: str, _ctx: Mapping[str, Any]) -> bool:
        return True

    with rules_hooks.temporary_hooks():
        rules_hooks.register(
            "test.pax_catalogue_guard.permit",
            rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, "test"),
            rules_hooks.HookKind.PERMIT,
            covers="leaders:ghostcommander",
            variant="black_spectrum",
        )(permit)
        info = faction_components.form(state, pax, "p1", "leader", "ghostcommander")
        assert info["implemented"] is True


def test_the_guard_covers_every_replaced_key(pax: StaticDataRegistry) -> None:
    """Sanity: the parametrisation is the live ``variant_replaced`` of a PAX game."""
    assert set(PAX_KEYS) == set(pax.variant_replaced)
    assert len(PAX_KEYS) > 200


def _leader_state(faction: str) -> GameState:
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players={"p1": PlayerState(player_id="p1", color="red", faction=faction)},
    )


def test_no_replaced_key_leaks_anywhere(pax: StaticDataRegistry) -> None:
    """One assertion for the whole catalogue; the parametrised tests name each offending key."""
    leaks = [
        (key, found)
        for key in sorted(pax.variant_replaced)
        if (found := _leaks(pax, key))
    ]
    assert leaks == []
