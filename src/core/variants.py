"""Game content sets: the official game and the PAX 1.1 fan expansion.

A game picks exactly one content set — ``official`` or ``pax-1.1``. The official set is
the plain catalog of the enabled sources, with no overlay at all. PAX 1.1 is described by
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
from typing import TYPE_CHECKING, Any, Final, Literal, TypeVar, cast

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
OFFICIAL: Final[Literal["official"]] = "official"
PAX: Final[Literal["pax-1.1"]] = "pax-1.1"
CONTENT_SETS: tuple[str, ...] = (OFFICIAL, PAX)
# Fan sources the PAX manifest draws from (their ids appear in ``variant_replaced``).
BLACK_SPECTRUM = "black_spectrum"
ABSOL = "absol"


def content_set_id(version: str) -> str:
    """Content-set identifier derived from the manifest version (``pax-1.1``)."""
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


# --- PAX 1.1 manifest -------------------------------------------------------------------------


@dataclass(frozen=True)
class ShardCopies:
    """Allowed number of Shard of the Throne copies (user decision 2026-12-05)."""

    default: int
    min: int
    max: int


@dataclass(frozen=True)
class PaxManifest:
    """The PAX 1.1 card list parsed from ``assets/config/pax.json``."""

    version: str
    shard_copies: ShardCopies
    # Kategoria -> {id wpisu: źródło}. Wpis może być erratą (``homebrewReplacesID``) albo nowym
    # komponentem pod własnym id.
    cards: Mapping[ComponentCategory, Mapping[str, str]]
    # Kategoria -> {id wpisu: id oficjalne} tylko dla wpisów BEZ ``homebrewReplacesID``.
    replaces: Mapping[ComponentCategory, Mapping[str, str]]
    # Typ talii -> pełny skład talii. Talie nieobecne tutaj = oficjalny skład (erraty w miejscu).
    decks: Mapping[str, tuple[str, ...]]
    # Relic id repeated for extra Shard copies (``shard`` in PAX 1.1) and UI badges per source.
    repeat_relic: str | None = None
    badges: Mapping[str, str] = field(default_factory=dict)
    # Category -> ids of errata that KEEP the official effect and add only a delta
    # (``inherit_official``; R67.8, plan chapter 9 item 4). Default: the official effect is off.
    inherit_official: Mapping[ComponentCategory, frozenset[str]] = field(
        default_factory=dict
    )

    def sources(self) -> frozenset[str]:
        """Wszystkie źródła użyte przez karty PAX (absol, black_spectrum, uncharted_space)."""
        return frozenset(src for by_id in self.cards.values() for src in by_id.values())

    @property
    def content_set(self) -> str:
        """Content-set id derived from the version (``pax-1.1``)."""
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
    inherit_official = _pax_inherit(raw.get("inherit_official"), cards)
    return PaxManifest(
        version=version,
        shard_copies=copies,
        cards=cards,
        replaces=_pax_categories(raw.get("replaces"), "replaces"),
        decks=_pax_decks(raw.get("decks")),
        repeat_relic=repeat,
        badges=dict(badges),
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


def required_entry_source(entry_id: str) -> str:
    """Like :func:`entry_source` but never ``None`` (a registration must not fall back to official).

    Raises:
        VariantConfigError: The entry is not selected by the PAX manifest.
    """
    source = entry_source(entry_id)
    if source is None:
        raise VariantConfigError(
            f"assets/config/pax.json does not select {entry_id!r}; a PAX registration needs its "
            "real source."
        )
    return source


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
) -> dict[str, str]:
    """Id wpisów-errat zestawu -> id oficjalne (z danych i z jawnych mapowań ``pax.json``)."""
    wanted = {entry_id for ids in selected.values() for entry_id in ids}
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
    """Load plan of the PAX 1.1 manifest (one content set, no module pairs)."""
    sources_by_category = {
        category: frozenset(by_id.values()) for category, by_id in manifest.cards.items()
    }
    # Reuse ``adds``/``replacements`` as "which sources may appear here"; the exact id list in
    # ``selected`` decides what actually enters the registry.
    if "relic" in manifest.decks and manifest.repeat_relic is None:
        raise VariantConfigError(
            "pax.json: a relic deck needs 'repeat_relic' for the extra Shard copies."
        )
    selected = {
        category: frozenset(by_id) for category, by_id in manifest.cards.items()
    }
    id_map = _scan_id_map(selected, manifest.replaces, data_dir)
    source_order = tuple(sorted(manifest.sources()))
    rank = {source: index for index, source in enumerate(source_order)}
    # Which source wins the overlay for each replaced component: the earlier source in
    # ``source_order`` (the same rule as ``VariantLoadPlan._rank`` / ``overlay``).
    winning: dict[str, int] = {}
    for category, by_id in manifest.cards.items():
        for entry_id, source in by_id.items():
            target = id_map.get(entry_id)
            if target is None:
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


def rule_value[T](registry: StaticDataRegistry, key: str, default: T) -> T:
    """Rule/setup parameter from the content set (``rules``) or ``default``."""
    if key not in registry.variant_rules:
        return default
    return cast("T", registry.variant_rules[key])


# --- The PAX gate for non-hook code ------------------------------------------------------------
# Hook registrations are gated by ``rules_hooks.variant_active``. Registries outside the hook
# system (leader unlocks, faction-component side tables, cooperative pulls) use the two functions
# below, so there is ONE definition of "the version in play" (R67 §67.8 point 7).


def replaced_by(registry: StaticDataRegistry, component_key: str) -> str | None:
    """Source of the module whose erratum replaced ``component_key`` in this game, or ``None``.

    The ONE lookup for "which version of the component is in play" with an explicit registry
    (``rules_hooks.replaced_by`` is the same question for the bound registry; R67 §67.8 point 7).
    """
    return registry.variant_replaced.get(component_key)


def official_active(registry: StaticDataRegistry, component_key: str) -> bool:
    """Is the OFFICIAL version of ``component_key`` (``"<category>:<id>"``) in play?

    ``False`` only when the content set replaced the component in place and the erratum is not
    marked ``inherit_official``. Every registry keyed by a component must ask this before serving
    an official registration: under a replaced card no official logic runs (R67 §67.8 point 7).
    """
    return entry_active(registry, component_key, None)


def variant_source_of(registry: StaticDataRegistry, component_key: str) -> str | None:
    """Source of the variant entry that owns this component id (a component PAX adds), or None.

    A NEW component (no official counterpart) is emitted by the overlay under its own id into
    ``registry.variant_entries``; that id exists only in the content set, so its version is the
    variant's - the gate must treat it like a replaced component (R67.8 point 7).
    """
    entry = registry.variant_entries.get(component_key)
    if entry is None:
        return None
    raw = entry.get(VARIANT_SOURCE_FIELD) or entry.get("source")
    return raw if isinstance(raw, str) else None


def entry_active(
    registry: StaticDataRegistry, component_key: str, variant: str | None
) -> bool:
    """Is a registration made for ``variant`` active for ``component_key`` in this game?

    ``variant=None`` is the official registration; a string is a fan source
    (``"black_spectrum"``). A registration is active when its version is the version the
    registry put in play. Errata marked ``inherit_official`` keep the official registration
    active next to their delta (R67 §67.8).

    This is the single gate definition: ``rules_hooks.variant_active`` and every side registry
    (leader unlocks, faction components, cooperative pulls) delegate here.
    """
    current = registry.variant_replaced.get(component_key)
    if current is None:
        own = variant_source_of(registry, component_key)
        if own is not None:
            return variant == own
    if variant == current:
        return True
    return (
        variant is None
        and current is not None
        and component_key in registry.variant_plan.inherit_official
    )


def active_entries[V](
    registry: StaticDataRegistry,
    component_key: str,
    official: V | None,
    by_variant: Mapping[tuple[str, str], V],
    entry_key: str,
) -> list[V]:
    """Registrations in play for ``component_key`` (``"<category>:<id>"``), R67 §67.8 point 7.

    ``official`` is the ``variant=None`` registration; ``by_variant`` maps
    ``(source, entry_key)`` to the variant one (``entry_key`` = the registry's own key: note
    template, relic id, effect key). A component PAX does not touch serves the official entry.
    A replaced component serves the variant entry of the source in play; when it is marked
    ``inherit_official`` the official entry comes first and the variant delta after it. A
    replaced component with no variant entry and no inheritance is inert (empty list) - no
    official logic runs under PAX text.

    One definition for every side registry; :func:`entry_active` decides each version.
    """
    current = registry.variant_replaced.get(component_key)
    if current is None:
        own = variant_source_of(registry, component_key)
        if own is None:
            return [official] if official is not None else []  # untouched component
        current = own  # a component only the content set adds has no official version
    entries: list[V] = []
    if official is not None and entry_active(registry, component_key, None):
        entries.append(official)
    variant = by_variant.get((current, entry_key))
    if variant is not None:
        entries.append(variant)
    return entries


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


def relic_copy_slots(
    registry: StaticDataRegistry, relic_deck: Iterable[str]
) -> dict[str, list[str]]:
    """Display-only ids of the physical copies of a repeated relic (PAX Shard of the Throne).

    The game deck keeps ONE id per relic (T-0121: every Shard hook reads ``shard``), so the
    Components view cannot tell the copies apart. The manifest selects one variant entry per
    copy (``absol_shardofthethrone1..3``); this returns those ids, one per deck slot, keyed by
    the repeated official id. An official deck (or a relic without copies) gives ``{}``.
    """
    plan = registry.variant_plan
    repeat = plan.repeat_relic
    if repeat is None:
        return {}
    count = sum(1 for card_id in relic_deck if card_id == repeat)
    if count == 0:
        return {}
    selected = plan.selected.get(ComponentCategory.RELIC, frozenset())
    copy_ids = sorted(entry for entry in selected if plan.id_map.get(entry) == repeat)
    slots = copy_ids[:count]
    slots.extend([repeat] * (count - len(slots)))
    return {repeat: slots}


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


def ui_payload(
    registry: StaticDataRegistry, shard_copies: int | None = None
) -> dict[str, object]:
    """Dane dla UI gry z zestawem treści: plakietki, wpisy zmienione/dodane i talie PAX.

    ``entries``: {kategoria: {id: surowy wpis}}; ``decks``: {klucz talii frontu: [id kart]}.
    Talia zachowuje powtórzone sloty (np. trzy egzemplarze Shard of the Throne w PAX), więc
    biblioteka komponentów liczy kopie; składy talii w grze buduje ``game_deck_ids``.
    ``relic_copies`` (tylko podgląd): id fizycznych kopii powtórzonej relikwii, po jednym na
    slot talii (PAX: ``absol_shardofthethrone1..N``), by widok pokazał osobne kafelki z własnym
    lore. ``shard_copies`` = liczba kopii wybrana przy tworzeniu gry (``None`` = domyślna).
    """
    entries: dict[str, dict[str, Mapping[str, object]]] = {}
    for key, entry in sorted(registry.variant_entries.items()):
        category, _, component_id = key.partition(":")
        entries.setdefault(category, {})[component_id] = entry
    decks: dict[str, list[str]] = {}
    for deck_type in registry.variant_plan.deck_cards:
        deck_key = UI_DECK_KEYS.get(deck_type)
        if deck_key is not None:
            decks[deck_key] = sorted(game_deck_ids(registry, deck_type, shard_copies))
    payload: dict[str, object] = {
        "variants": [registry.content_set] if registry.content_set != OFFICIAL else [],
        "badges": source_badges(registry),
        "entries": entries,
        "decks": decks,
    }
    copies = relic_copy_slots(registry, decks.get("relic", []))
    if copies:
        payload["relic_copies"] = copies
    return payload


# PAX per-card automation status (T-0078, R67.8). ``official`` = a card of a PAX deck kept
# from the official set (choice O); it has no ``variant_entries`` row, so only the coverage
# report uses it.
PAX_STATUS_CODED = "coded"
PAX_STATUS_PARTIAL = "partial"
PAX_STATUS_INHERITS_OFFICIAL = "inherits-official"
PAX_STATUS_TEXT_ONLY = "text-only"
PAX_STATUS_OFFICIAL = "official"


def pax_registered(registry: StaticDataRegistry, component_key: str) -> bool:
    """Does the content set register ANY logic for ``component_key`` (R67 §67.8 point 7)?

    ONE predicate for every variant-aware registry: hooks/effects/inputs/abilities and the
    ``declare_*`` declarations (``rules_hooks.variant_registered``), leader unlocks, the
    faction-component side tables, cooperative pulls, promissory-note conditions/blockers,
    relic blockers/agent/on-lost/planets, agenda riders, exploration instants, tech contexts
    and objective declarations. ``pax_component_status`` and the shared PAX test kit ask this
    instead of keeping a second list (T-0098, T-0101).

    A component the content set does not touch has no PAX registration (False). An official
    registration never counts: only an entry of the replacement source (replaced or own id)
    does.
    """
    from src.core import (
        agenda_riders,
        cooperative,
        exploration,
        faction_components,
        leaders,
        objective_progress,
        promissory_play,
        relic_actions,
        relic_planets,
        relics,
        rules_hooks,
        tech_effects,
    )

    rules_hooks.ensure_loaded()
    source = registry.variant_replaced.get(component_key)
    if source is None:
        entry = registry.variant_entries.get(component_key)
        if entry is None:
            return False
        raw = entry.get(VARIANT_SOURCE_FIELD) or entry.get("source")
        if not isinstance(raw, str):
            return False
        source = raw
    if rules_hooks.variant_registered(component_key, source):
        return True
    if objective_progress.variant_objective_registered(component_key, source):
        return True
    category, _, component_id = component_key.partition(":")
    if category == "leaders" and (source, component_id) in leaders._VARIANT_UNLOCKS:  # noqa: SLF001
        return True
    if any(
        (source, component_key) in table
        for table in (
            faction_components._VARIANT_BLOCKERS,  # noqa: SLF001
            faction_components._VARIANT_WINDOW_USES,  # noqa: SLF001
            faction_components._VARIANT_STANDING_WINDOWS,  # noqa: SLF001
            faction_components._VARIANT_HOLD_RESPONSES,  # noqa: SLF001
            faction_components._VARIANT_DEFERRED_COST,  # noqa: SLF001
            faction_components._VARIANT_RESERVE_UNITS,  # noqa: SLF001
        )
    ):
        return True
    if (source, component_key) in cooperative._VARIANT_PULL_HOOKS:  # noqa: SLF001
        return True
    if (source, component_key) in cooperative._VARIANT_PULL_COMPONENTS:  # noqa: SLF001
        return True
    if category == "promissory_notes" and (
        (source, component_id) in promissory_play._VARIANT_CONDITIONS  # noqa: SLF001
        or (source, component_id) in promissory_play._VARIANT_ACTION_BLOCKERS  # noqa: SLF001
    ):
        return True
    if category == "relics" and (
        (source, component_id) in relic_actions._VARIANT_BLOCKERS  # noqa: SLF001
        or (source, component_id) in relic_actions._VARIANT_AGENT_RELICS  # noqa: SLF001
        or (source, component_id) in relic_planets._VARIANT_VALUES  # noqa: SLF001
        or (source, component_id) in relics._VARIANT_ON_LOST  # noqa: SLF001
    ):
        return True
    if (source, component_key) in agenda_riders._VARIANT_CARDS:  # noqa: SLF001
        return True
    if (source, component_key) in agenda_riders._VARIANT_SETTLERS:  # noqa: SLF001
        return True
    if category == "technologies" and (
        (source, component_id) in tech_effects._VARIANT_CONTEXTS  # noqa: SLF001
    ):
        return True
    if category == "explores":
        card = registry.catalog.get(ComponentCategory.EXPLORATION, component_id)
        if isinstance(card, ExplorationDef):
            name = (card.name or "").lower()
            if name and (
                (source, name) in exploration._VARIANT_INSTANT  # noqa: SLF001
                or exploration.variant_attach_registered(source, name)
            ):
                return True
    return False


def pax_component_status(registry: StaticDataRegistry, component_key: str) -> str:
    """Automation status of one PAX component (``"<category>:<id>"``), R67.8.

    ``coded`` = a PAX registration exists for the version in play (:func:`pax_registered`:
    hook/effect/inputs/ability, a variant declaration, a side-registry registration, an
    objective declaration); ``partial`` = a PAX registration exists but the card declared some
    clause not automated (``rules_hooks.declare_partial``); for an erratum the registration is
    the delta that runs after the official effect only when ``inherit_official`` is set;
    ``inherits-official`` = the flag is set but no delta exists yet (the guard in
    ``tests/test_pax_errata_inherit.py`` forbids shipping that); ``text-only`` = nothing coded.
    An OFFICIAL hook, effect, declaration or side registry never makes a replaced component
    coded (R67 §67.8 point 7, the interim state).

    The variant lookup reads the hooks registry bound by the game (``rules_hooks.bind_registry``
    via ``rules_hooks.variant_registered``).
    """
    from src.core import rules_hooks

    rules_hooks.ensure_loaded()
    source = registry.variant_replaced.get(component_key) or variant_source_of(
        registry, component_key
    )
    if source is not None and rules_hooks.is_partial(component_key, source):
        # Some clauses are automated, some are not: never call it done (T-0110 follow-up).
        return PAX_STATUS_PARTIAL
    inherited = component_key in registry.variant_plan.inherit_official
    if pax_registered(registry, component_key):
        return PAX_STATUS_CODED
    if inherited:
        return PAX_STATUS_INHERITS_OFFICIAL
    return PAX_STATUS_TEXT_ONLY
