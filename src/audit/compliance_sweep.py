"""Compliance sweep (T-0254): one list per content set of broken / untested / ok components.

The user asks one question without playing a game: which cards, leaders, technologies, notes,
relics, agendas and abilities do not do what their text says, or cannot be used by a human
player? The answer is spread over the guards and reports; this module runs them and merges the
result into ``docs/audit/2026-12-09/COMPLIANCE_OFFICIAL.md`` and ``COMPLIANCE_PAX.md``
(``uv run python -m src.audit.compliance_sweep --write``).

Every cell comes from an existing source; the guard readers are reused, not copied:

* the component universe - ``hook_coverage.collect_rows`` (action cards, relics, promissory
  notes, exploration, galactic events, leaders, abilities, technologies, breakthroughs, faction
  units, legendary planets) plus the catalog categories hook coverage does not visit (objectives,
  attachments, generic cards, every agenda, border anomalies). Only the token and deck tables are
  skipped: they are board objects, no card text;
* the card text - the catalog; an agenda keeps its ``target`` clause (Covert Legislation carries
  its whole text there);
* implemented / not implemented - ``rules_hooks.covered_components(registry)`` plus every hook
  whose source is the component itself (``hook_component_key``, gated by
  ``variant_active_for``) - a unit ability implemented under its own source but without
  ``covers`` counts;
* the player inputs - ``rules_hooks.inputs_for`` (plus the technology ability of
  ``register_ability``);
* the UI channel and the dead-window lists - ``timing_reach.analyse`` (RULES.md 54.8), plus the
  two PAX shapes the static analysis cannot see (a ``window_use`` of the version in play and a
  note the engine applies without a hand play - :func:`_apply_reach`, T-0280);
* the flow scenario and the faction component kinds - ``tests.factions.test_flow_coverage``,
  counted per content set (T-0452): unprefixed ``@covers`` keys credit the official set, ``pax:``
  keys credit the PAX set, and an unprefixed key credits a PAX component only when its PAX text
  (the sweep's catalog body) is identical to the official one;
* the ruling test and the ``gap`` / ``requires`` counts - ``tests.test_ruling_coverage``
  (its ``marked_ids`` / ``statuses``) with the contract of ``tests/rulings.py``. A status is
  NOT a test: a ``gap`` or ``na`` entry never makes a component ``ok``. In the PAX set only,
  a ``@pax_ruling`` test (``tests.test_pax_ruling_coverage.marked_ids``, T-0453) likewise
  credits the components its corpus point names - the point's guard-validated ``card``
  ``src`` tokens, resolved through the registry's variant ``id_map``; a PAX status
  (``covered-by-flow`` / ``todo`` / ``not-engine``) credits nothing;
* the exploration archetype tests - the explicit ``ARCHETYPE_COVERS`` mappings of
  ``tests/test_exploration.py`` and ``tests/rulings_general/test_rulings_exploration.py``
  (T-0428): their tirules sections are empty, so no ``@ruling`` ID exists to credit them;
  each test names the explore ids it proves instead of a fuzzy name match;
* the PAX status - ``variants.pax_component_status`` (R67.8), and the card-level counts come
  from ``pax_coverage`` so the report matches ``docs/PAX_COVERAGE.md``; the PAX corpus guard is
  ``tests/test_pax_ruling_coverage.py``;
* the text pin state - ``text_pins.check`` for the component key (T-0828): ``ok`` /
  ``unverified`` / ``text_changed``, a separate field on each row so the severity classes and
  the ``broken`` / ``untested`` counts do not move; a pin key the catalog no longer has is
  carried in ``Sweep.stale_pins``. A missing or unreadable pins file counts as no pins (every
  catalog component ``unverified``) instead of aborting the sweep.

This is a developer report: it reads the guard helpers and test decorators statically/through
their public functions, never executes a scenario. ``src/core``, ``src/api`` and ``src/engine``
never import it.

The reachable universe (T-0261) answers "what in the game I play does not work": severity
buckets apply only to catalog entries a faction of the content set or a deck really uses (see
:func:`reachable_universe`). Entries outside it are listed separately and never count as
``broken``:

* **not-used** - no faction list and no deck references the entry: ``replaced by `<id>``` (the
  content set uses a newer entry of the same category and card family), ``superseded by <winner>``
  (the engine declares the entry superseded by errata, ``rules_hooks.declare_superseded`` - it
  stays ``not-used`` even when an old deck still lists it), a homebrew entry whose faction has no
  data in the content set, or no reference at all;
* **token-of** - the entry is the token/marker of a used component (same name in another
  category, such as ``void_tether`` <-> ``empyreanbt``); reported under that component.

Severity and the review buckets (Step 1 of the ticket):

* **broken** - the text has a game effect but the engine registers nothing for the component, or
  its window can never reach the player (a ``timing_reach`` dead hook / dead hand card / dead
  effect), or the effect has no channel at all. A finding, never something fixed here;
* **untested** - it works, but no API flow scenario and no ``@ruling`` test names it;
* **ok** - it works and a test names it;
* **via-unit** - a unit ability the engine implements through a unit-source hook or through the
  upgrade technology of the unit (the unit key itself has no channel), or the inverse: a generic
  unit-upgrade technology whose printed attributes live on its upgraded II unit (T-0362): listed,
  not broken;
* **inline** - the component id is a string literal in a ``src/core`` rule module (the effect is
  implemented inline) but there is no coverage key: HOOK-CANDIDATE, listed for review. Objectives
  are the exception (T-0451): they are implemented inline and evaluated automatically, so they are
  counted ``ok`` / ``untested`` by whether a ruling test names them, never ``inline``;
* **off-deck** - a catalog agenda the content set does not put in its agenda deck: not playable,
  so not a fix ticket;
* **no-effect** - the card text declares that it has no effect (mutated plot cards);
* **no-text** - the catalog carries no card text (structural data such as attachment modifiers).

A component action ("ACTION:" on the card, RULES.md 31.8) is a channel ``timing_reach`` does not
model (there is no timing window to open): the sweep asks the core dispatch (the action card
timing spec, ``effect_for`` of a technology or a frontier card, ``relic_actions``,
``planet_abilities``, ``promissory_play``, ``faction_components.is_action``) and reports it as
channel ``action``.
"""

from __future__ import annotations

import argparse
import ast
import io
import json
import subprocess
import sys
from collections import Counter, defaultdict
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from src.audit.text_pins import PinIssue, PinKind

from src.audit import hook_coverage, pax_coverage, timing_catalog, timing_reach
from src.core import (
    faction_components,
    planet_abilities,
    promissory_play,
    relic_actions,
    rules_hooks,
    variants,
)
from src.core.component_loader import Exclusion
from src.core.components import ComponentBase, ComponentCategory, ComponentRef
from src.core.registry import StaticDataRegistry
from src.core.timing_spec import TriggerKind

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "src" / "core"
DOC_DIR = ROOT / "docs" / "audit" / "2026-12-09"
REPORT_PATHS: Mapping[str, Path] = {
    variants.OFFICIAL: DOC_DIR / "COMPLIANCE_OFFICIAL.md",
    variants.PAX: DOC_DIR / "COMPLIANCE_PAX.md",
}

BROKEN = "broken"
UNTESTED = "untested"
OK = "ok"
VIA_UNIT = "via-unit"
INLINE = "inline"
OFF_DECK = "off-deck"
NO_EFFECT = "no-effect"
NO_TEXT = "no-text"
UNUSED = "not-used"
TOKEN_OF = "token-of"
# Default text pin state of a row (T-0828); issue states are ``text_pins.PinKind`` spellings.
PIN_OK: Literal["ok"] = "ok"
SEVERITIES = (
    BROKEN,
    UNTESTED,
    OK,
    VIA_UNIT,
    INLINE,
    OFF_DECK,
    NO_EFFECT,
    NO_TEXT,
    UNUSED,
    TOKEN_OF,
)

# Catalog categories hook coverage does not visit (added here) and the structural ones it skips.
_EXTRA_CATALOG: tuple[ComponentCategory, ...] = (
    ComponentCategory.PUBLIC_OBJECTIVE,
    ComponentCategory.SECRET_OBJECTIVE,
    ComponentCategory.ATTACHMENT,
    ComponentCategory.GENERIC_CARD,
    ComponentCategory.AGENDA,
    ComponentCategory.BORDER_ANOMALY,
)
_SKIPPED_CATALOG: tuple[ComponentCategory, ...] = (
    ComponentCategory.TOKEN,
    ComponentCategory.DECK,
)

