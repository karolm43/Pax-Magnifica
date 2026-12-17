"""Static literal guard for replaced PAX ids (T-0107, R67 §67.8 point 7 + "Interim state").

A component the PAX manifest replaces in place keeps its official id, so a bare string literal
equal to that id looks like any other word. This guard does not guess intent: it enumerates how
``src/core``, ``src/engine`` and ``src/api`` USE every replaced id and tags each occurrence with
one class.

An occurrence is keyed by ``(file, scope, id)`` and counted. ``scope`` is the enclosing function
qualname, or ``<module>`` for a module-level literal / constant. A module constant that holds a
replaced id (``PROMISE = "pop"``) counts once at ``<module>`` and once for every ``Name`` load in
the module, so moving a read into another function or adding a second unguarded read fails.

Classes:

- ``gated`` - the scope (or a same-module helper it calls) asks the PAX gate
  (``variants.official_active`` / ``entry_active`` / ``active_entries`` /
  ``rules_hooks.variant_active``) for that component's key. The test verifies this with the AST:
  renaming a gated scope, dropping the id from it or deleting the gate call fails.
- ``ownership`` - "the player owns or holds component X"; the id stays in PAX, so it is not a
  behaviour read (the ownership exemption of the 2026-12-05 audit).
- ``display`` - lookup, label or vocabulary: a command-token pool, a card-type label, a
  base-rule attachment id, or a word that merely collides with a component id ("tactical",
  "secret", "st").
- ``combo-stage`` - an official card reads a replaced card whose PAX text keeps the clause; the
  cross-card combination is its own card-stage ticket, not a change to this gate.
- ``registration`` - the literal keys an official hook/effect/table; ``rules_hooks``,
  ``promissory_play`` and the side registries gate that registration, so the literal is not a
  second check.

DMZ attachment reads (``planet_stats.is_demilitarized``,
``strategy_cards.common.structure_problem``, ``hooks/action_cards_board._is_demilitarized``) are
``display``, NOT "state only a gated card can create": a PAX game still attaches ``dmz``.
``tests/test_pax_gate_exploration_tech.py`` pins that on purpose -
``test_pax_dmz_does_not_run_the_official_branch`` asserts
``planet_attachments == {..., ["dmz"]}`` and ``test_pax_dmz_still_blocks_placement`` asserts the
attachment still stops placement - so the reads are live by design (reported in T-0107).
``exploration._apply_attach`` / ``resolve`` are ``display`` for the same reason: the literal is
the attachment id; the official branch after it is gated dynamically by ``_official_card`` and
cannot be proven by a static key check.

Known blind spot: a literal that is a full component key (``"action_cards:tactical"``) is not
equal to a bare id, and a suffix check (``template.endswith("sftt")``, winnu.py:646) is not a
literal equality. Both already go through the normal registries and are class C combos, not new
id checks.

T-0107 fixed the three class A leaks (Pillage / Promise of Protection, Technological Singularity /
Antivirus, Mitosis / Letani Behemoth); they appear below as ``gated``.
"""

from __future__ import annotations

import ast
from collections import Counter
from pathlib import Path
from typing import Literal

import pytest

from src.core import variants
from src.core.registry import StaticDataRegistry

ClassName = Literal["gated", "ownership", "display", "combo-stage", "registration"]
CLASSES = frozenset({"gated", "ownership", "display", "combo-stage", "registration"})
_GATE_NAMES = frozenset(
    {"official_active", "entry_active", "active_entries", "variant_active", "variant_active_for"}
)
_SOURCE_DIRS = ("src/core", "src/engine", "src/api")
_REPO_ROOT = Path(__file__).resolve().parent.parent
MODULE = "<module>"


def _replaced_ids(registry: StaticDataRegistry) -> frozenset[str]:
    """The id part of every ``variant_replaced`` key (``"technologies:amd"`` -> ``"amd"``)."""
    return frozenset(key.partition(":")[2] for key in registry.variant_replaced)


# Side-effect free: the registry only overlays a content set, it binds no hooks (T-0098 does the
# same). The constant is the live PAX catalogue, so a new replacement re-runs this guard.
PAX_REPLACED_IDS: frozenset[str] = _replaced_ids(StaticDataRegistry(content_set=variants.PAX))
PATHS: tuple[Path, ...] = tuple(
    path for sub in _SOURCE_DIRS for path in sorted((_REPO_ROOT / sub).rglob("*.py"))
)
TREES: dict[str, ast.Module] = {
    path.relative_to(_REPO_ROOT).as_posix(): ast.parse(path.read_text(encoding="utf-8-sig"))
    for path in PATHS
}


def _module_constants(tree: ast.Module) -> dict[str, ast.expr]:
    """Module-level ``NAME = <expr>`` bindings (for key resolution, not only string literals)."""
    found: dict[str, ast.expr] = {}
    for node in tree.body:
        targets: list[ast.expr] = []
        value: ast.expr | None = None
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign):
            targets, value = [node.target], node.value
        if value is None or len(targets) != 1 or not isinstance(targets[0], ast.Name):
            continue
        found[targets[0].id] = value
    return found


CONSTANTS: dict[str, dict[str, ast.expr]] = {
    rel: _module_constants(tree) for rel, tree in TREES.items()
}


def _functions(tree: ast.Module) -> dict[str, ast.AST]:
    """Every function by dotted qualname (nested functions included)."""
    found: dict[str, ast.AST] = {}

    def walk(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = f"{prefix}.{child.name}" if prefix else child.name
                found[name] = child
                walk(child, name)
            else:
                walk(child, prefix)

    walk(tree, "")
    return found


FUNCTIONS: dict[str, dict[str, ast.AST]] = {
    rel: _functions(tree) for rel, tree in TREES.items()
}


class _Walker(ast.NodeVisitor):
    """Counts literal occurrences and Name loads of module constants holding a replaced id."""

    def __init__(self, ids: frozenset[str], constants: dict[str, str]) -> None:
        self._ids = ids
        self._constants = constants
        self._scope: list[str] = []
        self.found: Counter[tuple[str, str]] = Counter()

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, ast.Load) and node.id in self._constants:
            self.found[(".".join(self._scope) or MODULE, self._constants[node.id])] += 1
        self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, str) and node.value in self._ids:
            self.found[(".".join(self._scope) or MODULE, node.value)] += 1
        self.generic_visit(node)

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        # Decorators and defaults belong to the decorated function: a ``covers=...{PROMISE}``
        # registration is a registration in that function, not a module-level use.
        self._scope.append(node.name)
        for deco in node.decorator_list:
            self.visit(deco)
        for default in [*node.args.defaults, *node.args.kw_defaults]:
            if default is not None:
                self.visit(default)
        for stmt in node.body:
            self.visit(stmt)
        self._scope.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_function(node)


def _occurrences() -> dict[tuple[str, str, str], int]:
    found: dict[tuple[str, str, str], int] = {}
    for rel, tree in TREES.items():
        constants = {
            name: expr.value
            for name, expr in CONSTANTS[rel].items()
            if isinstance(expr, ast.Constant)
            and isinstance(expr.value, str)
            and expr.value in PAX_REPLACED_IDS
        }
        walker = _Walker(PAX_REPLACED_IDS, constants)
        walker.visit(tree)
        for (scope, cid), count in walker.found.items():
            found[(rel, scope, cid)] = count
    return found


OCCURRENCES = _occurrences()


def _call_name(func: ast.expr) -> str | None:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _mentions(node: ast.AST, literal: str, constants: dict[str, ast.expr],
              seen: frozenset[str] = frozenset()) -> bool:
    """Does ``node`` statically name the component key of ``literal`` (``"<category>:<id>"``)?"""
    if isinstance(node, ast.Constant):
        return isinstance(node.value, str) and (
            node.value == literal or node.value.endswith(":" + literal)
        )
    if isinstance(node, ast.JoinedStr):
        for part in node.values:
            if isinstance(part, ast.Constant):
                if isinstance(part.value, str) and (
                    part.value == literal or part.value.endswith(":" + literal)
                ):
                    return True
            elif isinstance(part, ast.FormattedValue) and _mentions(
                part.value, literal, constants, seen
            ):
                return True
        return False
    if isinstance(node, ast.Name):
        expression = constants.get(node.id)
        if expression is not None and node.id not in seen:
            return _mentions(expression, literal, constants, seen | {node.id})
        return False
    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Attribute) and node.func.attr == "effect_key" and node.args:
            return _mentions(node.args[0], literal, constants, seen)
        return any(
            _mentions(arg, literal, constants, seen)
            for arg in [*node.args, *(keyword.value for keyword in node.keywords)]
        )
    return any(_mentions(child, literal, constants, seen) for child in ast.iter_child_nodes(node))


def _has_gate_call(node: ast.AST, literal: str, constants: dict[str, ast.expr]) -> bool:
    return any(
        isinstance(call, ast.Call)
        and _call_name(call.func) in _GATE_NAMES
        and any(
            _mentions(arg, literal, constants)
            for arg in [*call.args, *(keyword.value for keyword in call.keywords)]
        )
        for call in ast.walk(node)
    )


def _called_helpers(node: ast.AST) -> set[str]:
    return {
        name
        for call in ast.walk(node)
        if isinstance(call, ast.Call)
        for name in (_call_name(call.func),)
        if name is not None
    }


def _gated_by_ast(file: str, scope: str, literal: str) -> bool:
    """Does the scope (or a same-module helper it calls) gate this component's key?"""
    functions = FUNCTIONS[file]
    constants = CONSTANTS[file]
    queue: list[ast.AST] = [functions[scope]] if scope != MODULE else [TREES[file]]
    seen: set[str] = set()
    while queue:
        node = queue.pop()
        if _has_gate_call(node, literal, constants):
            return True
        for helper in _called_helpers(node) & functions.keys():
            if helper not in seen:
                seen.add(helper)
                queue.append(functions[helper])
    return False


