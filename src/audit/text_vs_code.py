"""Text-vs-code review packets (T-0284): one file per faction / card type.

A cheap overnight check (T-0285) asks one question per implemented component: does the
code do exactly what the card text says? The material is spread over the rules corpus, the
hook package and the tests; this module collects it into self-contained packets a reviewer
can read without the repository:

* the **component universe** of a content set - the same list ``compliance_sweep`` reports
  on (``hook_coverage.collect_rows`` plus the catalog categories hook coverage skips), so a
  component that appears in the compliance report appears here too. A component with no
  engine code at all is only listed under ``no_code`` in ``index.json``;
* the **card text** - the catalog (official and, for the PAX content set, the overlay text),
  through ``compliance_sweep._catalog_text`` / the hook coverage rows;
* the **code** - the registered functions of the component: the effect and inputs
  (``rules_hooks.effect_for`` / ``inputs_for``), the technology ability of
  ``register_ability``, the preview, and every hook whose ``covers`` (or source) is the
  component (``rules_hooks.all_hooks``, ``hook_component_key``). Sources come from
  ``inspect.getsourcefile`` / ``inspect.getsource`` - no audit recorded the implementing
  module before. ``Hook.fn`` (and its condition/inputs/decider) is the hook body; a combined
  official+PAX effect (``inherit_official``) is unwrapped so both parts are shown;
* the **inline mentions** - the component id as a string literal in ``src/core`` (the
  compliance sweep's ``inline`` bucket, capped at 40 lines per component);
* the **tests** - ``@covers`` keys, ``@ruling`` / ``@pax_ruling`` ids naming the component
  or one of its ruling sections, and test functions whose name or string constants name it
  (``file::test_name`` only, never the body);
* the **rulings** - the matching ``##`` section text of ``docs/rules_tirules/F_<faction>.md``
  and ``C_<type>.md``, plus (PAX) ``docs/rules_pax/F_<faction>.md`` and ``C_<type>.md``.
  A section no component of the packet matches is kept in the packet's appendix, so nothing
  silently disappears.

Output: ``fuzz_reports/text_vs_code/<content>/<group>.md`` (git-ignored, regenerated) plus
``fuzz_reports/text_vs_code/index.json``. Groups: one per faction (abilities, leaders,
faction technologies, units, promissory notes, breakthrough of that faction) and one per
generic card type (``action_cards``, ``agendas``, ``relics``, ``technologies``, ``explores``,
``public_objectives``, ``secret_objectives``, ``promissory_notes``, plus ``units``,
``abilities``, ``leaders``, ``breakthroughs``, ``planets``, ``galactic_events`` and the
structural categories when they carry code). A group above ~60 k characters is split into
``<group>_2.md``, ``<group>_3.md`` ... at component boundaries.

Every packet starts with the T-0285 review instructions, copied verbatim, so a reviewer
needs nothing else. This is a developer report: it reads the registry and the tests
statically/through their public functions, never executes a scenario, and no file under
``src/core``, ``src/api`` or ``src/engine`` imports it.
"""

from __future__ import annotations

import argparse
import ast
import inspect
import io
import json
import re
import sys
import textwrap
from collections import defaultdict
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from src.audit import compliance_sweep
from src.core import rules_hooks, variants
from src.core.components import ComponentCategory
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import Hook
from tests.rulings import _slug, name_key, rulings_file

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "src" / "core"
TESTS = ROOT / "tests"
TIRULES = ROOT / "docs" / "rules_tirules"
PAX_RULES = ROOT / "docs" / "rules_pax"
OUT_DIR = ROOT / "fuzz_reports" / "text_vs_code"

# A packet file stops at a component boundary once it would exceed this many characters.
PACKET_LIMIT = 60_000
# A single registered function longer than this is truncated (the reviewer gets file:line).
SOURCE_LIMIT = 400
# Inline literal mentions of one component id, in lines of code (T-0284 Context).
INLINE_LIMIT = 40
# Test references per packet entry (context for the reviewer, capped to keep a packet readable).
TEST_LIMIT = 60
# ``src/core`` files whose string literals are vocabulary, not component ids.
_PLUMBING = frozenset({"activity.py", "actor.py"})
# Modules that wrap a registered function: their closure holds the real implementation.
_WRAPPER_MODULES = frozenset({"src.core.spend_forms"})

