"""Action-card window audit: does a human get a chance to play every action card?

The question (T-0255): a reaction card can only be played while its window is open, and the game
does not wait for reactions (RULES.md 53.7). This module measures, for every action card of the
``official`` and PAX content sets, which engine mechanism keeps its window open long enough for a
human to react, and writes the answer to ``docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md``.

Classes (one per card, the strongest mechanism among its window points):

* ``waits`` - a protective pause (``core/reaction_pause.PAUSE_POINTS``, RULES.md 54.10), the
  Sabotage hold-play window (``core/card_hold.py``, RULES.md 53.6) or an engine timing window
  whose queue includes the holder (combat assignment, announce retreats);
* ``holder-gated`` - the step after the window needs the holder's own input, so it cannot be
  closed by somebody else's move (the holder's own turn/action, or the holder as the target that
  assigns Space Cannon hits);
* ``rewind`` - only hold-rewind covers it (RULES.md 53.7); the report says whether a die roll,
  deck change or phase/round change blocks that rewind;
* ``slips`` - another player's next legal move closes it and rewind cannot recover it;
* ``unreachable`` - no window provider ever makes it playable (cross-checked with
  ``timing_reach.dead_hand``) or a window point has no rule.

What is DERIVED from the engine (not declared here): pause moments (``PAUSE_POINTS``), the
irreversible kinds hold-rewind refuses (a test probes ``hold_rewind.is_irreversible_step``), the
provider ``file:line`` (AST), the phase filter (``game_events.classify_window`` and the provider
context), whether the card's condition pins the holder as the target (the condition source) and
which engine window holds a point (the provider source, cross-checked by a test). What is
DECLARED in ``RULES``: the step that closes each window and a default gate; a test fails when a
point has no rule or an unknown gate.

CLI: ``uv run python -m src.audit.action_card_windows --write`` regenerates the report.
"""

from __future__ import annotations

import argparse
import ast
import inspect
import sys
import textwrap
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from src.audit import timing_reach
from src.core import hold_rewind, reaction_cards, rules_hooks, variants
from src.core.components import ActionCardDef, ComponentCategory
from src.core.game_events import GameEvent, Moment, classify_window
from src.core.game_state import GameState, Phase
from src.core.reaction_cards import SELF
from src.core.reaction_pause import PAUSE_POINTS
from src.core.registry import StaticDataRegistry

REPORT_DATE = "2026-12-09"
DOC_PATH = (
    Path(__file__).resolve().parent.parent.parent
    / "docs" / "audit" / REPORT_DATE / "ACTION_CARD_WINDOWS.md"
)
SRC = Path(__file__).resolve().parent.parent
HOOKS_DIR = SRC / "core" / "hooks"

Point = tuple[str, str]

WAITS = "waits"
HOLDER_GATED = "holder-gated"
REWIND = "rewind"
SLIPS = "slips"
UNREACHABLE = "unreachable"
CLASSES: tuple[str, ...] = (WAITS, HOLDER_GATED, REWIND, SLIPS, UNREACHABLE)
# Unknown point/gate ranks above every real class: the card is reported as unreachable instead
# of being silently folded into a class the audit cannot prove.
_RANK = {UNREACHABLE: 4, WAITS: 3, HOLDER_GATED: 2, REWIND: 1, SLIPS: 0}

# Irreversible step kinds. ``hold_rewind.is_irreversible_step`` is the only source of truth;
# ``tests/test_action_card_windows.py`` probes it for each kind (and fails if one disappears).
ROLL = "roll"
DRAW = "draw"
PHASE = "phase"
BLOCK_KINDS: frozenset[str] = frozenset({ROLL, DRAW, PHASE})

# Window queues an engine timing window can hold. The audit test proves the provider function
# really gates on the named window, so removing the window moves the audit.
ASSIGN_QUEUE = "assign_queue"  # WindowType.COMBAT_ASSIGN_HITS
RETREAT_QUEUE = "retreat_queue"  # WindowType.COMBAT_RETREAT
TARGET_ASSIGN = "target_assign"  # Space Cannon hits wait for the target to assign
SPACE_CANNON_STEP = "space_cannon_step"  # Space Cannon Offense step
OPENING = "opening"  # invasion opening (bombardment / commit)
GROUND_COMBAT = "ground_combat"  # ground combat rolls
PLAIN = "plain"  # no engine timing window; the ordinary step closes it

