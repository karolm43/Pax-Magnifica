"""Faction briefing documents (``docs/briefing/<faction_id>.md``).

Pure parsing and lookups: the markdown format is documented in
``docs/briefing/README.md``. Heading matching in source tags reuses the section
normalisation of :mod:`src.core.rules_content`, so a briefing tag resolves against
the offline ruling dump or the PAX rulings overlay.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from src.core.rules_content import _heading_key, _split_sections

#: (key, heading, min bullets, max bullets) in the mandatory order.
_SECTIONS: tuple[tuple[str, str, int, int], ...] = (
    ("how_you_play", "How you play", 3, 5),
    ("your_edge", "Your edge", 2, 5),
    ("rules_to_remember", "Rules to remember", 3, 8),
    ("watch_out", "Watch out", 2, 4),
)

_TITLE_RE: re.Pattern[str] = re.compile(r"^#[ \t]+(.+?)\s*$")
_TAGLINE_RE: re.Pattern[str] = re.compile(r"^>[ \t]*(.+?)\s*$")
_TAG_RE: re.Pattern[str] = re.compile(
    r"^(.*?)\s*\[([A-Za-z0-9_]+)#([^\[\]]+)\]\s*$"
)
_ITALICS_RE: re.Pattern[str] = re.compile(r"\*[^*\n]+\*")
_SOURCE_FILE_RE: re.Pattern[str] = re.compile(r"[A-Za-z0-9_]+")

_TAGLINE_MAX = 160


@dataclass(frozen=True)
class BriefingItem:
    """One bullet of a briefing section, with its optional ruling source tag.

    Attributes:
        text: Bullet text without the trailing source tag (inline markdown stays).
        source_file: Ruling file stem from the tag, e.g. ``F_creuss``.
        source_heading: Exact ``##`` heading from the tag, e.g. ``Slipstream``.
    """

    text: str
    source_file: str | None = None
    source_heading: str | None = None


@dataclass(frozen=True)
class BriefingSection:
    """One section of a faction briefing (key, heading and bullets)."""

    key: str
    heading: str
    items: tuple[BriefingItem, ...]


@dataclass(frozen=True)
class FactionBriefing:
    """A parsed faction briefing document."""

    faction: str
    title: str
    tagline: str
    sections: tuple[BriefingSection, ...]


def _fail(line_no: int, message: str) -> ValueError:
    return ValueError(f"line {line_no}: {message}")


def _parse_item(key: str, content: str, line_no: int) -> BriefingItem:
    """Parses one bullet body, extracting the tag where the section requires/allows it."""
    if key == "rules_to_remember":
        match = _TAG_RE.match(content)
        if match is None or not match.group(1).strip() or not match.group(3).strip():
            raise _fail(
                line_no,
                "Rules to remember bullet must end with a source tag [<file>#<heading>]",
            )
        return BriefingItem(
            text=match.group(1).strip(),
            source_file=match.group(2),
            source_heading=match.group(3).strip(),
        )
    if key == "watch_out":
        match = _TAG_RE.match(content)
        if match is not None and match.group(1).strip() and match.group(3).strip():
            return BriefingItem(
                text=match.group(1).strip(),
                source_file=match.group(2),
                source_heading=match.group(3).strip(),
            )
        return BriefingItem(text=content)
    if key == "your_edge" and _ITALICS_RE.search(content) is None:
        raise _fail(line_no, "Your edge bullet must name its component in *italics*")
    return BriefingItem(text=content)


def parse_briefing(text: str) -> FactionBriefing:
    """Parses a faction briefing markdown document.

    Args:
        text: Raw markdown text of ``docs/briefing/<faction>.md``.

    Returns:
        The parsed ``FactionBriefing`` with sections in the mandatory order.

    Raises:
        ValueError: On any format error; the message starts with ``line <n>:``.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise _fail(1, "missing frontmatter opening '---'")

    i = 1
    faction: str | None = None
    while i < len(lines) and lines[i].strip() != "---":
        raw = lines[i]
        key, sep, value = raw.partition(":")
        if not sep or not key.strip():
            raise _fail(i + 1, "expected '<field>: <value>' in frontmatter")
        if key.strip() != "faction":
            raise _fail(i + 1, f"unknown frontmatter field '{key.strip()}'")
        if faction is not None:
            raise _fail(i + 1, "duplicate frontmatter field 'faction'")
        faction = value.strip()
        if not faction:
            raise _fail(i + 1, "empty frontmatter field 'faction'")
        i += 1
    if i >= len(lines):
        raise _fail(len(lines), "missing frontmatter closing '---'")
    if faction is None:
        raise _fail(1, "missing frontmatter field 'faction'")
    i += 1

    while i < len(lines) and not lines[i].strip():
        i += 1
    if i >= len(lines):
        raise _fail(len(lines), "missing title '# <title>'")
    title_match = _TITLE_RE.match(lines[i].strip())
    if title_match is None:
        raise _fail(i + 1, "expected title '# <title>'")
    title = title_match.group(1).strip()
    i += 1

    while i < len(lines) and not lines[i].strip():
        i += 1
    if i >= len(lines):
        raise _fail(len(lines), "missing tagline '> ...'")
    tagline_match = _TAGLINE_RE.match(lines[i].strip())
    if tagline_match is None:
        raise _fail(i + 1, "expected tagline '> ...'")
    tagline = tagline_match.group(1).strip()
    if not tagline or len(tagline) > _TAGLINE_MAX:
        raise _fail(i + 1, f"tagline must be 1-{_TAGLINE_MAX} characters")
    i += 1

    sections: list[BriefingSection] = []
    for key, heading, min_items, max_items in _SECTIONS:
        while i < len(lines) and not lines[i].strip():
            i += 1
        if i >= len(lines):
            raise _fail(len(lines), f"missing section '## {heading}'")
        if lines[i].strip() != f"## {heading}":
            raise _fail(i + 1, f"expected section '## {heading}'")
        heading_line_no = i + 1
        i += 1
        bullets: list[tuple[int, str]] = []
        while i < len(lines):
            raw = lines[i]
            stripped = raw.strip()
            if stripped.startswith("##"):
                break
            if not stripped:
                i += 1
                continue
            if raw.startswith("- ") and raw[2:].strip():
                bullets.append((i + 1, raw[2:].strip()))
                i += 1
                continue
            raise _fail(i + 1, f"expected a '- ' bullet in section '{heading}'")
        if not min_items <= len(bullets) <= max_items:
            raise _fail(
                heading_line_no,
                f"section '{heading}' must have {min_items}-{max_items} bullets, "
                f"got {len(bullets)}",
            )
        items = tuple(
            _parse_item(key, content, line_no) for line_no, content in bullets
        )
        sections.append(
            BriefingSection(key=key, heading=heading, items=items)
        )

    while i < len(lines):
        if lines[i].strip():
            raise _fail(i + 1, "unexpected content after the last section")
        i += 1

    return FactionBriefing(
        faction=faction,
        title=title,
        tagline=tagline,
        sections=tuple(sections),
    )


