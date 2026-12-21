"""Component text pins (T-0827): every catalog component's card text is pinned to a wording.

For each catalog component (every ``ComponentBase`` entry of a content set with text fields,
the same keys the compliance sweep uses: ``<category>:<id>``) the pins registry stores the
sha256 hash of its normalised ``{texts, window}`` JSON - the agenda ``raw["target"]`` clause
included, like ``compliance_sweep._catalog_text``. When the asset text changes the hash
changes, and the component is reported as ``text_changed`` until someone reviews the card
again and re-pins it. A component with no pin or with ``verified: null`` is ``unverified``;
a pinned key that no longer exists in the catalog is a ``stale_pin``.

The registry lives in ``docs/audit/text_pins.json`` (one section per content set, official
and pax). It **is** the dated artefact (Phase 09): the seed pins every component at its
current hash as ``baseline-2026-12-20``, except components whose asset texts/window changed
between the last review wave commit (``80eb709f``) and the working tree, which start
unverified.

Scope: catalog ``ComponentBase`` entries only (tokens, decks and categories with no text
fields such as attachments are skipped). Leaders, abilities, technologies, units,
breakthroughs and factions are not pinned - a director follow-up.

CLI (``uv run python -m src.audit.text_pins``):

* ``--seed [--force]`` - regenerate the file with the seed rule above (refuses to overwrite
  an existing file without ``--force``);
* ``--pin <key> --by <T-xxxx|user>`` - store the current hash + today's date + who verified;
* ``--packet <key>`` - print the single-component review packet (``text_vs_code`` rendering);
* ``--check`` - list every issue and exit 1 when there is any.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import io
import json
import re
import subprocess
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import ValidationError

from src.audit import text_vs_code
from src.core import variants
from src.core.components import (
    CATEGORY_SPECS,
    CategorySpec,
    ComponentBase,
    ComponentCatalog,
    ComponentCategory,
    build_component,
)
from src.core.registry import StaticDataRegistry

ROOT = Path(__file__).resolve().parents[2]
PINS_PATH = ROOT / "docs" / "audit" / "text_pins.json"
# Last review wave commit (2026-12-12): assets changed after it are unverified at seed time.
REVIEW_WAVE_COMMIT = "80eb709f"
BASELINE_LABEL = "baseline-2026-12-20"
# Board objects: no card text to pin (same skip list as compliance_sweep).
_SKIPPED_CATEGORIES: frozenset[ComponentCategory] = frozenset(
    {ComponentCategory.TOKEN, ComponentCategory.DECK}
)
_SECTION_BY_CONTENT_SET: Mapping[str, str] = {
    variants.OFFICIAL: "official",
    variants.PAX: "pax",
}

PinKind = Literal["unverified", "text_changed", "stale_pin"]

_DOC = (
    "Component text pins (T-0827). One section per content set (official, pax); every catalog "
    "component key '<category>:<id>' (the compliance sweep key format; catalog ComponentBase "
    "entries with text fields only - tokens, decks and no-text categories such as attachments "
    "are skipped, and leaders, abilities, technologies, units, breakthroughs and factions are "
    "not pinned) maps to its pin: 'hash' = sha256 of the normalised JSON of {texts, window} "
    "(sorted keys, whitespace collapsed, the agenda target clause included); 'verified' = the "
    "date (or the seed label 'baseline-2026-12-20') the text was last checked against the "
    "implementation, or null when unverified; 'by' = the ticket id or 'user' who verified it "
    "('baseline' for the seed, null while unverified). Re-pin procedure: print the "
    "single-component packet with `uv run python -m src.audit.text_pins --packet <key>`, check "
    "the text against the code, then store the new hash with `uv run python -m "
    "src.audit.text_pins --pin <key> --by <T-xxxx|user>`. Check all components with "
    "`uv run python -m src.audit.text_pins --check`."
)


class CatalogRegistry(Protocol):
    """What the pin functions need from a registry (tests pass a catalog stub)."""

    content_set: str
    catalog: ComponentCatalog


@dataclass(frozen=True)
class PinIssue:
    """One component whose text pin needs attention."""

    key: str
    kind: PinKind
    detail: str = ""


# ------------------------------------------------------------------------------------ hashing


def _normalise_text(value: str) -> str:
    return " ".join(value.split())


def component_hash(component: ComponentBase) -> str:
    """sha256 over the normalised ``{texts, window}`` JSON of one catalog component.

    Text values are whitespace-collapsed, keys are sorted, and an agenda's ``raw["target"]``
    clause joins the texts (mirrors ``compliance_sweep._catalog_text``). Numbers live inside
    the text, so they are covered too.
    """
    texts: dict[str, str] = {}
    for key, value in component.texts.items():
        if isinstance(value, str) and _normalise_text(value):
            texts[key] = _normalise_text(value)
    target = component.raw.get("target")
    if isinstance(target, str) and _normalise_text(target):
        texts["target"] = _normalise_text(target)
    window = component.window
    window_text = (
        _normalise_text(window) if isinstance(window, str) and _normalise_text(window) else None
    )
    payload = json.dumps(
        {"texts": texts, "window": window_text},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------------- discovery


def section_for(content_set: str) -> str:
    """The pins-file section name of a content set (``official`` / ``pax``)."""
    try:
        return _SECTION_BY_CONTENT_SET[content_set]
    except KeyError:
        raise ValueError(f"Unknown content set: {content_set!r}") from None


def catalog_components(registry: CatalogRegistry) -> dict[str, ComponentBase]:
    """``{"<category>:<id>": component}`` for every pinned category of the content set.

    Skips tokens and decks (board objects) and any category whose spec declares no text
    fields (attachments would all hash to the empty-text payload, so a pin on them is vacuous).
    """
    found: dict[str, ComponentBase] = {}
    for category in ComponentCategory:
        if category in _SKIPPED_CATEGORIES:
            continue
        spec = CATEGORY_SPECS.get(category)
        if spec is None or not spec.text_fields:
            continue
        for component_id, component in registry.catalog.all(category).items():
            found[f"{category.value}:{component_id}"] = component
    return found


# ---------------------------------------------------------------------------------- registry io


def load_pins(path: Path = PINS_PATH) -> dict[str, Any]:
    """Load the pins registry (JSON object with a ``_doc`` header and one section per set)."""
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return payload


def save_pins(pins: Mapping[str, Any], path: Path = PINS_PATH) -> None:
    """Write the pins registry with sorted keys, deterministic formatting."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(pins, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )


# -------------------------------------------------------------------------------------- check


def _pin_hash(pin: Mapping[str, Any] | None) -> str | None:
    if pin is None:
        return None
    value = pin.get("hash")
    return value if isinstance(value, str) else None


def _pin_verified(pin: Mapping[str, Any] | None) -> str | None:
    if pin is None:
        return None
    value = pin.get("verified")
    return value if isinstance(value, str) and value else None


def check(registry: CatalogRegistry, pins: Mapping[str, Any]) -> list[PinIssue]:
    """Compare the content set's current catalog text hashes against its pins section.

    Kinds: ``unverified`` (no pin or ``verified`` null), ``text_changed`` (hash differs),
    ``stale_pin`` (pinned key no longer in the catalog). Sorted by key then kind.
    """
    section = pins.get(section_for(registry.content_set))
    section_pins: Mapping[str, Any] = section if isinstance(section, Mapping) else {}
    current = catalog_components(registry)
    issues: list[PinIssue] = []
    for key in sorted(current):
        pin = section_pins.get(key)
        pin_map = pin if isinstance(pin, Mapping) else None
        if _pin_verified(pin_map) is None:
            detail = "no pin" if pin_map is None else "verified is null"
            issues.append(PinIssue(key, "unverified", detail))
            continue
        pinned_hash = _pin_hash(pin_map)
        current_hash = component_hash(current[key])
        if pinned_hash != current_hash:
            issues.append(
                PinIssue(
                    key,
                    "text_changed",
                    f"pinned {pinned_hash or '?'} != current {current_hash}",
                )
            )
    for key in sorted(section_pins):
        if key not in current:
            issues.append(PinIssue(key, "stale_pin", "key no longer in the catalog"))
    issues.sort(key=lambda issue: (issue.key, issue.kind))
    return issues