# The T-0285 review instructions, copied verbatim (T-0285 ``## Context``, "Review instructions").
REVIEW_INSTRUCTIONS: tuple[str, ...] = (
    "For each component: read the card text, the rulings section, then the code. Answer ONLY from what is in this",  # noqa: E501
    "packet. Verdict per component: `match` (code does what the text says), `mismatch` (name the exact text clause",  # noqa: E501
    "and the code line that disagrees, quote both), `missing` (a clause of the text has no code at all - quote it),",  # noqa: E501
    "`unclear` (cannot decide from the packet - say what is missing). Do not suggest fixes. Do not judge style.",  # noqa: E501
    "Numbers (costs, dice, ranges) must match the text exactly. Output one Markdown table:",
    "`| key | verdict | text clause | code (file:line) | note |`, then nothing else.",
)

# Rulings files of card categories: ``<stem>`` -> categories its ``##`` sections name.
_CARD_FILES: Mapping[str, tuple[ComponentCategory, ...]] = {
    "C_action_cards": (ComponentCategory.ACTION_CARD,),
    "C_agendas": (ComponentCategory.AGENDA,),
    "C_events": (ComponentCategory.GALACTIC_EVENT,),
    "C_exploration_cards": (ComponentCategory.EXPLORATION,),
    "C_leaders": (ComponentCategory.LEADER,),
    "C_legendary_planets": (ComponentCategory.PLANET,),
    "C_objectives": (
        ComponentCategory.PUBLIC_OBJECTIVE,
        ComponentCategory.SECRET_OBJECTIVE,
    ),
    "C_promissory_notes": (ComponentCategory.PROMISSORY_NOTE,),
    "C_relics": (ComponentCategory.RELIC,),
    "C_technology": (ComponentCategory.TECHNOLOGY,),
    "C_units": (ComponentCategory.UNIT,),
}
_CATEGORY_FILES: Mapping[ComponentCategory, tuple[str, ...]] = {
    category: tuple(stem for stem, block in _CARD_FILES.items() if category in block)
    for category in {cat for block in _CARD_FILES.values() for cat in block}
}
# Sections of a rulings file that carry no points (PAX corpus; tirules "Related Topics").
_SKIPPED_HEADINGS = frozenset(
    {"related topics", "related-topics", "open questions", "implementation gaps"}
)
_PAREN = re.compile(r"\s*\([^)]*\)\s*$")
_HALF = re.compile(r"^[ox] ")
_TITLE_SPLIT = re.compile(r"\s+(?:[-\u2013\u2014]|/)\s+|\s*/\s*")
_ROMAN = ("iii", "ii", "iv", "i")


# ----------------------------------------------------------------------------------- entries


@dataclass(frozen=True)
class CodeBlock:
    """One registered function of a component: where it lives and its source."""

    file: str
    start_line: int
    source: str
    label: str


@dataclass(frozen=True)
class InlineHit:
    """The component id as a string literal in ``src/core`` (the sweep's ``inline`` bucket)."""

    file: str
    line: int
    text: str


@dataclass(frozen=True)
class Entry:
    """One component of a packet: its text, code, inline mentions, tests and rulings."""

    key: str
    name: str
    group: str
    text: str
    code: tuple[CodeBlock, ...]
    inline: tuple[InlineHit, ...]
    tests: tuple[str, ...]
    rulings: str


@dataclass(frozen=True)
class Packets:
    """One content set: the packet entries and the components with no code at all."""

    content: str
    entries: tuple[Entry, ...]
    no_code: tuple[str, ...]

    def groups(self) -> dict[str, list[Entry]]:
        """Entries by packet group, in a deterministic order."""
        grouped: dict[str, list[Entry]] = defaultdict(list)
        for entry in self.entries:
            grouped[entry.group].append(entry)
        return {
            group: sorted(entries, key=lambda item: item.key)
            for group, entries in grouped.items()
        }