def load_briefing(
    directory: Path, faction_id: str, short_name: str | None
) -> FactionBriefing | None:
    """Loads the briefing for a faction, falling back to the short-name file.

    Args:
        directory: Briefing folder (``config.BRIEFING_DIR``).
        faction_id: Faction id from the registry, e.g. ``keleresm``.
        short_name: ``FactionDef.short_name`` (``None`` when absent).

    Returns:
        The parsed briefing, or ``None`` when neither ``<faction_id>.md`` nor
        ``<short_name lower>.md`` exists.

    Raises:
        ValueError: On a parser error, or when the frontmatter faction does not
            resolve to the requested faction (id or short name).
    """
    candidates = [directory / f"{faction_id}.md"]
    if short_name:
        fallback = directory / f"{short_name.lower()}.md"
        if fallback != candidates[0]:
            candidates.append(fallback)
    for path in candidates:
        if path.is_file():
            briefing = parse_briefing(path.read_text(encoding="utf-8"))
            matches = briefing.faction == faction_id or (
                short_name is not None
                and briefing.faction.casefold() == short_name.casefold()
            )
            if not matches:
                raise ValueError(
                    f"{path.name}: frontmatter faction {briefing.faction} "
                    f"does not match {faction_id}"
                )
            return briefing
    return None


def resolve_source(rules_dirs: Sequence[Path], file: str, heading: str) -> bool:
    """Checks that a source tag's heading exists in the named ruling file.

    Args:
        rules_dirs: Ruling folders searched in order (``config.RULES_DIR``,
            ``config.RULES_PAX_DIR``).
        file: File stem from the tag, e.g. ``F_creuss``.
        heading: ``##`` heading text from the tag.

    Returns:
        ``True`` when one of the folders holds ``<file>.md`` with a ``##`` heading
        matching ``heading`` through the shared heading normalisation.
    """
    if not _SOURCE_FILE_RE.fullmatch(file) or not heading.strip():
        return False
    target = _heading_key(heading)
    for directory in rules_dirs:
        path = directory / f"{file}.md"
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        _preamble, sections = _split_sections(text)
        if any(_heading_key(section_heading) == target for section_heading, _, _ in sections):
            return True
    return False