# --------------------------------------------------------------------------------------- pin


def pin_component(
    pins: dict[str, Any],
    key: str,
    by: str,
    today: str,
    registries: Mapping[str, CatalogRegistry],
) -> list[str]:
    """Store ``key``'s current hash + date + ``by`` in every content set whose catalog has it.

    Returns the updated section names (empty when the key is in no catalog).
    """
    updated: list[str] = []
    for content_set, registry in registries.items():
        component = catalog_components(registry).get(key)
        if component is None:
            continue
        section = section_for(content_set)
        pins.setdefault(section, {})[key] = {
            "hash": component_hash(component),
            "verified": today,
            "by": by,
        }
        updated.append(section)
    return updated


# -------------------------------------------------------------------------------------- seed


def _git_output(args: list[str]) -> str | None:
    """Output of one git command, or ``None`` when git cannot run or exits non-zero."""
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout if result.returncode == 0 else None


def _spec_for(path: Path) -> CategorySpec | None:
    resolved = path.resolve()
    for spec in CATEGORY_SPECS.values():
        if spec.directory.resolve() == resolved.parent:
            return spec
    return None


def _entries_by_id(raw: object, spec: CategorySpec) -> dict[str, dict[str, Any]]:
    """Entries of an asset JSON file keyed by their id field (dict-shaped file = one entry)."""
    if isinstance(raw, dict):
        raw = [raw]
    found: dict[str, dict[str, Any]] = {}
    if not isinstance(raw, list):
        return found
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        entry_id = entry.get(spec.id_field)
        if isinstance(entry_id, str) and entry_id:
            found[entry_id] = entry
    return found


def _entry_hash(entry: Mapping[str, Any] | None, spec: CategorySpec) -> str | None:
    if entry is None:
        return None
    try:
        return component_hash(build_component(entry, spec))
    except ValidationError:
        return json.dumps(entry, sort_keys=True, ensure_ascii=False)


def _asset_key(
    registry: StaticDataRegistry, spec: CategorySpec, entry: Mapping[str, Any]
) -> str | None:
    """The catalog key an asset entry is loaded under in this content set, or ``None``.

    Mirrors ``VariantLoadPlan.overlay`` precedence (variants.py:436-442): an enabled-source
    entry keeps its own id; otherwise a selected entry with a replacement target maps to the
    target id, and only then an admitted new entry keeps its own id.
    """
    entry_id = entry.get(spec.id_field)
    if not isinstance(entry_id, str) or not entry_id:
        return None
    category = spec.category
    source = entry.get("source")
    if isinstance(source, str) and source in registry.enabled_sources:
        return f"{category.value}:{entry_id}"
    plan = registry.variant_plan
    if not isinstance(source, str) or source not in plan.sources_for(category):
        return None
    target = plan.target(category, entry)
    selected = plan.selected.get(category)
    if target is not None and (selected is None or entry_id in selected):
        return f"{category.value}:{target}"
    if plan.admits(category, entry):
        return f"{category.value}:{entry_id}"
    return None