# Every occurrence, by file, scope and id: class + expected count. Regenerate by classifying what
# the scan finds; never edit an entry to silence a real leak - gate the code, then tag it.
_ALLOWED: dict[str, dict[str, dict[str, tuple[ClassName, int]]]] = {
    "src/api/bot_http.py": {
        "<module>": {
            "secret": ("display", 1),
            "tactical": ("display", 1),
        },
    },
    "src/api/web_agenda.py": {
        "build_agenda_payload": {
            "covert": ("display", 1),
        },
    },
    "src/api/web_players.py": {
        "_galvanize_supply": {
            "galvanize": ("display", 1),
        },
    },
    "src/api/web_points.py": {
        "<module>": {
            "emphidia": ("display", 1),
            "shard": ("display", 1),
            "thesilverflame": ("display", 1),
        },
        "_other_chances": {
            "emphidia": ("display", 1),
            "thesilverflame": ("display", 1),
        },
    },
    "src/core/activity.py": {
        "<module>": {
            "tactical": ("display", 1),
        },
        "_parse_tactical": {
            "tactical": ("display", 10),
        },
    },
    "src/core/actor.py": {
        "_setup_waits": {
            "secret": ("display", 1),
        },
    },
    "src/core/agenda_phase.py": {
        "<module>": {
            "covert": ("gated", 2),
            "pi": ("gated", 2),
        },
        "_open_top_agenda": {
            "covert": ("gated", 1),
        },
        "_resolve": {
            "covert": ("display", 1),
            "pi": ("ownership", 3),
        },
        "cast_vote": {
            "pi": ("ownership", 2),
        },
        "predictive_ready": {
            "pi": ("gated", 2),
        },
    },
    "src/core/card_amounts.py": {
        "<module>": {
            "amass_wealth": ("registration", 2),
            "ancient_monuments": ("registration", 1),
            "centralize_trade": ("registration", 1),
            "ers": ("registration", 1),
            "galvanize": ("registration", 1),
            "golden_age": ("registration", 1),
            "lead": ("registration", 1),
            "manipulate_law": ("registration", 1),
            "monument": ("registration", 1),
            "sway_council": ("registration", 1),
            "trade_routes": ("registration", 1),
            "vast_reserves": ("registration", 2),
        },
        "ers_trade_goods": {
            "ers": ("registration", 1),
        },
    },
    "src/core/chronicle.py": {
        "<module>": {
            "mr": ("display", 1),
        },
        "_ordinal": {
            "st": ("display", 1),
        },
    },
    "src/core/chronicle_log.py": {
        "<module>": {
            "mr": ("display", 1),
        },
    },
    "src/core/command_tokens.py": {
        "<module>": {
            "tactical": ("display", 3),
        },
        "return_board_token_to_pool": {
            "tactical": ("display", 1),
        },
        "strategy_token_input": {
            "emelpar": ("combo-stage", 1),
        },
    },
    "src/core/expedition_state.py": {
        "<module>": {
            "secret": ("display", 1),
        },
    },
    "src/core/expeditions.py": {
        "_pay": {
            "secret": ("display", 1),
        },
    },
    "src/core/exploration.py": {
        "<module>": {
            "tactical": ("display", 1),
        },
        "_apply_attach": {
            "dmz": ("display", 1),
        },
        "options_for": {
            "dmz": ("display", 1),
        },
        "resolve": {
            "dmz": ("display", 1),
        },
    },
    "src/core/exploration_frontier.py": {
        "<module>": {
            "tactical": ("display", 1),
        },
    },
    "src/core/faction_support.py": {
        "<module>": {
            "obsidian": ("display", 1),
        },
    },
    "src/core/game_events.py": {
        "<module>": {
            "secret": ("display", 1),
        },
    },
    "src/core/hooks/action_card_inputs_board.py": {
        # T-0651: PAX Overrule inputs look up the card's own open window by its id.
        "overrule_pax_inputs": {
            "overrule": ("registration", 1),
        },
    },
    "src/core/hooks/action_cards_board.py": {
        "<module>": {
            "dmz": ("display", 1),
            # T-0651: the PAX Overrule reaction registration.
            "overrule": ("registration", 1),
        },
        "_is_demilitarized": {
            "dmz": ("display", 1),
        },
    },
    "src/core/hooks/action_cards_other.py": {
        "insubordination": {
            "tactical": ("display", 1),
        },
    },
    "src/core/hooks/agendas_directives.py": {
        "<module>": {
            "artifact": ("display", 1),  # _ARTIFACT_CARD: the id whose card text is read
            "covert": ("registration", 1),
            "secret": ("registration", 1),
            "tactical": ("display", 1),
            "warrant": ("registration", 1),
        },
        "_abolishment": {
            "abolishment": ("registration", 1),
        },
        "_antiquities": {
            "minister_antiquities": ("registration", 1),
        },
        "_archived_secret": {
            "secret": ("registration", 2),
        },
        "_arms_against": {
            "arms_reduction": ("registration", 2),
        },
        "_arms_against_apply": {
            "arms_reduction": ("registration", 3),
        },
        "_arms_for": {
            "arms_reduction": ("registration", 1),
        },
        "_articles_against": {
            "articles_war": ("registration", 1),
        },
        "_artifact": {
            "artifact": ("registration", 1),
        },
        "artifact_hit_threshold": {
            "artifact": ("display", 1),  # the card whose text states the die threshold
        },
        "artifact_outcome": {
            "artifact": ("display", 1),  # the scheduled research effect
        },
        "_artifact_disaster_run": {
            "artifact": ("display", 1),  # the scheduled losses effect
        },
        "_artifact_losses": {
            "artifact": ("registration", 4),
        },
        "_artifact_research": {
            "artifact": ("registration", 4),
        },
        "_censure": {
            "censure": ("registration", 1),
        },
        "_clandestine_against": {
            "cladenstine": ("registration", 1),
        },
        "_clandestine_for": {
            "cladenstine": ("registration", 1),
        },
        "_classified": {
            "classified": ("registration", 1),
        },
        "_constitution": {
            "constitution": ("registration", 2),
        },
        "_constitution_apply": {
            "constitution": ("registration", 3),
        },
        "_conventions_against": {
            "conventions": ("registration", 1),
        },
        "_crisis": {
            "crisis": ("registration", 2),
        },
        "_defense_against": {
            "defense_act": ("registration", 1),
        },
        "_disarmament": {
            "disarmament": ("registration", 1),
        },
        "_equality": {
            "economic_equality": ("registration", 1),
        },
        "_execution": {
            "execution": ("registration", 1),
        },
        "_grant": {
            "grant_reallocation": ("registration", 1),
        },
        "_incentive": {
            "incentive": ("registration", 1),
        },
        "_miscount": {
            "miscount": ("registration", 1),
        },
        "_mutiny": {
            "mutiny": ("registration", 1),
        },
        "_nexus_against": {
            "nexus": ("registration", 1),
        },
        "_plowshares": {
            "plowshares": ("registration", 1),
        },
        "_rearm_against": {
            "rearmament": ("registration", 1),
        },
        "_rearm_for": {
            "rearmament": ("registration", 1),
        },
        "_recon_against": {
            "wormhole_recon": ("registration", 1),
        },
        "_redistribution": {
            "redistribution": ("registration", 1),
        },
        "_redistribution_run": {
            "redistribution": ("registration", 1),
        },
        "_redistribution_infantry": {
            "redistribution": ("registration", 3),
        },
        "_redistribution_place": {
            "redistribution": ("registration", 5),
        },
        "_regulations": {
            "regulations": ("registration", 1),
        },
        "_rep_against": {
            "rep_govt": ("registration", 2),
        },
        "_rep_against_apply": {
            "rep_govt": ("registration", 3),
        },
        "_revolution_against": {
            "revolution": ("registration", 2),
        },
        "_revolution_apply": {
            "revolution": ("registration", 3),
        },
        "_sanctions_against": {
            "sanctions": ("registration", 1),
        },
        "_schematics_against": {
            "schematics": ("registration", 1),
        },
        "_seed": {
            "seed_empire": ("registration", 1),
        },
        "_shared_against": {
            "shared_research": ("registration", 1),
        },
        "_standardization": {
            "standardization": ("registration", 1),
        },
        "_travel_ban_against": {
            "travel_ban": ("registration", 1),
        },
        "_unconventional": {
            "unconventional": ("registration", 1),
        },
        "_warrant": {
            "warrant": ("registration", 2),
        },
        "_wr_against": {
            "wormhole_research": ("registration", 1),
        },
        "_wr_destroy": {
            "wormhole_research": ("registration", 1),
        },
        "_wr_research": {
            "wormhole_research": ("registration", 1),
        },
    },
    "src/core/hooks/agendas_laws.py": {
        "<module>": {
            "minister_war": ("registration", 2),
        },
        "_arbiter": {
            "arbiter": ("registration", 3),
        },
        "_arbiter_ready": {
            "arbiter": ("registration", 1),
        },
        "_articles": {
            "articles_war": ("registration", 1),
        },
        "_censure_ban": {
            "censure": ("registration", 3),
        },
        "_censure_lost": {
            "censure": ("registration", 3),
        },
        "_checks": {
            "checks": ("registration", 3),
        },
        "_checks_against": {
            "checks": ("registration", 4),
        },
        "_checks_limit": {
            "checks": ("registration", 2),
        },
        "_checks_over": {
            "checks": ("registration", 3),
        },
        "_checks_ready": {
            "checks": ("registration", 3),
        },
        "_classified_discarded": {
            "classified": ("registration", 3),
        },
        "_commerce": {
            "minister_commerce": ("registration", 3),
        },
        "_committee": {
            "committee": ("registration", 4),
        },
        "_committee_ready": {
            "committee": ("registration", 1),
        },
        "_conscription": {
            "conscription": ("registration", 3),
        },
        "_conventions": {
            "conventions": ("registration", 3),
        },
        "_defense_act": {
            "defense_act": ("registration", 3),
        },
        "_defense_act_discarded": {
            "defense_act": ("registration", 3),
        },
        "_exploration": {
            "minister_exploration": ("registration", 3),
        },
        "_industry": {
            "minister_industry": ("registration", 4),
        },
        "_minister_war": {
            "minister_war": ("registration", 2),
        },
        "_nexus": {
            "nexus": ("registration", 3),
        },
        "_peace": {
            "minister_peace": ("registration", 3),
        },
        "_peace_ready": {
            "minister_peace": ("registration", 1),
        },
        "_policy": {
            "minister_policy": ("registration", 3),
        },
        "_prophecy": {
            "prophecy": ("registration", 3),
        },
        "_prophecy_discard": {
            "prophecy": ("registration", 4),
        },
        "_recon": {
            "wormhole_recon": ("registration", 3),
        },
        "_regulations": {
            "regulations": ("registration", 3),
        },
        "_rep_govt": {
            "rep_govt": ("registration", 3),
        },
        "_revolution": {
            "revolution": ("registration", 3),
        },
        "_sanctions": {
            "sanctions": ("registration", 3),
        },
        "_schematics_prereqs": {
            "schematics": ("registration", 3),
        },
        "_schematics_sustain": {
            "schematics": ("registration", 3),
        },
        "_sciences": {
            "minister_sciences": ("registration", 3),
        },
        "_shared_research": {
            "shared_research": ("registration", 3),
        },
        "_travel_ban": {
            "travel_ban": ("registration", 3),
            "wormhole_recon": ("registration", 1),
        },
        "_war_extra_action": {
            "minister_war": ("registration", 2),
        },
        "_war_ready": {
            "minister_war": ("registration", 1),
        },
        "revealed_secrets": {
            "warrant": ("registration", 1),
        },
    },
    "src/core/hooks/agendas_pax.py": {
        "<module>": {
            "disarmament": ("registration", 1),
            "economic_equality": ("registration", 1),
            "execution": ("display", 2),  # decorator + effect_key("execution", ...)
            "grant_reallocation": ("registration", 1),
            "incentive": ("registration", 1),
            "plowshares": ("registration", 1),
            "redistribution": ("display", 1),  # effect_key("redistribution", ...)
            "secret": ("registration", 6),
            "standardization": ("registration", 1),
        },
        "_seed_apply": {
            "seed_empire": ("display", 1),
            "tactical": ("display", 1),
        },
        "archived_secret": {
            "secret": ("registration", 3),
        },
        "disarmament": {
            "disarmament": ("registration", 1),
        },
        "_pax_disarmament_run": {
            "disarmament": ("registration", 1),
        },
        "equality_against": {
            "economic_equality": ("display", 1),
        },
        "equality_commodity": {
            "economic_equality": ("display", 3),
        },
        "equality_for": {
            "economic_equality": ("display", 1),
        },
        "grant_reallocation": {
            "grant_reallocation": ("registration", 1),
        },
        "incentive_program": {
            "incentive": ("registration", 1),
        },
        "plowshares_against": {
            "plowshares": ("registration", 1),
        },
        "plowshares_for": {
            "plowshares": ("registration", 1),
        },
        "public_execution": {
            "execution": ("registration", 1),
        },
        "redistribution": {
            "redistribution": ("registration", 1),
        },
        "seed_empire": {
            "seed_empire": ("registration", 1),
        },
        "standardization": {
            "standardization": ("registration", 2),
        },
    },
    "src/core/hooks/agendas_pax_1.py": {
        "<module>": {
            "abolishment": ("registration", 1),
            "arms_reduction": ("registration", 1),
            "artifact": ("display", 7),  # effect keys / effect sources of the card
            "cladenstine": ("registration", 1),
            "classified": ("registration", 1),
            "conscription": ("display", 2),  # top-voter declaration + deferred effect key
            "constitution": ("registration", 1),
            "conventions": ("registration", 1),
            "miscount": ("display", 2),  # top-voter declaration + extra-votes effect key
            "mutiny": ("registration", 1),
            "schematics": ("registration", 1),
        },
        "_abolish_ready": {
            "abolishment": ("display", 1),
        },
        "_artifact_attached": {
            "artifact": ("display", 1),  # the attachment id on Mecatol Rex
        },
        "_constitution_note_inputs": {
            "gift": ("display", 1),  # form key, collides with no component but reads as one
        },
        "_prophecy_can_take": {
            "prophecy": ("display", 1),
        },
        "_token_distributions": {
            "tactical": ("display", 1),  # command-token pool name
        },
        "abolishment_against": {
            "abolishment": ("registration", 3),
        },
        "abolishment_outcome": {
            "abolishment": ("display", 1),
        },
        "abolishment_repeal": {
            "abolishment": ("registration", 2),
        },
        "arms_reduction_against": {
            "arms_reduction": ("registration", 1),
        },
        "arms_reduction_for": {
            "arms_reduction": ("registration", 1),
        },
        "arms_reduction_token": {
            "arms_reduction": ("registration", 1),
        },
        "artifact_against": {
            "artifact": ("display", 3),
        },
        "artifact_control_gained": {
            "artifact": ("registration", 2),
        },
        "artifact_control_lost": {
            "artifact": ("registration", 2),
        },
        "artifact_for": {
            "artifact": ("registration", 1),
        },
        "clandestine_against": {
            "cladenstine": ("registration", 1),
        },
        "clandestine_for": {
            "cladenstine": ("display", 2),
        },
        "clandestine_remove": {
            "cladenstine": ("display", 1),
        },
        "classified_discarded": {
            "classified": ("registration", 3),
        },
        "classified_leak": {
            "classified": ("registration", 1),
        },
        "conscription_against": {
            "conscription": ("registration", 3),
        },
        "conscription_exhaust": {
            "conscription": ("registration", 3),
        },
        "conscription_for": {
            "conscription": ("registration", 1),
        },
        "conscription_production": {
            "conscription": ("display", 3),
        },
        "constitution_against": {
            "constitution": ("registration", 1),
        },
        "constitution_for": {
            "constitution": ("registration", 2),
        },
        "constitution_note": {
            "gift": ("display", 1),
        },
        "conventions_against": {
            "conventions": ("registration", 2),
        },
        "conventions_bombardment": {
            "conventions": ("display", 3),
        },
        "conventions_for": {
            "conventions": ("registration", 1),
        },
        "miscount": {
            "miscount": ("registration", 1),
        },
        "miscount_extra_votes": {
            "miscount": ("registration", 2),
        },
        "miscount_revote_done": {
            "miscount": ("registration", 2),
        },
        "mutiny": {
            "mutiny": ("registration", 2),
        },
        "prophecy": {
            "prophecy": ("display", 2),
        },
        "prophecy_fighters": {
            "prophecy": ("display", 3),
        },
        "prophecy_hits": {
            "prophecy": ("display", 3),
        },
        "prophecy_prerequisites": {
            "prophecy": ("display", 3),
        },
        "prophecy_return": {
            "prophecy": ("display", 5),
        },
        "prophecy_take": {
            "prophecy": ("display", 4),
        },
        "schematics": {
            "schematics": ("registration", 1),
        },
        "schematics_prerequisites": {
            "schematics": ("display", 3),
        },
        "schematics_sustain": {
            "schematics": ("display", 3),
        },
    },
    "src/core/hooks/agendas_pax_2.py": {
        "<module>": {
            "<color>_ps": ("registration", 1),
            "arbiter": ("display", 1),  # ARBITER_USED effect key
            "crisis": ("registration", 2),  # CRISIS_PACT + declare_top_voter
            "minister_antiquities": ("registration", 3),
            "minister_commerce": ("registration", 3),
            "minister_exploration": ("registration", 1),
            "minister_industry": ("registration", 1),
            "minister_peace": ("registration", 1),
            "minister_policy": ("registration", 1),
            "minister_sciences": ("registration", 3),
            "minister_war": ("registration", 1),
        },
        "_arbiter_limits": {
            "arbiter": ("registration", 1),
        },
        "_commerce_ready": {
            "minister_commerce": ("registration", 1),
        },
        "_exploration_token_ready": {
            "minister_exploration": ("registration", 1),
        },
        "_explore_ready": {
            "minister_exploration": ("registration", 1),
        },
        "_pax_political_secret_note": {
            "<color>_ps": ("registration", 1),
        },
        "_peace_ready": {
            "minister_peace": ("registration", 1),
        },
        "_policy_owner": {
            "minister_policy": ("registration", 1),
        },
        "_political_secret_condition": {
            "<color>_ps": ("registration", 1),
        },
        "_war_ready": {
            "minister_war": ("registration", 1),
        },
        "_war_used_key": {
            "minister_war": ("display", 1),
        },
        "absol_political_secret": {
            "<color>_ps": ("registration", 3),
        },
        "antiquities_relic_instead": {
            "minister_antiquities": ("registration", 1),
        },
        "policy_deal": {
            "minister_policy": ("registration", 1),
        },
        "arbiter_elected": {
            "arbiter": ("registration", 2),
        },
        "arbiter_swap": {
            "arbiter": ("registration", 3),
        },
        "crisis_followed": {
            "crisis": ("registration", 2),
        },
        "crisis_pact": {
            "crisis": ("registration", 1),
        },
        "crisis_primary": {
            "crisis": ("registration", 1),
        },
        "exploration_after_tactical": {
            "minister_exploration": ("registration", 3),
        },
        "exploration_extra_token": {
            "minister_exploration": ("registration", 3),
        },
        "industry_production": {
            "minister_industry": ("registration", 4),
        },
        "peace_end_turn": {
            "minister_peace": ("registration", 3),
        },
        "war_action": {
            "minister_war": ("registration", 3),
        },
    },
    "src/core/hooks/diplomacy_tokens.py": {
        "<module>": {
            "tactical": ("display", 1),
        },
    },
    "src/core/hooks/explores.py": {
        "<module>": {
            "aw1": ("registration", 1),
            "aw2": ("registration", 1),
            "aw3": ("registration", 1),
            "aw4": ("registration", 1),
            "ds": ("registration", 1),
            "frln1": ("registration", 1),
            "frln2": ("registration", 1),
            "frln3": ("registration", 1),
        },
    },
    "src/core/hooks/factions/arborec.py": {
        "<module>": {
            "arboreccommander": ("registration", 1),
            "bio": ("registration", 1),
            "tactical": ("display", 1),
        },
        "_commander_unlocked": {
            "arboreccommander": ("registration", 1),
        },
        "_has_mech_option": {
            "arborec_mech": ("ownership", 1),
        },
        "_mech_deploy_active": {
            "arborec_mech": ("gated", 1),
        },
        "bioplasmosis": {
            "bio": ("registration", 2),
        },
        "dirzuga_rophal": {
            "arboreccommander": ("registration", 2),
        },
        "dirzuga_rophal_pax": {
            "arboreccommander": ("registration", 2),
        },
    },
    "src/core/hooks/factions/argent.py": {
        "<module>": {
            "ah": ("registration", 1),
            "ambuscade": ("registration", 2),
            "amd": ("registration", 1),
            "argentcommander": ("registration", 7),
        },
        "_ambuscade_condition": {
            "ambuscade": ("registration", 1),
        },
        "_commander_unlocked": {
            "argentcommander": ("registration", 1),
        },
        "helix_destinations": {
            "amd": ("ownership", 1),
        },
        "hololattice_blocks": {
            "ah": ("registration", 2),
        },
        "hololattice_production": {
            "ah": ("registration", 2),
        },
        "strike_wing_ambuscade": {
            "ambuscade": ("registration", 1),
        },
        "trrakan_remote_ability": {
            "argentcommander": ("registration", 2),
        },
    },
    "src/core/hooks/factions/bastion.py": {
        "<module>": {
            "galvanize": ("registration", 1),
            "helios2": ("registration", 4),
        },
        "galvanize_tokens": {
            "galvanize": ("registration", 1),
        },
        "helios_one": {
            "helios2": ("combo-stage", 1),
        },
        "helios_two": {
            "helios2": ("registration", 1),
        },
        "helios_two_home": {
            "helios2": ("registration", 2),
        },
    },
    "src/core/hooks/factions/cabal.py": {
        "<module>": {
            "cabal_spacedock2": ("combo-stage", 3),
            "dt2": ("registration", 3),
        },
        "_tear_positions": {
            "cabal_spacedock2": ("combo-stage", 1),
        },
        "dimensional_tear_two_home": {
            "dt2": ("registration", 2),
        },
    },
    "src/core/hooks/factions/empyrean.py": {
        "<module>": {
            "tactical": ("display", 1),
        },
    },
    "src/core/hooks/factions/firmament.py": {
        "<module>": {
            "assail": ("registration", 1),
            "enervate": ("registration", 1),
            "extract": ("registration", 1),
            "firmamentbt": ("registration", 1),
            "malevolency": ("registration", 1),
            "obsidian": ("registration", 1),
            "obsidian_mech": ("registration", 1),
            "obsidianbt": ("registration", 1),
            "seethe": ("registration", 1),
            "siphon": ("registration", 1),
            "tactical": ("display", 1),
        },
        "_all_puppets": {
            "obsidian": ("registration", 1),
        },
        "_malevolency_holder": {
            "obsidian": ("registration", 1),
        },
        "assail": {
            "obsidian": ("registration", 1),
        },
        "blades_orchestra": {
            "obsidian": ("registration", 2),
        },
        "enervate_free": {
            "obsidian": ("registration", 1),
        },
        "enervate_leadership": {
            "obsidian": ("registration", 1),
        },
        "extract_gain": {
            "obsidian": ("registration", 1),
        },
        "extract_reveal": {
            "obsidian": ("registration", 1),
        },
        "puppeted": {
            "obsidian": ("registration", 1),
        },
        "puppets_of_the_blade": {
            "obsidian": ("registration", 1),
        },
        "seethe_destroy": {
            "obsidian": ("registration", 1),
        },
        "seethe_reveal": {
            "obsidian": ("registration", 1),
        },
        "seethe_status": {
            "obsidian": ("registration", 1),
        },
        "siphon": {
            "obsidian": ("registration", 1),
        },
    },
    "src/core/hooks/factions/ghost.py": {
        "<module>": {
            "ds": ("registration", 1),
            "ghostagent": ("registration", 4),
            "ghostcommander": ("registration", 2),
            "iff": ("registration", 2),
        },
        "_iff_condition": {
            "iff": ("registration", 1),
        },
        "_pax_allow_ready": {
            "ghostcommander": ("registration", 1),
        },
        "_seravus_unlocked": {
            "ghostcommander": ("registration", 1),
        },
        "_seravus_unlocked_pax": {
            "ghostcommander": ("registration", 1),
        },
        "_taivra_ready": {
            "ghostagent": ("registration", 1),
        },
        "creuss_iff": {
            "iff": ("registration", 2),
        },
        "dimensional_splicer": {
            "ds": ("registration", 3),
        },
        "emissary_taivra": {
            "ghostagent": ("registration", 4),
        },
        "emissary_taivra_pax": {
            "ghostagent": ("registration", 4),
        },
        "iff_inputs": {
            "iff": ("registration", 1),
        },
        "pax_taivra_action_wormholes": {
            "ghostagent": ("registration", 1),
        },
        "pax_taivra_adjacent": {
            "ghostagent": ("registration", 1),
        },
        "pax_taivra_cut": {
            "ghostagent": ("registration", 1),
        },
        "sai_seravus": {
            "ghostcommander": ("registration", 3),
        },
        "sai_seravus_pax": {
            "ghostcommander": ("registration", 3),
        },
        "sai_seravus_pax_allow": {
            "ghostcommander": ("registration", 3),
        },
        "sai_seravus_pax_gate": {
            "ghostcommander": ("registration", 2),
        },
    },
    "src/core/hooks/factions/hacan.py": {
        "<module>": {
            "convoys": ("registration", 1),
            "pm": ("registration", 1),
        },
        "_activated_hacan_system": {
            "convoys": ("registration", 1),
        },
        "biomes_inputs": {
            "pm": ("registration", 1),
        },
        "convoys_any_player": {
            "convoys": ("registration", 1),
        },
        "convoys_return": {
            "convoys": ("registration", 3),
        },
        "production_biomes": {
            "pm": ("registration", 4),
        },
        "trade_convoys": {
            "convoys": ("registration", 1),
        },
    },
    "src/core/hooks/factions/jolnar.py": {
        "<module>": {
            "ers": ("registration", 3),
            "scc": ("registration", 2),
        },
        "_scc_ready": {
            "scc": ("registration", 1),
        },
        "e_res_siphons": {
            "ers": ("registration", 2),
        },
        "spatial_conduit": {
            "scc": ("registration", 3),
        },
    },
    "src/core/hooks/factions/keleres.py": {},
    "src/core/hooks/factions/l1z1x.py": {
        "<module>": {
            "amd": ("registration", 1),
            "is": ("registration", 1),
            "l1z1xagent": ("registration", 3),
            "l1z1xcommander": ("registration", 2),
            "sdn2": ("registration", 3),
        },
        "_agent_ready": {
            "l1z1xagent": ("registration", 1),
        },
        "_commander_unlocked": {
            "l1z1xcommander": ("registration", 1),
        },
        "_commander_unlocked_pax": {
            "l1z1xcommander": ("registration", 1),
        },
        "_pax_agent_ready": {
            "l1z1xagent": ("registration", 1),
        },
        "_pax_two_ram_champion": {
            "l1z1xcommander": ("registration", 1),
        },
        "_swap": {
            "l1z1xagent": ("registration", 1),
        },
        "hero_destinations": {
            "amd": ("ownership", 1),
        },
        "i48s": {
            "l1z1xagent": ("registration", 4),
        },
        "i48s_pax": {
            "l1z1xagent": ("registration", 3),
        },
        "i48s_pax_remove": {
            "l1z1xagent": ("registration", 3),
        },
        "i48s_swap": {
            "l1z1xagent": ("registration", 2),
        },
        "inheritance_systems": {
            "is": ("registration", 3),
        },
        "two_ram": {
            "l1z1xcommander": ("registration", 2),
        },
        "two_ram_pax_dice": {
            "l1z1xcommander": ("registration", 2),
        },
        "two_ram_pax_prevention": {
            "l1z1xcommander": ("registration", 2),
        },
        "two_ram_pax_shield": {
            "l1z1xcommander": ("registration", 2),
        },
    },
    "src/core/hooks/factions/letnev.py": {
        "<module>": {
            "letnevagent": ("registration", 6),
            "letnevcommander": ("registration", 2),
            "letnevhero": ("registration", 3),
            "war_funding": ("registration", 3),
        },
        "_agent_ready": {
            "letnevagent": ("registration", 1),
        },
        "_commander_unlocked": {
            "letnevcommander": ("registration", 1),
        },
        "_pax_agent_ready": {
            "letnevagent": ("registration", 1),
        },
        "_pax_hero_refund": {
            "letnevhero": ("registration", 1),
        },
        "_viscount_die_pax": {
            "letnevagent": ("registration", 1),
        },
        "dark_matter_affinity_pax": {
            "letnevhero": ("registration", 1),
        },
        "darktalon_treilla_pax_end": {
            "letnevhero": ("registration", 5),
        },
        "darktalon_treilla_pax_tokens": {
            "letnevhero": ("registration", 2),
        },
        "hero_no_fleet_limit_pax": {
            "letnevhero": ("registration", 1),
        },
        "rear_admiral_farran_pax_gain": {
            "letnevcommander": ("registration", 2),
        },
        "rear_admiral_farran_pax_start": {
            "letnevcommander": ("registration", 3),
        },
        "viscount_unlenn_pax": {
            "letnevagent": ("registration", 3),
        },
        "viscount_unlenn_pax_trade_goods": {
            "letnevagent": ("registration", 3),
        },
        "_war_funding_condition": {
            "war_funding": ("registration", 1),
        },
        # T-0302: the official round-end purge hook keys the hero PAX replaces (the registration
        # is gated by ``rules_hooks.variant_active``, class "registration").
        "darktalon_treilla_end": {
            "letnevhero": ("registration", 5),
        },
        "dark_matter_affinity": {
            "letnevhero": ("registration", 1),
        },
        "l4_disruptors": {
            "l4": ("registration", 1),
        },
        "rear_admiral_farran": {
            "letnevcommander": ("registration", 2),
        },
        "viscount_unlenn": {
            "letnevagent": ("registration", 3),
        },
        "war_funding": {
            "war_funding": ("registration", 3),
        },
        "war_funding_inputs": {
            "war_funding": ("registration", 1),
        },
    },
    "src/core/hooks/factions/mahact.py": {
        "<module>": {
            "cl2": ("registration", 9),
            "mahact_infantry2": ("registration", 1),
            "tactical": ("display", 2),
        },
        "legionnaire2_commodity_pax": {
            "mahact_infantry2": ("registration", 3),
        },
        "legionnaire2_destroyed": {
            "mahact_infantry2": ("registration", 2),
        },
        "legionnaire_place": {
            "cl2": ("registration", 1),
        },
        "legionnaire_return": {
            "cl2": ("registration", 2),
        },
        "starlancer_gain": {
            "tactical": ("display", 1),
        },
    },
    "src/core/hooks/factions/mentak.py": {
        "<module>": {
            "mentakagent": ("registration", 3),
            "mentakcommander": ("registration", 1),
            "mentakhero": ("registration", 4),
            "pop": ("gated", 1),
        },
        "_activated_mentak_system": {
            "pop": ("registration", 1),
        },
        "_agent_ready": {
            "mentakagent": ("registration", 1),
        },
        "_commander_unlocked": {
            "mentakcommander": ("registration", 1),
        },
        "_hero_ready": {
            "mentakhero": ("registration", 1),
        },
        # T-0172: the literal only labels the public `ability_used` fact Sleeper Cell writes
        # ("leaders:mentakhero"); `_place_sleepers` reads no component state, so there is nothing
        # to gate - it is called by the already registered Sleeper Cell hooks.
        "_place_sleepers": {
            "mentakhero": ("display", 1),
        },
        "moll_terminus": {
            "mentak_mech": ("registration", 2),
        },
        "pillage_reason": {
            "pop": ("gated", 2),
        },
        "promise_of_protection": {
            "pop": ("registration", 1),
        },
        "promise_return": {
            "pop": ("registration", 3),
        },
        "sleeper_after_losses": {
            "mentakhero": ("registration", 1),
        },
        "sleeper_before_round": {
            "mentakhero": ("registration", 1),
        },
        "sleeper_cell": {
            "mentakhero": ("registration", 4),
        },
        "sleeper_cell_pax": {
            "mentakhero": ("registration", 4),
        },
        "sleeper_direct_hit": {
            "mentakhero": ("registration", 1),
        },
        "sleeper_on_direct_hit": {
            "mentakhero": ("registration", 1),
        },
        "sleeper_pax_after_losses": {
            "mentakhero": ("registration", 1),
        },
        "sleeper_pax_before_round": {
            "mentakhero": ("registration", 1),
        },
        "sleeper_pax_direct_hit": {
            "mentakhero": ("registration", 1),
        },
        "sleeper_pax_lock": {
            "mentakhero": ("registration", 1),
        },
        "sleeper_pax_on_direct_hit": {
            "mentakhero": ("registration", 1),
        },
        "suffi_an": {
            "mentakagent": ("registration", 3),
        },
        "suffi_an_pax": {
            "mentakagent": ("registration", 3),
        },
        "sula_mentarion": {
            "mentakcommander": ("registration", 2),
        },
        "sula_mentarion_give": {
            "mentakcommander": ("registration", 1),
        },
        "sula_mentarion_pax": {
            "mentakcommander": ("registration", 2),
        },
        "sula_mentarion_pax_give": {
            "mentakcommander": ("registration", 2),
        },
    },
    "src/core/hooks/factions/muaat.py": {
        "<module>": {
            "fires": ("registration", 1),
            "mr": ("registration", 1),
            "muaat_mech": ("registration", 3),
            "muaat_warsun2": ("registration", 1),
            "muaatcommander": ("registration", 3),
            "pws2": ("registration", 2),
        },
        "_fires_blocker": {
            "fires": ("registration", 1),
        },
        "_reactor_value": {
            "mr": ("registration", 1),
        },
        "ember_colossus": {
            "muaat_mech": ("registration", 3),
        },
        "fires_of_the_gashlai": {
            "fires": ("registration", 1),
        },
        "magmus": {
            "muaatcommander": ("registration", 3),
        },
        "magmus_pax_capacity": {
            "muaatcommander": ("registration", 2),
        },
        "magmus_reactor_move": {
            "mr": ("registration", 2),
        },
        "magmus_reactor_production": {
            "mr": ("registration", 2),
        },
        "magmus_reactor_survives": {
            "mr": ("registration", 2),
        },
        "magmus_unlock": {
            "muaatcommander": ("registration", 3),
        },
        "_magmus_unlocked_pax": {
            "muaatcommander": ("registration", 1),
        },
        "prototype_war_sun_shields": {
            "muaat_warsun2": ("registration", 2),
            "pws2": ("registration", 1),
        },
        "prototype_war_sun_supernova": {
            "muaat_warsun2": ("registration", 1),
            "pws2": ("registration", 2),
        },
        "prototype_war_sun_supernova_destroyed": {
            "muaat_warsun2": ("registration", 1),
            "pws2": ("registration", 1),
        },
    },
    "src/core/hooks/factions/naalu.py": {
        "<module>": {
            "gift": ("registration", 1),
        },
        "_gift_condition": {
            "gift": ("registration", 1),
        },
        "_gift_in_play": {
            "gift": ("combo-stage", 1),
        },
        "_naalu_player": {
            "gift": ("registration", 1),
        },
        "gift_of_prescience": {
            "gift": ("registration", 1),
        },
        "gift_returns": {
            "gift": ("registration", 4),
        },
    },
    "src/core/hooks/factions/naaz.py": {
        "<module>": {
            "tactical": ("display", 1),
        },
    },
    "src/core/hooks/factions/nekro.py": {
        "<module>": {
            "antivirus": ("registration", 3),
            "tactical": ("display", 2),
        },
        "_antivirus_condition": {
            "antivirus": ("registration", 1),
        },
        "antivirus": {
            "antivirus": ("registration", 2),
        },
        "antivirus_protects": {
            "antivirus": ("gated", 2),
        },
    },
    "src/core/hooks/factions/ralnel.py": {
        "hero_inputs": {
            "tactical": ("display", 1),
        },
    },
    "src/core/hooks/factions/saar.py": {
        "<module>": {
            "ffac2": ("registration", 4),
            "ragh": ("registration", 1),
            "saar_spacedock2": ("registration", 4),
        },
        "_ragh_condition": {
            "ragh": ("registration", 1),
        },
        "_saar_owner": {
            "ragh": ("registration", 1),
        },
        "floating_factory_two_home": {
            "ffac2": ("registration", 2),
        },
        "ragh_inputs": {
            "ragh": ("registration", 1),
        },
        "raghs_call": {
            "ragh": ("registration", 1),
        },
    },
    "src/core/hooks/factions/sardakk.py": {
        "<module>": {
            "sardakk_mech": ("registration", 5),
            "sardakkagent": ("registration", 3),
            "sardakkhero": ("registration", 6),
            "tekklar": ("registration", 3),
            "vpw": ("registration", 1),
        },
        "_agent_ready": {
            "sardakkagent": ("registration", 1),
        },
        "_hero_window": {
            "sardakkhero": ("registration", 1),
        },
        "_pax_agent_ready": {
            "sardakkagent": ("registration", 1),
        },
        "_tekklar_condition": {
            "tekklar": ("registration", 1),
        },
        "pax_hero_blocks_action_cards": {
            "sardakkhero": ("registration", 1),
        },
        "pax_hero_effect_inputs": {
            "sardakkhero": ("registration", 1),
        },
        "pax_hero_hits": {
            "sardakkhero": ("registration", 2),
        },
        "pax_hero_skips_bombardment": {
            "sardakkhero": ("registration", 1),
        },
        "supremacy_inputs": {
            "tactical": ("display", 1),
        },
        "tekklar_conditioning": {
            "sardakkhero": ("registration", 1),
        },
        "tekklar_conditioning_pax": {
            "sardakkhero": ("registration", 2),
        },
        "tekklar_legion": {
            "tekklar": ("registration", 1),
        },
        "tro_exhaust": {
            "sardakkagent": ("registration", 3),
        },
        "tro_exhaust_pax": {
            "sardakkagent": ("registration", 3),
        },
        "tro_place": {
            "sardakkagent": ("registration", 2),
        },
        "tro_place_pax": {
            "sardakkagent": ("registration", 3),
        },
        "valkyrie_exoskeleton": {
            "sardakk_mech": ("registration", 2),
        },
        "valkyrie_particle_weave": {
            "vpw": ("registration", 2),
        },
    },
    "src/core/hooks/factions/sol.py": {
        "<module>": {
            "ac2": ("registration", 1),
            "ms": ("registration", 2),
            "solagent": ("registration", 5),
            "solcommander": ("registration", 1),
        },
        "_agent_ready": {
            "solagent": ("registration", 1),
        },
        "_commander_unlocked": {
            "solcommander": ("registration", 1),
        },
        "_evelyn_die_pax": {
            "solagent": ("registration", 1),
        },
        "_pax_landing_ready": {
            "tactical": ("display", 1),
        },
        "claire_gibson_pax_landing": {
            "solcommander": ("registration", 3),
        },
        "claire_gibson_pax_trade": {
            "solcommander": ("registration", 3),
        },
        "claire_gibson_transport": {
            "solcommander": ("registration", 2),
        },
        "evelyn_delouis_pax": {
            "solagent": ("registration", 3),
        },
        "_support_condition": {
            "ms": ("registration", 1),
        },
        "advanced_carrier_two_move": {
            "ac2": ("registration", 2),
        },
        "claire_gibson": {
            "solcommander": ("registration", 2),
        },
        "evelyn_delouis": {
            "solagent": ("registration", 3),
        },
        "military_support": {
            "ms": ("registration", 1),
        },
        "support_inputs": {
            "ms": ("registration", 1),
        },
    },
    "src/core/hooks/factions/winnu.py": {
        "<module>": {
            "htp": ("registration", 2),
            "lgf": ("registration", 1),
            "winnucommander": ("registration", 1),
            "winnuhero": ("registration", 2),
        },
        "_commander_unlocked": {
            "winnucommander": ("registration", 1),
        },
        "_mathis_pax_blocker": {
            "winnuhero": ("registration", 1),
        },
        "_mathis_pax_ready": {
            "winnuhero": ("registration", 1),
        },
        "hegemonic_trade_policy": {
            "htp": ("registration", 3),
        },
        "hero_inputs": {
            "winnuhero": ("registration", 1),
        },
        "htp_inputs": {
            "htp": ("registration", 1),
        },
        "imperial_seal": {
            "winnuhero": ("registration", 1),
        },
        "imperial_seal_pax": {
            "winnuhero": ("registration", 4),
        },
        "lazax_gate_folding": {
            "lgf": ("registration", 2),
        },
        "lazax_gate_folding_action": {
            "lgf": ("registration", 4),
        },
        "lazax_gate_wormholes": {
            "lgf": ("registration", 2),
        },
        "reclaimer": {
            "winnu_mech": ("registration", 2),
        },
        "rickar_rickani": {
            "winnucommander": ("registration", 2),
        },
        "rickar_rickani_pax": {
            "winnucommander": ("registration", 2),
        },
    },
    "src/core/hooks/factions/xxcha.py": {
        "<module>": {
            "favor": ("registration", 1),
            "it": ("registration", 2),
            "xxchaagent": ("registration", 2),
            "xxchacommander": ("registration", 1),
        },
        "_agent_blocker": {
            "xxchaagent": ("registration", 1),
        },
        "_pax_agent_available": {
            "xxchaagent": ("registration", 2),
        },
        "_commander_unlocked": {
            "xxchacommander": ("registration", 1),
        },
        "_favor_condition": {
            "favor": ("registration", 1),
        },
        "_instinct_ready": {
            "it": ("registration", 2),
        },
        "_instinct_window": {
            "it": ("registration", 1),
        },
        "agent_inputs": {
            "xxchaagent": ("registration", 1),
        },
        "archons_gift": {
            "xxchabt": ("registration", 2),
        },
        "ggrocuto_rinn": {
            "xxchaagent": ("registration", 1),
        },
        "ggrocuto_rinn_pax": {
            "xxchaagent": ("registration", 2),
        },
        "ggrocuto_rinn_pax_inputs": {
            "xxchaagent": ("registration", 1),
        },
        "elder_qanoj_pax": {
            "xxchacommander": ("registration", 3),
        },
        "qanoj_unblockable_pax": {
            "xxchacommander": ("registration", 2),
        },
        "qanoj_votes_pax": {
            "xxchacommander": ("registration", 2),
        },
        "instinct_canceller": {
            "it": ("registration", 2),
        },
        "instinct_training": {
            "it": ("registration", 1),
        },
        "political_favor": {
            "favor": ("registration", 1),
        },
        "qanoj_unblockable": {
            "xxchacommander": ("registration", 2),
        },
        "qanoj_votes": {
            "xxchacommander": ("registration", 2),
        },
    },
    "src/core/hooks/factions/yin.py": {
        "<module>": {
            "ic": ("registration", 1),
            "yinhero": ("registration", 2),
            "yso": ("registration", 1),
        },
        "_hero_blocker": {
            "yinhero": ("registration", 1),
        },
        "_hero_blocker_pax": {
            "yinhero": ("registration", 1),
        },
        "_pax_hero_blocks_action_cards": {
            "yinhero": ("registration", 1),
        },
        "_scored_public": {
            "secret": ("display", 1),
        },
        "hero_inputs": {
            "yinhero": ("registration", 1),
        },
        "hero_inputs_pax": {
            "yinhero": ("registration", 1),
        },
        "quantum_dissemination_pax": {
            "yinhero": ("registration", 3),
        },
        "impulse_core": {
            "ic": ("registration", 2),
        },
        "quantum_dissemination": {
            "yinhero": ("registration", 3),
        },
        "yin_spinner": {
            "yso": ("registration", 2),
        },
    },
    "src/core/hooks/factions/yssaril.py": {
        "<module>": {
            "spynet": ("registration", 3),
        },
        "_spy_net_condition": {
            "spynet": ("registration", 1),
        },
        "spy_net": {
            "spynet": ("registration", 2),
        },
    },
    "src/core/hooks/planets_legendary.py": {
        "<module>": {
            "emelpar": ("combo-stage", 1),
        },
        "_hyperion_inputs": {
            "tactical": ("display", 1),
        },
    },
    "src/core/elimination.py": {
        # T-0119: the Support for the Throne settlement is keyed by its template.
        "_support_held_by_another": {"<color>_sftt": ("registration", 1)},
    },
    "src/core/hooks/promissory_pax.py": {
        # T-0119: every literal is the note's own id keying its PAX registration (effect,
        # condition, hook or the template it resolves from a hand). ``promissory_play`` gates
        # each of them on the replacement source (R67.8 point 7).
        "<module>": {
            "<color>_sftt": ("registration", 3),
            "ambuscade": ("registration", 2),
            "antivirus": ("registration", 2),
            "convoys": ("registration", 2),
            "favor": ("registration", 4),
            "fires": ("registration", 2),
            "gift": ("registration", 4),
            "iff": ("registration", 2),
            "malevolency": ("registration", 2),
            "ms": ("registration", 3),
            "pop": ("registration", 2),
            "ragh": ("registration", 2),
            "spynet": ("registration", 2),
            "tekklar": ("registration", 2),
            "war_funding": ("registration", 3),
        },
        "_ambuscade_condition_pax": {"ambuscade": ("registration", 1)},
        "ambuscade_pax_blocked": {"ambuscade": ("registration", 1)},
        "_antivirus_ban": {"antivirus": ("registration", 1)},
        "_antivirus_condition": {"antivirus": ("registration", 2)},
        "_convoys_condition": {"convoys": ("registration", 1)},
        "_convoys_grant_finished": {"convoys": ("registration", 1)},
        "_convoys_reduction": {"convoys": ("registration", 1)},
        "_favor_produce": {"favor": ("registration", 1)},
        "_favor_condition": {"favor": ("registration", 2)},
        "_fires_condition": {"fires": ("registration", 2)},
        "_fires_ignores": {"fires": ("registration", 2)},
        "_gift_holders": {"gift": ("registration", 1)},
        "_iff_adjacent": {"iff": ("registration", 1)},
        "_iff_condition": {"iff": ("registration", 2)},
        "_iff_move": {"iff": ("registration", 1)},
        "_iff_unstoppable": {"iff": ("registration", 1)},
        "_malevolency_condition_pax": {"malevolency": ("registration", 1)},
        "_ms_condition": {"ms": ("registration", 2)},
        "_other_copy_has_token": {"<color>_sftt": ("registration", 1)},
        "_own_sftt_given_away": {"<color>_sftt": ("registration", 1)},
        "_pop_condition": {"pop": ("registration", 2)},
        "_ragh_condition": {"ragh": ("registration", 2)},
        "_sftt_holders": {"<color>_sftt": ("registration", 1)},
        "_sftt_lose": {"<color>_sftt": ("registration", 1)},
        "_spy_condition": {"spynet": ("registration", 3)},
        "_tekklar_condition": {"tekklar": ("registration", 2)},
        "_tekklar_modifier": {"tekklar": ("registration", 3)},
        "_war_funding_condition": {"war_funding": ("registration", 2)},
        "antivirus": {"antivirus": ("registration", 2)},
        "convoys_inputs": {"convoys": ("registration", 2)},
        "creuss_iff": {"iff": ("registration", 2)},
        "favor_inputs": {"favor": ("registration", 1)},
        "favor_outcome": {"favor": ("registration", 1)},
        "fires_returns": {"fires": ("registration", 2)},
        "gift_highest_turn": {"gift": ("registration", 2)},
        "gift_received_action_phase": {"gift": ("registration", 5)},
        "gift_returns": {"gift": ("registration", 1)},
        "gift_strategy_phase": {"gift": ("registration", 2)},
        "malevolency_give_pax": {"malevolency": ("registration", 1)},
        "malevolency_inputs_pax": {"malevolency": ("registration", 1)},
        "malevolency_status": {"malevolency": ("registration", 3)},
        "military_support": {"ms": ("registration", 3)},
        "ms_inputs": {"ms": ("registration", 2)},
        "settle_eliminated": {"<color>_sftt": ("registration", 3)},
        "political_favor": {"favor": ("registration", 2)},
        "pop_inputs": {"pop": ("registration", 2)},
        "promise_of_protection": {"pop": ("registration", 2)},
        "ragh_call": {"ragh": ("registration", 2)},
        "ragh_inputs": {"ragh": ("registration", 1)},
        "spy_net": {"spynet": ("registration", 3)},
        "spy_net_pick": {"spynet": ("registration", 1)},
        "spy_net_show": {"spynet": ("registration", 2)},
        "spy_show_inputs": {"spynet": ("registration", 1)},
        "support_activation": {"<color>_sftt": ("registration", 1)},
        "support_tokens": {"<color>_sftt": ("registration", 2)},
        "strike_wing_ambuscade_pax": {"ambuscade": ("registration", 1)},
        "tekklar_legion": {"tekklar": ("registration", 2)},
        "trade_convoys": {"convoys": ("registration", 4)},
        "war_funding_inputs": {"war_funding": ("registration", 1)},
        "war_funding_pax": {"war_funding": ("registration", 1)},
    },
    "src/core/hooks/promissory_generic.py": {
        "<module>": {
            "<color>_ps": ("registration", 1),
            "<color>_sftt": ("registration", 2),
        },
        "political_secret": {
            "<color>_ps": ("registration", 1),
        },
        "settle_eliminated": {
            "<color>_sftt": ("registration", 2),
        },
        "support_received": {
            "<color>_sftt": ("registration", 1),
        },
    },
    "src/core/hooks/reactions_agenda.py": {
        "<module>": {
            # The official registration plus the PAX override/registration (T-0115).
            "bribery": ("registration", 2),
            "const_rider": ("registration", 2),
            "confusing": ("registration", 1),
            "hack": ("registration", 1),
        },
    },
    "src/core/hooks/reactions_combat.py": {
        "<module>": {
            "dh1": ("registration", 1),
            "dh2": ("registration", 1),
            "dh3": ("registration", 1),
            "dh4": ("registration", 1),
            "salvage": ("registration", 3),
        },
        "_pax_salvage_in_play": {
            "salvage": ("gated", 1),
        },
        "_salvage_effect": {
            "salvage": ("registration", 1),
        },
        "salvage_pax": {
            "salvage": ("registration", 1),
        },
        "salvage_pax_capture": {
            "salvage": ("registration", 2),
        },
        "salvage_pax_trade_goods": {
            "salvage": ("registration", 3),
        },
    },
    "src/core/hooks/reactions_invasion.py": {
        "<module>": {
            # The official reaction override plus the PAX one (T-0115).
            "ghost_squad": ("registration", 2),
        },
        "ghost_squad_inputs": {
            "ghost_squad": ("registration", 1),
        },
        "ghost_squad_pax": {
            "ghost_squad": ("registration", 2),
        },
        "ghost_squad_pax_inputs": {
            "ghost_squad": ("registration", 1),
        },
    },
    "src/core/hooks/reactions_misc.py": {
        "<module>": {
            "crisis": ("registration", 1),
        },
        "crisis_effect": {
            "crisis": ("registration", 1),
        },
        "summit_inputs": {
            "tactical": ("display", 1),
        },
    },
    "src/core/hooks/reactions_tactical.py": {
        "counterstroke": {
            "tactical": ("display", 1),
        },
    },
    "src/core/hooks/relics_actions.py": {
        "<module>": {
            "titanprototype": ("registration", 3),
        },
        "_codex_end_can_use": {
            "codex": ("ownership", 1),
        },
        "_exhaust_titan": {
            "titanprototype": ("ownership", 3),
        },
        "_titan_blocker": {
            "titanprototype": ("registration", 3),
        },
        "_titan_blocker_pax": {
            "titanprototype": ("registration", 1),
        },
        "_tears_plans": {
            "prophetstears": ("registration", 1),
        },
        "_tears_after_first": {
            "prophetstears": ("registration", 1),
        },
        "codex": {
            "codex": ("registration", 1),
        },
        "codex_end_of_turn": {
            "codex": ("registration", 3),
        },
        "dynamis_core": {
            "dynamiscore": ("registration", 1),
        },
        "dynamis_core_pax": {
            "dynamiscore": ("registration", 1),
        },
        "nano_forge": {
            "nanoforge": ("registration", 2),
        },
        "prophetstears_pax": {
            "prophetstears": ("registration", 1),
        },
        "silver_flame_tradable": {
            "thesilverflame": ("registration", 3),
        },
        "stellar_converter": {
            "stellarconverter": ("registration", 1),
        },
        "the_silver_flame": {
            "thesilverflame": ("registration", 1),
        },
    },
    "src/core/hooks/relics_combat.py": {
        "<module>": {
            "emelpar": ("registration", 2),
            "heartofixth": ("registration", 4),
            "prophetstears": ("registration", 4),
        },
        "_own_research": {
            "prophetstears": ("registration", 1),
        },
        "_pax_tears_held": {
            "prophetstears": ("ownership", 1),
        },
        "crown_of_thalnos": {
            "thalnos": ("registration", 1),
        },
        "heart_of_ixth_ready": {
            "heartofixth": ("registration", 3),
        },
        "lightrail_ordnance": {
            "lightrailordnance": ("registration", 1),
        },
        "metali_void_armaments": {
            "metalivoidarmaments": ("registration", 1),
        },
        "metali_void_armaments_grant": {
            "metalivoidarmaments": ("registration", 1),
        },
        # T-0242: the official SUSTAIN DAMAGE grant registers on the card PAX now errata.
        "metali_void_shielding": {
            "metalivoidshielding": ("registration", 1),
        },
        "prophets_tears_draw": {
            "prophetstears": ("registration", 3),
        },
        "prophets_tears_draw_pax": {
            "prophetstears": ("registration", 1),
        },
        "prophets_tears_faction_pax": {
            "prophetstears": ("registration", 1),
        },
    },
    "src/core/hooks/relics_events.py": {
        "<module>": {
            "dominusorb": ("registration", 1),
        },
        "_after_own_tactical": {
            "emphidia": ("registration", 1),
        },
        "_holds_relic": {
            "nanoforge": ("registration", 1),
        },
        "dominus_move_pax": {
            "dominusorb": ("registration", 1),
        },
        "dominus_orb": {
            "dominusorb": ("registration", 2),
        },
        "emphidia_explore": {
            "emphidia": ("registration", 2),
        },
        "emphidia_explore_pax": {
            "emphidia": ("registration", 1),
        },
        "emphidia_tomb": {
            "emphidia": ("registration", 2),
        },
        "emphidia_tomb_pax": {
            "emphidia": ("registration", 1),
        },
        "neuraloop": {
            "nanoforge": ("registration", 1),
        },
        "neuraloop_inputs": {
            "nanoforge": ("registration", 3),
        },
    },
    "src/core/hooks/relics_passive.py": {
        "dynamis_bonus": {
            "dynamiscore": ("registration", 1),
        },
        "dynamis_bonus_pax": {
            "dynamiscore": ("registration", 1),
        },
        "dynamis_lost": {
            "dynamiscore": ("registration", 1),
        },
        "dynamis_lost_pax": {
            "dynamiscore": ("registration", 1),
        },
        "maw_of_worlds": {
            "mawofworlds": ("registration", 2),
        },
        "obsidian_gained": {
            "obsidian": ("registration", 2),
        },
        "obsidian_gained_pax": {
            "obsidian": ("registration", 2),
        },
        "obsidian_limit": {
            "obsidian": ("registration", 1),
        },
        "obsidian_limit_pax": {
            "obsidian": ("registration", 1),
        },
        "quantumcore_gained": {
            "quantumcore": ("registration", 2),
        },
        "quantumcore_synergy": {
            "quantumcore": ("registration", 1),
        },
        "shard_gained": {
            "shard": ("registration", 2),
        },
        "shard_gained_pax": {
            "shard": ("registration", 2),
        },
        "shard_lost": {
            "shard": ("registration", 1),
        },
        "shard_lost_pax": {
            "shard": ("registration", 1),
        },
        "shard_passes": {
            "shard": ("registration", 2),
        },
        "shard_passes_pax": {
            "shard": ("registration", 2),
        },
        "shard_votes": {
            "shard": ("registration", 2),
        },
    },
    "src/core/hooks/relics_pax_b.py": {
        "<module>": {
            "emelpar": ("registration", 3),
            # T-0199: the relic ids the two new clauses work on (constants + their registrations).
            "lightrailordnance": ("registration", 3),
            "mawofworlds": ("registration", 1),
            # T-0241: the two Thunder's Edge errata (constants + their registrations).
            "metalivoidarmaments": ("registration", 1),
            "thesilverflame": ("registration", 1),
            # T-0242: the third Thunder's Edge errata (the constant).
            "metalivoidshielding": ("registration", 1),
        },
        "_shielding_ready": {
            "metalivoidshielding": ("ownership", 1),
        },
        "metali_void_shielding_pax": {
            "metalivoidshielding": ("registration", 3),
        },
        "_maw_condition": {
            "mawofworlds": ("ownership", 1),
        },
        "_maw_substitute_ready": {
            "mawofworlds": ("ownership", 1),
        },
        "_nanoforge_attached": {
            "nanoforge": ("display", 1),  # attachment id on the planet
        },
        "_nanoforge_ready": {
            "nanoforge": ("ownership", 1),
        },
        "_thalnos_ready": {
            "thalnos": ("ownership", 1),
        },
        "converter_supernova_bonus": {
            "stellarconverter": ("registration", 1),
        },
        "converter_through_supernova": {
            "stellarconverter": ("registration", 1),
        },
        "lightrail_grant": {
            "lightrailordnance": ("registration", 1),
        },
        "lightrail_inputs": {
            "lightrailordnance": ("registration", 1),
        },
        "lightrail_purge": {
            "lightrailordnance": ("registration", 2),
        },
        "maw_of_worlds_pax": {
            "mawofworlds": ("registration", 2),
        },
        "maw_substitute": {
            "mawofworlds": ("registration", 4),
        },
        "metali_void_armaments_pax": {
            "metalivoidarmaments": ("registration", 6),
        },
        "nanoforge": {
            "nanoforge": ("registration", 2),
        },
        "quantumcore_gained_pax": {
            "quantumcore": ("registration", 1),  # decorator source of the gain hook
        },
        "quantumcore_return": {
            # "purge this card": the relic that granted the technology, if still held
            "quantumcore": ("registration", 2),
        },
        "reconstruction_matrix": {
            "nanoforge": ("registration", 1),
        },
        "scepter_action": {
            "emelpar": ("registration", 1),
        },
        "silver_flame_pax": {
            "thesilverflame": ("registration", 6),
        },
        "silver_flame_scoring": {
            "thesilverflame": ("registration", 1),
        },
        "silver_flame_tradable_pax": {
            "thesilverflame": ("registration", 4),
        },
        "stellar_converter_pax": {
            "stellarconverter": ("registration", 1),
        },
        "thalnos_dice": {
            "thalnos": ("registration", 2),
        },
    },
    "src/core/hooks/technologies.py": {
        "<module>": {
            "amd": ("registration", 1),
            "fl": ("registration", 1),
            "hm": ("registration", 1),
            "lwd": ("registration", 1),
            "nm": ("registration", 1),
            "ps": ("registration", 1),
            "st": ("registration", 1),
        },
        "light_wave_pass_foreign_ships": {
            "lwd": ("registration", 2),
        },
        "antimass_enter_asteroids": {
            "amd": ("registration", 2),
        },
        "antimass_space_cannon": {
            "amd": ("registration", 2),
        },
        "fleet_logistics_actions": {
            "fl": ("registration", 2),
        },
        "hyper_metabolism_tokens": {
            "hm": ("registration", 2),
        },
        "neural_motivator_cards": {
            "nm": ("registration", 2),
        },
        "plasma_scoring_bombardment": {
            "ps": ("registration", 2),
        },
        "plasma_scoring_space_cannon": {
            "ps": ("registration", 2),
        },
        "sarween_tools_cost": {
            "st": ("registration", 2),
        },
    },
    "src/core/hooks/technologies_actions.py": {
        "<module>": {
            "ie": ("registration", 1),
            "pa": ("registration", 1),
            "pi": ("registration", 1),
            "sar": ("registration", 1),
            "sdn": ("registration", 1),
            "sr": ("registration", 1),
            "td": ("registration", 4),
        },
        "_self_assembly_ready": {
            "sar": ("registration", 1),
        },
        "_td_ready": {
            "td": ("registration", 1),
        },
        "integrated_economy": {
            "ie": ("registration", 2),
        },
        "predictive_intelligence": {
            "pi": ("registration", 4),
            "tactical": ("display", 1),
        },
        "predictive_intelligence_inputs": {
            "tactical": ("display", 1),
        },
        "psychoarchaeology": {
            "pa": ("registration", 1),
        },
        "psychoarchaeology_inputs": {
            "pa": ("registration", 1),
        },
        "scanlink": {
            "sdn": ("registration", 2),
        },
        "self_assembly_mech": {
            "sar": ("registration", 3),
        },
        "sling_relay": {
            "sr": ("registration", 3),
        },
        "sling_relay_inputs": {
            "sr": ("registration", 1),
        },
        "transit_diodes": {
            "td": ("registration", 1),
        },
    },
    "src/core/hooks/technologies_choices.py": {
        "<module>": {
            "dxa": ("registration", 1),
        },
        "dacxive_animators": {
            "dxa": ("registration", 2),
        },
    },
    "src/core/hooks/technologies_combat.py": {
        "<module>": {
            "asc": ("registration", 1),
            "da": ("registration", 1),
            "gd": ("registration", 1),
            "md": ("registration", 1),
            "x89c4": ("registration", 1),
        },
        "assault_cannon": {
            "asc": ("registration", 2),
        },
        "duranium_armor": {
            "da": ("registration", 2),
        },
        "duranium_armor_repairs": {
            "da": ("registration", 1),
        },
        "gravity_drive_move_value": {
            "gd": ("registration", 2),
        },
        "magen_hit": {
            "md": ("registration", 2),
        },
        "magen_place_infantry": {
            "md": ("registration", 2),
        },
        "x89_bombard_empty_planets": {
            "x89c4": ("registration", 2),
        },
        "x89_double_hits": {
            "x89c4": ("registration", 2),
        },
        "x89_exhaust_planets": {
            "x89c4": ("registration", 2),
        },
    },
    "src/core/hooks/technologies_passive.py": {
        "<module>": {
            "cl2": ("registration", 1),
            "inf2": ("registration", 2),
            "lw2": ("registration", 2),
            "pa": ("registration", 1),
            "sar": ("registration", 2),
            "so2": ("registration", 2),
        },
        "_pax_alias_in_effect": {
            "cl2": ("registration", 1),
        },
        "_register_pax_contexts": {
            "cl2": ("registration", 1),
            "sar": ("registration", 1),
        },
        "_sar_capture_ready": {
            "sar": ("ownership", 2),
        },
        "psychoarchaeology_specialties": {
            "pa": ("registration", 1),
        },
        "self_assembly_capture": {
            "sar": ("registration", 5),
        },
        "self_assembly_produce": {
            "sar": ("registration", 3),
        },
        "self_assembly_trade_good": {
            "sar": ("registration", 1),
        },
    },
    "src/core/hooks/technologies_pax.py": {
        # T-0110 (ten cards) and T-0111 (nine more): every literal keys a registration (source,
        # covers or declaration); the PAX gate makes those registrations inert in an official game.
        "<module>": {
            "amd": ("registration", 3),
            "asc": ("registration", 4),
            "da": ("registration", 2),
            "dxa": ("registration", 2),
            "fl": ("registration", 3),
            "gd": ("registration", 2),
            "gls": ("registration", 3),
            "hm": ("registration", 2),
            "ie": ("registration", 2),
            "md": ("registration", 2),
            "nm": ("registration", 3),
            "pa": ("registration", 3),
            "pi": ("registration", 5),
            "ps": ("registration", 4),
            "sd2": ("registration", 2),
            "sdn": ("registration", 4),
            "sr": ("registration", 2),
            "st": ("registration", 3),
            "td": ("registration", 4),
            # T-0240 removed the last module-level declaration of the id (``declare_partial``):
            # the constant and the technology-context row are left.
            "x89c4": ("registration", 2),
        },
        "_asc_round_ready": {
            "asc": ("registration", 1),
        },
        "_dxa_available": {
            "dxa": ("registration", 1),
        },
        "_dxa_marker_key": {
            "dxa": ("registration", 1),
        },
        "_gravity_ready_again": {
            "gd": ("registration", 1),
        },
        "_hm_ready": {
            "hm": ("registration", 1),
        },
        "_other_extra_draw_permit": {
            "sdn": ("registration", 1),
        },
        "_pa_targets": {
            "pa": ("registration", 3),
        },
        "_scanlink_extra_ok": {
            "sdn": ("registration", 1),
        },
        "_td_combat_ready": {
            "td": ("registration", 1),
        },
        "_x89_ready": {
            "x89c4": ("registration", 1),
        },
        "_x89_prevention_ready": {
            "x89c4": ("registration", 1),
        },
        "_amd_reroll_ready": {
            "amd": ("registration", 1),
        },
        "_dxa_place": {
            "dxa": ("registration", 1),
        },
        "antimass_retreat_penalty": {
            "amd": ("registration", 2),
        },
        "antimass_reroll": {
            "amd": ("registration", 4),
        },
        "assault_cannon_round": {
            "asc": ("registration", 3),
        },
        "dacxive_pax_destroyed": {
            "dxa": ("registration", 2),
        },
        "dacxive_pax_win": {
            "dxa": ("registration", 2),
        },
        "duranium_armor": {
            "da": ("registration", 2),
        },
        "fleet_logistics_pax": {
            "fl": ("registration", 3),
        },
        "fleet_logistics_pax_inputs": {
            "fl": ("registration", 1),
        },
        "graviton_planetary_shield": {
            "gls": ("registration", 2),
        },
        "gravity_drive_exhaust": {
            "gd": ("registration", 4),
        },
        "gravity_drive_move": {
            "gd": ("registration", 3),
        },
        "gravity_drive_ready": {
            "gd": ("registration", 3),
        },
        "hyper_metabolism_pax": {
            "hm": ("registration", 3),
        },
        "hyper_metabolism_pax_inputs": {
            "tactical": ("display", 1),
        },
        "hyper_metabolism_ready_cost": {
            "hm": ("registration", 4),
        },
        "integrated_economy_pax": {
            "ie": ("registration", 4),
        },
        "integrated_economy_pax_inputs": {
            "ie": ("registration", 2),
        },
        "magen_hits": {
            "md": ("registration", 2),
        },
        "magen_space_cannon": {
            "md": ("registration", 2),
        },
        "magen_war_sun": {
            "md": ("registration", 2),
        },
        "neural_motivator_hand_limit": {
            "nm": ("registration", 2),
        },
        "psychoarchaeology_pax": {
            "pa": ("registration", 2),
        },
        "psychoarchaeology_pax_inputs": {
            "pa": ("registration", 1),
        },
        "scanlink_extra_draw": {
            "sdn": ("registration", 2),
        },
        "scanlink_extra_draw_cost": {
            "sdn": ("registration", 3),
        },
        "sling_relay_pax": {
            "sr": ("registration", 3),
        },
        "sling_relay_pax_inputs": {
            "sr": ("registration", 1),
        },
        "space_dock_two_home": {
            "sd2": ("registration", 2),
        },
        "transit_diodes_combat": {
            "td": ("registration", 3),
        },
        "x89_pax_destroy": {
            "x89c4": ("registration", 3),
        },
        "x89_pax_prevent": {
            "x89c4": ("registration", 3),
        },
    },
    "src/core/legendary_planets.py": {
        "<module>": {
            "mr": ("display", 1),
        },
    },
    "src/core/milty_slices.py": {
        "<module>": {
            "emelpar": ("display", 1),
        },
        "_legendary_bonus": {
            "emelpar": ("display", 1),
        },
    },
    "src/core/movement.py": {
        "fire_ships_moved": {
            "tactical": ("display", 1),
        },
    },
    "src/core/objective_events.py": {
        "<module>": {
            "btv": ("registration", 1),
            "dp": ("registration", 1),
            "dyp": ("registration", 1),
            "sar": ("registration", 1),
            "uf": ("registration", 1),
        },
        "_dyp_ship_goal": {
            "dyp": ("registration", 1),
        },
        "on_combat_end": {
            "btv": ("registration", 4),
            "dyp": ("registration", 5),
            "sar": ("registration", 3),
            "uf": ("registration", 3),
        },
        "on_laws_changed": {
            "dp": ("registration", 3),
        },
    },
    "src/core/objective_payment.py": {
        "<module>": {
            "centralize_trade": ("registration", 1),
            "galvanize": ("registration", 1),
            "golden_age": ("registration", 1),
            "lead": ("registration", 1),
            "manipulate_law": ("registration", 1),
            "monument": ("registration", 1),
            "sway_council": ("registration", 1),
            "trade_routes": ("registration", 1),
            "dhw": ("registration", 1),
            "fsn": ("registration", 1),
        },
        "auto_payment": {
            "tactical": ("display", 2),
        },
    },
    "src/core/objective_progress.py": {
        "<module>": {
            "amass_wealth": ("registration", 3),
            "ancient_monuments": ("registration", 1),
            "ans": ("registration", 3),
            "become_legend": ("registration", 3),
            "btgk": ("registration", 3),
            "btv": ("registration", 1),
            "centralize_trade": ("registration", 2),
            "command_armada": ("registration", 3),
            "control_borderlands": ("registration", 3),
            "deep_space": ("registration", 3),
            "develop": ("registration", 3),
            "diversify": ("registration", 3),
            "dp": ("registration", 3),
            "dyp": ("registration", 1),
            "eh": ("registration", 3),
            "engineer_marvel": ("registration", 3),
            "expand_borders": ("registration", 3),
            "fc": ("registration", 2),
            "fwm": ("registration", 3),
            "galvanize": ("registration", 2),
            "gamf": ("registration", 3),
            "golden_age": ("registration", 2),
            "hrm": ("registration", 3),
            "intimidate": ("registration", 3),
            "lead": ("registration", 2),
            "lsc": ("registration", 3),
            "make_history": ("registration", 3),
            "manipulate_law": ("registration", 2),
            "master_science": ("registration", 3),
            "mlp": ("registration", 3),
            "monument": ("registration", 2),
            "mtm": ("registration", 3),
            "outer_rim": ("registration", 3),
            "raise_fleet": ("registration", 3),
            "revolutionize": ("registration", 3),
            "sai": ("registration", 3),
            "sar": ("registration", 1),
            "sb": ("registration", 3),
            "subdue": ("registration", 3),
            "sway_council": ("registration", 2),
            "te": ("registration", 3),
            "trade_routes": ("registration", 2),
            "uf": ("registration", 1),
            "vast_reserves": ("registration", 3),
            "vast_territories": ("registration", 3),
            "build_defenses": ("registration", 3),
            "infrastructure": ("registration", 3),
            "massive_cities": ("registration", 3),
            "protect_border": ("registration", 3),
            "pem": ("registration", 4),
            "dhw": ("registration", 4),
            "fsn": ("registration", 4),
        },
        "_official_threshold": {
            "fc": ("registration", 1),
        },
        "_p_command_tokens": {
            "tactical": ("display", 1),
        },
    },
    "src/core/objectives.py": {
        "record_foreign_secret": {
            "secret": ("display", 1),
        },
        "score_public": {
            "secret": ("display", 1),
        },
    },
    "src/core/planet_stats.py": {
        "<module>": {
            "dmz": ("display", 1),
        },
        "is_demilitarized": {
            "dmz": ("display", 1),
        },
    },
    "src/core/player_undo.py": {
        "batch_tag": {
            "tactical": ("display", 1),
        },
    },
    "src/core/production.py": {
        # T-0110: the PAX Sarween Tools second clause (the constant keys the exhaust);
        # T-0206: the PAX Integrated Economy fresh placement (same pattern).
        "<module>": {
            "ie": ("registration", 1),
            "st": ("registration", 1),
        },
        "integrated_economy_allowance": {
            "ie": ("ownership", 1),
        },
        "integrated_economy_pax": {
            "ie": ("registration", 1),
        },
        "produce": {
            "st": ("registration", 1),
        },
        "sarween_ready": {
            "st": ("registration", 2),
        },
        "sarween_pax": {
            "st": ("registration", 1),
        },
    },
    "src/core/retreat.py": {
        "<module>": {
            "tactical": ("display", 1),
        },
    },
    "src/core/space_cannon.py": {
        "<module>": {
            "gls": ("display", 2),
        },
        "_gls_official": {
            "gls": ("gated", 1),
        },
        "_gls_pax": {
            "gls": ("gated", 3),
        },
        "assign_hits": {
            "gls": ("display", 1),
        },
        "fire_offense": {
            "gls": ("ownership", 3),
        },
        "gls_exhaust_available": {
            "gls": ("ownership", 2),
        },
    },
    "src/core/status_phase.py": {
        "complete_status": {
            "tactical": ("display", 1),
        },
        "redistribute": {
            "tactical": ("display", 1),
        },
        "score_objective": {
            "secret": ("display", 1),
        },
    },
    "src/core/strategic_action.py": {
        "<module>": {
            "tactical": ("display", 1),
        },
        "_token_unpayable": {
            # internal window tag written by the _crisis outcome hook ("agenda": "crisis"),
            # not a component lookup; that hook's registration gates the behaviour.
            "crisis": ("display", 1),
        },
    },
    "src/core/strategy_cards/common.py": {
        "<module>": {
            "dmz": ("display", 1),
        },
        "structure_problem": {
            "dmz": ("display", 1),
        },
    },
    "src/core/strategy_cards/warfare.py": {
        "_options": {
            "tactical": ("display", 1),
        },
        "redistribute": {
            "tactical": ("display", 1),
        },
    },
    "src/core/tactical.py": {
        "_activate_own_token": {
            "tactical": ("display", 2),
        },
        "activate_system": {
            "tactical": ("display", 3),
        },
    },
    "src/core/tech_effects.py": {
        "<module>": {
            "amd": ("registration", 1),
            "asc": ("registration", 1),
            "da": ("registration", 1),
            "dxa": ("registration", 1),
            "fl": ("registration", 1),
            "gd": ("registration", 1),
            "gls": ("registration", 1),
            "hm": ("registration", 1),
            "ie": ("registration", 1),
            "inf2": ("registration", 1),
            "lwd": ("registration", 1),
            "md": ("registration", 1),
            "nm": ("registration", 1),
            "pa": ("registration", 1),
            "pi": ("registration", 1),
            "ps": ("registration", 1),
            "sar": ("registration", 1),
            "sd2": ("registration", 1),
            "sdn": ("registration", 1),
            "sr": ("registration", 1),
            "st": ("registration", 1),
            "td": ("registration", 1),
            "x89c4": ("registration", 1),
        },
    },
    "src/engine/actions.py": {
        "<module>": {
            "secret": ("display", 1),
        },
    },
    "src/engine/legal.py": {
        "_status_phase": {
            "tactical": ("display", 1),
        },
        "_status_scores": {
            "secret": ("display", 1),
        },
    },
    "src/engine/legal_components.py": {
        "_cheapest_payment": {
            "secret": ("display", 2),
        },
    },
    "src/engine/legal_strategy.py": {
        "<module>": {
            "tactical": ("display", 1),
        },
        "_all_in": {
            "tactical": ("display", 3),
        },
        "_even_split": {
            "tactical": ("display", 3),
        },
        "_pool_distributions": {
            "tactical": ("display", 3),
        },
        "leadership_secondary": {
            "tactical": ("display", 1),
        },
        "status_redistributions": {
            "tactical": ("display", 3),
        },
    },
    "src/engine/simulate.py": {
        "_draw_decks": {
            "secret": ("display", 1),
        },
        "_draw_hands": {
            "secret": ("display", 10),
        },
        "_located_ids": {
            "secret": ("display", 6),
        },
        "_pools": {
            "secret": ("display", 1),
        },
    },
}