@dataclass(frozen=True)
class Section:
    """One ``##`` section of a rulings file."""

    file: str
    heading: str
    slug: str
    text: str

    @property
    def identifier(self) -> str:
        """``<file stem>/<heading slug>`` - the prefix of a ruling / clause id."""
        return f"{Path(self.file).stem}/{self.slug}"


# --------------------------------------------------------------------------- registry binding


@contextmanager
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    """Bind ``registry`` for the ``rules_hooks`` version lookups, then restore the previous one."""
    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(registry)
    try:
        yield
    finally:
        rules_hooks.bind_registry(previous)


def _registry_for(content: str) -> StaticDataRegistry:
    if content == variants.OFFICIAL:
        return StaticDataRegistry()
    if content == variants.PAX:
        return StaticDataRegistry(content_set=variants.PAX)
    raise ValueError(f"Unknown content set: {content!r}")


# ---------------------------------------------------------------- universe and implementation


def _engine_keys(registry: StaticDataRegistry) -> frozenset[str]:
    """Component keys with any engine registration in this content set (the code signal)."""
    with _bound(registry):
        covered = rules_hooks.covered_components(registry)
        source: set[str] = set()
        for hook in rules_hooks.all_hooks():
            if not rules_hooks.variant_active_for(hook, registry):
                continue
            key = rules_hooks.hook_component_key(hook)
            if key is not None:
                source.add(rules_hooks.gate_key(key))
        abilities = {
            f"technologies:{tech_id}" for tech_id in rules_hooks.all_abilities()
        }
        inputs = set(rules_hooks.all_input_keys())
        previews = set(rules_hooks.all_previews())
    keys = covered | frozenset(source) | frozenset(abilities) | frozenset(inputs)
    return keys | frozenset(previews)


def _hooks_by_key(registry: StaticDataRegistry) -> dict[str, list[Hook]]:
    """Every active hook of the content set, grouped by the component key it implements."""
    found: dict[str, list[Hook]] = defaultdict(list)
    for hook in rules_hooks.all_hooks():
        if not rules_hooks.variant_active_for(hook, registry):
            continue
        key = rules_hooks.hook_component_key(hook)
        if key is None:
            continue
        found[rules_hooks.gate_key(key)].append(hook)
    return found


def universe(registry: StaticDataRegistry) -> dict[str, compliance_sweep._Component]:
    """The component universe of the content set (the compliance sweep's own list)."""
    return {component.key: component for component in compliance_sweep._components(registry)}


# ---------------------------------------------------------------------------------- code blocks


def _unwrap(
    fn: Callable[..., object], wanted: frozenset[str] | None = None
) -> list[Callable[..., object]]:
    """``fn`` plus the functions an ``inherit_official`` / ``spend_forms`` wrapper closes over."""
    code = getattr(fn, "__code__", None)
    closure = getattr(fn, "__closure__", None) or ()
    wrapper = getattr(fn, "__module__", "") in _WRAPPER_MODULES
    if code is None or not closure:
        return [fn]
    if wanted is None:
        wanted = frozenset({"fn", "condition"} if wrapper else {"official", "delta"})
    inner: list[Callable[..., object]] = []
    for name, cell in zip(code.co_freevars, closure, strict=True):
        if name not in wanted:
            continue
        try:
            value = cell.cell_contents
        except ValueError:  # pragma: no cover - empty cell of a not-yet-bound closure
            continue
        if callable(value):
            inner.append(value)
    if not inner:
        return [fn]
    unwrapped = [part for value in inner for part in _unwrap(value)]
    return unwrapped if wrapper else [fn, *unwrapped]