# Every gate a PointRule may declare; anything else makes the card unreachable (and a test
# fails), never a silent fall-through to rewind.
GATES: frozenset[str] = frozenset({"self", "holder", "other", "hold"})

HOLD_POINT: Point = ("cards.action_played", "when")  # Sabotage hold-play (RULES.md 53.6)


@dataclass(frozen=True)
class PointRule:
    """Declared fact for one (event, moment): the closing step and its default gate.

    ``gate``: ``self`` (the holder acts next when the card's subject is ``self``), ``holder``
    (the holder is always the one who acts next), ``other`` (another player's step closes it) or
    ``hold`` (the Sabotage hold window). ``block`` is the irreversible kind of the closing step
    (``roll`` / ``draw`` / ``phase``); the engine probe in the tests proves the kind is real.
    """

    gate: str
    closes: str
    block: str | None = None


# Hand-declared closing steps; the class logic and the engine windows are derived (see module
# docstring). A new action card with a new window point must add its row - the test fails.
RULES: dict[Point, PointRule] = {
    ("agenda.elected", "when"): PointRule(
        "other", "the agenda outcome is resolved (the speaker's counting step)"
    ),
    ("agenda.outcome_resolved", "during"): PointRule(
        "other", "the outcome resolution proceeds"
    ),
    ("agenda.revealed", "after"): PointRule("other", "the reveal resolves"),
    ("agenda.revealed", "when"): PointRule("other", "the reveal resolves"),
    ("agenda.votes_cast", "after"): PointRule("other", "the next voter casts votes"),
    ("cards.action_discarded", "after"): PointRule(
        "other", "the next committed action clears the discard trace"
    ),
    ("cards.action_played", "when"): PointRule("hold", "the Sabotage hold-play window"),
    ("combat", "start"): PointRule(
        "other", "the first combat round is rolled", ROLL
    ),
    ("combat.hits_assigned", "before"): PointRule(
        "other", "the assignment step ends"
    ),
    ("combat.retreat", "after"): PointRule("other", "the retreating fleet moves"),
    ("combat.roll", "after"): PointRule("other", "the opponent's combat roll", ROLL),
    ("combat.roll", "before"): PointRule("other", "the roll the card modifies", ROLL),
    ("combat.round", "end"): PointRule("other", "the combat is closed"),
    ("combat.round", "start"): PointRule(
        "other", "the round's dice are rolled", ROLL
    ),
    ("combat.step", "start"): PointRule(
        "other", "the Space Cannon shot is made", ROLL
    ),
    ("combat.won", "after"): PointRule("other", "the won combat closes"),
    ("component.action", "after"): PointRule(
        "self", "the holder's next action or end of turn"
    ),
    ("invasion", "start"): PointRule(
        "other", "the invader bombards or commits", ROLL
    ),
    ("phase", "start"): PointRule("other", "the first phase step"),
    ("planet.control_gained", "after"): PointRule(
        "other", "the new controller's turn continues"
    ),
    ("planet.control_gained", "when"): PointRule(
        "self", "the holder's invasion continues"
    ),
    ("production.used", "when"): PointRule("self", "the holder's production order"),
    ("strategy.action", "when"): PointRule("other", "the strategic action resolves"),
    ("strategy.card_chosen", "when"): PointRule("other", "the next picker picks"),
    ("strategy.cards_returned", "when"): PointRule(
        "other", "the status step returns the cards and starts the next round", PHASE
    ),
    ("tactical.ships_moved", "after"): PointRule(
        "other", "the active player continues into combat or invasion"
    ),
    ("tactical.system_activated", "after"): PointRule(
        "self", "the active player's first ship move"
    ),
    ("tactical.units_committed", "after"): PointRule(
        "other", "the ground combat rolls", ROLL
    ),
    ("transaction", "after"): PointRule(
        "other", "the next committed action clears the transaction trace"
    ),
    ("transaction", "when"): PointRule("holder", "the transaction resolves"),
    ("turn", "end"): PointRule("other", "the next player's turn starts"),
    ("turn", "start"): PointRule(
        "other", "the subject's own turn begins (their action)"
    ),
    ("unit.ability_used", "after"): PointRule("other", "the hits are assigned"),
    ("unit.destroyed", "after"): PointRule("other", "the next combat roll", ROLL),
    ("unit.destroyed", "when"): PointRule("other", "the hits are assigned"),
    ("unit.sustain_damage", "after"): PointRule("other", "the Sustain Damage window closes"),
    ("unit.sustain_damage", "when"): PointRule("other", "the Sustain Damage window closes"),
}