# T-0114 (PAX faction technologies): every read below is a registration or an ownership read of
# the card the function implements/uses (``covers=``/``variant=`` keys, "do you own it", exhaust).
# Merged over ``_ALLOWED`` so two lanes editing this guard at once never overwrite each other.
_T0114: dict[str, dict[str, dict[str, int]]] = {
    "src/core/card_amounts.py": {
        "<module>": {"ic": 1, "l4": 2, "lgf": 2, "pm": 2},
    },
    "src/core/hooks/factions/arborec.py": {
        "<module>": {"bio": 2},
        "_bio_pax_ready": {"bio": 2},
        "bioplasmosis_pax": {"bio": 4},
        "bioplasmosis_production_cost": {"bio": 3},
    },
    "src/core/hooks/factions/argent.py": {
        "<module>": {"ah": 3},
        "_ah_allow_ready": {"ah": 1},
        "_ah_move_ready": {"ah": 2},
        "hololattice_allow": {"ah": 3},
        "hololattice_blocks_pax": {"ah": 2},
        "hololattice_leaves_token_systems": {"ah": 2},
        "hololattice_move": {"ah": 3},
    },
    "src/core/hooks/factions/ghost.py": {
        "dimensional_splicer_pax": {"ds": 3},
    },
    "src/core/hooks/factions/hacan.py": {
        "<module>": {"pm": 2},
        "_biomes_other_inputs": {"pm": 1},
        "production_biomes_pax": {"pm": 6},
    },
    "src/core/hooks/factions/jolnar.py": {
        "_scc_pax_ready": {"scc": 2},
        "conduit_pax_adjacency": {"scc": 1},
        "spatial_conduit_pax": {"scc": 3},
    },
    "src/core/hooks/factions/l1z1x.py": {
        "<module>": {"is": 3},
        "_inheritance_ready": {"is": 2},
        "inheritance_systems_pax_gain": {"is": 4},
    },
    "src/core/hooks/factions/letnev.py": {
        "l4_disruptors_pax": {"l4": 3},
    },
    "src/core/hooks/factions/muaat.py": {
        "<module>": {"mr": 4},
        "_magmus_commodity_ready": {"mr": 1},
        "magmus_reactor_commodity": {"mr": 3},
    },
    "src/core/hooks/factions/sardakk.py": {
        "<module>": {"vpw": 5},
        "_vpw_commit_window": {"vpw": 1},
        "valkyrie_commit_pax": {"vpw": 1},
    },
    "src/core/hooks/factions/winnu.py": {
        "<module>": {"htp": 3, "lgf": 2},
        "_lgf_link_ready": {"lgf": 2},
        "hegemonic_trade_policy_pax": {"htp": 1},
        "htp_swapped_pax": {"htp": 1},
        "lazax_gate_pax_action": {"lgf": 7},
        "lazax_gate_pax_adjacency": {"lgf": 1},
        "lazax_gate_pax_link": {"lgf": 3},
    },
    "src/core/hooks/factions/xxcha.py": {
        "_instinct_pax_ready": {"it": 2},
        "_instinct_pax_window": {"it": 1},
        "instinct_canceller_pax": {"it": 2},
        "instinct_training_pax": {"it": 1},
    },
    "src/core/hooks/factions/yin.py": {
        "<module>": {"ic": 2, "yso": 3},
        "_ic_max_ships": {"ic": 1},
        "impulse_core_pax": {"ic": 4},
        "impulse_pax_hits": {"ic": 3},
        "yin_spinner_research_commodities": {"yso": 2},
    },
    "src/core/hooks/technologies_pax.py": {
        "<module>": {
            "ah": 1, "bio": 1, "ds": 1, "htp": 1, "ic": 1, "is": 1, "it": 1, "l4": 1,
            "lgf": 1, "mr": 1, "pm": 1, "scc": 1, "vpw": 1, "yso": 1,
        },
    },
}


