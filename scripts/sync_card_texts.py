"""Sync card texts from the engine assets into the frontend card data files.

Why: the frontend card popups render their own copy of the card text. The copies
come from an older AsyncTI4 export, so a player could read a different card than
the one the engine enforces. The source of truth is ``assets/data`` (cards) and
``assets/planets`` (planets), the same data ``StaticDataRegistry`` reads.

For every frontend entry whose id/alias exists in the assets, the asset's rules
text fields are written into the TS file. Entries without an asset match keep
their text, minus any AsyncTI4 ``[Note ...]`` remark. Markdown escapes ``\\_``
are rendered as ``_``. Action cards and agendas also gain deck cards that are
missing from the frontend copy.

Usage: ``uv run python scripts/sync_card_texts.py`` after asset changes;
``--check`` only reports (exit code 1 on drift); guard: ``tests/test_card_text_sync.py``.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.core.objectives import deck_card_ids  # noqa: E402
from src.core.registry import StaticDataRegistry  # noqa: E402

DATA = ROOT / "frontend" / "src" / "entities" / "data"


class CardFile:
    """One frontend data file and the asset fields it mirrors."""

    __slots__ = ("deck_kind", "fields", "folder", "key", "ts_file")

    def __init__(
        self,
        ts_file: str,
        folder: str | None,  # None = assets/planets/*.json, one planet per file
        key: str,  # "alias" (most components) or "id" (abilities, leaders, units, planets)
        fields: tuple[tuple[str, str], ...],  # (frontend field, asset field)
        deck_kind: str | None = None,  # deck cards missing from the frontend get appended
    ) -> None:
        self.ts_file = ts_file
        self.folder = folder
        self.key = key
        self.fields = fields
        self.deck_kind = deck_kind


SPECS: tuple[CardFile, ...] = (
    CardFile(
        "abilities.ts",
        "abilities",
        "id",
        (
            ("name", "name"),
            ("window", "window"),
            ("windowEffect", "windowEffect"),
            ("permanentEffect", "permanentEffect"),
        ),
    ),
    CardFile(
        "actionCards.ts",
        "action_cards",
        "alias",
        (("name", "name"), ("window", "window"), ("text", "text")),
        deck_kind="action_card",
    ),
    CardFile(
        "agendas.ts",
        "agendas",
        "alias",
        (
            ("name", "name"),
            ("type", "type"),
            ("target", "target"),
            ("text1", "text1"),
            ("text2", "text2"),
        ),
        deck_kind="agenda",
    ),
    CardFile(
        "breakthroughs.ts",
        "breakthroughs",
        "alias",
        (("name", "name"), ("text", "text")),
    ),
    CardFile(
        "explorations.ts",
        "explores",
        "id",
        (("name", "name"), ("type", "type"), ("resolution", "resolution"), ("text", "text")),
    ),
    CardFile(
        "leaders.ts",
        "leaders",
        "id",
        (
            ("name", "name"),
            ("title", "title"),
            ("abilityWindow", "abilityWindow"),
            ("abilityText", "abilityText"),
            ("unlockCondition", "unlockCondition"),
            ("tfName", "tfName"),
            ("tfTitle", "tfTitle"),
            ("tfAbilityWindow", "tfAbilityWindow"),
            ("tfAbilityText", "tfAbilityText"),
        ),
    ),
    CardFile(
        "planets.ts",
        None,
        "id",
        (
            ("name", "name"),
            ("legendaryAbilityName", "legendaryAbilityName"),
            ("legendaryAbilityText", "legendaryAbilityText"),
        ),
    ),
    CardFile(
        "promissoryNotes.ts",
        "promissory_notes",
        "alias",
        (("name", "name"), ("text", "text")),
    ),
    CardFile(
        "publicObjectives.ts",
        "public_objectives",
        "alias",
        (("name", "name"), ("phase", "phase"), ("text", "text"), ("points", "points")),
    ),
    CardFile(
        "relics.ts",
        "relics",
        "alias",
        (("name", "name"), ("text", "text")),
    ),
    CardFile(
        "secretObjectives.ts",
        "secret_objectives",
        "alias",
        (("name", "name"), ("phase", "phase"), ("text", "text"), ("points", "points")),
    ),
    CardFile(
        "tech.ts",
        "technologies",
        "alias",
        (("name", "name"), ("text", "text"), ("requirements", "requirements")),
    ),
    CardFile(
        "units.ts",
        "units",
        "id",
        (("name", "name"), ("ability", "ability")),
    ),
)

_ENTRY_START = re.compile(r"^  \{$", re.M)
_NOTE = re.compile(r"\s*\[Note[^\]]*\]?", re.I)


def _assets(folder: str | None) -> dict[str, dict[str, Any]]:
    """Card id/alias -> asset entry (the first one, keys are unique per folder)."""
    cards: dict[str, dict[str, Any]] = {}
    paths = (ROOT / "assets" / "planets").glob("*.json") if folder is None else (
        ROOT / "assets" / "data" / folder
    ).glob("*.json")
    for path in sorted(paths):
        raw = json.loads(path.read_text(encoding="utf-8"))
        for card in raw if isinstance(raw, list) else [raw]:
            cards.setdefault(card.get("alias") or card["id"], card)
    return cards


def _skip_string(text: str, index: int) -> int:
    """Index just past the string literal that starts at ``index``."""
    quote = text[index]
    index += 1
    while index < len(text):
        char = text[index]
        if char == "\\":
            index += 2
            continue
        if char == quote:
            return index + 1
        index += 1
    return index


def _skip_value(text: str, index: int) -> int:
    """Index just past a JSON-like value (string, array/object or bare token)."""
    char = text[index]
    if char in "\"'`":
        return _skip_string(text, index)
    if char in "[{":
        close = "]" if char == "[" else "}"
        depth = 0
        while index < len(text):
            char = text[index]
            if char in "\"'`":
                index = _skip_string(text, index)
                continue
            if char == ("[" if close == "]" else "{"):
                depth += 1
            elif char == close:
                depth -= 1
                if depth == 0:
                    return index + 1
            index += 1
        return index
    while index < len(text) and text[index] not in ",\n}":
        index += 1
    return index


def _fields(body: str) -> dict[str, tuple[int, int]]:
    """Top-level ``field: value`` spans of one TS object literal."""
    spans: dict[str, tuple[int, int]] = {}
    index = body.index("{") + 1
    depth = 1
    while index < len(body):
        char = body[index]
        if char in "\"'`":
            index = _skip_string(body, index)
            continue
        if char in "{[":
            depth += 1
            index += 1
            continue
        if char in "}]":
            depth -= 1
            index += 1
            continue
        if depth == 1 and (char.isalpha() or char == "_"):
            end = index
            while end < len(body) and (body[end].isalnum() or body[end] == "_"):
                end += 1
            name = body[index:end]
            colon = end
            while colon < len(body) and body[colon] in " \t\r\n":
                colon += 1
            if colon < len(body) and body[colon] == ":":
                start = colon + 1
                while start < len(body) and body[start] in " \t\r\n":
                    start += 1
                stop = _skip_value(body, start)
                spans[name] = (start, stop)
                index = stop
                continue
            index = end
            continue
        index += 1
    return spans


def _blocks(text: str) -> list[tuple[int, int]]:
    """Spans of the top-level ``  { ... }`` entries in a TS data file."""
    found: list[tuple[int, int]] = []
    for match in _ENTRY_START.finditer(text):
        depth = 0
        index = match.start()
        while index < len(text):
            char = text[index]
            if char in "\"'`":
                index = _skip_string(text, index)
                continue
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    found.append((match.start(), index + 1))
                    break
            index += 1
    return found


def _raw(body: str, span: tuple[int, int]) -> Any:
    """Decode a field's literal to a Python value for comparison."""
    start, stop = span
    raw = body[start:stop]
    if raw[:1] == '"':
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw[1:-1]
    if raw[:1] == "'":
        return raw[1:-1].replace("\\'", "'").replace('\\"', '"')
    if raw in ("null", "undefined"):
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def _value(body: str, spans: dict[str, tuple[int, int]], key: str) -> Any:
    span = spans.get(key)
    return _raw(body, span) if span else None


