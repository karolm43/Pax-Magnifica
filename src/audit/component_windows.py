"""Window audit for every non-action-card component with a player-decision window.

T-0255 asked whether a human can play every action card before its window closes
(``action_card_windows``). This module asks the same question for the rest of the
components: promissory notes, leaders, faction abilities, technologies, breakthroughs
and relics of the official and PAX content sets. T-0309 only finds and records.

The universe is every ``timing_catalog.collect`` entry of those categories whose
``timing_reach`` channel is a player decision (``offer`` / ``hand`` / ``now`` /
``button``); components with only ``auto`` / ``mod`` / ``rule`` act on their own and are
not listed. The seven categories are the ones the ticket names; action cards are T-0255,
agendas are not held by a player and galactic events are excluded by the user
(``assets/excluded_components.json``).

Classes (mirroring ``action_card_windows``):

* ``waits`` - a protective pause (``PAUSE_POINTS``), the Sabotage hold window, or an
  optional/mandatory offer (an offer blocks the game until it is answered
  ``phase_flow.ready_to_auto_advance``);
* ``holder-gated`` - the step after the window needs the holder's own input;
* ``rewind`` - only hold-rewind covers it... except that ``hold_rewind`` covers ACTION
  CARDS only (``hold_rewind._cards_at`` calls ``action_cards.playability``). No note or
  window use has a HOLD net, so a point that would be ``rewind`` for an action card is
  reported as ``slips`` here. The report states this central finding.
* ``slips`` - another player's next legal move closes the window and there is no cover;
* ``unreachable`` - the window never opens (no provider / no active registration), the
  data names no calendar point, or the closing step has no rule.

What is DERIVED from the engine (removing the engine fact moves the audit): ``PAUSE_POINTS``,
``hold_rewind.is_irreversible_step`` (the tests probe it), the ``@window_provider``
``file:line`` and window contexts (AST), the ``@on_event`` registration line (AST), the
``window_use`` / ``register_ability`` decorator line (``inspect``), the active version of
a variant registration, and the note provider. What is DECLARED in ``EXTRA_RULES``: the
closing step and gate of points the action-card table does not cover (e.g. ``phase/during``,
``any_time/any``, the note-only ``component.gained/when``); a point without a rule is
reported as ``unreachable``, never silently classified.

CLI: ``uv run python -m src.audit.component_windows --write`` regenerates the report.
"""

from __future__ import annotations

import argparse
import ast
import inspect
import sys
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from src.audit import action_card_windows as cards
from src.audit import timing_catalog, timing_reach
from src.audit.compliance_sweep import _note_applies_itself  # noqa: SLF001 - shared T-0280 gate
from src.core import faction_components, promissory_play, reaction_cards, rules_hooks, variants
from src.core.game_events import GameEvent, Moment, event_point
from src.core.registry import StaticDataRegistry

REPORT_DATE = "2026-12-10"
DOC_PATH = (
    Path(__file__).resolve().parent.parent.parent
    / "docs" / "audit" / REPORT_DATE / "COMPONENT_WINDOWS.md"
)
SRC = Path(__file__).resolve().parent.parent
REPO = SRC.parent
HOOKS_DIR = SRC / "core" / "hooks"

Point = tuple[str, str]
CATEGORIES: tuple[str, ...] = (
    "abilities",
    "breakthroughs",
    "explores",
    "leaders",
    "promissory_notes",
    "relics",
    "technologies",
)
CHANNELS: tuple[str, ...] = ("offer", "hand", "now", "button")
DECISIONS: frozenset[str] = frozenset(CHANNELS)

CLASSES: tuple[str, ...] = cards.CLASSES
WAITS = cards.WAITS
HOLDER_GATED = cards.HOLDER_GATED
REWIND = cards.REWIND
SLIPS = cards.SLIPS
UNREACHABLE = cards.UNREACHABLE
_RANK = cards._RANK
BLOCK_KINDS = cards.BLOCK_KINDS
ROLL = cards.ROLL
DRAW = cards.DRAW
PHASE = cards.PHASE
GATES = cards.GATES
HOLD_POINT = cards.HOLD_POINT
PLAIN = cards.PLAIN
PointRule = cards.PointRule