# T-0125 (Absol laws with control tokens): every read of a replaced law id by the batch-3 hooks,
# `core.law_tokens` and the readers they touch. It overrides an older entry for the same key.
_T0125: dict[str, dict[str, dict[str, tuple[ClassName, int]]]] = {
    "src/core/agenda_phase.py": {
        "_planets_of": {
            "rep_govt": ("display", 1),
        },
    },
    "src/core/hooks/agendas_laws.py": {
        "_articles": {
            "articles_war": ("registration", 2),
        },
    },
    "src/core/hooks/agendas_pax_3.py": {
        "<module>": {
            "articles_war": ("registration", 2),
            "censure": ("registration", 1),
            "checks": ("registration", 3),
            "nexus": ("registration", 1),
            "regulations": ("registration", 1),
            "rep_govt": ("registration", 1),
            "sanctions": ("registration", 1),
            "shared_research": ("registration", 2),
            "travel_ban": ("registration", 1),
            "warrant": ("registration", 5),
        },
        "_committee_ready": {
            "committee": ("registration", 1),
        },
        "_limits_note_inputs": {
            "gift": ("display", 1),
        },
        "_warrant_return": {
            "warrant": ("registration", 2),
        },
        "_warrant_take_effect": {
            "warrant": ("registration", 1),
        },
        "_warrant_takers": {
            "warrant": ("registration", 1),
        },
        "_warrant_take": {
            "warrant": ("registration", 2),
        },
        "shared_explore": {
            "shared_research": ("registration", 1),
        },
        "articles_against": {
            "articles_war": ("registration", 1),
        },
        "articles_for": {
            "articles_war": ("registration", 2),
        },
        "censure": {
            "censure": ("registration", 1),
        },
        "censure_ban": {
            "censure": ("registration", 3),
        },
        "censure_lost": {
            "censure": ("registration", 3),
        },
        "censure_speaker": {
            "censure": ("registration", 3),
        },
        "checks_against": {
            "checks": ("registration", 1),
        },
        "checks_for": {
            "checks": ("registration", 2),
        },
        "committee_choose": {
            "committee": ("registration", 4),
        },
        "committee_elected": {
            "committee": ("registration", 2),
        },
        "limits_note": {
            "gift": ("display", 1),
        },
        "nexus_against": {
            "nexus": ("registration", 1),
        },
        "nexus_blocked": {
            "nexus": ("registration", 4),
        },
        "regulations_against": {
            "regulations": ("registration", 2),
        },
        "regulations_cap": {
            "regulations": ("registration", 5),
        },
        "regulations_for": {
            "regulations": ("registration", 4),
        },
        "rep_govt_against": {
            "rep_govt": ("registration", 1),
        },
        "rep_govt_end": {
            "rep_govt": ("registration", 2),
        },
        "rep_govt_exhaust": {
            "rep_govt": ("registration", 2),
        },
        "rep_govt_for": {
            "rep_govt": ("registration", 1),
        },
        "rep_govt_votes": {
            "rep_govt": ("registration", 3),
        },
        "sanctions_against": {
            "sanctions": ("registration", 2),
        },
        "sanctions_for": {
            "sanctions": ("registration", 2),
        },
        "sanctions_limit": {
            "sanctions": ("registration", 5),
        },
        "shared_against": {
            "shared_research": ("registration", 1),
        },
        "shared_for": {
            "shared_research": ("registration", 1),
        },
        "shared_ignore_anomalies": {
            "shared_research": ("registration", 3),
        },
        "travel_ban_against": {
            "travel_ban": ("registration", 1),
        },
        "travel_ban_blocked": {
            "travel_ban": ("registration", 4),
        },
        "travel_ban_for": {
            "travel_ban": ("registration", 2),
        },
        "warrant_elected": {
            "warrant": ("registration", 4),
        },
    },
    "src/core/law_tokens.py": {
        "<module>": {
            "articles_war": ("registration", 2),
            "checks": ("registration", 2),
            "nexus": ("registration", 1),
            "regulations": ("registration", 1),
            "sanctions": ("registration", 1),
            "travel_ban": ("registration", 2),
            "warrant": ("registration", 1),
        },
        "can_spend_nexus": {
            "nexus": ("registration", 3),
        },
        "spend_law": {
            "nexus": ("registration", 1),
        },
        "spend_nexus": {
            "nexus": ("registration", 3),
        },
    },
    "src/engine/legal.py": {
        "_law_token_spends": {
            "nexus": ("display", 2),
        },
    },
}