def _clean(value: str) -> str:
    """Render markdown-escaped underscores (``\\_``) as plain ``_``."""
    return value.replace("\\_", "_")


def _strip_notes(value: str) -> str:
    """Drop AsyncTI4 ``[Note ...]`` remarks, keeping the rest of the text."""
    cleaned = _NOTE.sub("", value)
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


def _norm(value: Any) -> str:
    """Compare texts the way the popup renders them (quotes, spaces, notes)."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value).lower()
    if not isinstance(value, str):
        return str(value)
    text = _clean(value).replace("\u2019", "'").replace("\\n", " ")
    return re.sub(r"\s+", " ", _strip_notes(text)).strip()


def _literal(card: dict[str, Any], spec: CardFile) -> str:
    lines = [f"    {spec.key}: {json.dumps(card.get(spec.key), ensure_ascii=False)},"]
    for ts_field, asset_field in spec.fields:
        value = card.get(asset_field)
        if isinstance(value, str):
            value = _clean(value)
        if value is not None:
            lines.append(f"    {ts_field}: {json.dumps(value, ensure_ascii=False)},")
    if card.get("source") is not None:
        lines.append(f"    source: {json.dumps(card['source'], ensure_ascii=False)},")
    return "  {\n" + "\n".join(lines) + "\n  },\n"


def _set_field(body: str, spans: dict[str, tuple[int, int]], name: str, value: Any) -> str:
    """Replace (or insert after the key) one field literal."""
    literal = json.dumps(value, ensure_ascii=False)
    if name in spans:
        start, stop = spans[name]
        return body[:start] + literal + body[stop:]
    anchor = spans.get("alias") or spans.get("id")
    if anchor is None:
        # No key span: add after the opening brace.
        brace = body.index("{") + 1
        return body[:brace] + f"\n    {name}: {literal}," + body[brace:]
    line_end = body.index("\n", anchor[1])
    return body[:line_end] + f"\n    {name}: {literal}," + body[line_end:]


def _has_note(body: str, span: tuple[int, int]) -> bool:
    return "[Note" in body[span[0] : span[1]]


def field_diffs(
    spec: CardFile, text: str, registry: StaticDataRegistry | None = None
) -> list[str]:
    """Drift lines for one frontend file (used by ``--check`` and the test)."""
    assets = _assets(spec.folder)
    out: list[str] = []
    keys: set[str] = set()
    for start, stop in _blocks(text):
        body = text[start:stop]
        spans = _fields(body)
        key = _value(body, spans, spec.key)
        if not isinstance(key, str):
            continue
        keys.add(key)
        if any(_has_note(body, span) for span in spans.values()):
            out.append(f"{spec.ts_file}: {key} [Note]")
            continue
        asset = assets.get(key)
        if asset is None:
            continue
        for ts_field, asset_field in spec.fields:
            want = asset.get(asset_field)
            if want is None:
                continue
            if isinstance(want, str):
                want = _clean(want)
            current = _value(body, spans, ts_field)
            if _norm(current) != _norm(want) or (
                isinstance(current, str) and "\\_" in current
            ):
                out.append(f"{spec.ts_file}: {key}.{ts_field}")
    if spec.deck_kind is not None:
        found = deck_card_ids(registry or StaticDataRegistry(), spec.deck_kind)
        missing = set(found) - keys
        out.extend(f"{spec.ts_file}: missing {alias}" for alias in sorted(missing))
    return out


def diffs(registry: StaticDataRegistry | None = None) -> list[str]:
    """All drift lines across the frontend card data files."""
    registry = registry or StaticDataRegistry()
    out: list[str] = []
    for spec in SPECS:
        text = (DATA / spec.ts_file).read_text(encoding="utf-8")
        out.extend(field_diffs(spec, text, registry))
    return out


def sync(registry: StaticDataRegistry | None = None) -> int:
    """Write asset texts into the TS files; returns the number of changed fields."""
    registry = registry or StaticDataRegistry()
    changes = 0
    for spec in SPECS:
        assets = _assets(spec.folder)
        path = DATA / spec.ts_file
        text = path.read_text(encoding="utf-8")
        blocks = _blocks(text)
        existing = {
            _value(text[start:stop], _fields(text[start:stop]), spec.key) for start, stop in blocks
        }
        # Process from the end so earlier offsets stay valid.
        for start, stop in reversed(blocks):
            body = text[start:stop]
            spans = _fields(body)
            key = _value(body, spans, spec.key)
            asset = assets.get(key) if isinstance(key, str) else None
            new_body = body
            if asset is not None:
                for ts_field, asset_field in spec.fields:
                    want = asset.get(asset_field)
                    if want is None:
                        continue
                    if isinstance(want, str):
                        want = _clean(want)
                    current = _value(new_body, _fields(new_body), ts_field)
                    stale = isinstance(current, str) and (
                        "\\_" in current or _NOTE.search(current)
                    )
                    if _norm(current) == _norm(want) and not stale:
                        continue
                    new_body = _set_field(new_body, _fields(new_body), ts_field, want)
                    changes += 1
            else:
                new_spans = _fields(new_body)
                for ts_field, span in list(new_spans.items()):
                    current = _raw(new_body, span)
                    if isinstance(current, str) and _NOTE.search(current):
                        new_body = _set_field(
                            new_body, _fields(new_body), ts_field, _strip_notes(current)
                        )
                        changes += 1
            text = text[:start] + new_body + text[stop:]
        if spec.deck_kind is not None:
            present = {key for key in existing if isinstance(key, str)}
            missing = sorted(set(deck_card_ids(registry, spec.deck_kind)) - present)
            if missing:
                tail = text.rindex("];")
                additions = "".join(_literal(assets[a], spec) for a in missing)
                text = text[:tail] + additions + text[tail:]
                changes += len(missing)
        path.write_text(text, encoding="utf-8")
    return changes


def main() -> int:
    registry = StaticDataRegistry()
    if "--check" in sys.argv:
        found = diffs(registry)
        print("\n".join(found) or "OK")
        return 1 if found else 0
    print(f"Updated {sync(registry)} field(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
