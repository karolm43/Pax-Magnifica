"""Guard: hardcoded component-id tables stay pinned to the catalog and cannot grow unlisted.

Every table in ``TABLES`` is checked against both content sets (official and PAX):
- name-pinned tables must contain every catalog copy of the named component (a missing copy fails),
  hold no stray id of another component, and their name must match at least one catalog component;
- every table id must exist in at least one content set's catalog (a dangling id fails);
- fixed id sets spanning several components are listed by name with a one-line reason.

The Veto registration ids are inline in ``core.hooks.reactions_agenda``; the guard AST-extracts
the ``for _veto in (...)`` tuple and the ``declare_reaction(...)`` positional args and compares
both to the expected set.

The AST ratchet scans ``src/core/**/*.py`` module-level tuple/list/set/frozenset constants
(direct literals or ``set(...)``/``tuple(...)``/``list(...)``/``frozenset(...)`` calls) of
catalog ids and fails when a new constant is not listed in ``TABLES``. Known blind spots:
dict literals, starred elements, concatenated/computed expressions and ``for`` loop iterables.
"""

from __future__ import annotations

import ast
import importlib
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from src.audit.locality import collect_sources
from src.core.components import ComponentBase, ComponentCategory
from src.core.registry import StaticDataRegistry

REPO = Path(__file__).resolve().parents[1]
CORE_DIR = REPO / "src" / "core"
COPY_SUFFIX_RE = re.compile(r"\s*\(\d+\)$")
CONTAINER_CALLS = frozenset({"set", "tuple", "list", "frozenset"})
VETO_KEY = "src.core.hooks.reactions_agenda:veto"
VETO_SOURCE = "hooks/reactions_agenda.py"


@dataclass(frozen=True)
class CopyPin:
    """Every catalog copy of ``name`` in ``category`` must be in the table."""

    category: ComponentCategory
    name: str
    expected: frozenset[str] | None = None
    reason: str = ""


TABLES: dict[str, CopyPin | str] = {
    # Reaction / action cards that exist in several identical copies.
    "src.core.card_hold.SABOTAGE_IDS": CopyPin(ComponentCategory.ACTION_CARD, "Sabotage"),
    "src.core.reaction_cards._NOT_REWINDABLE": CopyPin(ComponentCategory.ACTION_CARD, "Sabotage"),
    "src.core.hooks.reactions_invasion._MJETS": CopyPin(
        ComponentCategory.ACTION_CARD, "Maneuvering Jets"
    ),
    "src.core.hooks.reactions_combat._MORALE_BOOST": CopyPin(
        ComponentCategory.ACTION_CARD, "Morale Boost"
    ),
    "src.core.hooks.reactions_combat._SKILLED_RETREAT": CopyPin(
        ComponentCategory.ACTION_CARD, "Skilled Retreat"
    ),
    "src.core.hooks.reactions_combat._SHIELDS_HOLDING": CopyPin(
        ComponentCategory.ACTION_CARD, "Shields Holding"
    ),
    "src.core.hooks.reactions_combat.DIRECT_HIT": CopyPin(
        ComponentCategory.ACTION_CARD, "Direct Hit"
    ),
    "src.core.hooks.reactions_tactical._FLANK_SPEED": CopyPin(
        ComponentCategory.ACTION_CARD, "Flank Speed"
    ),
    "src.core.hooks.reactions_tactical._WAR_MACHINE": CopyPin(
        ComponentCategory.ACTION_CARD, "War Machine"
    ),
    "src.core.hooks.reactions_agenda._DIPLOMATIC_PRESSURE": CopyPin(
        ComponentCategory.ACTION_CARD, "Diplomatic Pressure"
    ),
    "src.core.hooks.action_card_inputs_board._PIRATE_CONTRACTS": CopyPin(
        ComponentCategory.ACTION_CARD, "Pirate Contract"
    ),
    "src.core.hooks.action_card_inputs_board._STRATEGIZE_CARDS": CopyPin(
        ComponentCategory.ACTION_CARD, "Strategize"
    ),
    "src.core.hooks.action_cards_board._PIRATE_CONTRACTS": CopyPin(
        ComponentCategory.ACTION_CARD, "Pirate Contract"
    ),
    "src.core.hooks.action_cards_board._STRATEGIZE_CARDS": CopyPin(
        ComponentCategory.ACTION_CARD, "Strategize"
    ),
    "src.core.hooks.agendas_pax_4._EMERGENCIES": CopyPin(
        ComponentCategory.AGENDA, "Emergency Session"
    ),
    "src.core.hooks.frontier_cards.ENIGMATIC_DEVICE_IDS": CopyPin(
        ComponentCategory.EXPLORATION, "Enigmatic Device"
    ),
    # Fixed id sets spanning several components (kept literal; dangling check only).
    "src.core.agenda_phase._TECH_GROUPS": (
        "technology groups / exploration attachment traits; no single card name"
    ),
    "src.core.card_amounts.TEXT_AMOUNT_OBJECTIVES": (
        "official spend/control objectives whose amount is a number in the card text"
    ),
    "src.core.card_amounts.MIXED_OBJECTIVES": (
        "official objectives whose text lists the amount three times"
    ),
    "src.core.exploration._ION_STORM_ATTACHMENTS": (
        "Ion Storm token attachments (tokens category has no component name)"
    ),
    "src.core.hooks.explores._CORE_EXPLORES": (
        "exploration cards handled by the core exploration modules (mixed categories)"
    ),
    "src.core.hooks.factions.keleres.RIDERS": "Keleres rider promissory notes; no single card name",
    "src.core.law_tokens.TOKEN_LAWS": "laws whose 'For' outcome places control tokens",
    "src.core.objective_events.EVENT_OBJECTIVES": (
        "objectives scored by an event in the Action or Agenda phase"
    ),
    "src.core.objective_payment._TRADE_GOODS": "objectives paid with trade goods",
    "src.core.objective_payment._TOKENS": "objectives paid with control tokens",
    "src.core.objective_payment._RESOURCES": "objectives paid with resources",
    "src.core.objective_payment._INFLUENCE": "objectives paid with influence",
    "src.core.objective_progress.SPEND_OBJECTIVES": (
        "objectives that spend tokens or resources when scored"
    ),
}