# T-0116 (PAX mechs and breakthroughs): the PAX hooks of the eight mechs and the three breakthroughs
# key their registrations / Activity notes / card-text lookups by the replaced ids; the two scopes
# that read the PAX gate itself are ``gated``. The entries it replaces were removed from
# ``_ALLOWED``, so every key here has one number.
_T0116: dict[str, dict[str, dict[str, tuple[ClassName, int]]]] = {
    "src/core/hooks/factions/arborec.py": {
        "<module>": {"arborec_mech": ("registration", 3)},
        "letani_is_a_structure": {"arborec_mech": ("registration", 2)},
        "letani_not_from_space_docks": {"arborec_mech": ("registration", 2)},
        "letani_stays_on_its_planet": {"arborec_mech": ("registration", 2)},
    },
    "src/core/hooks/factions/firmament.py": {
        "<module>": {"firmament_mech": ("registration", 1)},
    },
    "src/core/hooks/factions/mentak.py": {
        "<module>": {"mentak_mech": ("registration", 2)},
        "moll_terminus_system": {"mentak_mech": ("registration", 2)},
        "moll_terminus_trade_goods": {"mentak_mech": ("registration", 5)},
    },
    "src/core/hooks/factions/sardakk.py": {
        "_pax_hit_count": {"sardakk_mech": ("registration", 1)},
        "valkyrie_destroyed_hit": {"sardakk_mech": ("registration", 3)},
        "valkyrie_exoskeleton_pax": {"sardakk_mech": ("registration", 2)},
        "valkyrie_infantry_bonus": {"sardakk_mech": ("registration", 3)},
        "valkyrie_space_combat_fought": {"sardakk_mech": ("registration", 2)},
    },
    "src/core/hooks/factions/winnu.py": {
        "<module>": {"winnu_mech": ("registration", 4)},
        "_pax_reclaimer": {"winnu_mech": ("gated", 1)},
        "reclaimer": {"winnu_mech": ("registration", 3)},
    },
    "src/core/hooks/factions/xxcha.py": {
        "<module>": {"xxchabt": ("registration", 1)},
        "archons_gift_secondary": {"xxchabt": ("registration", 2)},
        "archons_gift_swap": {"xxchabt": ("registration", 2)},
    },
    "src/core/hooks/factions/yin.py": {
        "<module>": {"yin_mech": ("registration", 4)},
        "_mech_version": {"yin_mech": ("gated", 2)},
        "indoctrination_cost": {"yin_mech": ("registration", 1)},
    },
}