# Objective categories (T-0451): implemented inline, counted ok/untested by ruling test.
_OBJECTIVE_CATEGORIES: tuple[ComponentCategory, ...] = (
    ComponentCategory.PUBLIC_OBJECTIVE,
    ComponentCategory.SECRET_OBJECTIVE,
)

# Generic/rule components (T-0261 Step 1): used by the game itself, never by one faction only.
_GENERIC_CATALOG: tuple[ComponentCategory, ...] = (
    ComponentCategory.AGENDA,
    ComponentCategory.PUBLIC_OBJECTIVE,
    ComponentCategory.SECRET_OBJECTIVE,
    ComponentCategory.RELIC,
    ComponentCategory.EXPLORATION,
    ComponentCategory.GENERIC_CARD,
)
# Deck type -> catalog category of its cards (``variants.game_deck_ids``).
_DECK_CATEGORIES: tuple[tuple[str, ComponentCategory], ...] = (
    ("action_card", ComponentCategory.ACTION_CARD),
    ("technology", ComponentCategory.TECHNOLOGY),
)
# Board objects: a catalog entry of one of these can be the token/marker of another component.
_BOARD_CATEGORIES = frozenset(
    {ComponentCategory.BORDER_ANOMALY, ComponentCategory.ATTACHMENT}
)
# A word of a card name this short does not identify the card family (``II``, ``of``).
_NAME_WORD_MIN = 4

# ``src/core`` files whose string literals are vocabulary, not component ids.
_PLUMBING = frozenset({"activity.py", "actor.py"})

# Display order of the channels (timing_reach kinds plus the derived component action).
_CHANNEL_ORDER = ("auto", "offer", "hand", "now", "button", "mod", "rule", "action")
_TEXT_LIMIT = 96
_STATE = {"pass": "\u2705 pass", "fail": "\u274c fail", "skipped": "\u23ed skipped"}
# The whole card text of a plot card that has no effect at all (``mutated_*``).
_NO_EFFECT_TEXT = "has no effect"


@dataclass(frozen=True)
class Guard:
    """One guard of the ticket's Context and the content sets its verdict belongs to."""

    source: str
    about: str
    content_sets: tuple[str, ...] = variants.CONTENT_SETS


GUARDS: tuple[Guard, ...] = (
    Guard("tests/test_timing_reach.py", "every window reaches the player (RULES.md 54.8)"),
    Guard("tests/test_ruling_coverage.py", "every ruling and card clause has a test (or a status)"),
    Guard(
        "tests/factions/test_flow_coverage.py",
        "every interactive component has an API scenario",
    ),
    Guard(
        "tests/test_pax_ruling_coverage.py",
        "every PAX corpus point has a test or a status",
        (variants.PAX,),
    ),
)
DATA_AUDIT = "uv run python -m src.audit"


@dataclass(frozen=True)
class Row:
    """One component of the content set and what the engine does with it."""

    key: str
    category: str
    component_id: str
    name: str
    source: str
    body: str
    effect: bool
    inputs: bool
    provider: str
    channels: tuple[str, ...]
    action: bool
    dead: bool
    flow: bool
    rulings_tested: bool
    gaps: int
    requires: int
    pax_status: str | None
    severity: str
    reason: str
    duplicate_of: str | None = None
    archetype_tested: bool = False
    pin_state: PinKind | Literal["ok"] = PIN_OK


@dataclass(frozen=True)
class Sweep:
    """The whole list of one content set plus the counts the report shows."""

    content_set: str
    rows: tuple[Row, ...]
    severity: Counter[str]
    by_category: Mapping[str, Counter[str]]
    reachable: int
    dead_hooks: tuple[str, ...]
    dead_hand: tuple[str, ...]
    dead_effects: tuple[str, ...]
    windows: int
    timed_windows: int
    engine_keys: int
    coverage_keys: int
    pax_statuses: Counter[str]
    pax_cards: Counter[str]
    pax_points: int
    pax_points_cited: int
    pax_point_statuses: Counter[str]
    exclusions: tuple[Exclusion, ...] = ()
    stale_pins: tuple[str, ...] = ()

    @property
    def total(self) -> int:
        return len(self.rows)

    def of(self, severity: str) -> tuple[Row, ...]:
        return tuple(row for row in self.rows if row.severity == severity)


@dataclass(frozen=True)
class GuardResult:
    """Pass/fail state of one guard (or of the data audit) at generation time."""

    source: str
    state: str
    detail: str


@dataclass(frozen=True)
class _Component:
    """One component of the universe, before the engine facts are attached."""

    key: str
    category: ComponentCategory
    component_id: str
    name: str
    source: str
    body: str


# ------------------------------------------------------------------------ guard inputs (reused)


@cache
def scenario_covers() -> dict[str, frozenset[str]]:
    """Component keys an API flow scenario checks, per content set - the flow guard's reader.

    Keyed by content set (``variants.OFFICIAL`` / ``variants.PAX``), values stripped of any
    ``pax:`` prefix (T-0452).
    """
    from tests.factions.test_flow_coverage import scenario_covers as guard_scenarios

    return {content_set: frozenset(keys) for content_set, keys in guard_scenarios().items()}


@cache
def _official_bodies() -> dict[str, str]:
    """``{component key: catalog body}`` of the official set - the same-text baseline (T-0452)."""
    official = StaticDataRegistry(content_set=variants.OFFICIAL)
    with _bound(official):
        return {component.key: component.body for component in _components(official)}


def _flow_credited(
    key: str,
    *,
    content_set: str,
    official_covers: frozenset[str],
    pax_covers: frozenset[str],
    same_text_as_official: bool,
) -> bool:
    """Does a flow scenario credit ``key`` in this content set? (T-0452)

    Official: an unprefixed key only. PAX: a ``pax:`` key, or an unprefixed key when the
    component's PAX text is identical to the official one (``same_text_as_official``; a
    component with no official counterpart is never credited that way).
    """
    if content_set != variants.PAX:
        return key in official_covers
    if key in pax_covers:
        return True
    return same_text_as_official and key in official_covers


@cache
def ruling_marks() -> frozenset[str]:
    """Ruling / clause IDs a test names - the ruling guard's own ``marked_ids``."""
    from tests.test_ruling_coverage import marked_ids

    return frozenset(marked_ids())


@cache
def ruling_mark_tests() -> dict[str, frozenset[str]]:
    """``{ruling ID: test names citing it}`` - the guard's ``marked_ids`` with its test names.

    The names matter for the inverse via-unit case (T-0362 attempt 2): a bare mark is shared
    with older tests that assert far less, so the credit also requires a citing test that
    names the unit it covers.
    """
    from tests.test_ruling_coverage import marked_ids

    return {ruling_id: frozenset(names) for ruling_id, names in marked_ids().items()}


@cache
def pax_ruling_marks() -> frozenset[str]:
    """PAX ruling point IDs a test names - the PAX guard's own ``marked_ids`` (T-0453)."""
    from tests.test_pax_ruling_coverage import marked_ids

    return frozenset(marked_ids())


@cache
def ruling_statuses() -> dict[str, dict[str, object]]:
    """Explicit ruling statuses (``na`` / ``gap`` / ``requires``) - the guard's own table."""
    from tests.test_ruling_coverage import statuses

    return dict(statuses())


@cache
def archetype_covers() -> frozenset[str]:
    """Component keys an archetype test proves (T-0428) - the tests' own mappings.

    Covers exploration archetypes and objective condition tests (T-0503):
    ``ARCHETYPE_COVERS`` of ``tests/test_exploration.py`` and
    ``tests/rulings_general/test_rulings_exploration.py`` maps each test function name to
    the explore keys it proves, and ``OBJECTIVE_COVERS`` of
    ``tests/test_objective_conditions.py`` maps each test function name to the objective
    keys it proves. The tirules sections of those archetypes and objectives are empty, so
    no ``@ruling`` ID exists for the ruling credit above; the mappings are the explicit,
    checkable attribution instead of a fuzzy name match. A name that is not a test
    function in its module is a stale mapping and fails loudly here.
    """
    import importlib

    covered: set[str] = set()
    sources = (
        ("tests.test_exploration", "ARCHETYPE_COVERS"),
        ("tests.rulings_general.test_rulings_exploration", "ARCHETYPE_COVERS"),
        ("tests.test_objective_conditions", "OBJECTIVE_COVERS"),
    )
    for module_name, attribute in sources:
        module = importlib.import_module(module_name)
        mapping = getattr(module, attribute, {})
        for test_name, keys in mapping.items():
            if not callable(getattr(module, test_name, None)):
                raise ValueError(f"{module_name}.{attribute}: no test {test_name!r}")
            covered.update(keys)
    return frozenset(covered)


