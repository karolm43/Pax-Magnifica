"""Game content sets: the official game and the PAX 1.0 fan expansion.

A game picks exactly one content set — ``official`` or ``pax-1.0``. The official set is
the plain catalog of the enabled sources, with no overlay at all. PAX 1.0 is described by
``assets/config/pax.json``: the exact list of Absol/Black Spectrum component ids that enter
the game (the ``**Wybór:**`` decisions in ``docs/plans/pax-karty.md``), the replacement target
for entries whose data has no ``homebrewReplacesID``, its own agenda and relic decks, and the
number of Shard of the Throne copies (1-3, chosen at game creation).

The overlay machinery from the former variant modules is reused:

- a replacement entry (``homebrewReplacesID`` or a target from ``pax.json``) overwrites the
  official component in place — same official id, new text/numbers; internal references are
  remapped from the fan id to the official one (``bsp_inf2`` -> ``inf2``). The registry
  records the source in ``registry.variant_replaced`` and ``rules_hooks`` disables the
  official hook. An entry listed in ``inherit_official`` is the exception: its official
  hooks/effects stay active and the variant registrations run as a delta after them (T-0077).
- an entry without a replacement target is a new component under its own id.

The registry is built PER CONTENT SET (``StaticDataRegistry(content_set=...)``);
``AppContext.registry`` returns the registry of the current game (``GameState.decks.content_set``).
"""

from __future__ import annotations

import json
from collections.abc import Collection, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypeVar, cast

from src import config
from src.core.components import ComponentCategory, DeckDef, ExplorationDef
from src.core.sources import AGENDA_STANDARD, source_rank

if TYPE_CHECKING:
    from src.core.registry import StaticDataRegistry

# Pole surowego wpisu: id oficjalnego komponentu, który ten wpis zastępuje (dane AsyncTI4).
REPLACES_FIELD = "homebrewReplacesID"
# Pola dopisywane do nadpisanego wpisu (ślad dla UI i raportów).
VARIANT_SOURCE_FIELD = "variantSource"
VARIANT_ID_FIELD = "variantId"
# Pola tożsamości - nie są kopiowane z wpisu wariantu na komponent oficjalny.
_IDENTITY_FIELDS = frozenset({"id", "alias", "source", REPLACES_FIELD})
# Pola oficjalnego wpisu, które errata unieważnia (obrazek karty pokazywałby stary tekst).
_STALE_FIELDS = frozenset({"imageURL", "image", "imageUrl"})
ALL = "all"
EXPLORE = "explore"

# Supported content sets (user decision 2026-12-05: one switch, no per-module toggles).
# The PAX id is derived from ``pax.json.version`` (``pax-<version>``); the constant is the
# current manifest's id and is kept for call sites and tests.
OFFICIAL = "official"
PAX = "pax-1.0"
CONTENT_SETS: tuple[str, ...] = (OFFICIAL, PAX)


def content_set_id(version: str) -> str:
    """Content-set identifier derived from the manifest version (``pax-1.0``)."""
    if not version:
        raise VariantConfigError("pax.json: 'version' must be a non-empty string.")
    return f"pax-{version}"

# Typ talii (``DeckDef.deck_type`` / klucze ``decks``) -> kategoria kart w katalogu.
DECK_TYPE_CATEGORY: Mapping[str, ComponentCategory] = {
    "agenda": ComponentCategory.AGENDA,
    "action_card": ComponentCategory.ACTION_CARD,
    "relic": ComponentCategory.RELIC,
    EXPLORE: ComponentCategory.EXPLORATION,
    "secret_objective": ComponentCategory.SECRET_OBJECTIVE,
    "public_stage_1_objective": ComponentCategory.PUBLIC_OBJECTIVE,
    "public_stage_2_objective": ComponentCategory.PUBLIC_OBJECTIVE,
}
# Kategorie, które zestaw treści może podmieniać/dodawać (bez ``decks``).
VARIANT_CATEGORIES: frozenset[ComponentCategory] = frozenset(ComponentCategory) - {
    ComponentCategory.DECK
}


class VariantConfigError(ValueError):
    """Błędny manifest zestawu treści albo wybór zestawu (nieznany / niespójny)."""


# --- PAX 1.0 manifest -------------------------------------------------------------------------


@dataclass(frozen=True)
class ShardCopies:
    """Allowed number of Shard of the Throne copies (user decision 2026-12-05)."""

    default: int
    min: int
    max: int