@dataclass(frozen=True)
class Provider:
    """One ``@window_provider`` function that yields a point."""

    where: str  # file:decorator line
    phase: str  # literal "phase" from the window context, or ""
    module: str  # dotted module (for the home-module filter)
    function: str
    source: str  # provider + helper sources (gate cross-check)


@dataclass(frozen=True)
class Window:
    """One action card of one content set, with its measured class."""

    content_set: str
    card_id: str
    name: str
    source: str
    timing: str
    reaction: bool
    points: tuple[Point, ...]
    providers: tuple[str, ...]
    contexts: tuple[str, ...]
    klass: str
    basis: str
    closes: str
    block: str | None
    rewindable: bool


# ------------------------------------------------------------------------------- engine facts


def pause_coverage() -> frozenset[Point]:
    """Points held by a protective pause: keys plus the WHEN moments the pause covers."""
    return frozenset(
        (event.value, moment.value)
        for key, covered in PAUSE_POINTS.items()
        for event, moment in (key, *covered)
    )


# Pause points whose pause is GATED only in one phase (T-0307 review). ``(PHASE, START)`` opens
# at every phase start, but only the agenda phase has a step that waits for it
# (``agenda_phase.reveal_agenda``). The strategy-phase start (``manipulate_investments``,
# ``summit``) is NOT gated yet - ``strategy_phase.pick_strategy_card`` has no pause gate, so the
# first pick still closes the window (open follow-up for the director). The map is the engine
# fact the classifier reads; the report follows it.
GATED_BY_PHASE: dict[Point, str] = {("phase", "start"): "agenda"}


def pause_gated(point: Point, provider_phase: str) -> bool:
    """Is the pause of ``point`` backed by a step that waits, in this engine window?"""
    if point not in pause_coverage():
        return False
    phase = GATED_BY_PHASE.get(point)
    return phase is None or phase == provider_phase


def irreversible_reasons() -> dict[str, str | None]:
    """Probe ``hold_rewind.is_irreversible_step`` for each declared kind.

    The result maps ``roll`` / ``draw`` / ``phase`` to the engine's reason (``None`` means the
    engine no longer treats that step as irreversible - the audit test fails then).
    """
    base = GameState()

    def probe(mutate: Callable[[GameState], None]) -> str | None:
        nxt = base.clone()
        mutate(nxt)
        return hold_rewind.is_irreversible_step(base, nxt)

    def roll(state: GameState) -> None:
        state.rng_counter += 1

    def draw(state: GameState) -> None:
        state.decks.relic_deck = [*state.decks.relic_deck, "audit-probe"]

    def phase(state: GameState) -> None:
        state.phase = Phase.STATUS

    return {ROLL: probe(roll), DRAW: probe(draw), PHASE: probe(phase)}


def condition_pins_target(condition: Callable[..., bool] | None) -> bool:
    """Does the card's condition require the holder to be the window's ``target``?

    Reads the condition source (an engine fact, not card text): a comparison between
    ``ctx.get("target")`` and the card player. ``Maneuvering Jets`` has it; ``Scramble Frequency``
    does not (any player may force the reroll).
    """
    if condition is None:
        return False
    try:
        source = textwrap.dedent(inspect.getsource(condition))
        tree = ast.parse(source)
    except (OSError, TypeError, SyntaxError):
        return False
    for node in ast.walk(tree):
        if not isinstance(node, ast.Compare):
            continue
        sides = [node.left, *node.comparators]
        has_target = any(_constant_in_call(side, "target") for side in sides)
        has_holder = any(
            isinstance(side, ast.Name) and side.id in ("player_id", "player") for side in sides
        )
        if has_target and has_holder:
            return True
    return False