def changed_component_keys(
    registries: Mapping[str, StaticDataRegistry],
) -> dict[str, frozenset[str]]:
    """Catalog keys whose asset texts/window changed between the review wave and the tree.

    Runs ``git diff --name-only <REVIEW_WAVE_COMMIT> -- assets/`` (the review commit against
    the working tree: committed, staged and unstaged edits to tracked files), keeps the
    category data files (``CATEGORY_SPECS``), compares the old (``git show <review>:<path>``)
    JSON with the working-tree file per entry and maps each changed entry to the catalog key
    it is loaded under in each content set. Documented limitation: untracked new asset files
    are not listed by ``git diff`` and are therefore not detected.
    """
    command = ["diff", "--name-only", REVIEW_WAVE_COMMIT, "--", "assets/"]
    output = _git_output(command)
    if output is None:
        raise RuntimeError(
            f"git {' '.join(command)} failed: cannot list asset changes since "
            f"{REVIEW_WAVE_COMMIT} (is git installed and the repository intact?)"
        )
    changed: dict[str, set[str]] = {set_name: set() for set_name in registries}
    for relative in output.splitlines():
        relative = relative.strip()
        if not relative:
            continue
        spec = _spec_for(ROOT / relative)
        if spec is None:
            continue
        old_text = _git_output(["show", f"{REVIEW_WAVE_COMMIT}:{relative}"])
        new_path = ROOT / relative
        new_text = new_path.read_text(encoding="utf-8") if new_path.is_file() else None
        old_raw = json.loads(old_text) if old_text is not None else []
        new_raw = json.loads(new_text) if new_text is not None else []
        old_entries = _entries_by_id(old_raw, spec)
        new_entries = _entries_by_id(new_raw, spec)
        for entry_id in sorted(set(old_entries) | set(new_entries)):
            old_entry = old_entries.get(entry_id)
            new_entry = new_entries.get(entry_id)
            if _entry_hash(old_entry, spec) == _entry_hash(new_entry, spec):
                continue
            entry = new_entry if new_entry is not None else old_entry
            assert entry is not None
            for content_set, registry in registries.items():
                key = _asset_key(registry, spec, entry)
                if key is not None:
                    changed[content_set].add(key)
    return {content_set: frozenset(keys) for content_set, keys in changed.items()}


def non_baseline_verifications(pins: Mapping[str, Any]) -> int:
    """Count pins carrying a real verification date (not the seed baseline and not null)."""
    count = 0
    for content_set in variants.CONTENT_SETS:
        section = pins.get(section_for(content_set))
        if not isinstance(section, Mapping):
            continue
        for pin in section.values():
            if not isinstance(pin, Mapping):
                continue
            verified = pin.get("verified")
            if isinstance(verified, str) and verified and verified != BASELINE_LABEL:
                count += 1
    return count


def seed_pins(
    registries: Mapping[str, CatalogRegistry],
    changed: Mapping[str, frozenset[str]],
) -> dict[str, Any]:
    """Build the pins file: current hash for every component, unverified if its text changed."""
    pins: dict[str, Any] = {"_doc": _DOC}
    for content_set, registry in registries.items():
        section: dict[str, Any] = {}
        for key, component in sorted(catalog_components(registry).items()):
            verified = None if key in changed.get(content_set, frozenset()) else BASELINE_LABEL
            section[key] = {
                "hash": component_hash(component),
                "verified": verified,
                "by": "baseline" if verified is not None else None,
            }
        pins[section_for(content_set)] = section
    return pins


# ------------------------------------------------------------------------------------ packet


def _packet_entry(
    registry: StaticDataRegistry, key: str
) -> text_vs_code.Entry | None:
    """The text_vs_code review entry of one catalog key in this content set."""
    component = text_vs_code.universe(registry).get(key)
    if component is None:
        return None
    return text_vs_code.entry_for(
        key, component, registry.content_set, registry, text_vs_code._hooks_by_key(registry)
    )


def build_packet(
    key: str, registries: Mapping[str, StaticDataRegistry]
) -> str | None:
    """The single-component review packet for ``key`` across the content sets that have it."""
    blocks: list[str] = []
    for content_set, registry in registries.items():
        entry = _packet_entry(registry, key)
        if entry is None:
            continue
        lines = [
            f"# Text pin packet - `{key}` - {content_set}",
            "",
            f"Generated by `uv run python -m src.audit.text_pins --packet {key}` (T-0827).",
            "",
            text_vs_code._render_entry(entry),
        ]
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) if blocks else None


# ---------------------------------------------------------------------------------------- cli