# Points only non-action-card components use (the action-card table is imported and kept
# untouched). Every gate must be in GATES; a test proves that. The closing step is the
# engine step that ends the window when the channel has no protective pause.
EXTRA_RULES: dict[Point, PointRule] = {
    ("agenda.votes_cast", "when"): PointRule("other", "the next voter casts votes"),
    ("any_time", "any"): PointRule(
        "holder", "no step closes it - the holder may use it at any time"
    ),
    ("combat", "end"): PointRule("other", "the combat closes"),
    ("combat.step", "after"): PointRule("other", "the next combat step resolves"),
    ("component.gained", "when"): PointRule("other", "the gain resolves"),
    ("economy.commodities_replenished", "when"): PointRule(
        "other", "the replenish step ends"
    ),
    ("economy.resources_spent", "when"): PointRule("other", "the research resolves"),
    ("phase", "during"): PointRule("self", "the phase ends after the holder's own turn"),
    ("phase", "end"): PointRule("other", "the first step of the next phase"),
    ("state.condition", "when"): PointRule(
        "holder", "the condition stays until the holder uses it"
    ),
    ("status.step", "when"): PointRule("self", "the status step proceeds"),
    ("tactical.action", "end"): PointRule("self", "the holder's tactical action ends"),
    ("tactical.units_committed", "during"): PointRule(
        "self", "the ground combat rolls"
    ),
    ("technology.research", "after"): PointRule("other", "the research resolves"),
    ("turn", "during"): PointRule("self", "the holder's turn ends"),
    ("technology.research", "when"): PointRule("other", "the research resolves"),
    ("unit.ability_used", "when"): PointRule(
        "other", "the unit ability roll resolves", ROLL
    ),
}
RULES: dict[Point, PointRule] = {**cards.RULES, **EXTRA_RULES}

# Declared window points the text classifier misses because the trigger phrase is not at
# the start of the card text (T-0402). Each entry is the point the component's own hook
# checks: Genetic Recombination's window_use requires open voting with a current voter
# (``factions/mahact.py`` ``_gr_window``) - the provider opens
# ``agenda.votes_cast/when`` while that voter is about to cast
# (``hooks/reactions_agenda.py`` ``agenda_windows``; no provider opens the ``before``
# moment, which only GR's own effect fires). Hegemonic Trade Policy's ability requires
# the holder to be the producing player before production is used
# (``factions/winnu.py`` ``_producing``). The official HTP text ("Exhaust this card when
# ... use PRODUCTION") classifies to no window; the PAX text starts with "When" and
# already carries this point as its declared window.
DECLARED_POINTS: dict[str, Point] = {
    "technologies:gr": ("agenda.votes_cast", "when"),
    "technologies:htp": ("production.used", "when"),
}

_EVENT_POINTS: dict[str, Point] = {
    event_point(event, moment): (event.value, moment.value)
    for event in GameEvent
    for moment in Moment
}


# ---------------------------------------------------------------------------------- structure


@dataclass(frozen=True)
class Measurement:
    """One channel's reading of one window point (the class logic works per point)."""

    point: Point | None
    channel: str
    klass: str
    closes: str
    block: str | None = None
    where: str | None = None


@dataclass(frozen=True)
class Window:
    """One component of one content set, with its measured class."""

    content_set: str
    category: str
    component_id: str
    name: str
    source: str
    kind: str
    timing: str
    channel: str
    channels: tuple[str, ...]
    points: tuple[Point, ...]
    offers: tuple[Point, ...]
    providers: tuple[str, ...]
    klass: str
    basis: str
    closes: str
    block: str | None
    optional: bool
    identity: tuple[str, str, str, str, str]
    same_as_official: bool = False

    @property
    def key(self) -> str:
        return f"{self.category}:{self.component_id}"


# ------------------------------------------------------------------------------- engine facts


def pause_coverage() -> frozenset[Point]:
    """Points held by a protective pause, read from ``reaction_pause.PAUSE_POINTS``."""
    return cards.pause_coverage()


def irreversible_reasons() -> dict[str, str | None]:
    """Probe ``hold_rewind.is_irreversible_step`` for the declared block kinds."""
    return cards.irreversible_reasons()


# --------------------------------------------------------------------------------- providers


def _where(path: Path, line: int) -> str:
    try:
        relative = path.resolve().relative_to(REPO)
    except ValueError:
        relative = path
    return f"{relative.as_posix()}:{line}"


def _function_where(fn: Callable[..., Any]) -> str:
    """``file:line`` of a registered function/decorator (unwraps ``functools.wraps``)."""
    original = inspect.unwrap(fn)
    try:
        _source, line = inspect.getsourcelines(original)
        path = inspect.getsourcefile(original)
    except (OSError, TypeError):
        return "?"
    if path is None:
        return "?"
    return _where(Path(path), line)


def _read(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))