@dataclass(frozen=True)
class PaxManifest:
    """The PAX 1.0 card list parsed from ``assets/config/pax.json``."""

    version: str
    shard_copies: ShardCopies
    # Kategoria -> {id wpisu: źródło}. Wpis może być erratą (``homebrewReplacesID``) albo nowym
    # komponentem pod własnym id.
    cards: Mapping[ComponentCategory, Mapping[str, str]]
    # Kategoria -> {id wpisu: id oficjalne} tylko dla wpisów BEZ ``homebrewReplacesID``.
    replaces: Mapping[ComponentCategory, Mapping[str, str]]
    # Typ talii -> pełny skład talii. Talie nieobecne tutaj = oficjalny skład (erraty w miejscu).
    decks: Mapping[str, tuple[str, ...]]
    # Relic id repeated for extra Shard copies (``shard`` in PAX 1.0) and UI badges per source.
    repeat_relic: str | None = None
    badges: Mapping[str, str] = field(default_factory=dict)
    # Category -> {template id: {faction: own-id version}}. Such a note enters under its OWN id
    # (it is not an in-place erratum of the template) and the seat of that faction receives it
    # instead of the template (PAX Alliance, R67.6).
    faction_notes: Mapping[ComponentCategory, Mapping[str, Mapping[str, str]]] = field(
        default_factory=dict
    )
    # Category -> ids of errata that KEEP the official effect and add only a delta
    # (``inherit_official``; R67.8, plan chapter 9 item 4). Default: the official effect is off.
    inherit_official: Mapping[ComponentCategory, frozenset[str]] = field(
        default_factory=dict
    )

    def sources(self) -> frozenset[str]:
        """Wszystkie źródła użyte przez karty PAX (absol, black_spectrum)."""
        return frozenset(src for by_id in self.cards.values() for src in by_id.values())

    @property
    def content_set(self) -> str:
        """Content-set id derived from the version (``pax-1.0``)."""
        return content_set_id(self.version)


def _pax_categories(raw: object, key: str) -> dict[ComponentCategory, dict[str, str]]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise VariantConfigError(f"pax.json: {key!r} must be an object.")
    result: dict[ComponentCategory, dict[str, str]] = {}
    for category_name, entries in raw.items():
        try:
            category = ComponentCategory(category_name)
        except ValueError:
            raise VariantConfigError(
                f"pax.json: unknown category {category_name!r} in {key!r}."
            ) from None
        if category is ComponentCategory.DECK:
            raise VariantConfigError("pax.json: use 'decks' for whole decks.")
        if not isinstance(entries, dict) or not all(
            isinstance(k, str) and isinstance(v, str) and k and v
            for k, v in entries.items()
        ):
            raise VariantConfigError(
                f"pax.json: {key}.{category_name} must map component id -> source."
            )
        result[category] = dict(entries)
    return result


def _pax_decks(raw: object) -> dict[str, tuple[str, ...]]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise VariantConfigError("pax.json: 'decks' must be an object.")
    result: dict[str, tuple[str, ...]] = {}
    for deck_type, ids in raw.items():
        if deck_type not in DECK_TYPE_CATEGORY:
            raise VariantConfigError(f"pax.json: unknown deck type {deck_type!r}.")
        if not isinstance(ids, list) or not all(isinstance(i, str) and i for i in ids):
            raise VariantConfigError(
                f"pax.json: deck {deck_type!r} must be a list of ids."
            )
        result[deck_type] = tuple(ids)
    return result