# Tables written inline at module level (no module constant to import in ``TABLES``).
INLINE_TABLES: dict[str, CopyPin] = {
    VETO_KEY: CopyPin(
        ComponentCategory.ACTION_CARD,
        "Veto",
        frozenset({"veto", "veto3", "veto4"}),
        "inline registration spellings for the Veto reaction (no module constant)",
    ),
}


@cache
def _core_sources() -> dict[str, str]:
    return collect_sources(CORE_DIR, ["**/*.py"])


def _base_name(name: str | None) -> str:
    """Component name without a PAX copy suffix such as ``Direct Hit (1)``."""
    return COPY_SUFFIX_RE.sub("", name or "")


def _load_table(key: str) -> frozenset[str]:
    module_name, _, attr = key.rpartition(".")
    value: object = getattr(importlib.import_module(module_name), attr)
    if not isinstance(value, (tuple, list, set, frozenset)) or not all(
        isinstance(item, str) for item in value
    ):
        raise TypeError(f"{key} is not a table of string ids")
    return frozenset(item for item in value if isinstance(item, str))


def _named_ids_in(pin: CopyPin, components: Mapping[str, ComponentBase]) -> frozenset[str]:
    return frozenset(
        component_id
        for component_id, component in components.items()
        if _base_name(component.name) == pin.name
    )


def _named_copy_ids(
    pin: CopyPin, registries: tuple[StaticDataRegistry, ...]
) -> frozenset[str]:
    return frozenset(
        component_id
        for registry in registries
        for component_id in _named_ids_in(pin, registry.catalog.all(pin.category))
    )


def _catalog_ids(registries: tuple[StaticDataRegistry, ...]) -> frozenset[str]:
    return frozenset(
        component_id
        for registry in registries
        for category in ComponentCategory
        for component_id in registry.catalog.all(category)
    )