def _registries() -> dict[str, StaticDataRegistry]:
    return {
        content_set: (
            StaticDataRegistry()
            if content_set == variants.OFFICIAL
            else StaticDataRegistry(content_set=content_set)
        )
        for content_set in variants.CONTENT_SETS
    }


def _missing_pins_message() -> str:
    return f"pins file not found: {PINS_PATH.as_posix()} (run --seed first)"


def _print_issues(label: str, issues: Iterable[PinIssue]) -> int:
    count = 0
    for issue in issues:
        detail = f" ({issue.detail})" if issue.detail else ""
        print(f"{label}: {issue.kind}: {issue.key}{detail}")
        count += 1
    return count


def main(argv: list[str] | None = None) -> int:
    """CLI: ``--seed`` | ``--pin KEY --by WHO`` | ``--packet KEY`` | ``--check``."""
    parser = argparse.ArgumentParser(description="Component text pins (T-0827).")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--seed", action="store_true", help="seed the pins file")
    action.add_argument("--pin", metavar="KEY", help="re-pin one component key")
    action.add_argument("--packet", metavar="KEY", help="print one component's review packet")
    action.add_argument("--check", action="store_true", help="list issues, exit 1 if any")
    parser.add_argument("--by", metavar="WHO", help="ticket id or 'user' for --pin")
    parser.add_argument(
        "--force", action="store_true", help="allow --seed to overwrite an existing pins file"
    )
    args = parser.parse_args(argv)
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.force and not args.seed:
        parser.error("--force is only valid with --seed")
    if args.pin is not None:
        if not args.by:
            parser.error("--pin requires --by")
        if re.fullmatch(r"user|T-\d+", args.by) is None:
            parser.error("--by must be 'user' or a ticket id like T-0827")

    if args.packet is not None:
        packet = build_packet(args.packet, _registries())
        if packet is None:
            print(f"unknown component key: {args.packet}")
            return 1
        print(packet)
        return 0

    if args.seed:
        if PINS_PATH.exists() and not args.force:
            existing = load_pins(PINS_PATH)
            discard = non_baseline_verifications(existing)
            if discard:
                print(
                    f"refusing to overwrite {PINS_PATH.as_posix()}: {discard} non-baseline "
                    "verification(s) would be discarded; pass --force to re-seed"
                )
                return 2
        registries = _registries()
        try:
            changed = changed_component_keys(registries)
        except RuntimeError as exc:
            print(str(exc))
            return 2
        pins = seed_pins(registries, changed)
        save_pins(pins, PINS_PATH)
        unverified = sorted(
            {
                key
                for content_set in variants.CONTENT_SETS
                for key in changed.get(content_set, frozenset())
            }
        )
        counts = ", ".join(
            f"{len(pins.get(section_for(content_set), {}))} {section_for(content_set)}"
            for content_set in variants.CONTENT_SETS
        )
        print(
            f"Wrote {PINS_PATH.as_posix()} ({counts} pins; "
            f"{len(unverified)} unverified seed keys)"
        )
        for key in unverified:
            print(f"unverified: {key}")
        return 0

    if args.pin is not None:
        try:
            pins = load_pins(PINS_PATH)
        except FileNotFoundError:
            print(_missing_pins_message())
            return 2
        registries = _registries()
        today = datetime.date.today().isoformat()
        updated = pin_component(pins, args.pin, args.by, today, registries)
        if not updated:
            print(f"unknown component key: {args.pin}")
            return 1
        save_pins(pins, PINS_PATH)
        print(f"Pinned {args.pin} by {args.by} in: {', '.join(sorted(updated))}")
        return 0

    try:
        pins = load_pins(PINS_PATH)
    except FileNotFoundError:
        print(_missing_pins_message())
        return 2
    total = 0
    for content_set, registry in _registries().items():
        label = section_for(content_set)
        total += _print_issues(label, check(registry, pins))
    if total:
        print(f"text pins: {total} issue(s)")
        return 1
    print("text pins: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