def _pax_faction_notes(
    raw: object,
) -> dict[ComponentCategory, dict[str, dict[str, str]]]:
    """Per-faction versions of a generic note (``faction_notes`` in ``pax.json``)."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise VariantConfigError("pax.json: 'faction_notes' must be an object.")
    result: dict[ComponentCategory, dict[str, dict[str, str]]] = {}
    for category_name, targets in raw.items():
        try:
            category = ComponentCategory(category_name)
        except ValueError:
            raise VariantConfigError(
                f"pax.json: unknown category {category_name!r} in 'faction_notes'."
            ) from None
        if category is ComponentCategory.DECK:
            raise VariantConfigError("pax.json: 'faction_notes' does not apply to decks.")
        if not isinstance(targets, dict):
            raise VariantConfigError(
                f"pax.json: faction_notes.{category_name} must be an object."
            )
        by_target: dict[str, dict[str, str]] = {}
        for target, by_faction in targets.items():
            if not isinstance(by_faction, dict) or not all(
                isinstance(faction, str) and faction
                and isinstance(entry_id, str) and entry_id
                for faction, entry_id in by_faction.items()
            ):
                raise VariantConfigError(
                    f"pax.json: faction_notes.{category_name}.{target} must map "
                    "faction -> own component id."
                )
            by_target[str(target)] = dict(by_faction)
        result[category] = by_target
    return result


def _pax_inherit(
    raw: object, cards: Mapping[ComponentCategory, Mapping[str, str]]
) -> dict[ComponentCategory, frozenset[str]]:
    """Ids of PAX errata that keep the official effect and add only a delta (``inherit_official``).

    A card outside ``cards`` is refused: the flag only makes sense for an entry that enters PAX.
    """
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise VariantConfigError("pax.json: 'inherit_official' must be an object.")
    result: dict[ComponentCategory, frozenset[str]] = {}
    for category_name, ids in raw.items():
        try:
            category = ComponentCategory(category_name)
        except ValueError:
            raise VariantConfigError(
                f"pax.json: unknown category {category_name!r} in 'inherit_official'."
            ) from None
        if category is ComponentCategory.DECK:
            raise VariantConfigError(
                "pax.json: 'inherit_official' does not apply to decks."
            )
        if not isinstance(ids, list) or not all(isinstance(i, str) and i for i in ids):
            raise VariantConfigError(
                f"pax.json: inherit_official.{category_name} must be a list of card ids."
            )
        chosen = cards.get(category, {})
        unknown = sorted(i for i in ids if i not in chosen)
        if unknown:
            raise VariantConfigError(
                f"pax.json: inherit_official.{category_name} names cards outside "
                f"cards.{category_name}: {', '.join(unknown)}."
            )
        result[category] = frozenset(ids)
    return result


def parse_pax(raw: object) -> PaxManifest:
    """Parses a PAX manifest (pure; used by the loader and the tests)."""
    if not isinstance(raw, dict):
        raise VariantConfigError("pax.json must contain an object.")
    version = raw.get("version")
    if not isinstance(version, str) or not version:
        raise VariantConfigError("pax.json: 'version' must be a non-empty string.")
    content_set_id(version)  # validates the version shape early and derives the id
    shard = raw.get("shard_copies")
    if not isinstance(shard, dict):
        raise VariantConfigError("pax.json: 'shard_copies' must be an object.")
    default, minimum, maximum = (shard.get(key) for key in ("default", "min", "max"))
    if not (
        isinstance(default, int) and not isinstance(default, bool)
        and isinstance(minimum, int) and not isinstance(minimum, bool)
        and isinstance(maximum, int) and not isinstance(maximum, bool)
    ):
        raise VariantConfigError("pax.json: shard_copies default/min/max must be integers.")
    copies = ShardCopies(default=default, min=minimum, max=maximum)
    if not (0 < copies.min <= copies.max and copies.min <= copies.default <= copies.max):
        raise VariantConfigError(
            "pax.json: shard_copies must satisfy 0 < min <= default <= max."
        )
    repeat = raw.get("repeat_relic")
    if repeat is not None and (not isinstance(repeat, str) or not repeat):
        raise VariantConfigError("pax.json: 'repeat_relic' must be a non-empty id.")
    badges = raw.get("badges") or {}
    if not isinstance(badges, dict) or not all(
        isinstance(k, str) and k and isinstance(v, str) and v for k, v in badges.items()
    ):
        raise VariantConfigError("pax.json: 'badges' must map source -> non-empty badge.")
    cards = _pax_categories(raw.get("cards"), "cards")
    faction_notes = _pax_faction_notes(raw.get("faction_notes"))
    inherit_official = _pax_inherit(raw.get("inherit_official"), cards)
    seen_own: dict[str, str] = {}
    for category, by_target in faction_notes.items():
        chosen = cards.get(category, {})
        for target, by_faction in by_target.items():
            for faction, own_id in by_faction.items():
                if own_id not in chosen:
                    raise VariantConfigError(
                        f"pax.json: faction_notes.{category.value}.{target}.{faction} "
                        f"references {own_id!r}, which is not in cards.{category.value}."
                    )
                if own_id in seen_own:
                    raise VariantConfigError(
                        f"pax.json: faction note {own_id!r} is assigned to both "
                        f"{seen_own[own_id]!r} and {faction!r}."
                    )
                seen_own[own_id] = faction
    return PaxManifest(
        version=version,
        shard_copies=copies,
        cards=cards,
        replaces=_pax_categories(raw.get("replaces"), "replaces"),
        decks=_pax_decks(raw.get("decks")),
        repeat_relic=repeat,
        badges=dict(badges),
        faction_notes=faction_notes,
        inherit_official=inherit_official,
    )


@cache
def load_pax(path: Path = config.PAX_PATH) -> PaxManifest | None:
    """PAX manifest from ``pax.json`` (``None`` when the file is absent). Cached."""
    if not path.is_file():
        return None
    return parse_pax(json.loads(path.read_text(encoding="utf-8")))


def pax_manifest() -> PaxManifest | None:
    """PAX manifest of the default configuration file."""
    return load_pax(config.PAX_PATH)


def content_set_sources() -> frozenset[str]:
    """Sources used by the PAX manifest (excluded from the official deck composition)."""
    manifest = pax_manifest()
    return manifest.sources() if manifest is not None else frozenset()


def entry_source(entry_id: str) -> str | None:
    """Source (``absol`` / ``black_spectrum``) of one PAX entry, or ``None`` when not selected.

    Used by hooks whose effect must register a variant version of a card (``variant=<source>``);
    the manifest is data, so the source name is never duplicated in Python.
    """
    manifest = pax_manifest()
    if manifest is None:
        return None
    for by_id in manifest.cards.values():
        if entry_id in by_id:
            return by_id[entry_id]
    return None


def variant_sources(mods: Iterable[object] | None = None) -> frozenset[str]:
    """Fan sources of the PAX set (kept for the deck/note filters; ``mods`` is ignored)."""
    del mods
    return content_set_sources()


# --- Plan ładowania i nakładanie wpisów (loader i rejestr) -----------------------------------

E = TypeVar("E")


@dataclass(frozen=True)
class VariantLoadPlan:
    """Co rejestr bierze ze źródeł zestawu treści (spoza ``enabled_sources.json``).

    ``full``/``adds``/``replacements``: kategoria -> źródła brane w całości / tylko nowe wpisy /
    wpisy zastępujące oficjalne. ``selected``: kategoria -> dokładny zbiór id wpisów, które
    wchodzą (pusty = brak filtra, zachowanie czystych testów). ``replaces``: id wpisu -> id
    oficjalne, dla danych bez ``homebrewReplacesID``. ``decks``: źródło -> typy talii;
    ``deck_cards``: typ talii -> pełny skład (PAX).
    """

    full: Mapping[ComponentCategory, frozenset[str]] = field(default_factory=dict)
    adds: Mapping[ComponentCategory, frozenset[str]] = field(default_factory=dict)
    replacements: Mapping[ComponentCategory, frozenset[str]] = field(default_factory=dict)
    decks: Mapping[str, frozenset[str]] = field(default_factory=dict)
    deck_cards: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    selected: Mapping[ComponentCategory, frozenset[str]] = field(default_factory=dict)
    replaces: Mapping[ComponentCategory, Mapping[str, str]] = field(default_factory=dict)
    # PAX manifest values needed by deck building/UI (from pax.json, never hardcoded in core).
    shard_copies: ShardCopies | None = None
    repeat_relic: str | None = None
    badges: Mapping[str, str] = field(default_factory=dict)
    # Generic note -> faction -> own-id version (PAX Alliance, R67.6).
    faction_notes: Mapping[ComponentCategory, Mapping[str, Mapping[str, str]]] = field(
        default_factory=dict
    )
    # Ids of ``faction_notes`` versions: they enter under their OWN id even though the asset
    # entry carries ``homebrewReplacesID`` (it describes the family, not an in-place errata).
    own_ids: frozenset[str] = frozenset()
    # Component keys (``"<category>:<official id>"``) of PAX errata that keep the official
    # effect/hooks and add a delta only (``inherit_official``; read by ``rules_hooks``).
    inherit_official: frozenset[str] = frozenset()
    # Odwołania w danych wariantu: id wpisu -> id oficjalne (``bsp_inf2`` -> ``inf2``).
    id_map: Mapping[str, str] = field(default_factory=dict)
    # Kolejność źródeł wg wyboru: gdy dwa wpisy poprawiają ten sam komponent, wygrywa
    # źródło wybrane WCZEŚNIEJ.
    source_order: tuple[str, ...] = ()

    def sources_for(self, category: ComponentCategory) -> frozenset[str]:
        """Źródła zestawu, które mają wpisy w danej kategorii."""
        if category is ComponentCategory.DECK:
            return frozenset(self.decks)
        return (
            self.full.get(category, frozenset())
            | self.adds.get(category, frozenset())
            | self.replacements.get(category, frozenset())
        )

    def own_sources_for(self, category: ComponentCategory) -> frozenset[str]:
        """Źródła, których wpisy wchodzą POD WŁASNYM id (całe talie i nowe komponenty)."""
        if category is ComponentCategory.DECK:
            return frozenset(self.decks)
        return self.full.get(category, frozenset()) | self.adds.get(category, frozenset())

    def _selected(self, category: ComponentCategory, entry_id: str | None) -> bool:
        """Czy wpis jest na liście PAX (brak listy = brak filtra)."""
        chosen = self.selected.get(category)
        return chosen is None or (entry_id is not None and entry_id in chosen)

    def target(
        self, category: ComponentCategory, entry: Mapping[str, object]
    ) -> str | None:
        """Id oficjalnego komponentu zastępowanego przez wpis (albo ``None``)."""
        own = _entry_id(entry)
        if own is not None and own in self.own_ids:
            return None
        override = self.replaces.get(category, {}).get(own) if own is not None else None
        if override is not None:
            return override
        target = entry.get(REPLACES_FIELD)
        return target if isinstance(target, str) else None

    def is_replacement(self, category: ComponentCategory, entry: Mapping[str, object]) -> bool:
        """Czy wpis to errata komponentu oficjalnego (nadpisanie w miejscu)."""
        source = entry.get("source")
        return (
            isinstance(source, str)
            and source in self.replacements.get(category, frozenset())
            and self.target(category, entry) is not None
            and self._selected(category, _entry_id(entry))
        )

    def admits(self, category: ComponentCategory, entry: Mapping[str, object]) -> bool:
        """Czy wpis źródła zestawu wchodzi do rejestru pod WŁASNYM id."""
        source = entry.get("source")
        if not isinstance(source, str):
            return False
        if category is ComponentCategory.DECK:
            return entry.get("type") in self.decks.get(source, frozenset())
        if not self._selected(category, _entry_id(entry)):
            return False
        if source in self.full.get(category, frozenset()):
            return True
        return (
            source in self.adds.get(category, frozenset())
            and self.target(category, entry) is None
        )

    def overlay(
        self,
        category: ComponentCategory,
        entries: Iterable[tuple[E, Mapping[str, object]]],
        enabled: Collection[str],
        replaced: dict[str, str] | None = None,
        emitted: dict[str, Mapping[str, object]] | None = None,
    ) -> Iterator[tuple[E, Mapping[str, object]]]:
        """Nakłada zestaw na wpisy kategorii (czysto, bez plików).

        Wpisy źródeł zestawu spoza ``enabled``: erraty nadpisują wpis oficjalny o id/alias =
        cel (wpis zachowuje oficjalne id i źródło), wpisy ``admits`` przechodzą bez zmian,
        reszta odpada. ``replaced`` (opcjonalnie) dostaje ``"<kategoria>:<id oficjalne>" ->
        źródło`` każdej nałożonej erraty, a ``emitted`` - surowe wpisy, które zestaw zmienił
        lub dodał (``"<kategoria>:<id>" -> wpis``, dla UI).
        """
        sources = self.sources_for(category)
        items = list(entries)
        if not sources:
            yield from items
            return
        errata: dict[str, Mapping[str, object]] = {}
        kept: list[tuple[E, Mapping[str, object]]] = []
        for origin, entry in items:
            source = entry.get("source")
            if not isinstance(source, str) or source not in sources or source in enabled:
                kept.append((origin, entry))
                continue
            target = self.target(category, entry)
            if target is not None and self._selected(category, _entry_id(entry)):
                known = errata.get(target)
                if known is None or self._rank(entry) < self._rank(known):
                    errata[target] = entry
            elif self.admits(category, entry):
                kept.append((origin, entry))
        for origin, entry in kept:
            source = entry.get("source")
            official_id = _entry_id(entry)
            patch = errata.get(official_id) if official_id is not None else None
            own = isinstance(source, str) and source in sources and source not in enabled
            if own:
                entry = self._remapped(entry)
                if emitted is not None and official_id is not None:
                    emitted[f"{category.value}:{official_id}"] = entry
                yield origin, entry
                continue
            if patch is None or source not in enabled:
                yield origin, entry
                continue
            assert official_id is not None
            merged = self.merge(entry, patch)
            if replaced is not None:
                replaced[f"{category.value}:{official_id}"] = str(patch.get("source"))
            if emitted is not None:
                emitted[f"{category.value}:{official_id}"] = merged
            yield origin, merged

    def _rank(self, entry: Mapping[str, object]) -> int:
        source = entry.get("source")
        order = self.source_order
        return order.index(source) if source in order else len(order)

    def merge(self, official: Mapping[str, object], patch: Mapping[str, object]) -> dict[str, Any]:
        """Wpis oficjalny z treścią erraty (tożsamość oficjalna, odwołania przemapowane)."""
        merged: dict[str, Any] = {
            k: v for k, v in official.items() if k not in _STALE_FIELDS or k in patch
        }
        for key, value in patch.items():
            if key not in _IDENTITY_FIELDS:
                merged[key] = _remap(value, self.id_map)
        merged[VARIANT_SOURCE_FIELD] = patch.get("source")
        merged[VARIANT_ID_FIELD] = _entry_id(patch)
        return merged

    def _remapped(self, entry: Mapping[str, object]) -> Mapping[str, object]:
        """Nowy komponent zestawu: jego odwołania do podmienionych wpisów -> id oficjalne."""
        if not self.id_map:
            return entry
        return {
            key: (value if key in _IDENTITY_FIELDS else _remap(value, self.id_map))
            for key, value in entry.items()
        }


def _entry_id(entry: Mapping[str, object]) -> str | None:
    for key in ("id", "alias"):
        value = entry.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def _remap(value: Any, id_map: Mapping[str, str]) -> Any:
    """Zamienia napisy równe id wpisu zestawu na id oficjalne (rekurencyjnie)."""
    if isinstance(value, str):
        return id_map.get(value, value)
    if isinstance(value, list):
        return [_remap(v, id_map) for v in value]
    if isinstance(value, dict):
        return {k: _remap(v, id_map) for k, v in value.items()}
    return value


def _scan_id_map(
    selected: Mapping[ComponentCategory, frozenset[str]],
    overrides: Mapping[ComponentCategory, Mapping[str, str]],
    data_dir: Path,
    own_ids: frozenset[str] = frozenset(),
) -> dict[str, str]:
    """Id wpisów-errat zestawu -> id oficjalne (z danych i z jawnych mapowań ``pax.json``)."""
    wanted = {entry_id for ids in selected.values() for entry_id in ids} - own_ids
    id_map: dict[str, str] = {
        own: target for by_id in overrides.values() for own, target in by_id.items()
    }
    if not wanted:
        return id_map
    for path in sorted(data_dir.rglob("*.json")):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for entry in raw if isinstance(raw, list) else [raw]:
            if not isinstance(entry, dict):
                continue
            target, own = entry.get(REPLACES_FIELD), _entry_id(entry)
            if isinstance(target, str) and own is not None and own in wanted and own != target:
                id_map.setdefault(own, target)
    return id_map


def empty_plan() -> VariantLoadPlan:
    """The official content set: no overlay at all."""
    return VariantLoadPlan()


def pax_plan(
    manifest: PaxManifest, data_dir: Path = config.DATA_DIR
) -> VariantLoadPlan:
    """Load plan of the PAX 1.0 manifest (one content set, no module pairs)."""
    sources_by_category = {
        category: frozenset(by_id.values()) for category, by_id in manifest.cards.items()
    }
    # Reuse ``adds``/``replacements`` as "which sources may appear here"; the exact id list in
    # ``selected`` decides what actually enters the registry.
    if "relic" in manifest.decks and manifest.repeat_relic is None:
        raise VariantConfigError(
            "pax.json: a relic deck needs 'repeat_relic' for the extra Shard copies."
        )
    own_ids = frozenset(
        own_id
        for by_target in manifest.faction_notes.values()
        for by_faction in by_target.values()
        for own_id in by_faction.values()
    )
    selected = {
        category: frozenset(by_id) for category, by_id in manifest.cards.items()
    }
    id_map = _scan_id_map(selected, manifest.replaces, data_dir, own_ids)
    source_order = tuple(sorted(manifest.sources()))
    rank = {source: index for index, source in enumerate(source_order)}
    # Which source wins the overlay for each replaced component: the earlier source in
    # ``source_order`` (the same rule as ``VariantLoadPlan._rank`` / ``overlay``).
    winning: dict[str, int] = {}
    for category, by_id in manifest.cards.items():
        for entry_id, source in by_id.items():
            target = id_map.get(entry_id)
            if target is None or entry_id in own_ids:
                continue
            key = f"{category.value}:{target}"
            best = rank.get(source, len(source_order))
            if key not in winning or best < winning[key]:
                winning[key] = best
    # A card that keeps the official effect is addressed by its official component key: the
    # errata overwrites that component in place (the asset id -> official id map is ``id_map``).
    # Only the version that actually wins the overlay may keep the official effect; a losing
    # errata never reaches the game, so its flag must not leak onto the winning component.
    inherit = frozenset(
        key
        for category, ids in manifest.inherit_official.items()
        for entry_id in ids
        if (key := f"{category.value}:{id_map.get(entry_id, entry_id)}") in winning
        and rank.get(manifest.cards[category][entry_id], len(source_order)) == winning[key]
    )
    return VariantLoadPlan(
        adds=sources_by_category,
        replacements=sources_by_category,
        deck_cards=manifest.decks,
        selected=selected,
        replaces=manifest.replaces,
        shard_copies=manifest.shard_copies,
        repeat_relic=manifest.repeat_relic,
        badges=manifest.badges,
        faction_notes=manifest.faction_notes,
        own_ids=own_ids,
        inherit_official=inherit,
        id_map=id_map,
        source_order=source_order,
    )


# --- Wybór zestawu w grze ---------------------------------------------------------------------


def pax_content_set_id() -> str | None:
    """The manifest's content-set id (``pax-<version>``) or ``None`` without a manifest."""
    manifest = pax_manifest()
    return manifest.content_set if manifest is not None else None