def _enum_pair(event: ast.expr, moment: ast.expr) -> Point | None:
    if not (isinstance(event, ast.Attribute) and isinstance(moment, ast.Attribute)):
        return None
    if getattr(event.value, "id", "") != "GameEvent" or getattr(moment.value, "id", "") != "Moment":
        return None
    try:
        return GameEvent[event.attr].value, Moment[moment.attr].value
    except KeyError:
        return None


def hook_locations(root: Path = HOOKS_DIR) -> dict[tuple[str, str, Point], str]:
    """Registration ``file:line`` of every ``@on_event`` decorator, keyed by point.

    A function may carry two ``@on_event`` decorators; the point in the decorator decides
    the line (the ``inspect`` line would be the first decorator only).
    """
    found: dict[tuple[str, str, Point], str] = {}
    for path in root.rglob("*.py"):
        module = _read(path)
        dotted = path.relative_to(REPO).with_suffix("").as_posix().replace("/", ".")
        for fn in ast.walk(module):
            if not isinstance(fn, ast.FunctionDef):
                continue
            for decorator in fn.decorator_list:
                if not isinstance(decorator, ast.Call):
                    continue
                func = decorator.func
                name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
                if name != "on_event" or len(decorator.args) < 2:
                    continue
                point = _enum_pair(decorator.args[0], decorator.args[1])
                if point is not None:
                    found[(dotted, fn.name, point)] = _where(path, decorator.lineno)
    return found


def _active_window_use(
    registry: StaticDataRegistry, key: str
) -> Callable[..., str | None] | None:
    return faction_components._active(  # noqa: SLF001 - the audit reads the engine registry
        faction_components._WINDOW_USES,
        faction_components._VARIANT_WINDOW_USES,
        registry,
        key,
    )


def _holds(key: str, registry: StaticDataRegistry) -> bool:
    return faction_components._flag(  # noqa: SLF001
        faction_components._HOLD_RESPONSES,
        faction_components._VARIANT_HOLD_RESPONSES,
        registry,
        key,
    )


def _inert(registry: StaticDataRegistry, key: str) -> bool:
    """A replaced component with no registration for the content set in play is inert."""
    category, _, component = key.partition(":")
    if category == "promissory_notes":
        return promissory_play.inert(registry, component)
    return faction_components._inert(registry, key)  # noqa: SLF001


def _dead_keys(reach: timing_reach.Reach) -> set[str]:
    return {entry.split(" @ ", 1)[0] for entry in reach.dead_hand}


def _reach(registry: StaticDataRegistry) -> timing_reach.Reach:
    rules_hooks.bind_registry(registry)
    return timing_reach.analyse(registry, set())


def _active_decision(
    registry: StaticDataRegistry,
    key: str,
    names: set[str],
) -> bool:
    """Is a decision channel registered for this content set (or inert/dead and flagged)?"""
    if "hand" in names:
        return True  # a note in the data keeps its window; inert/dead notes are unreachable
    if "offer" in names:
        for hook in rules_hooks.all_hooks():
            if not (hook.optional or hook.decide):
                continue
            if rules_hooks.hook_component_key(hook) != key:
                continue
            if hook.point in _EVENT_POINTS and rules_hooks.variant_active_for(hook, registry):
                return True
    if "now" in names and _active_window_use(registry, key) is not None:
        return True
    if "button" in names:
        _, _, component = key.partition(":")
        if rules_hooks.ability_for(component) is not None:
            return True
    return False


def universe(registry: StaticDataRegistry) -> dict[str, timing_catalog.Entry]:
    """Components of the audited categories with a player-decision channel (non-excluded).

    A channel counts only while its registration is in play (``variant_active_for``,
    ``_active_window_use``, ``ability_for``): an inactive variant hook of another content
    set does not put a component into the universe. A replaced/inert note stays in it so
    the report can call it ``unreachable``.
    """
    reach = _reach(registry)
    entries = {
        entry.key: entry
        for entry in timing_catalog.collect(registry)
        if entry.key.partition(":")[0] in CATEGORIES
        and not rules_hooks._excluded_component(entry.key)
    }
    wanted: set[str] = set()
    dead = _dead_keys(reach)
    for key in entries:
        names = {
            item.split("@")[0]
            for item in reach.channels.get(key, [])
            if item.split("@")[0] in DECISIONS
        }
        if names == {"hand"} and key in dead and _note_applies_itself(registry, reach, key):
            # A held note whose own mechanism applies it without a hand play (the
            # shared T-0280 gate in compliance_sweep, e.g. Fires of the Gashlai
            # under PAX) is never played from the hand: its dead hand window is a
            # false positive, not a player decision, so it stays out of the universe.
            continue
        if names and _active_decision(registry, key, names):
            wanted.add(key)
    ordered = sorted(wanted, key=lambda key: (entries[key].kind, key))
    return {key: entries[key] for key in ordered}