def _block(fn: Callable[..., object], label: str) -> CodeBlock | None:
    """``inspect`` source of one registered function, or ``None`` when it is not Python source."""
    target = inspect.unwrap(fn)  # ``spend_forms`` wraps effects/inputs/conditions (functools.wraps)
    try:
        file = inspect.getsourcefile(target)
        _source, start = inspect.getsourcelines(target)
    except (OSError, TypeError):
        return None
    if file is None:
        return None
    source = inspect.getsource(target)
    lines = source.splitlines()
    if len(lines) > SOURCE_LIMIT:
        kept = lines[:SOURCE_LIMIT]
        kept.append(f"# ... {len(lines) - SOURCE_LIMIT} more lines, see {_relative(file)}")
        source = "\n".join(kept)
    return CodeBlock(_relative(file), start, source.rstrip("\n"), label)


def _relative(path: str | Path) -> str:
    """Repository-relative POSIX path (deterministic across machines)."""
    return Path(path).resolve().relative_to(ROOT).as_posix()


def _component_code(
    key: str, registry: StaticDataRegistry, hooks: Mapping[str, Sequence[Hook]]
) -> tuple[CodeBlock, ...]:
    """The registered functions of one component, sorted by file and line."""
    blocks: list[CodeBlock] = []
    seen: set[int] = set()

    def add(
        fn: Callable[..., object] | None, label: str, wanted: frozenset[str] | None = None
    ) -> None:
        if fn is None:
            return
        for part in _unwrap(fn, wanted):
            if id(part) in seen:
                continue
            seen.add(id(part))
            block = _block(part, label)
            if block is not None:
                blocks.append(block)

    with _bound(registry):
        add(rules_hooks.effect_for(key), "effect")
        add(rules_hooks.inputs_for(key), "inputs")
        add(rules_hooks.preview_for(key), "preview")
        if key.startswith("technologies:"):
            ability = rules_hooks.ability_for(key.partition(":")[2])
            if ability is not None:
                add(ability[0], "technology ability")
                add(ability[1], "technology ability inputs")
    for hook in hooks.get(key, ()):
        label = f"hook {hook.point} ({hook.kind.name.lower()})"
        add(hook.fn, label)
        add(hook.condition, f"{label} condition")
        add(hook.inputs, f"{label} inputs", frozenset({"fn"}))
        add(hook.decider, f"{label} decider")
    return tuple(sorted(blocks, key=lambda block: (block.file, block.start_line, block.label)))


# -------------------------------------------------------------------------------- inline bucket