@dataclass(frozen=True)
class PaxCorpus:
    """PAX corpus guard figures (``tests/test_pax_ruling_coverage.py``)."""

    points: int
    cited: int
    statuses: Counter[str]


@cache
def pax_corpus() -> PaxCorpus:
    """In-force PAX points, how many a test cites, and the status counts."""
    from tests.test_pax_ruling_coverage import IN_FORCE, marked_ids, parse_corpus, statuses

    points = [point for point in parse_corpus()[0] if point.cls in IN_FORCE]
    marks = marked_ids()
    cited = sum(1 for point in points if point.id in marks)
    counts = Counter(str(entry.get("status")) for entry in statuses().values())
    return PaxCorpus(points=len(points), cited=cited, statuses=counts)


def _objective_prefixes(registry: StaticDataRegistry) -> dict[str, frozenset[str]]:
    """``objective key -> C_objectives/<section>`` prefixes (sweep-side map, T-0451).

    ``C_objectives`` stays out of ``tests.rulings.CARD_FILES`` (adding it would turn every
    objective section into a ruling-coverage requirement), so the sweep builds the
    section -> component map itself, by card name, the way ``section_components`` does for
    the card files: section slug ``amass-wealth`` -> ``Amass Wealth`` -> the objective key.
    """
    from tests.rulings import general_rulings, name_key

    by_name: dict[str, list[str]] = defaultdict(list)
    for category in _OBJECTIVE_CATEGORIES:
        for component_id, component in registry.catalog.all(category).items():
            if component.name:
                by_name[name_key(component.name)].append(f"{category.value}:{component_id}")
    prefixes: dict[str, set[str]] = defaultdict(set)
    for identifier in general_rulings("C_objectives"):
        section = identifier.split("/")[1]
        key = section.replace("-", "")
        while key not in by_name and key.endswith("omega"):
            key = key[: -len("omega")]
        for component_key in by_name.get(key, []):
            prefixes[component_key].add(f"C_objectives/{section}")
    return {key: frozenset(values) for key, values in prefixes.items()}


def _ruling_prefixes(registry: StaticDataRegistry) -> dict[str, frozenset[str]]:
    """``component key -> ruling IDs that name it`` (faction clauses and ``C_*`` card sections)."""
    from tests.rulings import (  # the guard's contract: which ruling ID names which component
        CARD_FILES,
        faction_contract,
        general_files,
        section_components,
    )

    prefixes: dict[str, set[str]] = defaultdict(set)
    for stem in general_files():
        if stem not in CARD_FILES:
            continue
        for section, keys in section_components(registry, stem).items():
            for key in keys:
                prefixes[key].add(f"{stem}/{section}")
    for faction in registry.factions:
        for ruling_id in faction_contract(registry, faction):
            key = ruling_id.partition("#")[0]
            if ":" in key:
                prefixes[key].add(ruling_id)
    for key, values in _objective_prefixes(registry).items():
        prefixes[key].update(values)
    return {key: frozenset(values) for key, values in prefixes.items()}


def _pax_ruling_prefixes(
    registry: StaticDataRegistry, known_keys: frozenset[str]
) -> dict[str, frozenset[str]]:
    """``component key -> PAX point IDs a ``@pax_ruling`` test cites for it`` (T-0453).

    A point names the components of its ``card <category>/<id>`` ``src`` tokens: the PAX
    corpus guard requires every ``src`` token to resolve, so those ids are the point's own
    declared components - no card-name matching (PAX names carry copy suffixes such as
    ``Abandoned Warehouses (1)`` and asset spelling variants, which a name match miscounts).
    A variant asset id (``bsp_abandoned_warehouses1``) resolves through the registry's own
    ``variant_plan.id_map`` to the canonical key of this content set (``explores:aw1``);
    only keys the sweep lists are credited, so template ids such as ``<color>_ps`` credit
    nothing. Only a point a test actually cites counts - a status entry
    (``covered-by-flow`` / ``todo`` / ``not-engine``) is not a test and credits nothing.
    The caller applies this map in the PAX set only: PAX point ids reuse the tirules
    ``<stem>/<section>/<index>`` shape, so the marks must never leak into the official set.
    """
    from tests.test_pax_ruling_coverage import IN_FORCE, parse_corpus

    marks = pax_ruling_marks()
    prefixes: dict[str, set[str]] = defaultdict(set)
    id_map = registry.variant_plan.id_map
    for point in parse_corpus()[0]:
        if point.cls not in IN_FORCE or point.id not in marks:
            continue
        for token in point.src.split(";"):
            token = token.strip()
            if not token.startswith("card "):
                continue
            category, _, component_id = token[5:].strip().partition("/")
            if not category or not component_id:
                continue
            for candidate in (component_id, id_map.get(component_id, component_id)):
                key = f"{category}:{candidate}"
                if key in known_keys:
                    prefixes[key].add(point.id)
                    break
    return {key: frozenset(values) for key, values in prefixes.items()}


def _named_by(prefixes: frozenset[str], ids: frozenset[str]) -> bool:
    """Is one of ``ids`` this component's ruling (``C_x/card/1`` or ``abilities:y#2``)?

    Exact section match, deliberately: Codex variants are different cards - the ``-omega``
    (Ω) and ``-omega-omega`` (ΩΩ) sections carry different texts, and the Ω card is
    superseded by ΩΩ in play (``tests/rulings_status.json``). Pooling the omega suffixes
    would let ΩΩ marks credit the Ω component (and vice versa) although its only status
    is ``na`` - a status is not a test (T-0358 attempt 2).
    """
    return any(
        identifier == prefix or identifier.startswith(f"{prefix}/")
        for prefix in prefixes
        for identifier in ids
    )


def _status_totals(
    prefixes: frozenset[str], statuses: Mapping[str, Mapping[str, object]]
) -> tuple[int, int]:
    """``(gap, requires)`` statuses that name this component."""
    gaps = requires = 0
    for identifier, entry in statuses.items():
        if not _named_by(prefixes, frozenset((identifier,))):
            continue
        if "gap" in entry:
            gaps += 1
        if "requires" in entry:
            requires += 1
    return gaps, requires


def _pin_issues(registry: StaticDataRegistry) -> list[PinIssue]:
    """T-0827 ``text_pins.check`` issues for this content set (T-0828).

    A missing or unreadable pins file (``OSError`` / ``JSONDecodeError``) counts as no pins:
    every catalog component comes back ``unverified``, the honest state for text never checked
    against the implementation, instead of aborting the sweep and the release gate.
    """
    from src.audit import text_pins

    try:
        pins = text_pins.load_pins(text_pins.PINS_PATH)
    except (OSError, json.JSONDecodeError):
        pins = {}
    return list(text_pins.check(registry, pins))


# ------------------------------------------------------------------------------ per component


@contextmanager
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    """Bind ``registry`` for the ``rules_hooks`` version lookups, then restore the previous one."""
    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(registry)
    try:
        yield
    finally:
        rules_hooks.bind_registry(previous)


@cache
def _core_literals() -> frozenset[str]:
    """String literals of the ``src/core`` rule modules (the inline-implementation signal)."""
    found: set[str] = set()
    for path in sorted(CORE.rglob("*.py")):
        if path.name in _PLUMBING:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                found.add(node.value)
    return frozenset(found)


def _catalog_text(component: ComponentBase) -> str:
    """The whole text the catalog has: declared text fields plus the agenda ``target`` clause."""
    parts = [value for value in component.texts.values() if value]
    target = component.raw.get("target")
    if isinstance(target, str) and target.strip():
        parts.append(target)
    return " ".join(" ".join(parts).split())


def _components(registry: StaticDataRegistry) -> list[_Component]:
    """The sweep's list: hook coverage rows plus the catalog categories it does not visit."""
    found: list[_Component] = []
    seen: set[str] = set()
    for row in hook_coverage.collect_rows(registry):
        component = registry.catalog.get(row.category, row.component_id)
        body = _catalog_text(component) if component is not None else row.body
        found.append(
            _Component(row.key, row.category, row.component_id, row.name, row.source, body)
        )
        seen.add(row.key)
    for category in _EXTRA_CATALOG:
        for cid, component in registry.catalog.all(category).items():
            key = f"{category.value}:{cid}"
            if key in seen:
                continue
            found.append(
                _Component(
                    key,
                    category,
                    cid,
                    component.name or cid,
                    component.source,
                    _catalog_text(component),
                )
            )
            seen.add(key)
    found.sort(key=lambda item: (item.category.value, item.component_id))
    return found


# ------------------------------------------------------------------- reachable universe (T-0261)