# -------------------------------------------------------------------------------- classification


def _timing(entry: timing_catalog.Entry) -> str:
    if entry.category == "promissory_notes":
        window = promissory_play._window_text(entry.body)  # noqa: SLF001 - the note window
        if window:
            return window
    if entry.window_text:
        return entry.window_text
    if entry.clauses:
        return entry.clauses[0].text
    return entry.body


def _phase(entry: timing_catalog.Entry) -> str | None:
    if entry.window is None:
        return None
    return dict(entry.window.ctx).get("phase")


def _note_subject(entry: timing_catalog.Entry) -> str:
    window = promissory_play._window_text(entry.body)  # noqa: SLF001
    return reaction_cards.relation_from_text(window or entry.body)


def _point(entry: timing_catalog.Entry) -> Point | None:
    if entry.window is None:
        return DECLARED_POINTS.get(entry.key)
    return entry.window.event.value, entry.window.moment.value


def _no_hold(closes: str, block: str | None) -> str:
    """A closing step with no HOLD net (notes / window uses are not hold-rewindable)."""
    if block == ROLL:
        return f"{closes} - a die roll and no HOLD cover"
    return f"{closes} - no HOLD cover"


def classify_point(
    point: Point | None,
    rule: PointRule | None,
    subject: str,
    context: str = PLAIN,
    phase: str = "",
    pins_target: bool = False,
    *,
    channel: str,
) -> tuple[str, str, str | None]:
    """Class of one window point for a non-action-card channel.

    ``waits`` (pause/hold/queue), ``holder-gated`` and ``unreachable`` come from the shared
    action-card classifier. A ``rewind`` it returns is converted to ``slips``: hold-rewind
    covers action cards only (``hold_rewind._cards_at``), so no other channel has a net.
    """
    if point is None:
        return UNREACHABLE, "no window point in the data", None
    klass, closes, block = cards._point_class(  # noqa: SLF001 - shared class logic
        point, rule, subject, context, phase, pins_target
    )
    if channel == "hand" or channel in ("now", "button"):
        if klass == REWIND:
            klass = SLIPS
            closes = _no_hold(closes, block)
        elif klass == SLIPS and block in (DRAW, PHASE):
            closes = closes.replace("blocks the rewind", "and no HOLD cover")
    return klass, closes, block


def _measurement(
    point: Point | None,
    channel: str,
    rule: PointRule | None,
    subject: str,
    context: str = PLAIN,
    phase: str = "",
    pins_target: bool = False,
    where: str | None = None,
) -> Measurement:
    klass, closes, block = classify_point(
        point, rule, subject, context, phase, pins_target, channel=channel
    )
    return Measurement(point, channel, klass, closes, block, where)


def _offer_measurements(
    key: str,
    registry: StaticDataRegistry,
    locations: dict[tuple[str, str, Point], str],
) -> list[Measurement]:
    found: list[Measurement] = []
    for hook in rules_hooks.all_hooks():
        if not (hook.optional or hook.decide):
            continue
        if rules_hooks.hook_component_key(hook) != key:
            continue
        if not rules_hooks.variant_active_for(hook, registry):
            continue
        point = _EVENT_POINTS.get(hook.point)
        if point is None:
            continue
        where = locations.get(
            (hook.fn.__module__, hook.fn.__name__, point),
            _function_where(hook.fn),
        )
        found.append(
            Measurement(
                point,
                "offer",
                WAITS,
                "an offer blocks the game until it is answered",
                None,
                where,
            )
        )
    return found


def _hook_fallbacks(
    key: str,
    registry: StaticDataRegistry,
    locations: dict[tuple[str, str, Point], str],
) -> list[str]:
    """Registration lines of every active hook for ``key`` (the provider may be dynamic)."""
    found: list[str] = []
    for hook in rules_hooks.all_hooks():
        if rules_hooks.hook_component_key(hook) != key:
            continue
        if not rules_hooks.variant_active_for(hook, registry):
            continue
        point = _EVENT_POINTS.get(hook.point)
        where = _function_where(hook.fn)
        if point is not None:
            where = locations.get(
                (hook.fn.__module__, hook.fn.__name__, point), where
            )
        found.append(where)
    return found


def _note_home(registry: StaticDataRegistry, template: str) -> set[str]:
    modules: set[str] = set()
    effect = rules_hooks.effect_for(promissory_play.effect_key(template))
    if effect is not None:
        modules.add(effect.__module__)
    condition = promissory_play.condition_for(registry, template)
    if condition is not None:
        modules.add(condition.__module__)
    return modules