def _constant_in_call(node: ast.AST, value: str) -> bool:
    return isinstance(node, ast.Call) and any(
        isinstance(arg, ast.Constant) and arg.value == value for arg in node.args
    )


# ---------------------------------------------------------------------------------- providers


def _read(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))


def _pair_from_node(node: ast.AST) -> Point | None:
    if not isinstance(node, ast.Call) or getattr(node.func, "id", "") != "OpenWindow":
        return None
    if len(node.args) < 2:
        return None
    event, moment = node.args[0], node.args[1]
    if not (isinstance(event, ast.Attribute) and isinstance(moment, ast.Attribute)):
        return None
    try:
        return GameEvent[event.attr].value, Moment[moment.attr].value
    except KeyError:
        return None


def _phase_tag(node: ast.AST) -> str:
    """The literal ``phase`` in the window context (``phase/start`` has strategy and agenda)."""
    if not isinstance(node, ast.Call) or len(node.args) < 3:
        return ""
    context = node.args[2]
    if not isinstance(context, ast.Dict):
        return ""
    for key, value in zip(context.keys, context.values, strict=True):
        if (
            isinstance(key, ast.Constant)
            and key.value == "phase"
            and isinstance(value, ast.Constant)
            and isinstance(value.value, str)
        ):
            return value.value
    return ""


def _collect(
    fn: ast.FunctionDef, functions: dict[str, ast.FunctionDef], depth: int = 2
) -> tuple[list[tuple[Point, str]], list[str]]:
    """Pairs and source of a provider, following helper calls (``invasion_windows`` etc.)."""
    pairs: list[tuple[Point, str]] = []
    sources = [ast.unparse(fn)]
    called: set[str] = set()

    def scan(node: ast.AST, level: int) -> None:
        for child in ast.walk(node):
            pair = _pair_from_node(child)
            if pair is not None:
                pairs.append((pair, _phase_tag(child)))
            elif (
                level > 0
                and isinstance(child, ast.Call)
                and isinstance(child.func, ast.Name)
                and child.func.id in functions
                and child.func.id not in called
            ):
                called.add(child.func.id)
                helper = functions[child.func.id]
                sources.append(ast.unparse(helper))
                scan(helper, level - 1)

    scan(fn, depth)
    return pairs, sources


def providers(root: Path = HOOKS_DIR) -> dict[Point, list[Provider]]:
    """Window providers per point: decorator ``file:line``, context phase, module and source."""
    found: dict[Point, list[Provider]] = {}
    for path in root.rglob("*.py"):
        module = ast.parse(path.read_text(encoding="utf-8-sig"))
        functions = {
            node.name: node for node in ast.walk(module) if isinstance(node, ast.FunctionDef)
        }
        dotted = (
            path.relative_to(SRC.parent).with_suffix("").as_posix().replace("/", ".")
        )
        for fn in functions.values():
            decorators = [
                d for d in fn.decorator_list if getattr(d, "id", "") == "window_provider"
            ]
            if not decorators:
                continue
            where = f"{path.relative_to(SRC.parent).as_posix()}:{decorators[0].lineno}"
            pairs, sources = _collect(fn, functions)
            source = "\n".join(dict.fromkeys(sources))
            for pair, tag in pairs:
                if pair == ("phase", "start") and not tag:
                    # The agenda provider builds its context in a local (``start_ctx``); the
                    # module says which phase its provider opens.
                    tag = "agenda" if path.name == "reactions_agenda.py" else "strategy"
                found.setdefault(pair, []).append(
                    Provider(where=where, phase=tag, module=dotted, function=fn.name,
                             source=source)
                )
    return found


def dead_hand_keys(registry: StaticDataRegistry) -> set[str]:
    """Card keys ``timing_reach`` calls dead (a card with an effect and no provider)."""
    reach = timing_reach.analyse(registry, set())
    return {
        entry.split(" @ ", 1)[0]
        for entry in reach.dead_hand
        if entry.startswith("action_cards:")
    }


# -------------------------------------------------------------------------------- classification