def reachable_universe(registry: StaticDataRegistry) -> frozenset[str]:
    """Component keys a faction of the content set or a deck really uses (T-0261 Step 1).

    The edges are read from the registry, never from card text or a hand-written id list:

    * every list of ``FactionDef`` (units, leaders, faction/starting technologies, promissory
      notes, abilities) and the faction's breakthrough;
    * every card of the game decks (``variants.game_deck_ids``: action cards, technologies);
    * the generic/rule components - abilities, agendas, public and secret objectives, relics,
      exploration cards, legendary planets and generic cards;
    * the unit card behind every upgrade technology in use (``UnitDef.required_tech_id``);
    * the attachment every exploration card places (``ExplorationDef.attachment_id``).
    """
    reachable: set[str] = set()
    for faction_id, faction in registry.factions.items():
        reachable.update(f"units:{component_id}" for component_id in faction.units)
        reachable.update(
            f"technologies:{component_id}"
            for component_id in (
                *faction.faction_tech,
                *faction.starting_tech,
                *faction.starting_tech_options,
            )
        )
        reachable.update(f"leaders:{component_id}" for component_id in faction.leaders)
        reachable.update(
            f"promissory_notes:{component_id}"
            for component_id in faction.promissory_notes
        )
        reachable.update(f"abilities:{component_id}" for component_id in faction.abilities)
        breakthrough = registry.breakthrough_for_faction(faction_id)
        if breakthrough is not None:
            reachable.add(f"breakthroughs:{breakthrough.id}")
    for deck_type, category in _DECK_CATEGORIES:
        reachable.update(
            f"{category.value}:{card_id}"
            for card_id in variants.game_deck_ids(registry, deck_type)
        )
    for category in _GENERIC_CATALOG:
        reachable.update(
            f"{category.value}:{component_id}"
            for component_id in registry.catalog.all(category)
        )
    reachable.update(f"abilities:{ability_id}" for ability_id in registry.abilities)
    reachable.update(
        f"planets:{planet_id}"
        for planet_id, planet in registry.planets.items()
        if planet.legendary_ability_name
    )
    for unit_id, unit in registry.units.items():
        technology = unit.required_tech_id
        if technology and f"technologies:{technology}" in reachable:
            reachable.add(f"units:{unit_id}")
    for card in registry.catalog.all(ComponentCategory.EXPLORATION).values():
        attachment = getattr(card, "attachment_id", None)
        if isinstance(attachment, str) and attachment:
            reachable.add(f"attachments:{attachment}")
    return frozenset(reachable)


def _norm_name(text: str) -> str:
    """Card name for comparisons: lower case, whitespace collapsed, empty when absent."""
    return " ".join((text or "").casefold().split())


def _name_words(text: str) -> frozenset[str]:
    """The words of a card name that identify its family (``Iconoclast``, ``Eidolon``)."""
    return frozenset(
        word for word in _norm_name(text).split() if len(word) >= _NAME_WORD_MIN
    )


def _entry_faction(registry: StaticDataRegistry, component: _Component) -> str | None:
    """The ``faction`` field of the entry behind the component, or ``None``."""
    models: Mapping[ComponentCategory, Mapping[str, object]] = {
        ComponentCategory.UNIT: registry.units,
        ComponentCategory.LEADER: registry.leaders,
        ComponentCategory.TECHNOLOGY: registry.technologies,
        ComponentCategory.BREAKTHROUGH: registry.breakthroughs,
        ComponentCategory.ABILITY: registry.abilities,
    }
    table = models.get(component.category)
    if table is not None:
        model = table.get(component.component_id)
        if model is not None:
            value = getattr(model, "faction", None)
            return value if isinstance(value, str) and value else None
    entry = registry.catalog.get(component.category, component.component_id)
    if entry is None:
        return None
    value = entry.raw.get("faction")
    return value if isinstance(value, str) and value else None


def _replacement(
    registry: StaticDataRegistry,
    component: _Component,
    reachable_rows: tuple[_Component, ...],
) -> str | None:
    """The used entry of the same category and card family, or ``None``.

    Two entries are the same family when their names are equal, when they share an
    identifying word (``Iconoclast`` -> ``Iconoclast TE``), or - for leaders - when the
    faction uses another leader of the same type (``bastionhero`` for ``orlandohero``).
    """
    peers = [row for row in reachable_rows if row.category is component.category]
    name = _norm_name(component.name)
    if name:
        equal = sorted(row.key for row in peers if _norm_name(row.name) == name)
        if equal:
            return equal[0]
        words = _name_words(component.name)
        shared: list[tuple[int, int, str]] = []
        for row in peers:
            common = words & _name_words(row.name)
            if not common:
                continue
            peer_name = _norm_name(row.name)
            contained = int(name in peer_name or peer_name in name)
            shared.append((contained, len(common), row.key))
        if shared:
            # prefer the entry whose name carries this one (``Iconoclast`` -> ``Iconoclast TE``)
            return sorted(shared, key=lambda item: (-item[0], -item[1], item[2]))[0][2]
    if component.category is ComponentCategory.LEADER:
        leader = registry.leaders.get(component.component_id)
        faction_id = leader.faction if leader is not None else None
        faction = registry.factions.get(faction_id) if faction_id else None
        if leader is None or faction is None:
            return None
        same_type = [
            leader_id
            for leader_id in faction.leaders
            if leader_id in registry.leaders
            and registry.leaders[leader_id].type == leader.type
        ]
        if len(same_type) == 1:
            return f"leaders:{same_type[0]}"
    return None


def _token_owner(
    component: _Component, reachable_rows: tuple[_Component, ...]
) -> str | None:
    """The used component this entry is the token/marker of (same name, other category)."""
    if component.category not in _BOARD_CATEGORIES:
        return None
    name = _norm_name(component.name)
    if not name:
        return None
    owners = sorted(
        row.key
        for row in reachable_rows
        if row.category is not component.category and _norm_name(row.name) == name
    )
    return owners[0] if owners else None


@dataclass(frozen=True)
class _Unused:
    """Why a catalog entry is outside the reachable universe."""

    severity: str
    reason: str
    duplicate_of: str | None = None


def _unused_reason(
    registry: StaticDataRegistry,
    component: _Component,
    reachable_rows: tuple[_Component, ...],
) -> _Unused:
    """The T-0261 Step 2/3 reason for an entry no faction and no deck uses."""
    superseded = rules_hooks.superseded_components()
    if component.key in superseded:
        # T-0451: an errata-superseded version is not-used even when an old deck lists it;
        # the winner is the used, non-superseded entry of the same card family.
        live = tuple(row for row in reachable_rows if row.key not in superseded)
        winner = _replacement(registry, component, live)
        if winner is not None:
            return _Unused(UNUSED, f"superseded by `{winner}`")
        return _Unused(UNUSED, "superseded by errata (no winning version in this content set)")
    replacement = _replacement(registry, component, reachable_rows)
    if replacement is not None:
        return _Unused(UNUSED, f"replaced by `{replacement}`")
    owner = _token_owner(component, reachable_rows)
    if owner is not None:
        return _Unused(TOKEN_OF, f"token or marker of `{owner}`", owner)
    faction = _entry_faction(registry, component)
    if faction is not None and faction not in registry.factions:
        return _Unused(
            UNUSED,
            f"homebrew entry: faction `{faction}` has no faction data in this content set",
        )
    return _Unused(UNUSED, "no faction or deck of this content set references it")


def _engine_keys(registry: StaticDataRegistry) -> tuple[frozenset[str], frozenset[str]]:
    """``(every key with engine code, the coverage keys)``.

    The first set adds the hooks whose ``covers`` is empty but whose source is the component
    itself (a unit source, gated by the content set through ``variant_active_for``).
    """
    covered = rules_hooks.covered_components(registry)
    source: set[str] = set()
    for hook in rules_hooks.all_hooks():
        if not rules_hooks.variant_active_for(hook, registry):
            continue
        key = rules_hooks.hook_component_key(hook)
        if key is not None:
            source.add(key)
    return frozenset(covered | source), frozenset(covered)


def _has_inputs(key: str) -> bool:
    """Is a player choice registered for the effect (or the technology ability) of ``key``?"""
    if rules_hooks.inputs_for(key) is not None:
        return True
    if key.startswith("technologies:"):
        ability = rules_hooks.ability_for(key.partition(":")[2])
        return ability is not None and ability[1] is not None
    return False


@cache
def _kinds() -> Mapping[str, str]:
    """The flow guard's component kinds (``ability`` / ``leader`` / ``breakthrough``)."""
    from tests.factions.test_flow_coverage import _KIND

    return dict(_KIND)