def validate_content_set(content_set: str) -> str:
    """Known content set: ``official`` or the manifest's ``pax-<version>``.

    Raises: ``VariantConfigError`` naming the expected PAX id.
    """
    if content_set == OFFICIAL:
        return content_set
    expected = pax_content_set_id()
    if expected is None:
        raise VariantConfigError(
            f"Unknown content set {content_set!r}: assets/config/pax.json is missing."
        )
    if content_set != expected:
        raise VariantConfigError(
            f"Unknown content set {content_set!r}; this build supports {OFFICIAL!r} "
            f"and {expected!r}."
        )
    return content_set


def validate_shard_copies(copies: int | None) -> int:
    """Shard copy count from the manifest range (``None`` = the manifest default).

    Raises: ``VariantConfigError`` outside ``min..max`` — the single source is ``pax.json``.
    """
    manifest = pax_manifest()
    if manifest is None:
        raise VariantConfigError("PAX shard copies need assets/config/pax.json.")
    allowed = manifest.shard_copies
    value = allowed.default if copies is None else copies
    if not allowed.min <= value <= allowed.max:
        raise VariantConfigError(
            f"PAX Shard of the Throne copies must be {allowed.min}-{allowed.max}, "
            f"not {value}."
        )
    return value


def resolve_new_game(
    variant_ids: Iterable[str] | None = None, agenda_deck: str = AGENDA_STANDARD
) -> tuple[list[str], str]:
    """Deprecated legacy module selection (arena compatibility, T-0079 removes it).

    The old fan modules are gone; any non-empty legacy selection maps to the single PAX set,
    and the returned tuple is the historical ``(module ids, agenda variant)`` shape.
    """
    del agenda_deck
    legacy = list(variant_ids or [])
    return ([pax_content_set_id() or PAX] if legacy else []), AGENDA_STANDARD