def _hand_measurements(
    entry: timing_catalog.Entry,
    registry: StaticDataRegistry,
    providers: dict[Point, list[cards.Provider]],
    dead: set[str],
) -> list[Measurement]:
    key = entry.key
    template = entry.cid
    points = [(event.value, moment.value) for event, moment in
              promissory_play.reaction_points(registry, template)]
    if _inert(registry, key):
        return [
            Measurement(point, "hand", UNREACHABLE,
                        "replaced by the content set with no PAX registration", None)
            for point in points
        ] or [Measurement(None, "hand", UNREACHABLE,
                          "replaced by the content set with no PAX registration", None)]
    if key in dead:
        return [
            Measurement(point, "hand", UNREACHABLE,
                        "no window provider opens this note", None)
            for point in points
        ] or [Measurement(None, "hand", UNREACHABLE,
                          "no window provider opens this note", None)]
    if not points:
        return [Measurement(None, "hand", UNREACHABLE,
                            "the data names no reaction window", None)]
    subject = (
        reaction_cards.ANY
        if promissory_play.any_subject_active(registry, template)
        else _note_subject(entry)
    )
    phase_filter = _phase(entry)
    home = _note_home(registry, template)
    effect = rules_hooks.effect_for(promissory_play.effect_key(template))
    effect_where = _function_where(effect) if effect is not None else None
    found: list[Measurement] = []
    for point in points:
        available = sorted(
            providers.get(point, []), key=lambda provider: (provider.where, provider.function)
        )
        selected = cards._selected(  # noqa: SLF001 - same provider filter as T-0255
            available, phase_filter, home
        )
        contexts = sorted({cards._context(provider.function, point) for provider in selected})
        if not contexts:
            contexts = [PLAIN]
        phase = selected[0].phase if selected else ""
        where = (
            ", ".join(dict.fromkeys(provider.where for provider in selected))
            or effect_where
        )
        readings = [
            _measurement(point, "hand", RULES.get(point), subject, context, phase, False, where)
            for context in contexts
        ]
        found.append(min(readings, key=lambda item: _RANK[item.klass]))
    return found


def _now_measurements(
    entry: timing_catalog.Entry,
    registry: StaticDataRegistry,
    channel: str,
) -> list[Measurement]:
    key = entry.key
    if _inert(registry, key):
        return [Measurement(None, channel, UNREACHABLE,
                            "replaced by the content set with no PAX registration", None)]
    if channel == "button":
        technology = entry.cid
        ability = rules_hooks.ability_for(technology)
        if ability is None:
            return [Measurement(None, channel, UNREACHABLE,
                                "no active ability registration", None)]
        where = _function_where(ability[0])
    else:
        check = _active_window_use(registry, key)
        if check is None:
            return [Measurement(None, channel, UNREACHABLE,
                                "no active window-use registration", None)]
        where = _function_where(check)
    if _holds(key, registry):
        return [
            _measurement(
                HOLD_POINT, channel, RULES.get(HOLD_POINT), reaction_cards.SELF,
                phase="", where=where,
            )
        ]
    point = _point(entry)
    if point is None:
        return [Measurement(None, channel, UNREACHABLE,
                            "the data names no window the classifier recognises", where)]
    return [
        _measurement(
            point, channel, RULES.get(point), reaction_cards.SELF,
            phase=_phase(entry) or "", where=where,
        )
    ]