def _context(function: str, point: Point) -> str:
    """Which engine window the provider holds at ``point`` (cross-checked by the tests)."""
    if function == "offense_windows":
        return TARGET_ASSIGN
    if function == "invasion_windows":
        if point == ("invasion", "start"):
            return OPENING
        if point == ("tactical.units_committed", "after"):
            return GROUND_COMBAT
        if point in (("combat.hits_assigned", "before"), ("unit.ability_used", "after")):
            return TARGET_ASSIGN
        return PLAIN
    if function == "combat_windows":
        if point in (("combat.hits_assigned", "before"), ("unit.destroyed", "after")):
            return ASSIGN_QUEUE
        if point == ("combat.step", "start"):
            return RETREAT_QUEUE
        return PLAIN
    if function == "last_ship_destroyed":
        return ASSIGN_QUEUE
    if function == "emergency_repairs_windows":
        return SPACE_CANNON_STEP
    return PLAIN


def _point_class(
    point: Point,
    rule: PointRule | None,
    subject: str,
    context: str,
    provider_phase: str,
    pins_target: bool,
) -> tuple[str, str, str | None]:
    """``(class, closing move, block kind)`` for one window point in one engine context."""
    # T-0312: the (UNIT_ABILITY_USED, AFTER) pause is scoped to Scramble Frequency's AFB
    # branch (``reaction_pause._key_windows`` filters on ``scramble == "afb"``); the
    # Bombardment / Space Cannon branches share the point but do not pause, so in a
    # target-assign context the pause does not hold the window.
    if pause_gated(point, provider_phase) and not (
        point == ("unit.ability_used", "after") and context == TARGET_ASSIGN
    ):
        return WAITS, "protective pause (54.10)", None
    if point == HOLD_POINT:
        return WAITS, "Sabotage hold-play window (53.6)", None
    if context == ASSIGN_QUEUE:
        if subject == SELF:
            return WAITS, "the combat assignment window starts with the holder", None
        return REWIND, _closes(rule), _block(rule)
    if context == RETREAT_QUEUE:
        if subject == SELF:
            return WAITS, "the announce-retreats window starts with the holder", None
        return REWIND, _closes(rule), _block(rule)
    if context == TARGET_ASSIGN:
        if pins_target:
            return HOLDER_GATED, "the holder is the target that assigns the hits", None
        return REWIND, _closes(rule), _block(rule)
    if context == SPACE_CANNON_STEP:
        return REWIND, _closes(rule), _block(rule)
    if context == OPENING:
        if subject == SELF:
            return HOLDER_GATED, "the holder is the attacker whose next step it is", None
        return REWIND, _closes(rule), _block(rule)
    if context == GROUND_COMBAT:
        return REWIND, _closes(rule), _block(rule)
    if rule is None:
        return UNREACHABLE, "no rule for this window point", None
    if rule.gate not in GATES:
        return UNREACHABLE, f"unknown gate {rule.gate!r}", None
    if rule.gate == "hold":
        return WAITS, rule.closes, None
    if rule.gate == "holder":
        return HOLDER_GATED, rule.closes, None
    if rule.gate == "self" and subject == SELF:
        return HOLDER_GATED, rule.closes, None
    block = rule.block
    closes = rule.closes
    if point == ("phase", "start"):
        if provider_phase == "agenda":
            block = DRAW  # the first agenda reveal draws the agenda deck in the same step
            closes = "the first agenda reveal"
        elif provider_phase == "strategy":
            closes = "the first strategy pick"
    if block in (DRAW, PHASE):
        what = "a deck change" if block == DRAW else "a phase/round change"
        return SLIPS, f"{closes} - {what} blocks the rewind", None
    return REWIND, closes, block


def _closes(rule: PointRule | None) -> str:
    return rule.closes if rule is not None else "the step ends"


def _block(rule: PointRule | None) -> str | None:
    return rule.block if rule is not None else None


def _home_modules(card_id: str, spec: reaction_cards.ReactionSpec) -> set[str]:
    """Modules that implement the card's effect and condition (the window context lives there)."""
    modules: set[str] = set()
    effect = rules_hooks.effect_for(f"action_cards:{card_id}")
    if effect is not None:
        modules.add(effect.__module__)
    if spec.condition is not None:
        modules.add(spec.condition.__module__)
    return modules


def _selected(
    entries: list[Provider], phase_filter: str | None, home: set[str]
) -> list[Provider]:
    chosen = entries
    if phase_filter:
        by_phase = [entry for entry in chosen if entry.phase in ("", phase_filter)]
        if by_phase:
            chosen = by_phase
    if home:
        by_home = [entry for entry in chosen if entry.module in home]
        if by_home:
            chosen = by_home
    return chosen