@cache
def _literal_occurrences() -> dict[str, tuple[tuple[str, int, int], ...]]:
    """``{string literal: ((file, line, end_line), ...)}`` of the ``src/core`` rule modules."""
    found: dict[str, list[tuple[str, int, int]]] = defaultdict(list)
    for path in sorted(CORE.rglob("*.py")):
        if path.name in _PLUMBING:
            continue
        text = path.read_text(encoding="utf-8-sig")
        tree = ast.parse(text, filename=str(path))
        relative = _relative(path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                end = getattr(node, "end_lineno", None) or node.lineno
                found[node.value].append((relative, node.lineno, end))
    return {value: tuple(hits) for value, hits in found.items()}


@cache
def _core_lines(file: str) -> tuple[str, ...]:
    return tuple((ROOT / file).read_text(encoding="utf-8-sig").splitlines())


def _inline_hits(component_id: str) -> tuple[InlineHit, ...]:
    """The id as a string literal in ``src/core``, capped at ``INLINE_LIMIT`` source lines."""
    hits: list[InlineHit] = []
    budget = INLINE_LIMIT
    for file, line, end in _literal_occurrences().get(component_id, ()):
        if budget <= 0:
            break
        lines = _core_lines(file)
        segment = lines[line - 1 : min(end, line - 1 + budget)]
        text = " ".join(part.strip() for part in segment if part.strip())
        if not text:
            continue
        hits.append(InlineHit(file, line, text))
        budget -= max(len(segment), 1)
    return tuple(hits)


# ------------------------------------------------------------------------------------ rulings


@cache
def _sections(path_text: str) -> tuple[Section, ...]:
    """Every substantive ``##`` section of one rulings file (heading text and body)."""
    path = Path(path_text)
    lines = path.read_text(encoding="utf-8").splitlines()
    found: list[tuple[str, list[str]]] = []
    for line in lines:
        if line.startswith("## "):
            found.append((line[3:].strip(), []))
        elif found:
            found[-1][1].append(line)
    relative = _relative(path)
    return tuple(
        Section(relative, heading, _slug(heading), "\n".join(body).strip())
        for heading, body in found
        if heading.lower() not in _SKIPPED_HEADINGS
    )


def _name_forms(name: str) -> frozenset[str]:
    """Normalized spellings of a card name a section heading may use.

    Headings carry a trailing type parenthesis, a version marker (``Ω``), a plot half
    marker (``o ``/``x ``) and a hero title after a dash; unit headings drop the ``I``/``II``
    of the unit name (``Letani Warrior`` -> ``Letani Warrior I``).
    """
    text = name.strip()
    forms = {text}
    while True:
        stripped = _PAREN.sub("", text).strip()
        if stripped == text:
            break
        text = stripped
        forms.add(text)
    for form in list(forms):
        forms.add(_HALF.sub("", form))
    out: set[str] = set()
    for form in forms:
        out.add(name_key(form))
        out.update(name_key(part) for part in _TITLE_SPLIT.split(form))
    for key in list(out):
        for suffix in _ROMAN:
            if key.endswith(suffix) and len(key) > len(suffix) + 4:
                out.add(key[: -len(suffix)])
    return frozenset(part for part in out if part)


def _faction_files(content: str, faction: str) -> tuple[Path, ...]:
    """Rulings files of a faction: ``F_<faction>.md`` (PAX corpus first in a PAX game)."""
    official = rulings_file(faction)
    pax = PAX_RULES / official.name
    paths = [pax] if content == variants.PAX and pax.exists() else []
    if official.exists():
        paths.append(official)
    return tuple(paths)


def _category_files(content: str, category: ComponentCategory) -> tuple[Path, ...]:
    """Rulings files of a card category (``C_<type>.md``), PAX corpus first in a PAX game."""
    directories = (PAX_RULES, TIRULES) if content == variants.PAX else (TIRULES,)
    stems = _CATEGORY_FILES.get(category, ())
    return tuple(
        path
        for stem in stems
        for directory in directories
        if (path := directory / f"{stem}.md").exists()
    )


def _section_candidates(
    content: str, faction: str | None, category: ComponentCategory
) -> tuple[Path, ...]:
    """Rulings files that may carry a section for this component, in reading order."""
    factions = _faction_files(content, faction) if faction is not None else ()
    return (*factions, *_category_files(content, category))


def _render_section(section: Section) -> str:
    return "\n".join(
        [
            f"`{section.file}` - **{section.heading}**",
            "",
            "~~~~text",
            section.text or "(empty section)",
            "~~~~",
        ]
    )


# -------------------------------------------------------------------------------------- tests


@dataclass(frozen=True)
class _TestIndex:
    """Static index of the test functions: their decorators and the tokens they name."""

    covers: Mapping[str, tuple[str, ...]]
    rulings: tuple[tuple[str, str], ...]
    calls: tuple[tuple[frozenset[str], str], ...]


def _decorator_ids(fn: ast.FunctionDef | ast.AsyncFunctionDef, name: str) -> tuple[str, ...]:
    """Constant ids of one decorator (``covers`` / ``ruling`` / ``pax_ruling``)."""
    found: list[str] = []
    for decorator in fn.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        attribute = target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", "")
        if attribute != name or not isinstance(decorator, ast.Call):
            continue
        for argument in decorator.args:
            if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                found.append(argument.value)
    return tuple(found)


def _function_tokens(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> frozenset[str]:
    """Tokens a test function names: its normalized name and its string constants."""
    tokens = {name_key(fn.name)}
    for node in ast.walk(fn):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            value = node.value.strip()
            if value:
                tokens.add(name_key(value))
                tokens.add(value)
    return frozenset(tokens)


@cache
def _test_index() -> _TestIndex:
    """One pass over ``tests/``: ``@covers`` keys, ruling ids and the tokens of every test."""
    covers: dict[str, list[str]] = defaultdict(list)
    rulings: list[tuple[str, str]] = []
    calls: list[tuple[frozenset[str], str]] = []
    for path in sorted(TESTS.rglob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
        relative = _relative(path)
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            if not node.name.startswith("test"):
                continue
            ref = f"{relative}::{node.name}"
            for key in _decorator_ids(node, "covers"):
                covers[key].append(ref)
            for identifier in _decorator_ids(node, "ruling") + _decorator_ids(node, "pax_ruling"):
                rulings.append((identifier, ref))
                calls.append((frozenset({identifier.partition("#")[0]}), ref))
            calls.append((_function_tokens(node), ref))
    return _TestIndex(
        covers={key: tuple(sorted(set(refs))) for key, refs in covers.items()},
        rulings=tuple(rulings),
        calls=tuple(calls),
    )


def _tests_for(key: str, name: str, prefixes: Sequence[str]) -> tuple[str, ...]:
    """``file::test_name`` of every test that covers or names this component.

    Only the component key, its id and its whole name count: a word a card happens to share
    with a rule (``Infantry II`` / ``infantry``) would otherwise pull in every test of the
    rule. The list is capped - it is context for the reviewer, not evidence.
    """
    index = _test_index()
    refs: set[str] = set(index.covers.get(key, ()))
    for identifier, ref in index.rulings:
        base = identifier.partition("#")[0]
        if any(base == prefix or base.startswith(f"{prefix}/") for prefix in (*prefixes, key)):
            refs.add(ref)
    whole = " ".join(name.split()).casefold()
    named = frozenset({key, name_key(name), whole})
    for call_tokens, ref in index.calls:
        if call_tokens & named:
            refs.add(ref)
    found = sorted(refs)
    if len(found) > TEST_LIMIT:
        found = found[:TEST_LIMIT] + [f"... and {len(found) - TEST_LIMIT} more"]
    return tuple(found)


# ------------------------------------------------------------------------------------ collect


def _faction_of(registry: StaticDataRegistry, component: compliance_sweep._Component) -> str | None:
    return compliance_sweep._entry_faction(registry, component)


def _group(faction: str | None, category: ComponentCategory) -> str:
    return faction or category.value


def collect(content: str, registry: StaticDataRegistry | None = None) -> Packets:
    """Builds the packets of one content set (no file writes, deterministic)."""
    registry = registry if registry is not None else _registry_for(content)
    components = universe(registry)
    with _bound(registry):
        engine = _engine_keys(registry)
    hooks = _hooks_by_key(registry)

    entries: list[Entry] = []
    no_code: list[str] = []
    for key, component in sorted(components.items()):
        inline = _inline_hits(component.component_id)
        if key not in engine and not inline:
            no_code.append(key)
            continue
        faction = _faction_of(registry, component)
        sections = tuple(
            section
            for path in _section_candidates(content, faction, component.category)
            for section in _sections(str(path))
            if _name_forms(component.name) & _name_forms(section.heading)
        )
        entries.append(
            Entry(
                key=key,
                name=component.name,
                group=_group(faction, component.category),
                text=component.body,
                code=_component_code(key, registry, hooks),
                inline=inline,
                tests=_tests_for(key, component.name, tuple(s.identifier for s in sections)),
                rulings="\n\n".join(_render_section(section) for section in sections),
            )
        )
    return Packets(content=content, entries=tuple(entries), no_code=tuple(no_code))


# ----------------------------------------------------------------------------- unmatched rulings


def _unmatched_sections(
    content: str,
    registry: StaticDataRegistry,
    groups: Mapping[str, Sequence[Entry]],
) -> dict[str, tuple[Section, ...]]:
    """Sections of a group's rulings files that no component of the packet matched.

    A heading is matched with the same rule the entries use (``_name_forms``), so the
    appendix holds only sections a reviewer would otherwise never see.
    """
    components = universe(registry)
    appendix: dict[str, tuple[Section, ...]] = {}
    for group, entries in groups.items():
        files: set[Path] = set()
        if group in registry.factions:
            files.update(_faction_files(content, group))
        else:
            categories = {components[entry.key].category for entry in entries}
            for category in categories:
                files.update(_category_files(content, category))
        names = [_name_forms(entry.name) for entry in entries]
        leftovers: list[Section] = []
        for path in sorted(files):
            for section in _sections(str(path)):
                forms = _name_forms(section.heading)
                if any(forms & name for name in names):
                    continue
                leftovers.append(section)
        appendix[group] = tuple(leftovers)
    return appendix


# ----------------------------------------------------------------------------------- markdown


def _packet_header(content: str, group: str, count: int) -> list[str]:
    title = "official" if content == variants.OFFICIAL else "PAX 1.0"
    return [
        f"# Text-vs-code review packet - {title} - `{group}` ({count} components)",
        "",
        "Generated by `uv run python -m src.audit.text_vs_code --content all` (T-0284). "
        "Read-only material for T-0285; this file carries no verdicts.",
        "",
        "## Review instructions (T-0285, copied verbatim)",
        "",
        *(f"> {line}" for line in REVIEW_INSTRUCTIONS),
        "",
        f"## Components ({count})",
        "",
    ]


def _code_span(text: str) -> str:
    """A Markdown code span that survives backticks in the source line."""
    body = " ".join(text.split())
    fence = "``" if "`" in body else "`"
    return f"{fence}{body}{fence}"


def _render_entry(entry: Entry) -> str:
    lines = [
        f"### `{entry.key}` - {entry.name}",
        "",
        f"- group: `{entry.group}`",
        "",
        "**Text**",
        "",
    ]
    body = entry.text.strip()
    if body:
        lines.extend(f"> {line}" for line in textwrap.wrap(body, width=100))
    else:
        lines.append("> (the catalog carries no text for this component)")
    lines += ["", f"**Code** ({'registered functions' if entry.code else 'none'})", ""]
    if entry.code:
        for block in entry.code:
            lines += [
                f"`{block.file}:{block.start_line}` - {block.label}",
                "",
                "```python",
                block.source,
                "```",
                "",
            ]
    elif entry.inline:
        lines += [
            "No function is registered; the id appears inline in `src/core` (below).",
            "",
        ]
    else:
        lines += [
            "No function is registered. The component is covered by a declaration "
            "(data-driven stats, a core rule or an explicit player option).",
            "",
        ]
    if entry.inline:
        lines += [f"**Id as a string literal in `src/core`** ({len(entry.inline)} mentions)", ""]
        lines.extend(
            f"- `{hit.file}:{hit.line}` - {_code_span(hit.text)}" for hit in entry.inline
        )
        lines.append("")
    lines += [f"**Tests** ({len(entry.tests)})", ""]
    if entry.tests:
        lines.extend(f"- `{ref}`" for ref in entry.tests)
    else:
        lines.append(
            "- none found (no `@covers` key, no `@ruling` / `@pax_ruling` id, "
            "no test naming it)"
        )
    lines += [
        "",
        "**Rulings**",
        "",
        entry.rulings or "_No ruling section names this component._",
        "",
    ]
    return "\n".join(lines)


def _chunk(header: str, blocks: Sequence[str], limit: int) -> list[str]:
    """Packs rendered blocks into files no larger than ``limit`` characters (block boundaries)."""
    chunks: list[str] = []
    current = ""
    for block in blocks:
        block = block.rstrip("\n") + "\n\n"
        if current and len(header) + len(current) + len(block) > limit:
            chunks.append(current)
            current = ""
        current += block
    chunks.append(current)
    return chunks


def _file_names(stem: str, count: int) -> list[str]:
    return [f"{stem}.md" if index == 1 else f"{stem}_{index}.md" for index in range(1, count + 1)]


def render_group(
    packets: Packets,
    group: str,
    entries: Sequence[Entry],
    appendix: Sequence[Section] = (),
    limit: int = PACKET_LIMIT,
) -> list[tuple[str, str]]:
    """Renders one group: ``<group>.md``(+ ``_2``) for components, ``_rulings`` for the appendix."""
    header = "\n".join(_packet_header(packets.content, group, len(entries))) + "\n"
    blocks = [_render_entry(entry) for entry in entries]
    files: list[tuple[str, str]] = []
    chunks = _chunk(header, blocks, limit)
    for name, chunk in zip(_file_names(group, len(chunks)), chunks, strict=True):
        files.append((name, header + chunk))
    if appendix:
        title = "official" if packets.content == variants.OFFICIAL else "PAX 1.0"
        ruling_header = "\n".join(
            [
                f"# Ruling sections without a component - {title} - `{group}` "
                f"({len(appendix)} sections)",
                "",
                "Every `##` section of this group's rulings files that no component heading "
                "matched. Kept so no ruling disappears; a reviewer checks whether one of them "
                "belongs to a component of the packet.",
                "",
            ]
        ) + "\n"
        sections = [_render_section(section) for section in appendix]
        ruling_chunks = _chunk(ruling_header, sections, limit)
        for name, chunk in zip(
            _file_names(f"{group}_rulings", len(ruling_chunks)), ruling_chunks, strict=True
        ):
            files.append((name, ruling_header + chunk))
    return files


def write_packets(content: str, out_dir: Path = OUT_DIR) -> dict[str, object]:
    """Collects one content set, writes its packets and returns the index record."""
    registry = _registry_for(content)
    packets = collect(content, registry)
    groups = packets.groups()
    appendix = _unmatched_sections(content, registry, groups)
    content_dir = out_dir / ("official" if content == variants.OFFICIAL else "pax")
    content_dir.mkdir(parents=True, exist_ok=True)
    record: dict[str, object] = {
        "components": len(packets.entries),
        "groups": {},
        "no_code": list(packets.no_code),
    }
    group_records: dict[str, dict[str, object]] = {}
    written = 0
    for group in sorted(groups):
        entries = groups[group]
        files = render_group(packets, group, entries, appendix.get(group, ()))
        for name, text in files:
            target = content_dir / name
            target.write_text(text, encoding="utf-8", newline="\n")
            written += 1
        group_records[group] = {
            "components": len(entries),
            "files": [f"{content_dir.name}/{name}" for name, _ in files],
        }
    record["groups"] = group_records
    record["packets"] = written
    return record


def _index() -> dict[str, object]:
    return {"generated_by": "uv run python -m src.audit.text_vs_code --content all", "content": {}}


def main(argv: list[str] | None = None) -> int:
    """CLI: ``--content official|pax|all`` writes the packets and ``index.json``."""
    parser = argparse.ArgumentParser(description="Text-vs-code review packets (T-0284).")
    parser.add_argument(
        "--content",
        choices=("official", "pax", "all"),
        default="all",
        help="content set to build packets for (default: all)",
    )
    args = parser.parse_args(argv)
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    contents = (
        variants.CONTENT_SETS if args.content == "all" else (_content_set(args.content),)
    )
    index = _index()
    records: dict[str, object] = {}
    for content in contents:
        record = write_packets(content)
        records[content] = record
        label = "official" if content == variants.OFFICIAL else "PAX 1.0"
        groups = record["groups"]
        no_code = record["no_code"]
        assert isinstance(groups, dict)
        assert isinstance(no_code, list)
        print(
            f"{label}: {record['components']} components with code in {record['packets']} "
            f"packet files, {len(groups)} groups; {len(no_code)} components with no code"
            f" -> {OUT_DIR / ('official' if content == variants.OFFICIAL else 'pax')}"
        )
    index["content"] = records
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / "index.json"
    path.write_text(json.dumps(index, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote {path}")
    return 0


def _content_set(choice: str) -> str:
    return variants.OFFICIAL if choice == "official" else variants.PAX


if __name__ == "__main__":
    sys.exit(main())