# T-0126 (heavy Absol agendas): the batch-4 hooks key their registrations / Activity notes /
# card-text lookups by the replaced ids of the three cards that keep the official id.
_T0126: dict[str, dict[str, dict[str, tuple[ClassName, int]]]] = {
    "src/core/hooks/agendas_pax_4.py": {
        "<module>": {
            "covert": ("registration", 1),  # T-0191: the PAX Covert Legislation delta
            "defense_act": ("registration", 4),
            "rearmament": ("registration", 5),
            "revolution": ("registration", 2),
        },
        "_worth_six_run": {
            "revolution": ("registration", 1),
        },
        "_revolution_threshold": {
            "revolution": ("registration", 1),
        },
        "defense_for": {
            "defense_act": ("registration", 4),
        },
        "defense_extra_pds": {
            "defense_act": ("registration", 4),
        },
        "defense_note": {
            "defense_act": ("registration", 3),
        },
        "defense_note_choice": {
            "defense_act": ("registration", 1),
        },
        "rearm_against_tokens": {
            "rearmament": ("registration", 5),
        },
        "rearm_extra": {
            "rearmament": ("registration", 4),
        },
        "revolution_against": {
            "revolution": ("registration", 1),
        },
        "revolution_against_exhaust": {
            "revolution": ("registration", 1),
        },
        "revolution_double_prerequisites": {
            "revolution": ("registration", 3),
        },
        "revolution_for": {
            "revolution": ("registration", 2),
        },
    },
}