def _string_elements(node: ast.expr) -> tuple[str, ...] | None:
    elements: list[ast.expr]
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        elements = node.elts
    elif isinstance(node, ast.Call):
        if not (
            isinstance(node.func, ast.Name)
            and node.func.id in CONTAINER_CALLS
            and len(node.args) == 1
            and not node.keywords
        ):
            return None
        argument = node.args[0]
        if not isinstance(argument, (ast.Tuple, ast.List, ast.Set)):
            return None
        elements = argument.elts
    else:
        return None
    if len(elements) < 2:
        return None
    values: list[str] = []
    for element in elements:
        if not isinstance(element, ast.Constant) or not isinstance(element.value, str):
            return None
        values.append(element.value)
    return tuple(values)


def _module_statements(statements: list[ast.stmt]) -> Iterator[ast.stmt]:
    blocks: tuple[type[ast.stmt], ...] = (
        ast.If,
        ast.For,
        ast.AsyncFor,
        ast.While,
        ast.With,
        ast.AsyncWith,
        ast.Try,
        ast.TryStar,
    )
    for node in statements:
        yield node
        if isinstance(node, blocks):
            for child in ast.iter_child_nodes(node):
                if isinstance(child, ast.stmt):
                    yield from _module_statements([child])
            if isinstance(node, (ast.Try, ast.TryStar)):
                for handler in node.handlers:
                    yield from _module_statements(handler.body)


def _module_assignments(tree: ast.Module) -> Iterator[tuple[str, tuple[str, ...]]]:
    for node in _module_statements(tree.body):
        if isinstance(node, ast.Assign):
            values = _string_elements(node.value)
            if values is not None:
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        yield target.id, values
        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name) and node.value is not None:
                values = _string_elements(node.value)
                if values is not None:
                    yield node.target.id, values


def _veto_registration_ids(source: str) -> tuple[frozenset[str], frozenset[str]]:
    tree = ast.parse(source, filename="reactions_agenda.py")
    loop_ids: set[str] = set()
    declare_ids: set[str] = set()
    for statement in _module_statements(tree.body):
        if (
            isinstance(statement, ast.For)
            and isinstance(statement.target, ast.Name)
            and statement.target.id == "_veto"
        ):
            values = _string_elements(statement.iter)
            if values is not None:
                loop_ids.update(values)
            continue
        expression = statement.value if isinstance(statement, ast.Expr) else None
        if (
            isinstance(expression, ast.Call)
            and isinstance(expression.func, ast.Name)
            and expression.func.id == "declare_reaction"
            and len(expression.args) >= 2
            and all(
                isinstance(arg, ast.Constant) and isinstance(arg.value, str)
                for arg in expression.args
            )
        ):
            declare_ids.update(
                arg.value
                for arg in expression.args
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
            )
    return frozenset(loop_ids), frozenset(declare_ids)


def _veto_spelling_errors(source: str, expected: frozenset[str]) -> list[str]:
    loop_ids, declare_ids = _veto_registration_ids(source)
    errors: list[str] = []
    for label, ids in (("for _veto tuple", loop_ids), ("declare_reaction args", declare_ids)):
        if ids != expected:
            errors.append(
                f"{label}: missing {sorted(expected - ids)}, extra {sorted(ids - expected)}"
            )
    return errors


def _veto_ids() -> frozenset[str]:
    loop_ids, declare_ids = _veto_registration_ids(_core_sources()[VETO_SOURCE])
    return loop_ids | declare_ids


def _ratchet_violations(source: str, module: str, catalog_ids: frozenset[str]) -> list[str]:
    tree = ast.parse(source, filename=module)
    violations: list[str] = []
    for name, values in _module_assignments(tree):
        if all(value in catalog_ids for value in values):
            key = f"{module}.{name}"
            if key not in TABLES:
                violations.append(key)
    return violations