def check_decks(registry: StaticDataRegistry) -> None:
    """Checks that every PAX deck id exists in the registry catalog.

    Raises: ``VariantConfigError`` (a PAX game cannot start with a missing card).
    """
    for deck_type, ids in registry.variant_plan.deck_cards.items():
        category = DECK_TYPE_CATEGORY[deck_type]
        missing = [card for card in ids if registry.catalog.get(category, card) is None]
        if missing:
            raise VariantConfigError(
                f"PAX deck {deck_type!r} references missing components: "
                f"{', '.join(missing[:10])}."
            )


def faction_note_id(
    registry: StaticDataRegistry, template: str, faction: str | None
) -> str | None:
    """The faction's own version of a generic note (PAX Alliance, R67.6), or ``None``.

    ``template`` is the generic catalog id (``<color>_an``); the returned id is a separate
    component the seat of ``faction`` receives instead of the colour template.
    """
    if not faction:
        return None
    by_target = registry.variant_plan.faction_notes.get(ComponentCategory.PROMISSORY_NOTE, {})
    return by_target.get(template, {}).get(faction)


def faction_note_family(
    registry: StaticDataRegistry, template: str
) -> frozenset[str]:
    """The generic note and all its per-faction own-id versions (the PAX Alliance family).

    Rules that talk about a note by its generic identity (Hubris, the chronicle pact) must
    recognise every faction version without naming factions in Python.
    """
    by_target = registry.variant_plan.faction_notes.get(ComponentCategory.PROMISSORY_NOTE, {})
    return frozenset({template, *by_target.get(template, {}).values()})