# T-0196 (the three agendas that were text only): every read of the replaced id is the PAX module
# registering its own card - hook sources, ``covers=``, law ids and the card-text lookups.
_T0196: dict[str, dict[str, dict[str, tuple[ClassName, int]]]] = {
    "src/core/hooks/agendas_pax_5.py": {
        "<module>": {
            "unconventional": ("registration", 2),
            "wormhole_recon": ("registration", 2),
            "wormhole_research": ("registration", 2),
        },
        "_measures_token_inputs": {
            "unconventional": ("registration", 1),
        },
        "_recon_place_step": {
            "wormhole_recon": ("registration", 1),
        },
        "_wh_destroy_count": {
            "wormhole_research": ("registration", 1),
        },
        "_wh_offer_gain": {
            "wormhole_research": ("registration", 1),
        },
        "_wh_research_step": {
            "wormhole_research": ("registration", 1),
        },
        "_wh_returned_tokens": {
            "wormhole_research": ("registration", 1),
        },
        "_wormhole_prereq_cap": {
            "wormhole_research": ("registration", 1),
        },
        "measures_against_discard": {
            "unconventional": ("registration", 3),
        },
        "measures_against_exhaust": {
            "unconventional": ("registration", 2),
        },
        "measures_for_draw": {
            "unconventional": ("registration", 4),
        },
        "measures_for_token": {
            "unconventional": ("registration", 4),
        },
        "recon_against": {
            "wormhole_recon": ("registration", 1),
        },
        "recon_commodity": {
            "wormhole_recon": ("registration", 7),
        },
        "recon_for": {
            "wormhole_recon": ("registration", 5),
        },
        "recon_swap": {
            "wormhole_recon": ("registration", 3),
        },
        "recon_swap_cut": {
            "wormhole_recon": ("registration", 3),
        },
        "wh_against_token": {
            "wormhole_research": ("registration", 4),
        },
        "wh_destroy": {
            "wormhole_research": ("registration", 4),
        },
        "wh_for": {
            "wormhole_research": ("registration", 2),
        },
        "wh_gain": {
            "wormhole_research": ("registration", 1),
        },
    },
}