def _action_channel(registry: StaticDataRegistry, category: ComponentCategory, cid: str) -> bool:
    """Can the player use the component as a component action (RULES.md 31.8)?

    Asked of the core dispatch that runs the action, never of the card text.
    """
    if category is ComponentCategory.ACTION_CARD:
        spec = registry.catalog.timing_spec(ComponentRef(category, cid))
        return spec is not None and spec.trigger is TriggerKind.ACTION
    if category is ComponentCategory.TECHNOLOGY:
        return rules_hooks.effect_for(f"technologies:{cid}") is not None
    if category is ComponentCategory.RELIC:
        return relic_actions.is_action_relic(registry, cid)
    if category is ComponentCategory.PLANET:
        return planet_abilities.is_action_planet(registry, cid)
    if category is ComponentCategory.PROMISSORY_NOTE:
        return promissory_play.is_action(registry, cid)
    if category is ComponentCategory.EXPLORATION:
        # A frontier card is an ACTION card of the play area dispatched by ``frontier_cards``.
        return rules_hooks.effect_for(f"explores:{cid}") is not None
    kind = _kinds().get(category.value, category.name.lower())
    return faction_components.is_action(registry, kind, cid)


def _window_use_keys(registry: StaticDataRegistry) -> tuple[str, ...]:
    """Keys a ``window_use`` makes usable in the player's own window - the ``now`` channel.

    ``timing_reach`` walks the official ``faction_components._WINDOW_USES`` only, so a window use
    registered for the version in play (PAX Ggrocuto Rinn: "At any time: You may exhaust this card
    to ready any planet") never showed a channel. The gate is the engine's own
    (``faction_components._active_keys``), never a second reading of the card text (T-0280).
    """
    return tuple(
        faction_components._active_keys(
            set(faction_components._WINDOW_USES),
            set(faction_components._VARIANT_WINDOW_USES),
            registry,
        )
    )


def _note_templates(registry: StaticDataRegistry) -> frozenset[str]:
    """Promissory-note templates in play (the version the content set puts in the game)."""
    return frozenset(promissory_play._templates(registry))


def _note_applies_itself(
    registry: StaticDataRegistry, reach: timing_reach.Reach, key: str
) -> bool:
    """Is this promissory note applied by the engine without a hand play (T-0280)?

    Deliberately narrow, because a ``mod@`` channel alone must never excuse a dead hand window:

    * only a promissory note (an action card or a relic with a dead hand window stays broken);
    * it must already reach the player on a channel other than ``hand@`` (auto / offer / mod);
    * and that channel must come from the note's own held/placed mechanism: the note is placed
      faceup in the play area when received (``promissory_play.place_on_receive`` - PAX Gift of
      Prescience) or a hook is registered on the note's own source, i.e. it runs while the holder
      keeps the note (PAX Fires of the Gashlai, ``docs/rules_pax/C_promissory_notes.md``).
    """
    category, _, template = key.partition(":")
    if category != ComponentCategory.PROMISSORY_NOTE.value or not template:
        return False
    if not any(
        not channel.startswith("hand@") for channel in reach.channels.get(key, ())
    ):
        return False
    if template not in _note_templates(registry):
        return False
    rules_hooks.effect_for(key)  # loads the hook pack (the variant registrations)
    if promissory_play._placed_on_receive(registry, template):
        return True
    return any(
        hook.covers == key and rules_hooks.variant_active_for(hook, registry)
        for hook in rules_hooks.all_hooks()
    )


def _apply_reach(registry: StaticDataRegistry, reach: timing_reach.Reach) -> None:
    """Adds the two PAX channels the static analysis cannot see (T-0280).

    Both were reported as dead in a PAX game although the player gets the effect:

    * a ``window_use`` of the version in play is the ``now`` channel (see
      :func:`_window_use_keys`), so a dead effect that has it is not dead;
    * a promissory note the engine applies without a hand play (see
      :func:`_note_applies_itself`) - Gift of Prescience is placed faceup in the play area when
      received, Fires of the Gashlai runs while the holder keeps the note
      (``docs/rules_pax/C_promissory_notes.md``) - so an unopened hand window is not a dead card.
    """
    window_uses = _window_use_keys(registry)
    for key in window_uses:
        if "now" not in reach.channels[key]:
            reach.channels[key].append("now")
    now = frozenset(window_uses)
    reach.dead_effects[:] = [key for key in reach.dead_effects if key not in now]
    reach.dead_hand[:] = [
        entry
        for entry in reach.dead_hand
        if not _note_applies_itself(registry, reach, entry.partition(" @ ")[0])
    ]


def _dead_reasons(reach: timing_reach.Reach) -> dict[str, str]:
    """``component key -> why its window is dead`` (the lists of ``timing_reach``)."""
    reasons: dict[str, str] = {}
    for key in reach.dead_effects:
        reasons[key] = "effect with a window and no channel"
    for entry in reach.dead_hand:
        reasons.setdefault(entry.partition(" @ ")[0], "hand window never opened")
    for entry in reach.dead_hooks:
        name = entry.partition(" @ ")[0]
        if ":" in name:
            reasons.setdefault(name, "hook on a moment never emitted")
    return reasons


def _channel_kinds(channels: tuple[str, ...], action: bool) -> tuple[str, ...]:
    kinds = {item.partition("@")[0] for item in channels}
    if action:
        kinds.add("action")
    return tuple(kind for kind in _CHANNEL_ORDER if kind in kinds)


def _provider(channels: tuple[str, ...], action: bool) -> str:
    """The window a hand card is provided at, or the component action, or ``—``."""
    windows = sorted({item.partition("@")[2] for item in channels if item.startswith("hand@")})
    if windows:
        return ", ".join(windows)
    return "component action" if action else "\u2014"


def _pax_status(registry: StaticDataRegistry, key: str) -> str | None:
    """PAX status of a component the content set changes or adds; ``None`` = official card kept.

    ``variants.pax_component_status`` answers for every key (``text-only`` for an untouched
    official card), which would read like "nothing coded" for the unchanged cards. Only a
    component with a PAX entry is asked: replaced in place, added by the set, or flagged
    ``inherit_official``.
    """
    if registry.content_set != variants.PAX:
        return None
    changed = (
        key in registry.variant_replaced
        or variants.variant_source_of(registry, key) is not None
        or key in registry.variant_plan.inherit_official
    )
    return variants.pax_component_status(registry, key) if changed else None


# Ruling point the generic II unit-upgrade tests cite (T-0362): after gaining the upgrade, each
# unit of that type has the attributes and abilities printed on the upgrade card. The mark alone
# is not evidence (an older test in ``test_rulings_tech.py`` cites it for Cruiser II only), so
# the inverse via-unit case additionally requires a citing test whose name names the unit.
_UNIT_UPGRADE_RULING = "R_unit_upgrades/rules-reference/4"


def _via_unit_reason(
    registry: StaticDataRegistry,
    component: _Component,
    channels: tuple[str, ...],
    engine: frozenset[str],
    source_only: frozenset[str],
    *,
    kinds: tuple[str, ...] = (),
    tested: bool = False,
    evidence_tests: frozenset[str] = frozenset(),
) -> str | None:
    """Why a unit works even without a channel of its own, or ``None`` when it does not.

    A unit ability is often registered on the unit source without ``covers`` or implemented by
    the upgrade technology of the unit (``UnitDef.required_tech_id``); the tech key, not the
    unit key, then carries the engine code.

    The inverse direction (T-0362): a generic unit-upgrade technology has no engine hook of its
    own beyond the ``rule`` channel - its whole effect is the printed attributes on the upgraded
    II unit. It is listed here, not ``untested``, only when a per-unit evidence test (in
    ``tests/rulings_general/test_rulings_units.py``) cites ``R_unit_upgrades/rules-reference/4``,
    names the unit in its test name and really asserts the printed attributes on the resolved
    unit. The bare mark is not enough: an older test cites it while asserting only Cruiser II.
    Faction upgrades, upgrades with a mechanic of their own (``auto``/``offer``/``mod``
    channels, e.g. Infantry II) and War Sun (no I unit it replaces) keep their own buckets.
    """
    if component.category is ComponentCategory.TECHNOLOGY:
        return _via_unit_technology_reason(
            registry, component, engine, kinds=kinds, tested=tested,
            evidence_tests=evidence_tests,
        )
    if component.category is not ComponentCategory.UNIT or channels:
        return None
    if component.key in source_only:
        return "unit ability implemented through a unit-source hook"
    unit = registry.units.get(component.component_id)
    tech = unit.required_tech_id if unit is not None else None
    if tech and f"technologies:{tech}" in engine:
        return f"unit ability implemented through its upgrade technology (`{tech}`)"
    return None