def rule_value[T](registry: StaticDataRegistry, key: str, default: T) -> T:
    """Rule/setup parameter from the content set (``rules``) or ``default``."""
    if key not in registry.variant_rules:
        return default
    return cast("T", registry.variant_rules[key])


# --- Skład talii --------------------------------------------------------------------------------


def official_deck_ids(registry: StaticDataRegistry, deck_type: str) -> list[str]:
    """Karty NAJWIĘKSZEJ talii danego typu z aktywnych źródeł (źródła PAX pominięte).

    Remis rozmiaru rozstrzyga priorytet źródła (RULES.md 14), potem alias.
    """
    fan = variant_sources()
    best: DeckDef | None = None
    decks = registry.catalog.all(ComponentCategory.DECK)
    for deck_id in sorted(decks):
        deck = decks[deck_id]
        if not isinstance(deck, DeckDef) or deck.deck_type != deck_type:
            continue
        if deck.source in fan:
            continue
        if best is None or (-len(deck.card_ids), source_rank(deck.source)) < (
            -len(best.card_ids),
            source_rank(best.source),
        ):
            best = deck
    return list(best.card_ids) if best is not None else []


def game_deck_ids(
    registry: StaticDataRegistry, deck_type: str, shard_copies: int | None = None
) -> list[str]:
    """Skład talii ``deck_type`` w grze rejestru: talia PAX albo oficjalna.

    PAX relic deck holds ONE Shard of the Throne; every copy above the first repeats the
    manifest's ``repeat_relic`` id (``shard_copies``, chosen at game creation; ``None`` =
    the manifest default).
    """
    plan = registry.variant_plan
    cards = plan.deck_cards.get(deck_type)
    if not cards:
        return official_deck_ids(registry, deck_type)
    result = list(cards)
    repeat = plan.repeat_relic
    if deck_type == "relic" and repeat is not None:
        allowed = plan.shard_copies
        if allowed is None:
            raise VariantConfigError("pax.json: the relic deck needs shard_copies.")
        copies = allowed.default if shard_copies is None else shard_copies
        if not allowed.min <= copies <= allowed.max:
            raise VariantConfigError(
                f"PAX Shard of the Throne copies must be {allowed.min}-{allowed.max}, "
                f"not {copies}."
            )
        result.extend([repeat] * max(0, copies - 1))
    return result