def test_copy_tables_contain_every_catalog_copy(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    entries: list[tuple[str, CopyPin, frozenset[str]]] = [
        (key, spec, _load_table(key))
        for key, spec in TABLES.items()
        if isinstance(spec, CopyPin)
    ]
    for key, pin in INLINE_TABLES.items():
        assert key == VETO_KEY, f"no production extraction for inline table {key}"
        entries.append((key, pin, _veto_ids()))
    registries = (registry, pax_registry)

    for content_set, reg in zip(("official", "pax-1.1"), registries, strict=True):
        for key, pin, table_ids in entries:
            named = _named_ids_in(pin, reg.catalog.all(pin.category))
            missing = sorted(named - table_ids)
            assert not missing, (
                f"{key} misses {content_set} copies of {pin.name!r}: {missing}"
            )
            if pin.expected is not None:
                assert table_ids == pin.expected, (
                    f"{key} drifted from expected set: "
                    f"missing {sorted(pin.expected - table_ids)}, "
                    f"extra {sorted(table_ids - pin.expected)}"
                )
                assert pin.reason, f"{key} needs a one-line reason for its expected set"

    for key, pin, table_ids in entries:
        union_named = _named_copy_ids(pin, registries)
        assert union_named, (
            f"{key}: name {pin.name!r} matches no {pin.category.value} component"
        )
        stray = sorted(table_ids - union_named)
        assert not stray, (
            f"{key} holds ids that are not {pin.name!r} copies: {stray}"
        )


def test_veto_registration_matches_expected_set() -> None:
    pin = INLINE_TABLES[VETO_KEY]
    assert pin.expected is not None
    errors = _veto_spelling_errors(_core_sources()[VETO_SOURCE], pin.expected)
    assert not errors, "; ".join(errors)


def test_no_dangling_table_ids(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    catalog_ids = _catalog_ids((registry, pax_registry))
    dangling: list[str] = []
    for key in TABLES:
        missing = sorted(_load_table(key) - catalog_ids)
        if missing:
            dangling.append(f"{key}: {missing}")
    for key in INLINE_TABLES:
        assert key == VETO_KEY, f"no production extraction for inline table {key}"
        missing = sorted(_veto_ids() - catalog_ids)
        if missing:
            dangling.append(f"{key}: {missing}")
    assert not dangling, "table ids absent from every content set: " + "; ".join(dangling)


def test_ast_ratchet_lists_every_core_id_table(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    catalog_ids = _catalog_ids((registry, pax_registry))
    violations: list[str] = []
    for relative_path, source in sorted(_core_sources().items()):
        module = "src.core." + relative_path.removesuffix(".py").replace("/", ".")
        violations.extend(_ratchet_violations(source, module, catalog_ids))
    assert not violations, "unlisted component-id tables in src/core: " + ", ".join(violations)


def test_fake_fifth_sabotage_copy_fails_subset_check(
    registry: StaticDataRegistry,
) -> None:
    pin = TABLES["src.core.card_hold.SABOTAGE_IDS"]
    assert isinstance(pin, CopyPin)
    table_ids = _load_table("src.core.card_hold.SABOTAGE_IDS")
    components = dict(registry.catalog.all(ComponentCategory.ACTION_CARD))
    components["sabo5"] = components["sabo1"]
    assert sorted(_named_ids_in(pin, components) - table_ids) == ["sabo5"]


def test_mutated_veto_spelling_fails_check() -> None:
    pin = INLINE_TABLES[VETO_KEY]
    assert pin.expected is not None
    source = _core_sources()[VETO_SOURCE]
    mutated = source.replace('"veto4"', '"veto5"')
    assert mutated != source
    errors = _veto_spelling_errors(mutated, pin.expected)
    assert len(errors) == 2, errors


def test_new_id_tuple_in_scratch_module_fails_ratchet(
    registry: StaticDataRegistry,
    pax_registry: StaticDataRegistry,
    tmp_path: Path,
) -> None:
    catalog_ids = _catalog_ids((registry, pax_registry))
    scratch = tmp_path / "scratch_module.py"
    scratch.write_text('NEW_TABLE = ("sabo1", "sabo2")\n', encoding="utf-8")
    source = scratch.read_text(encoding="utf-8")
    assert _ratchet_violations(source, "scratch_module", catalog_ids) == [
        "scratch_module.NEW_TABLE"
    ]


def test_set_call_table_in_scratch_module_fails_ratchet(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    catalog_ids = _catalog_ids((registry, pax_registry))
    source = 'SET_TABLE = set(("sabo1", "sabo2"))\n'
    assert _ratchet_violations(source, "scratch_module", catalog_ids) == [
        "scratch_module.SET_TABLE"
    ]