def _via_unit_technology_reason(
    registry: StaticDataRegistry,
    component: _Component,
    engine: frozenset[str],
    *,
    kinds: tuple[str, ...],
    tested: bool,
    evidence_tests: frozenset[str],
) -> str | None:
    """The inverse via-unit case for a technology (T-0362), or ``None`` for its own buckets.

    ``evidence_tests`` are the test names citing ``_UNIT_UPGRADE_RULING``; the row is credited
    only when one of them names this technology's upgraded unit (a ``_``-separated word of the
    test name equals the unit name's stem, e.g. ``cruiser`` in ``test_cruiser_ii_...``), so the
    older Cruiser-only citation cannot credit Carrier II, Destroyer II, Dreadnought II or PDS II.
    """
    if tested or kinds != ("rule",) or component.key not in engine:
        return None
    technology = registry.technologies.get(component.component_id)
    if technology is None or "UNITUPGRADE" not in (technology.types or []):
        return None
    upgraded = sorted(
        unit.id
        for unit in registry.units.values()
        if unit.required_tech_id == component.component_id
        and unit.faction is None
        and unit.upgrades_from_unit_id
        and unit.upgrades_from_unit_id in registry.units
    )
    for unit_id in upgraded:
        unit = registry.units[unit_id]
        stem = unit.name.rsplit(" ", 1)[0].lower()
        if any(
            stem in name.rsplit("::", 1)[-1].lower().split("_") for name in evidence_tests
        ):
            return f"unit upgrade implemented through its unit (`{unit_id}`)"
    return None


def _classify(
    *,
    component: _Component,
    category: ComponentCategory,
    implemented: bool,
    inline: bool,
    via_unit: str | None,
    dead: str | None,
    channels: tuple[str, ...],
    tested: bool,
    agenda_deck: frozenset[str],
) -> tuple[str, str]:
    """Severity of one component and the one-line reason (see the module docstring)."""
    body = component.body
    if not body.strip():
        return NO_TEXT, "no card text in the catalog (structural data only)"
    if _NO_EFFECT_TEXT in body.lower():
        return NO_EFFECT, "the card text declares no effect"
    if category is ComponentCategory.AGENDA and component.component_id not in agenda_deck:
        return OFF_DECK, "not in the agenda deck of this content set"
    if via_unit is not None:
        return VIA_UNIT, via_unit
    if dead is not None:
        return BROKEN, dead
    if category in _OBJECTIVE_CATEGORIES:
        # T-0451: objectives are implemented inline in the core objective engine and evaluated
        # automatically at scoring (no window, no coverage key), so the inline / no-channel
        # branches below must not hide them: they count ok when a test names them, untested
        # otherwise. Other categories keep the inline rule.
        if not tested:
            return UNTESTED, "no flow scenario, no ruling test"
        return OK, ""
    if inline and not channels:
        return INLINE, "implemented inline in src/core, no coverage key (HOOK-CANDIDATE)"
    if not implemented:
        return BROKEN, "no effect, hook or declaration in the engine"
    if not channels:
        return BROKEN, "implemented but no channel to the player"
    if not tested:
        return UNTESTED, "no flow scenario, no ruling test"
    return OK, ""


def _snip(text: str) -> str:
    text = " ".join(text.split()).replace("|", "/")
    return text if len(text) <= _TEXT_LIMIT else text[: _TEXT_LIMIT - 1] + "\u2026"


def collect(registry: StaticDataRegistry) -> Sweep:
    """Builds the list of one content set (pure with respect to the assets, no file writes)."""
    covers_by_set = scenario_covers()
    official_covers = covers_by_set.get(variants.OFFICIAL, frozenset())
    pax_covers = covers_by_set.get(variants.PAX, frozenset())
    # T-0452: the same-text baseline is needed only for a PAX collect (an unprefixed key
    # credits a PAX component only when its text is identical to the official one).
    official_bodies = _official_bodies() if registry.content_set == variants.PAX else {}
    archetypes = archetype_covers()
    marks = ruling_marks()
    # T-0453: `@pax_ruling` credit exists in the PAX set only (never the official set).
    pax_marks = pax_ruling_marks() if registry.content_set == variants.PAX else frozenset()
    upgrade_evidence = ruling_mark_tests().get(_UNIT_UPGRADE_RULING, frozenset())
    statuses = ruling_statuses()
    literals = _core_literals()
    components = _components(registry)
    universe = reachable_universe(registry)
    used = tuple(component for component in components if component.key in universe)
    prefixes = _ruling_prefixes(registry)
    pax_prefixes = (
        _pax_ruling_prefixes(registry, frozenset(component.key for component in components))
        if registry.content_set == variants.PAX
        else {}
    )
    agenda_deck = frozenset(variants.game_deck_ids(registry, "agenda"))
    pin_issues = _pin_issues(registry)
    pin_states = {issue.key: issue.kind for issue in pin_issues}
    stale_pins = tuple(
        sorted(issue.key for issue in pin_issues if issue.kind == "stale_pin")
    )
    with _bound(registry):
        superseded = rules_hooks.superseded_components()
        engine, covered = _engine_keys(registry)
        source_only = engine - covered
        entries = timing_catalog.collect(registry)
        timed = {entry.key for entry in entries if entry.kind in ("timed", "gain")}
        reach = timing_reach.analyse(registry, timed)
        _apply_reach(registry, reach)
        dead = _dead_reasons(reach)
        pax_statuses: Counter[str] = Counter()
        rows: list[Row] = []
        for component in components:
            channels = tuple(reach.channels.get(component.key, ()))
            action = _action_channel(registry, component.category, component.component_id)
            kinds = _channel_kinds(channels, action)
            named = prefixes.get(component.key, frozenset())
            official_body = official_bodies.get(component.key)
            same_text_as_official = (
                official_body is not None and official_body.strip() == component.body.strip()
            )
            # T-0452 same-text guard, applied to archetype credit too (T-0503
            # attempt 2): an official-text test never credits a PAX component
            # whose PAX text differs. In the official set there is no baseline
            # to compare against, so the credit stands as-is there.
            archetype_tested = component.key in archetypes and (
                registry.content_set != variants.PAX or same_text_as_official
            )
            flow_tested = _flow_credited(
                component.key,
                content_set=registry.content_set,
                official_covers=official_covers,
                pax_covers=pax_covers,
                same_text_as_official=same_text_as_official,
            )
            pax_named = pax_prefixes.get(component.key, frozenset())
            rulings_tested = _named_by(named, marks) or _named_by(pax_named, pax_marks)
            tested = flow_tested or rulings_tested or archetype_tested
            gaps, requires = _status_totals(named, statuses) if named else (0, 0)
            pax_status = _pax_status(registry, component.key)
            if pax_status is not None:
                pax_statuses[pax_status] += 1
            implemented = component.key in engine or pax_status == variants.PAX_STATUS_CODED
            inline = component.component_id in literals
            via_unit = _via_unit_reason(
                registry, component, channels, engine, source_only,
                kinds=kinds, tested=tested, evidence_tests=upgrade_evidence,
            )
            duplicate_of: str | None = None
            if component.key not in universe or component.key in superseded:
                unused = _unused_reason(registry, component, used)
                severity, reason = unused.severity, unused.reason
                duplicate_of = unused.duplicate_of
            else:
                severity, reason = _classify(
                    component=component,
                    category=component.category,
                    implemented=implemented,
                    inline=inline,
                    via_unit=via_unit,
                    dead=dead.get(component.key),
                    channels=kinds,
                    tested=tested,
                    agenda_deck=agenda_deck,
                )
            rows.append(
                Row(
                    key=component.key,
                    category=component.category.value,
                    component_id=component.component_id,
                    name=component.name,
                    source=component.source,
                    body=component.body,
                    effect=implemented,
                    inputs=_has_inputs(component.key),
                    provider=_provider(channels, action),
                    channels=_channel_kinds(channels, action),
                    action=action,
                    dead=component.key in dead,
                    flow=flow_tested,
                    rulings_tested=rulings_tested,
                    gaps=gaps,
                    requires=requires,
                    pax_status=pax_status,
                    severity=severity,
                    reason=reason,
                    duplicate_of=duplicate_of,
                    archetype_tested=archetype_tested,
                    pin_state=pin_states.get(component.key, PIN_OK),
                )
            )
    by_category: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        by_category[row.category][row.severity] += 1
    corpus = pax_corpus() if registry.content_set == variants.PAX else None
    return Sweep(
        content_set=registry.content_set,
        rows=tuple(rows),
        severity=Counter(row.severity for row in rows),
        by_category={key: counts for key, counts in sorted(by_category.items())},
        reachable=len(used),
        dead_hooks=tuple(reach.dead_hooks),
        dead_hand=tuple(reach.dead_hand),
        dead_effects=tuple(reach.dead_effects),
        windows=len(entries),
        timed_windows=len(timed),
        engine_keys=len(engine),
        coverage_keys=len(covered),
        pax_statuses=pax_statuses,
        pax_cards=pax_card_counts(registry) if registry.content_set == variants.PAX else Counter(),
        pax_points=corpus.points if corpus is not None else 0,
        pax_points_cited=corpus.cited if corpus is not None else 0,
        pax_point_statuses=corpus.statuses if corpus is not None else Counter(),
        exclusions=registry.exclusions,
        stale_pins=stale_pins,
    )