def _analyse(registry: StaticDataRegistry) -> list[Window]:
    rules_hooks.bind_registry(registry)
    reach = _reach(registry)
    entries = universe(registry)
    providers = cards.providers()
    locations = hook_locations()
    dead = _dead_keys(reach)
    rows: list[Window] = []
    for key, entry in entries.items():
        channel_entries = reach.channels.get(key, [])
        raw_names = {item.split("@")[0] for item in channel_entries}
        measurements: list[Measurement] = []
        if "offer" in raw_names:
            measurements.extend(_offer_measurements(key, registry, locations))
        if "hand" in raw_names:
            measurements.extend(_hand_measurements(entry, registry, providers, dead))
        for channel in ("now", "button"):
            if channel in raw_names and (
                (channel == "now" and _active_window_use(registry, key) is not None)
                or (channel == "button" and rules_hooks.ability_for(entry.cid))
            ):
                measurements.extend(_now_measurements(entry, registry, channel))
        if not measurements:
            measurements = [
                Measurement(None, "none", UNREACHABLE,
                            "no active player-decision channel", None)
            ]
        chosen = max(measurements, key=lambda item: _RANK[item.klass])
        points = sorted(
            {
                item.point
                for item in measurements
                if item.point is not None and item.channel != "offer"
            },
            key=str,
        )
        offers = sorted(
            {item.point for item in measurements
             if item.channel == "offer" and item.point is not None},
            key=str,
        )
        channels = tuple(sorted({item.channel for item in measurements
                                 if item.channel != "none"}))
        basis = (
            f"{chosen.point[0]}/{chosen.point[1]} ({chosen.channel}): {chosen.closes}"
            if chosen.point is not None
            else f"{chosen.channel}: {chosen.closes}"
        )
        provider_lines = {item.where for item in measurements if item.where is not None}
        if not provider_lines:
            provider_lines = set(_hook_fallbacks(key, registry, locations))
        rows.append(
            Window(
                content_set=registry.content_set,
                category=entry.category,
                component_id=entry.cid,
                name=entry.name,
                source=entry.source,
                kind=entry.kind,
                timing=_timing(entry),
                channel=chosen.channel,
                channels=channels,
                points=tuple(points),
                offers=tuple(offers),
                providers=tuple(sorted(provider_lines)),
                klass=chosen.klass,
                basis=basis,
                closes=chosen.closes,
                block=chosen.block,
                optional=entry.optional,
                identity=(entry.name, entry.body, str(entry.window), entry.kind,
                          str(entry.optional)),
            )
        )
    return rows


def analyse(registry: StaticDataRegistry) -> list[Window]:
    """Classify every non-action-card component with a decision channel exactly once."""
    return _analyse(registry)


def _analyse_all() -> tuple[dict[str, list[Window]], dict[str, timing_reach.Reach]]:
    previous = rules_hooks.bound_registry()
    try:
        official_registry = StaticDataRegistry(content_set=variants.OFFICIAL)
        pax_registry = StaticDataRegistry(content_set=variants.PAX)
        official = _analyse(official_registry)
        pax = _analyse(pax_registry)
        official_by_key = {row.key: row for row in official}
        pax = [
            replace(
                row,
                same_as_official=(
                    row.key in official_by_key
                    and official_by_key[row.key].identity == row.identity
                ),
            )
            for row in pax
        ]
        coverage = {
            variants.OFFICIAL: _reach(official_registry),
            variants.PAX: _reach(pax_registry),
        }
        return {variants.OFFICIAL: official, variants.PAX: pax}, coverage
    finally:
        if previous is not None:
            rules_hooks.bind_registry(previous)


def analyse_all() -> dict[str, list[Window]]:
    """Both content sets, each with every audited component classified."""
    return _analyse_all()[0]


# ------------------------------------------------------------------------------------- report


def _cell(text: str) -> str:
    return text.replace("|", r"\|")


def _snip(text: str, limit: int = 90) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _row_set(row: Window) -> str:
    if row.content_set == variants.OFFICIAL:
        return "official"
    return "official (also in PAX)" if row.same_as_official else "PAX"


def _table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> list[str]:
    if not rows:
        return ["_None._", ""]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    lines.extend("| " + " | ".join(_cell(value) for value in row) + " |" for row in rows)
    lines.append("")
    return lines


def _class_rows(rows: list[Window], klass: str) -> list[tuple[str, ...]]:
    return [
        (
            row.key,
            _row_set(row),
            row.category,
            _snip(row.timing),
            _snip(row.closes),
            row.channel,
            ", ".join(row.providers) or "-",
        )
        for row in rows
        if row.klass == klass
    ]


def _counts_table(rows: list[Window], title: str) -> list[str]:
    counts = Counter(row.klass for row in rows)
    by_category: dict[str, Counter[str]] = {
        category: Counter(row.klass for row in rows if row.category == category)
        for category in CATEGORIES
    }
    lines = [f"### {title}", ""]
    lines += _table(
        ("category", *CLASSES, "total"),
        [
            (
                category,
                *(str(by_category[category].get(klass, 0)) for klass in CLASSES),
                str(sum(by_category[category].values())),
            )
            for category in CATEGORIES
        ]
        + [
            (
                "**total**",
                *(str(counts.get(klass, 0)) for klass in CLASSES),
                str(len(rows)),
            )
        ],
    )
    return lines


def _gaps(reach: timing_reach.Reach) -> list[str]:
    return [
        f"* dead hooks: **{len(reach.dead_hooks)}**"
        + (": " + ", ".join(f"`{item}`" for item in reach.dead_hooks) if reach.dead_hooks else ""),
        f"* dead hand windows: **{len(reach.dead_hand)}**"
        + (": " + ", ".join(f"`{item}`" for item in reach.dead_hand) if reach.dead_hand else ""),
        f"* effects with no channel: **{len(reach.dead_effects)}**"
        + (": " + ", ".join(f"`{item}`" for item in reach.dead_effects)
           if reach.dead_effects else ""),
    ]