def explore_deck_ids(registry: StaticDataRegistry, trait: str) -> list[str]:
    """Karty talii eksploracji danej cechy (posortowane) w grze rejestru."""
    cards = registry.catalog.all(ComponentCategory.EXPLORATION)

    def of_trait(card_id: str) -> bool:
        card = cards.get(card_id)
        return isinstance(card, ExplorationDef) and (card.type or "").lower() == trait

    fan = variant_sources()
    return sorted(c for c in cards if of_trait(c) and cards[c].source not in fan)


# --- Widok dla UI -------------------------------------------------------------------------------


def source_badges(registry: StaticDataRegistry | None = None) -> dict[str, str]:
    """{source: badge} for PAX components; an official game advertises none (no leftovers)."""
    if registry is not None and registry.content_set != PAX:
        return {}
    manifest = pax_manifest()
    return dict(manifest.badges) if manifest is not None else {}


# Typ talii -> klucz talii we froncie (``ActiveDeckKind`` + ``explore``).
UI_DECK_KEYS: Mapping[str, str] = {
    "agenda": "agenda",
    "action_card": "actionCard",
    "relic": "relic",
    "secret_objective": "secretObjective",
    "public_stage_1_objective": "stage1Objective",
    "public_stage_2_objective": "stage2Objective",
    EXPLORE: EXPLORE,
}