def pax_card_counts(registry: StaticDataRegistry) -> Counter[str]:
    """PAX card statuses exactly as ``src/audit/pax_coverage.py`` counts them (same report)."""
    with _bound(registry):
        return Counter(
            pax_coverage.row_status(registry, row)
            for row in pax_coverage.collect_rows(registry)
        )


# ----------------------------------------------------------------------------------- guards


def _run_pytest(root: Path, path: str) -> GuardResult:
    """Runs one guard file in its own process and records its own verdict (never a copy of it)."""
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", path]
    try:
        proc = subprocess.run(
            command, cwd=root, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=900, check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return GuardResult(path, "skipped", f"could not run pytest: {exc}")
    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    summary = lines[-1] if lines else "no output"
    summary = summary.split(" in ")[0]
    return GuardResult(path, "pass" if proc.returncode == 0 else "fail", summary)


def _run_data_audit(registry: StaticDataRegistry) -> GuardResult:
    """The data audit (``uv run python -m src.audit``) in process: its own critical flag."""
    from src.audit import report as data_audit

    try:
        audit = data_audit.build_report(registry, data_audit.collect_scans(registry))
    except (ValueError, OSError) as exc:
        return GuardResult(DATA_AUDIT, "skipped", f"could not run: {exc}")
    state = "fail" if data_audit.exit_code(audit) else "pass"
    detail = (
        f"critical={int(audit.has_critical)}, unresolved={len(audit.unresolved)}, "
        f"suspicious={len(audit.suspicious)}"
    )
    return GuardResult(DATA_AUDIT, state, detail)


def run_guards(registry: StaticDataRegistry, root: Path = ROOT) -> tuple[GuardResult, ...]:
    """Runs every guard of the ticket's Context; returns their own pass/fail state."""
    return (
        *(_run_pytest(root, guard.source) for guard in GUARDS),
        _run_data_audit(registry),
    )


# ------------------------------------------------------------------------------- markdown


def _cell(text: str) -> str:
    return text.replace("|", "/").replace("\n", " ")


def _channel_cell(row: Row) -> str:
    return "+".join(row.channels) if row.channels else "none"


def _rulings_cell(row: Row) -> str:
    if not row.rulings_tested and not row.archetype_tested and row.gaps == 0 and row.requires == 0:
        return "\u2014"
    if row.rulings_tested:
        test = "test"
    elif row.archetype_tested:
        test = "archetype test"
    else:
        test = "none"
    return f"{test} \u00b7 gap {row.gaps} / req {row.requires}"


def _header(sweep: Sweep, guards: tuple[GuardResult, ...]) -> list[str]:
    title = "official" if sweep.content_set == variants.OFFICIAL else "PAX 1.0"
    shown = [guard for guard in GUARDS if sweep.content_set in guard.content_sets]
    by_source = {result.source: result for result in guards}
    results = [by_source[guard.source] for guard in shown if guard.source in by_source]
    if DATA_AUDIT in by_source:
        results.append(by_source[DATA_AUDIT])
    failed = [result for result in results if result.state != "pass"]
    lines = [
        f"# Component compliance - {title} (generated, do not edit by hand)",
        "",
        "Generated by: `uv run python -m src.audit.compliance_sweep --write` (T-0254, T-0261). "
        "One row per component of the content set, worst first.",
        "",
        "**Severity.** `broken` = the text has a game effect but the engine registers no "
        "effect/hook/declaration for the component, its window can never reach the player "
        "(`timing_reach`: dead hook, dead hand card, dead effect), or the effect has no channel "
        "at all. `untested` = it works, but no API flow scenario and no `@ruling` test names "
        "it. `ok` = it works and a test names it. A broken component is a finding, not "
        "something this report fixes.",
        "",
        "**Reachable universe.** Severity buckets apply only to components a faction of the "
        "content set or a deck really uses (`reachable_universe`): every list of the faction "
        "data through the registry plus its breakthrough, every card of the game decks, the "
        "unit card behind an upgrade technology in use, the attachment an exploration card "
        "places, and the generic/rule components (abilities, agendas, objectives, relics, "
        "exploration cards, legendary planets, generic cards).",
        "",
        "**Outside the universe (not broken).** `not-used` = no faction list and no deck "
        "references it: `replaced by <id>` when the content set uses another entry of the same "
        "card family, a homebrew entry whose faction has no faction data, or no reference at "
        "all. `token-of` = the entry is the token/marker of a used component (same name in "
        "another category) and is reported under that component. Neither ever counts as "
        "broken.",
        "",
        "**Review buckets (not broken).** `via-unit` = a unit ability the engine implements "
        "through a unit-source hook or through the upgrade technology of the unit. `inline` = "
        "the component id is a string literal in a `src/core` rule module, so the effect is "
        "implemented inline without a coverage key (HOOK-CANDIDATE). `off-deck` = a catalog "
        "agenda the content set does not put in its agenda deck. `no-effect` = the card text "
        "declares no effect. `no-text` = the catalog carries no card text (structural data "
        "such as attachment modifiers).",
        "",
        "**Columns.** `Effect` = the engine implements the component (a coverage key, a "
        "unit-source hook or, in the PAX list, a `coded` PAX status). `Inputs` = a player "
        "choice is registered for it. `Provider` = the window a hand card is provided at, or "
        "the component action. `Channel` = how the player reaches it (`timing_reach`: auto / "
        "offer / hand / now / button / mod / rule, plus `action` = the component action of "
        "RULES.md 31.8). `Flow` = an `@covers` API scenario. `Rulings` = a `@ruling` test names "
        "the component, with its `gap` / `requires` status counts (a status is not a test).",
        "",
        "Universe source: `hook_coverage.collect_rows` plus the catalog categories it does not "
        "visit (public and secret objectives, attachments, generic cards, every agenda, border "
        "anomalies). Only the token and deck tables are skipped: board objects, no card text.",
        "",
        "## Guard state (run before this list)",
        "",
        f"Guards not passing: **{len(failed)}**. Their own verdict, next to the data audit:",
        "",
        "| Guard | State | Detail |",
        "|---|---|---|",
    ]
    lines += [
        f"| `{result.source}` | {_STATE.get(result.state, result.state)} | "
        f"{_cell(result.detail)} |"
        for result in results
    ]
    lines += [
        "",
        "Guard descriptions: "
        + "; ".join(f"`{guard.source}` - {guard.about}" for guard in shown)
        + f"; `{DATA_AUDIT}` - the data audit's own critical flag.",
        "",
        "## Report inputs",
        "",
        f"* `timing_catalog`: **{sweep.windows}** components with a window, "
        f"**{sweep.timed_windows}** reactions / gain effects.",
        f"* `timing_reach`: dead hooks **{len(sweep.dead_hooks)}**, dead hand cards "
        f"**{len(sweep.dead_hand)}**, dead effects **{len(sweep.dead_effects)}**.",
        f"* `rules_hooks`: **{sweep.engine_keys}** component keys reach the engine, "
        f"**{sweep.coverage_keys}** of them through `covered_components`.",
        f"* reachable universe: **{sweep.reachable}** of **{sweep.total}** catalog components "
        f"are used by a faction or a deck; **{sweep.severity[UNUSED]}** not used, "
        f"**{sweep.severity[TOKEN_OF]}** token/marker duplicates.",
    ]
    excluded = sweep.exclusions
    if excluded:
        excluded_ids = ", ".join(
            f"`{entry.category.value}:{entry.id}`" for entry in excluded
        )
        lines.append(
            "* excluded from the game by `assets/excluded_components.json` (T-0260): "
            f"**{len(excluded)}** entries - {excluded_ids} (reasons in the file)."
        )
    if sweep.content_set == variants.PAX:
        cards = ", ".join(
            f"`{status}` {number}" for status, number in sorted(sweep.pax_cards.items())
        )
        lines.append(
            "* `pax_coverage`: unique PAX cards by status - "
            f"{cards or '\u2014'} (same count as `docs/PAX_COVERAGE.md`)."
        )
        points = ", ".join(
            f"`{status}` {number}" for status, number in sorted(sweep.pax_point_statuses.items())
        )
        lines.append(
            "* `tests/test_pax_ruling_coverage.py`: **"
            f"{sweep.pax_points}** in-force corpus points, **{sweep.pax_points_cited}** cited "
            f"by `@pax_ruling`; statuses {points or '\u2014'} (`tests/pax_rulings_status.json`)."
        )
    return lines


def _summary(sweep: Sweep) -> list[str]:
    lines = [
        "",
        "## Summary",
        "",
        "| Severity | Components |",
        "|---|---:|",
    ]
    lines += [f"| {severity} | {sweep.severity[severity]} |" for severity in SEVERITIES]
    lines += [
        f"| **total** | **{sweep.total}** |",
        "",
        "| Type | Broken | Untested | OK | Other buckets | Total |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for category, counts in sweep.by_category.items():
        total = sum(counts.values())
        other = total - counts[BROKEN] - counts[UNTESTED] - counts[OK]
        lines.append(
            f"| {category} | {counts[BROKEN]} | {counts[UNTESTED]} | {counts[OK]} | "
            f"{other} | {total} |"
        )
    return lines


def _rows_table(rows: tuple[Row, ...], *, with_pax: bool) -> list[str]:
    head = "| Id | Name | Source | Effect | Inputs | Provider | Channel | Flow | Rulings |"
    sep = "|---|---|---|:---:|:---:|---|:---:|:---:|---|"
    if with_pax:
        head += " PAX |"
        sep += "---|"
    head += " Why / text |"
    sep += "---|"
    lines = [head, sep]
    for row in rows:
        cells = [
            f"`{row.component_id}`",
            _cell(row.name),
            row.source,
            "\u2714" if row.effect else "\u2014",
            "\u2714" if row.inputs else "\u2014",
            _cell(row.provider),
            _channel_cell(row),
            "\u2714" if row.flow else "\u2014",
            _cell(_rulings_cell(row)),
        ]
        if with_pax:
            cells.append(f"`{row.pax_status}`" if row.pax_status else "\u2014")
        cells.append(_cell(f"{row.reason} \u00b7 {_snip(row.body)}"))
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def _section(sweep: Sweep, severity: str, title: str, note: str) -> list[str]:
    rows = sweep.of(severity)
    by_category: dict[str, list[Row]] = defaultdict(list)
    for row in rows:
        by_category[row.category].append(row)
    lines = ["", f"## {title} ({len(rows)})", "", note]
    if not rows:
        return lines + ["", "None."]
    for category, group in sorted(by_category.items()):
        lines += [
            "",
            f"### {category} ({len(group)})",
            "",
            *_rows_table(tuple(group), with_pax=sweep.content_set == variants.PAX),
        ]
    return lines


_SECTION_NOTES: Mapping[str, tuple[str, str]] = {
    BROKEN: (
        "Broken",
        "Has card text with a game effect, but no engine code, a window that never reaches the "
        "player, or no channel at all. Worst first: these are the fix tickets.",
    ),
    VIA_UNIT: (
        "Covered through a unit hook or upgrade technology",
        "A unit ability the engine implements on a unit-source hook without `covers`, or "
        "through the upgrade technology of the unit (its `requiredTechId`). Works; the channel "
        "lives on the other key, which `timing_reach` reports.",
    ),
    INLINE: (
        "Implemented inline, no coverage key (HOOK-CANDIDATE)",
        "The component id is a string literal in a `src/core` rule module: the effect is coded "
        "inline (objective thresholds, unit aliases) without a `covered_components` key. Review "
        "only those that should react to an event.",
    ),
    OFF_DECK: (
        "Not in the agenda deck of this content set",
        "Catalog agendas the content set does not put in play (base-game laws removed by "
        "Prophecy of Kings, PAX choices). Not playable, so not a fix ticket.",
    ),
    NO_EFFECT: (
        "Card text declares no effect",
        "Plot-card variants whose text is `This plot card has no effect.` - nothing to code.",
    ),
    NO_TEXT: (
        "No card text in the catalog",
        "Structural data components without card text (attachment modifiers, technology "
        "specialities). Listed so no catalog component silently disappears.",
    ),
    UNTESTED: (
        "Untested",
        "Works, but neither an API flow scenario nor a `@ruling` test names the component "
        "(`@covers` / `@ruling`); a ruling status does not count. A ruling test is attributed "
        "through the card sections the guard maps (`C_action_cards`, `C_agendas`, `C_relics`, "
        "`C_technology`, `C_promissory_notes`, `C_events`) and the faction clauses; units and "
        "planets have no such section map, so only a flow scenario can mark them tested. "
        "Exploration archetypes whose tirules section is empty are credited through the "
        "explicit `ARCHETYPE_COVERS` mappings of the exploration tests (T-0428). "
        "In the PAX list a `@pax_ruling` test also credits the components its corpus point "
        "names through its `card` src tokens (T-0453); a PAX status alone never credits.",
    ),
    UNUSED: (
        "Not used by any faction or deck",
        "No faction list and no deck of this content set references the entry: a newer entry "
        "of the same card family is used instead (`replaced by <id>`), the entry is homebrew "
        "for a faction this content set does not have, or nothing references it. Listed for "
        "review, never a fix ticket - the player cannot meet it.",
    ),
}


def _token_section(sweep: Sweep) -> list[str]:
    """Token/marker duplicates, grouped under the used component they belong to."""
    rows = sweep.of(TOKEN_OF)
    lines = [
        "",
        f"## Token or marker of another component ({len(rows)})",
        "",
        "A catalog entry that is the token/marker of a used component (same name in another "
        "category). Reported under that component; not a card of its own, never broken.",
    ]
    if not rows:
        return lines + ["", "None."]
    by_owner: dict[str, list[Row]] = defaultdict(list)
    for row in rows:
        by_owner[row.duplicate_of or "\u2014"].append(row)
    for owner, group in sorted(by_owner.items()):
        lines += [
            "",
            f"### `{owner}` ({len(group)})",
            "",
            *_rows_table(tuple(group), with_pax=sweep.content_set == variants.PAX),
        ]
    return lines


def render_markdown(sweep: Sweep, guards: tuple[GuardResult, ...]) -> str:
    """Renders one report (deterministic for the same data and guard results)."""
    lines = _header(sweep, guards)
    lines += _summary(sweep)
    for severity in (BROKEN, VIA_UNIT, INLINE, OFF_DECK, NO_EFFECT, NO_TEXT):
        title, note = _SECTION_NOTES[severity]
        lines += _section(sweep, severity, title, note)
    lines += _token_section(sweep)
    for severity in (UNUSED, UNTESTED):
        title, note = _SECTION_NOTES[severity]
        lines += _section(sweep, severity, title, note)
    return "\n".join(lines) + "\n"


def _reconfigure_stdout() -> None:
    """Prints UTF-8 on any console (T-0428): a Windows cp1250 stdout cannot encode ``✅``.

    Same guarded pattern as ``tests/rulings.py``: streams that cannot be reconfigured
    (``io.StringIO``, redirected test doubles) are left alone instead of raising.
    """
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    """CLI: prints both reports, or writes them with ``--write``."""
    _reconfigure_stdout()
    parser = argparse.ArgumentParser(description="Component compliance sweep (T-0254).")
    parser.add_argument(
        "--write",
        action="store_true",
        help="write docs/audit/2026-12-09/COMPLIANCE_OFFICIAL.md and COMPLIANCE_PAX.md",
    )
    args = parser.parse_args(argv)
    official = StaticDataRegistry(content_set=variants.OFFICIAL)
    guards = run_guards(official)
    reports: dict[str, str] = {}
    for content_set in variants.CONTENT_SETS:
        registry = (
            official
            if content_set == variants.OFFICIAL
            else StaticDataRegistry(content_set=content_set)
        )
        reports[content_set] = render_markdown(collect(registry), guards)
    if args.write:
        DOC_DIR.mkdir(parents=True, exist_ok=True)
        for content_set, text in reports.items():
            path = REPORT_PATHS[content_set]
            path.write_text(text, encoding="utf-8", newline="\n")
            print(f"Wrote {path}")
        return 0
    print("\n\n".join(reports[content_set] for content_set in variants.CONTENT_SETS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