def analyse(registry: StaticDataRegistry) -> list[Window]:
    """Classify every action card of ``registry``'s content set exactly once."""
    rules_hooks.bind_registry(registry)
    found = providers()
    dead = dead_hand_keys(registry)
    rows: list[Window] = []
    for card_id in sorted(registry.catalog.all(ComponentCategory.ACTION_CARD)):
        card = registry.catalog.get(ComponentCategory.ACTION_CARD, card_id)
        if not isinstance(card, ActionCardDef):
            continue
        spec = reaction_cards.spec_for(registry, card_id)
        timing = (card.window or "Action").replace("\n", " ").strip()
        if spec is None:
            rows.append(
                Window(
                    content_set=registry.content_set,
                    card_id=card_id,
                    name=card.name or card_id,
                    source=card.source,
                    timing=timing,
                    reaction=False,
                    points=(),
                    providers=(),
                    contexts=(),
                    klass=HOLDER_GATED,
                    basis="ACTION card: played as the holder's own action (your turn, once)",
                    closes="only the holder's own turn advances past it",
                    block=None,
                    rewindable=False,
                )
            )
            continue
        points = tuple((event.value, moment.value) for event, moment in spec.points)
        if not points or f"action_cards:{card_id}" in dead:
            rows.append(
                Window(
                    content_set=registry.content_set,
                    card_id=card_id,
                    name=card.name or card_id,
                    source=card.source,
                    timing=timing,
                    reaction=True,
                    points=points,
                    providers=(),
                    contexts=(),
                    klass=UNREACHABLE,
                    basis="no window provider makes it playable",
                    closes="never opens",
                    block=None,
                    rewindable=reaction_cards.is_rewindable(registry, card_id),
                )
            )
            continue
        ref = classify_window(card.window or "")
        phase_filter = dict(ref.ctx).get("phase") if ref is not None else None
        home = _home_modules(card_id, spec)
        pins_target = condition_pins_target(spec.condition)
        measured: list[tuple[str, str, str | None, Point, str]] = []
        provider_lines: list[str] = []
        for point in points:
            entries = _selected(found.get(point, []), phase_filter, home)
            provider_lines.extend(entry.where for entry in entries)
            contexts = sorted({_context(entry.function, point) for entry in entries})
            if not contexts:
                contexts = [PLAIN]
            if point == ("combat.step", "start") and subject_is_self(spec.subject):
                if RETREAT_QUEUE in contexts:
                    contexts = [RETREAT_QUEUE]  # rout: the defender starts the retreat queue
            results = [
                (*_point_class(point, RULES.get(point), spec.subject, context,
                               entries[0].phase if entries else "", pins_target), point, context)
                for context in contexts
            ]
            measured.append(min(results, key=lambda row: _RANK[row[0]]))
        klass, closes, block, point, context = max(
            measured, key=lambda row: _RANK[row[0]]
        )
        rows.append(
            Window(
                content_set=registry.content_set,
                card_id=card_id,
                name=card.name or card_id,
                source=card.source,
                timing=timing,
                reaction=True,
                points=points,
                providers=tuple(sorted(set(provider_lines))),
                contexts=tuple(sorted({row[4] for row in measured})),
                klass=klass,
                basis=f"{point[0]}/{point[1]} ({context}): {closes}",
                closes=closes,
                block=block if klass == REWIND else None,
                rewindable=reaction_cards.is_rewindable(registry, card_id),
            )
        )
    return rows


def subject_is_self(subject: str) -> bool:
    return subject == SELF


def analyse_all() -> dict[str, list[Window]]:
    """Both content sets, each with every action card classified."""
    previous = rules_hooks.bound_registry()
    try:
        return {
            variants.OFFICIAL: analyse(StaticDataRegistry(content_set=variants.OFFICIAL)),
            variants.PAX: analyse(StaticDataRegistry(content_set=variants.PAX)),
        }
    finally:
        if previous is not None:
            rules_hooks.bind_registry(previous)


# ------------------------------------------------------------------------------------- report


def _cell(text: str) -> str:
    return text.replace("|", r"\|")