def _expected() -> dict[tuple[str, str, str], tuple[str, int]]:
    expected: dict[tuple[str, str, str], tuple[str, int]] = {
        (file, scope, literal): (class_name, count)
        for file, scopes in _ALLOWED.items()
        for scope, literals in scopes.items()
        for literal, (class_name, count) in literals.items()
    }
    for file, scopes in _T0114.items():
        for scope, literals in scopes.items():
            for literal, count in literals.items():
                expected[(file, scope, literal)] = ("registration", count)
    for file_, scopes_ in _T0125.items():
        for scope_, literals_ in scopes_.items():
            for literal_, (class_, count_) in literals_.items():
                expected[(file_, scope_, literal_)] = (class_, count_)
    for file_6, scopes_6 in _T0116.items():
        for scope_6, literals_6 in scopes_6.items():
            for literal_6, (class_6, count_6) in literals_6.items():
                expected[(file_6, scope_6, literal_6)] = (class_6, count_6)
    for file_7, scopes_7 in _T0126.items():
        for scope_7, literals_7 in scopes_7.items():
            for literal_7, (class_7, count_7) in literals_7.items():
                expected[(file_7, scope_7, literal_7)] = (class_7, count_7)
    for file_8, scopes_8 in _T0196.items():
        for scope_8, literals_8 in scopes_8.items():
            for literal_8, (class_8, count_8) in literals_8.items():
                expected[(file_8, scope_8, literal_8)] = (class_8, count_8)
    return expected


def test_every_occurrence_is_classified_with_its_count() -> None:
    """A new, moved or duplicated read of a replaced id fails until it is classified here."""
    expected = _expected()
    problems = []
    for key, count in sorted(OCCURRENCES.items()):
        known = expected.get(key)
        if known is None:
            problems.append(f"{key[0]}:{key[1]} {key[2]!r} x{count} is not classified")
        elif known[1] != count:
            problems.append(
                f"{key[0]}:{key[1]} {key[2]!r} expected x{known[1]}, found x{count}"
            )
    assert problems == [], (
        "Replaced-id reads are not classified/counted in _ALLOWED: "
        + "; ".join(problems)
        + ". Gate the read if it is a behaviour check, or add its class (T-0107)."
    )


def test_allowlist_has_no_stale_entries() -> None:
    problems = []
    for key, (class_name, count) in sorted(_expected().items()):
        file, scope, literal = key
        if class_name not in CLASSES:
            problems.append(f"{file}:{scope} {literal!r}: unknown class {class_name!r}")
        if literal not in PAX_REPLACED_IDS:
            problems.append(f"{file}:{scope} {literal!r} is no longer a replaced id")
        if key not in OCCURRENCES:
            problems.append(f"{file}:{scope} {literal!r} is no longer used")
        if count < 1:
            problems.append(f"{file}:{scope} {literal!r} has a non-positive count")
    assert problems == [], "Stale allowlist entries: " + "; ".join(problems)


def test_every_listed_file_exists() -> None:
    missing = [file for file in _ALLOWED if not (_REPO_ROOT / file).is_file()]
    assert missing == [], missing


def test_gated_entries_call_the_gate_for_their_component_key() -> None:
    """``gated`` is verified, not a label: the scope must ask the PAX gate for that key."""
    problems = []
    for key, (class_name, _count) in sorted(_expected().items()):
        file, scope, literal = key
        if class_name == "gated" and not _gated_by_ast(file, scope, literal):
            problems.append(f"{file}:{scope} reads {literal!r} without a matching gate call")
    assert problems == [], (
        "Entries classified 'gated' do not gate that component's key: " + "; ".join(problems)
    )


@pytest.mark.parametrize(
    ("file", "scope", "literal"),
    [
        ("src/core/hooks/factions/mentak.py", "pillage_reason", "pop"),
        ("src/core/hooks/factions/nekro.py", "antivirus_protects", "antivirus"),
        ("src/core/hooks/factions/arborec.py", "_mech_deploy_active", "arborec_mech"),
        ("src/core/agenda_phase.py", "_open_top_agenda", "covert"),
        ("src/core/space_cannon.py", "_gls_official", "gls"),
    ],
)
def test_the_class_a_reads_are_gated(file: str, scope: str, literal: str) -> None:
    """T-0107: Pillage, Singularity, Mitosis and the two core gates read the id through the gate."""
    assert _ALLOWED[file][scope][literal][0] == "gated"
    assert _gated_by_ast(file, scope, literal)


def test_the_scan_sees_a_known_read() -> None:
    """Self-test: the walker really visits the files (a deliberately added read must fail)."""
    assert OCCURRENCES[("src/core/hooks/factions/mentak.py", "pillage_reason", "pop")] == 2
    assert OCCURRENCES[("src/core/hooks/factions/mentak.py", MODULE, "pop")] == 1


def test_the_guard_uses_the_live_pax_catalogue() -> None:
    assert len(PAX_REPLACED_IDS) > 200
    assert {"pop", "antivirus", "arborec_mech", "dmz"} <= PAX_REPLACED_IDS


def test_pax_attaches_dmz_so_display_is_the_honest_class() -> None:
    """Review finding: the premise for ``gated-upstream`` fails - a PAX game still attaches dmz.

    ``tests/test_pax_gate_exploration_tech.py`` pins the same behaviour. If it ever changes, the
    DMZ reads become state only a gated card can create and must be reclassified.
    """
    from src.core import exploration, planet_stats, rules_hooks
    from tests.test_exploration import _CULT, _state, _with_card

    pax = StaticDataRegistry(content_set=variants.PAX)
    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(pax)
    try:
        state = exploration.resolve(
            _with_card(_state(planets={_CULT: {"infantry": 1}}), pax, "Demilitarized Zone"),
            pax,
            "attach_space",
        )
    finally:
        rules_hooks.bind_registry(previous)
    assert state.planet_attachments == {_CULT: ["dmz"]}
    assert planet_stats.is_demilitarized(state, _CULT) is True