def ui_payload(registry: StaticDataRegistry) -> dict[str, object]:
    """Dane dla UI gry z zestawem treści: plakietki, wpisy zmienione/dodane i talie PAX.

    ``entries``: {kategoria: {id: surowy wpis}}; ``decks``: {klucz talii frontu: [id kart]}.
    """
    entries: dict[str, dict[str, Mapping[str, object]]] = {}
    for key, entry in sorted(registry.variant_entries.items()):
        category, _, component_id = key.partition(":")
        entries.setdefault(category, {})[component_id] = entry
    decks: dict[str, list[str]] = {}
    for deck_type, ids in registry.variant_plan.deck_cards.items():
        if deck_type in UI_DECK_KEYS:
            decks[UI_DECK_KEYS[deck_type]] = sorted(set(ids))
    return {
        "variants": [registry.content_set] if registry.content_set != OFFICIAL else [],
        "badges": source_badges(registry),
        "entries": entries,
        "decks": decks,
    }


# PAX per-card automation status (T-0078, R67.8). ``official`` = a card of a PAX deck kept
# from the official set (choice O); it has no ``variant_entries`` row, so only the coverage
# report uses it.
PAX_STATUS_CODED = "coded"
PAX_STATUS_INHERITS_OFFICIAL = "inherits-official"
PAX_STATUS_TEXT_ONLY = "text-only"
PAX_STATUS_OFFICIAL = "official"


def pax_component_status(registry: StaticDataRegistry, component_key: str) -> str:
    """Automation status of one PAX component (``"<category>:<id>"``), R67.8.

    ``coded`` = a PAX hook/effect/inputs/ability is registered (for an erratum it is the
    delta that runs after the official effect only when ``inherit_official`` is set);
    ``inherits-official`` = the flag is set but no delta exists yet (the guard in
    ``tests/test_pax_errata_inherit.py`` forbids shipping that); ``text-only`` = nothing coded.

    The variant lookup reads the hooks registry bound by the game (``rules_hooks.bind_registry``).
    A new component (own id, not an erratum) counts as coded when it has a normal registration.
    A numbers-only erratum whose number is read from the card text of the content set
    (``core/card_amounts``) also counts as coded - it needs no per-card hook.
    """
    from src.core import rules_hooks

    rules_hooks.ensure_loaded()
    replaced = registry.variant_replaced.get(component_key)
    inherited = component_key in registry.variant_plan.inherit_official
    coded = (
        rules_hooks.variant_delta_registered(component_key)
        if replaced is not None
        else component_key in rules_hooks.covered_components()
    )
    if coded or (replaced is not None and _numbers_from_card_text(component_key)):
        return PAX_STATUS_CODED
    if inherited:
        return PAX_STATUS_INHERITS_OFFICIAL
    return PAX_STATUS_TEXT_ONLY


def _numbers_from_card_text(component_key: str) -> bool:
    """True for a numbers-only objective whose amount is read from the active card text."""
    from src.core import card_amounts

    category, _, component_id = component_key.partition(":")
    return (
        category == ComponentCategory.PUBLIC_OBJECTIVE.value
        and component_id in card_amounts.TEXT_AMOUNT_OBJECTIVES
    )