def render_markdown(
    data: dict[str, list[Window]],
    coverage: dict[str, timing_reach.Reach] | None = None,
) -> str:
    """The report of step 2 (deterministic: no clock, no random data)."""
    if coverage is None:
        previous = rules_hooks.bound_registry()
        try:
            coverage = {
                variants.OFFICIAL: _reach(StaticDataRegistry(content_set=variants.OFFICIAL)),
                variants.PAX: _reach(StaticDataRegistry(content_set=variants.PAX)),
            }
        finally:
            if previous is not None:
                rules_hooks.bind_registry(previous)
    official = data[variants.OFFICIAL]
    pax = data[variants.PAX]
    lines = [
        "# Component windows - can a human use every note, leader, ability, technology, "
        "breakthrough and relic before its window closes",
        "",
        f"Generated by `uv run python -m src.audit.component_windows --write` ({REPORT_DATE}).",
        "Audit only: it changes no game behaviour (T-0309).",
        "",
        "## Method",
        "",
        "The universe is every `timing_catalog.collect` entry of the seven named categories "
        "whose `timing_reach` channel is a player decision (`offer` / `hand` / `now` / "
        "`button`). A channel counts only while its registration is in play "
        "(`variant_active_for`, the active `window_use`, `ability_for`): an inactive variant "
        "hook of another content set does not put a component into the universe. A "
        "replaced/inert note stays in it so the report can call it `unreachable`. `auto`, "
        "`mod` and `rule` components act on their own and are not listed; "
        "action cards are T-0255, agendas are not held by a player and galactic events are "
        "excluded by the user (`assets/excluded_components.json`).",
        "",
        "Derived from the engine (removing the engine fact moves the audit):",
        "",
        "* **pause** moments: `reaction_pause.PAUSE_POINTS` keys plus the WHEN moments each "
        "pause covers; no pause list is kept in this module.",
        "* **blocking kind** of the closing step (`roll` / `draw` / `phase`): the tests probe "
        "`hold_rewind.is_irreversible_step` for each kind.",
        "* **provider** `file:line`: AST scan of `@window_provider` functions (T-0255 helper), "
        "filtered by phase and by the note's own module.",
        "* **offer registration** `file:line`: AST scan of `@on_event` decorators (a function "
        "with two decorators keeps both lines), only while the hook's version is in play "
        "(`rules_hooks.variant_active_for`).",
        "* **window-use / ability registration** `file:line`: `inspect` on the active "
        "`window_use` / `register_ability` wrapper (it follows `functools.wraps`).",
        "* **engine window** of a `now` / `button` use: the component's declared window "
        "(`timing_catalog.classify_window`).",
        "",
        "Declared in this module (`EXTRA_RULES` and `DECLARED_POINTS`, checked by the "
        "tests): the closing step and gate of points the action-card table does not cover, "
        "and the window of a component whose trigger phrase the classifier misses. A point "
        "without a rule, a "
        "window the data does not name, or a replaced/inert note with no active registration "
        "is reported as `unreachable`, never silently classified.",
        "",
        "One class per component: the strongest mechanism among its channels "
        "(`unreachable` > `waits` > `holder-gated` > `rewind` > `slips`).",
        "",
        "**HOLD covers action cards only.** `hold_rewind._cards_at` walks "
        "`action_cards.playability`; no promissory note and no window use can be recovered "
        "with `POST /hold/play`. A point that would be `rewind` for an action card is "
        "therefore `slips` here. The `rewind` table is empty by construction; the API test "
        "proves the note has no HOLD step.",
        "",
        "## Counts",
        "",
    ]
    lines += _counts_table(official, "official")
    lines += _counts_table(pax, "PAX")
    lines += [
        "PAX rows whose text and window are identical to the official component are "
        "labelled `official (also in PAX)` in the class tables.",
        "",
        "## Slips",
        "",
        "Another player's next legal move closes the window and there is no cover (no "
        "protective pause, no offer, no queue, no HOLD). This is the actionable list for the "
        "director.",
        "",
    ]
    lines += _table(
        ("component", "set", "category", "timing text", "what closes it", "channel",
         "provider / registration"),
        _class_rows(official, SLIPS) + _class_rows(pax, SLIPS),
    )
    lines += [
        "## Closed by a die roll",
        "",
        "The same `slips` rows whose closing step is a die roll (there is no HOLD net, so a "
        "roll is a hard stop).",
        "",
    ]
    lines += _table(
        ("component", "set", "category", "timing text", "the move that closes it (and rolls)",
         "channel", "provider / registration"),
        [
            (
                row.key, _row_set(row), row.category, _snip(row.timing), _snip(row.closes),
                row.channel, ", ".join(row.providers) or "-",
            )
            for row in [*official, *pax]
            if row.klass in (SLIPS, REWIND) and row.block == ROLL
        ],
    )
    lines += [
        "## Unreachable",
        "",
        "No active provider/registration, no window point in the data, or no rule for the "
        "point.",
        "",
    ]
    lines += _table(
        ("component", "set", "category", "timing text", "why", "channel",
         "provider / registration"),
        [
            (
                row.key, _row_set(row), row.category, _snip(row.timing), _snip(row.basis),
                row.channel, ", ".join(row.providers) or "-",
            )
            for row in [*official, *pax]
            if row.klass == UNREACHABLE
        ],
    )
    lines += [
        "## Rewind (hold-rewind is the only cover)",
        "",
        "Empty: `hold_rewind` covers action cards only (`hold_rewind._cards_at`), so no "
        "promissory note or window use can be rewound. Every such point is under `slips`; "
        "this table is kept so the absence is visible.",
        "",
    ]
    lines += _table(
        ("component", "set", "category", "timing text", "the move that closes it", "channel",
         "provider / registration"),
        [
            (
                row.key, _row_set(row), row.category, _snip(row.timing), _snip(row.closes),
                row.channel, ", ".join(row.providers) or "-",
            )
            for row in [*official, *pax]
            if row.klass == REWIND and row.block != ROLL
        ],
    )
    lines += [
        "## Holder-gated",
        "",
        "The step after the window needs the holder's own input, so another player's move "
        "cannot close it.",
        "",
    ]
    lines += _table(
        ("component", "set", "category", "timing text", "the step that waits for the holder",
         "channel", "provider / registration"),
        _class_rows(official, HOLDER_GATED) + _class_rows(pax, HOLDER_GATED),
    )
    lines += [
        "## Waits",
        "",
        "A protective pause, the Sabotage hold window, or an optional/mandatory offer "
        "(an offer blocks the game until it is answered).",
        "",
    ]
    lines += _table(
        ("component", "set", "category", "timing text", "what covers the moment", "channel",
         "provider / registration"),
        _class_rows(official, WAITS) + _class_rows(pax, WAITS),
    )
    lines += [
        "## Coverage gaps from `timing_reach`",
        "",
        "official:",
        "",
        *_gaps(coverage[variants.OFFICIAL]),
        "",
        "PAX:",
        "",
        *_gaps(coverage[variants.PAX]),
        "",
        "## Notes",
        "",
        "* The offer channel is `waits` by construction: `pending_offers` blocks the next "
        "step (`phase_flow.ready_to_auto_advance`), so an unanswered offer cannot be "
        "overtaken by another player. One API scenario proves it once.",
        "* `technologies:it` (Instinct Training) is a `window_use(holds=True)`: its window "
        "is the Sabotage hold-play window, so it waits.",
        "* `technologies:htp` (Hegemonic Trade Policy) and `technologies:gr` (Genetic "
        "Recombination) carry their window as a declared point (`DECLARED_POINTS`, T-0402): "
        "the classifier misses them because the trigger phrase is not at the start of the "
        "card text. HTP's point is `production.used/when`, gated by the holder's own "
        "production order; GR's point is `agenda.votes_cast/when`, closed by the voter "
        "casting votes.",
        "* A note whose window is opened by a generic provider (e.g. Stymie at "
        "`tactical.ships_moved/after`) has no HOLD net: the window is gone after the active "
        "player's next step and `promissory_play.play` has no rewind path.",
        "* `promissory_notes:fires` (PAX) is excluded from the universe (T-0402): its only "
        "decision channel is a dead hand window, but its effect is a MODIFY that runs while "
        "the holder keeps the note (T-0280, `auto`/`mod` channels) - it is never played from "
        "the hand, so there is no player-decision window to audit.",
        "",
    ]
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    """CLI: print the report or write it to ``docs/audit/2026-12-10/COMPONENT_WINDOWS.md``."""
    parser = argparse.ArgumentParser(description="Component window reach audit.")
    parser.add_argument("--write", action="store_true", help="write the markdown report")
    args = parser.parse_args(argv)
    data, coverage = _analyse_all()
    report = render_markdown(data, coverage)
    if args.write:
        DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
        DOC_PATH.write_text(report, encoding="utf-8", newline="\n")
        print(f"Wrote {DOC_PATH}")
    else:
        print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