def _set_label(content_set: str) -> str:
    return "official" if content_set == variants.OFFICIAL else "PAX"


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
        (row.card_id, _set_label(row.content_set), row.timing, row.closes,
         ", ".join(row.providers) or "-")
        for row in rows
        if row.klass == klass
    ]


def render_markdown(data: dict[str, list[Window]]) -> str:
    """The report of step 3 (deterministic: no clock, no random data)."""
    lines = [
        "# Action card windows - can a human play every card before its window slips away",
        "",
        f"Generated by `uv run python -m src.audit.action_card_windows --write` ({REPORT_DATE}).",
        "Audit only: it changes no game behaviour (T-0255).",
        "",
        "## Method",
        "",
        "Derived from the engine (removing the engine fact moves the audit):",
        "",
        "* **pause** moments: `reaction_pause.PAUSE_POINTS` keys plus the WHEN moments each pause",
        "  covers; no pause list is kept in this module.",
        "* **blocking kind** of the closing step (`roll` / `draw` / `phase`): the tests probe",
        "  `hold_rewind.is_irreversible_step` for each kind, so a removed check fails the audit.",
        "* **provider** `file:line`: AST scan of `@window_provider` functions (the decorator",
        "  line), following helper calls (`invasion_windows` -> `_defense_windows`); only",
        "  providers whose module/phase can yield the card are listed.",
        "* **phase filter**: `game_events.classify_window` (the engine's window classifier) and",
        "  the provider's window context; card text keywords are not used for a class decision.",
        "* **engine window** holding a point (combat assignment, announce retreats, Space Cannon):",
        "  the provider source, and a test proves the provider really gates on that WindowType /",
        "  `space_cannon.is_open`.",
        "* **holder is the target**: the card condition source compares `ctx[\"target\"]` with the",
        "  card player (`Maneuvering Jets` does; `Scramble Frequency` does not).",
        "",
        "Declared in this module (and checked by the tests): the step that closes each window",
        "and a default gate (`self` / `holder` / `other` / `hold`). A point without a rule or",
        "with an unknown gate is reported as `unreachable`, never silently classified.",
        "",
        "One class per card: the strongest mechanism among its points; within one point, the",
        "weakest context (a point provided by two different engine windows must hold in both).",
        "The card's subject decides the per-card gate where the window has a queue (`self` = the",
        "holder is the assigner/defender that the queue asks; `other`/`any` is not guaranteed).",
        "",
        "## Counts",
        "",
    ]
    official = data[variants.OFFICIAL]
    pax = data[variants.PAX]
    counts = {
        content: Counter(row.klass for row in rows)
        for content, rows in ((variants.OFFICIAL, official), (variants.PAX, pax))
    }
    lines += _table(
        ("class", "official", "PAX"),
        [
            (klass, str(counts[variants.OFFICIAL].get(klass, 0)),
             str(counts[variants.PAX].get(klass, 0)))
            for klass in CLASSES
        ]
        + [("**total**", str(len(official)), str(len(pax)))],
    )
    lines += [
        "The counts are the whole card pool of each set (the sets replace some official texts in",
        "place; PAX adds no new action-card ids).",
        "",
        "## Slips",
        "",
        "Another player's next legal move closes the window and hold-rewind cannot recover it",
        "(the way back crosses a die-free irreversible step: a deck change or a phase/round",
        "change).",
        "",
    ]
    slip_rows = _class_rows(official, SLIPS) + _class_rows(pax, SLIPS)
    lines += _table(
        ("card", "set", "timing text", "what closes it", "provider"),
        slip_rows,
    )
    if slip_rows:
        # Data-driven: the rows above say what closes each window, so the note never goes stale.
        lines += [
            f"`{card}` ({content}): {closes}."
            for card, content, _timing, closes, _providers in slip_rows
        ]
        lines += [
            "Each is playable in the window NOW; once the other player clicks, HOLD can no longer",
            "reach the snapshot.",
            "",
        ]
    lines += [
        "## Rewind blocked by a die roll",
        "",
        "Hold-rewind is the only cover and a die roll on the way back blocks it: the card can only",
        "be caught while the window is open. The check is per card: a window whose queue asks the",
        "holder (combat assignment, announce retreats) is under `waits`, not here.",
        "",
    ]
    blocked = [
        row for row in [*official, *pax] if row.klass == REWIND and row.block == ROLL
    ]
    lines += _table(
        ("card", "set", "timing text", "the move that closes it (and rolls)", "provider"),
        [
            (row.card_id, _set_label(row.content_set), row.timing, row.closes,
             ", ".join(row.providers) or "-")
            for row in blocked
        ],
    )
    lines += [
        "## Unreachable",
        "",
        "No provider ever opens the window (cross-checked with `timing_reach.dead_hand`) or the",
        "window point has no rule.",
        "",
    ]
    lines += _table(
        ("card", "set", "timing text", "windows", "provider"),
        [
            (row.card_id, _set_label(row.content_set), row.timing, str(list(row.points)),
             ", ".join(row.providers) or "-")
            for row in [*official, *pax]
            if row.klass == UNREACHABLE
        ],
    )
    lines += [
        "## Rewind (hold-rewind is the only cover)",
        "",
        "The window lasts until another player's next committed step; the holder recovers it with",
        "HOLD (`POST /hold/play`) as long as no die was rolled, no deck changed and the",
        "phase/round did not change on the way back.",
        "",
    ]
    lines += _table(
        ("card", "set", "timing text", "the move that closes it", "provider"),
        [
            (row.card_id, _set_label(row.content_set), row.timing, row.closes,
             ", ".join(row.providers) or "-")
            for row in [*official, *pax]
            if row.klass == REWIND and row.block != ROLL
        ],
    )
    lines += [
        "## Holder-gated",
        "",
        "The step after the window needs the holder's own input, so another player's move cannot",
        "close it.",
        "",
    ]
    lines += _table(
        ("card", "set", "timing text", "the step that waits for the holder", "provider"),
        [
            (row.card_id, _set_label(row.content_set), row.timing, row.closes,
             ", ".join(row.providers) or "-")
            for row in [*official, *pax]
            if row.klass == HOLDER_GATED and row.reaction
        ],
    )
    actions = sorted(
        {
            row.card_id
            for row in [*official, *pax]
            if row.klass == HOLDER_GATED and not row.reaction
        }
    )
    lines += [
        f"All {len(actions)} ACTION cards are holder-gated the same way (played as the holder's",
        "own action on their turn, once); they have no reaction window provider:",
        "",
        ", ".join(f"`{card_id}`" for card_id in actions) + ".",
        "",
    ]
    lines += [
        "## Waits",
        "",
        "A protective pause, the Sabotage hold window, or an engine timing window whose queue",
        "includes the holder.",
        "",
    ]
    lines += _table(
        ("card", "set", "timing text", "what covers the moment", "provider"),
        _class_rows(official, WAITS) + _class_rows(pax, WAITS),
    )
    lines += [
        "## Notes",
        "",
        "* `scramble` (Scramble Frequency): the ANTI-FIGHTER BARRAGE branch opens after that",
        "  player's AFB roll with hits and before the hits are assigned (`battle.reroll_afb`,",
        "  `battle.afb_hits_pending`), next to its BOMBARDMENT / SPACE CANNON windows. The AFB",
        "  branch waits for the protective pause (54.10, T-0312); the other branches share the",
        "  point but do not pause, and the card's condition does not pin the holder as the",
        "  target, so a third player can also play it: classified as `rewind` overall.",
        "* `emergency` (Emergency Repairs) at the Space Cannon Offense step is not held by the",
        "  shooters' queue (the queue is the shooters, only the target assigns) nor by a pause;",
        "  that branch alone is `rewind`, blocked by the shot's die roll - but the card waits",
        "  overall, because its combat-round windows pause (54.10, T-0312).",
        "",
    ]
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    """CLI: print the report or write it to ``docs/audit/<date>/ACTION_CARD_WINDOWS.md``."""
    parser = argparse.ArgumentParser(description="Action-card window reach audit.")
    parser.add_argument("--write", action="store_true", help="write the markdown report")
    args = parser.parse_args(argv)
    report = render_markdown(analyse_all())
    if args.write:
        DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
        DOC_PATH.write_text(report, encoding="utf-8", newline="\n")
        print(f"Wrote {DOC_PATH}")
    else:
        print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
