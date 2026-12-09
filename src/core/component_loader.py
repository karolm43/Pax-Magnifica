"""Loader komponentów TI4: iteracja wpisów, filtr źródeł, kolizje ``id``, walidacja modeli.

Moduł nie zawiera danych ani reguł gry. Logika wyboru wpisów (``select_entries``)
jest CZYSTA (bez plików i modeli), więc daje się testować samymi słownikami.
Plik wejściowy ma kształt listy obiektów albo pojedynczego obiektu.

Reguły wyboru (design D9, RULES.md 14):
- wpis wykluczony przez użytkownika (``assets/excluded_components.json``, T-0260) → pominięty;
- wpis bez ``source`` (albo ze ``source`` nie będącym napisem) → ``sourceless``;
- ``source`` spoza aktywnych → licznik ``skipped`` i indeks ``skipped_index``;
- canonical ``source`` inside a fan set's own file (``theodisi.json`` carrying a ``codex1``
  card) is a homebrew leak: skipped under the file's name (RULES.md 37.3);
- aktywny wpis bez poprawnego ``id`` → ``invalid_id``;
- kolizja ``id`` → wygrywa niższy ``source_rank``; remis rangi rozstrzyga
  wcześniejszy ``(file, index)``, więc wynik nie zależy od kolejności wejścia.

Wykluczenia (``Exclusion``) są JEDNĄ listą dla obu zestawów treści i JEDNYM predykatem
(``excluded_entry``) wołanym przez oba loadery: ``select_entries`` (kategorie katalogu)
i ``StaticDataRegistry._collect`` (kategorie rejestru). Gra nie zna żadnego id osobno.
"""

from __future__ import annotations

import json
from collections.abc import Collection, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

from pydantic import ValidationError

from src import config
from src.core.components import (
    CATEGORY_SPECS,
    CategorySpec,
    ComponentBase,
    ComponentCategory,
    build_component,
)
from src.core.sources import SOURCE_PRIORITY, known_source_ids, source_rank
from src.core.variants import VariantLoadPlan

RawEntry = dict[str, object]

# ``id`` wpisu wykluczenia, który wyłącza CAŁĄ kategorię (galaktyczne wydarzenia).
EXCLUDED_ALL = "*"


@dataclass(frozen=True)
class Exclusion:
    """Jeden komponent (albo cała kategoria) wyłączony z gry przez użytkownika.

    Źródło: ``assets/excluded_components.json`` (T-0260, decyzja użytkownika 2026-12-09).
    ``reason`` jest obowiązkowe: lista ma tłumaczyć, dlaczego komponent nie wchodzi.
    """

    category: ComponentCategory
    id: str
    reason: str


def parse_exclusions(raw: object) -> tuple[Exclusion, ...]:
    """Czysty parser pliku wykluczeń (lista ``{category, id, reason}``).

    Raises:
        ValueError: Zły kształt wpisu, nieznana kategoria, brak ``reason`` albo duplikat.
    """
    if not isinstance(raw, list):
        raise ValueError("excluded_components.json must contain a list of entries.")
    result: list[Exclusion] = []
    seen: set[tuple[ComponentCategory, str]] = set()
    for entry in raw:
        if not isinstance(entry, dict):
            raise ValueError("excluded_components.json: every entry must be an object.")
        category_name = entry.get("category")
        component_id = entry.get("id")
        reason = entry.get("reason")
        if not isinstance(category_name, str) or not category_name:
            raise ValueError(
                "excluded_components.json: every entry needs a non-empty 'category'."
            )
        try:
            category = ComponentCategory(category_name)
        except ValueError:
            raise ValueError(
                f"excluded_components.json: unknown category {category_name!r}."
            ) from None
        if not isinstance(component_id, str) or not component_id:
            raise ValueError(
                f"excluded_components.json: {category.value} needs a non-empty 'id' "
                f"('{EXCLUDED_ALL}' excludes the whole category)."
            )
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError(
                f"excluded_components.json: {category.value}:{component_id} needs a reason."
            )
        if (category, component_id) in seen:
            raise ValueError(
                f"excluded_components.json: duplicate exclusion for "
                f"{category.value}:{component_id}."
            )
        seen.add((category, component_id))
        result.append(Exclusion(category, component_id, reason))
    return tuple(result)


@cache
def load_exclusions(
    path: Path | None = None,
) -> tuple[Exclusion, ...]:
    """Lista wykluczeń z ``assets/excluded_components.json`` (jeden odczyt na rejestr).

    Cached per path: the file is static data, a change needs a server restart like any asset.

    Raises:
        FileNotFoundError: Gdy pliku brakuje — lista jest decyzją projektową, nie opcją.
        ValueError: Zły kształt pliku (patrz :func:`parse_exclusions`).
    """
    target = config.EXCLUDED_COMPONENTS_PATH if path is None else path
    return parse_exclusions(json.loads(target.read_text(encoding="utf-8")))


def excluded_entry(
    category: ComponentCategory | None,
    entry: Mapping[str, object],
    exclusions: Collection[Exclusion],
) -> bool:
    """Czy surowy wpis jest wykluczony (po ``id``/``alias`` albo cała jego kategoria)?

    JEDYNY predykat wykluczeń: wołają go oba loadery, więc gra nigdy nie porównuje id
    komponentów sama. ``category is None`` (np. systemy) nic nie wyklucza.
    """
    if category is None or not exclusions:
        return False
    component_id = entry.get("id")
    if not isinstance(component_id, str) or not component_id:
        alias = entry.get("alias")
        component_id = alias if isinstance(alias, str) else ""
    return category_excluded(category, exclusions) or any(
        exclusion.category == category and exclusion.id == component_id
        for exclusion in exclusions
    )


def category_excluded(
    category: ComponentCategory, exclusions: Collection[Exclusion]
) -> bool:
    """Czy CAŁA kategoria jest wykluczona (wpis ``"*"``)? Wtedy gra nie ładuje z niej nic."""
    return any(
        exclusion.category == category and exclusion.id == EXCLUDED_ALL
        for exclusion in exclusions
    )


def excluded_key(key: str, exclusions: Collection[Exclusion]) -> bool:
    """Czy klucz komponentu ``"<kategoria>:<id>"`` (jak w ``covered_components``) jest wykluczony?

    Klucz bez znanej kategorii (``unlocks:<lider>``) nie jest wykluczeniem komponentu.
    """
    category_name, _, component_id = key.partition(":")
    try:
        category = ComponentCategory(category_name)
    except ValueError:
        return False
    return category_excluded(category, exclusions) or any(
        exclusion.category == category and exclusion.id == component_id
        for exclusion in exclusions
    )


@dataclass(frozen=True)
class EntryOrigin:
    """Skąd pochodzi wpis: plik i numer wpisu w pliku (od 0)."""

    file: Path
    index: int


@dataclass(frozen=True)
class SourcelessEntry:
    """Wpis bez poprawnego pola ``source`` (pominięty)."""

    origin: EntryOrigin
    entry_id: object


@dataclass(frozen=True)
class InvalidIdEntry:
    """Aktywny wpis bez poprawnego identyfikatora (pominięty)."""

    origin: EntryOrigin
    source: str


@dataclass(frozen=True)
class IdConflict:
    """Kolizja ``id`` między aktywnymi wpisami: zwycięzca i przegrani."""

    entry_id: str
    winner: tuple[str, EntryOrigin]  # (source, origin)
    losers: tuple[tuple[str, EntryOrigin], ...]


@dataclass(frozen=True)
class Candidate:
    """Wpis wybrany do załadowania wraz z pochodzeniem."""

    origin: EntryOrigin
    source: str
    entry: RawEntry


@dataclass
class SelectionResult:
    """Wynik czystego wyboru wpisów dla jednej kategorii."""

    selected: dict[str, Candidate] = field(default_factory=dict)
    skipped: dict[str, int] = field(default_factory=dict)  # źródło -> liczba
    skipped_index: dict[str, str] = field(default_factory=dict)  # id -> źródło
    sourceless: list[SourcelessEntry] = field(default_factory=list)
    invalid_id: list[InvalidIdEntry] = field(default_factory=list)
    conflicts: list[IdConflict] = field(default_factory=list)
    # Id wpisów wykluczonych przez użytkownika (T-0260); licznik, nie źródło.
    excluded: list[str] = field(default_factory=list)


@dataclass
class LoadReport:
    """Raport ładowania wszystkich kategorii (liczby po deduplikacji)."""

    loaded: dict[ComponentCategory, dict[str, int]] = field(default_factory=dict)
    skipped: dict[ComponentCategory, dict[str, int]] = field(default_factory=dict)
    # kategoria -> id pominiętego (niekanonicznego) wpisu -> jego źródło.
    skipped_index: dict[ComponentCategory, dict[str, str]] = field(default_factory=dict)
    sourceless: dict[ComponentCategory, list[SourcelessEntry]] = field(default_factory=dict)
    invalid_id: dict[ComponentCategory, list[InvalidIdEntry]] = field(default_factory=dict)
    conflicts: dict[ComponentCategory, list[IdConflict]] = field(default_factory=dict)
    # Kategoria -> id wpisów wykluczonych przez użytkownika (``excluded_components.json``).
    excluded: dict[ComponentCategory, list[str]] = field(default_factory=dict)
    # Erraty modułów wariantów nałożone w miejscu: "<kategoria>:<id oficjalne>" -> źródło.
    variant_replaced: dict[str, str] = field(default_factory=dict)
    # Surowe wpisy zmienione/dodane przez moduły: "<kategoria>:<id>" -> wpis (teksty dla UI).
    variant_entries: dict[str, Mapping[str, object]] = field(default_factory=dict)


class DataValidationError(ValueError):
    """Wpis aktywnego źródła nie spełnia modelu kategorii."""

    def __init__(
        self, category: ComponentCategory, file: Path, entry_id: str, detail: str
    ) -> None:
        self.category = category
        self.file = file
        self.entry_id = entry_id
        super().__init__(
            f"Invalid component entry: category={category.value}, "
            f"file={file}, id={entry_id}: {detail}"
        )


def _read_entries(path: Path) -> list[RawEntry]:
    """Czyta plik JSON jako listę wpisów (lista obiektów albo pojedynczy obiekt)."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return [entry for entry in raw if isinstance(entry, dict)]
    if isinstance(raw, dict):
        return [raw]
    return []


def iter_entries_with_origin(directory: Path) -> Iterator[tuple[EntryOrigin, RawEntry]]:
    """Iteruje wpisy wszystkich ``*.json`` katalogu (alfabetycznie) z ich pochodzeniem."""
    for path in sorted(directory.glob("*.json")):
        for index, entry in enumerate(_read_entries(path)):
            yield EntryOrigin(path, index), entry


def _sort_key(candidate: Candidate) -> tuple[int, str, int]:
    return (
        source_rank(candidate.source),
        str(candidate.origin.file),
        candidate.origin.index,
    )


def select_entries(
    entries: Iterable[tuple[EntryOrigin, Mapping[str, object]]],
    enabled: Collection[str],
    id_field: str,
    fan_sources: Collection[str] = (),
    *,
    category: ComponentCategory | None = None,
    exclusions: Collection[Exclusion] = (),
) -> SelectionResult:
    """Czysty wybór wpisów: wykluczenia, filtr po ``source`` i kolizje ``id``."""
    result = SelectionResult()
    groups: dict[str, list[Candidate]] = {}
    for origin, entry in entries:
        if excluded_entry(category, entry, exclusions):
            dropped = entry.get(id_field)
            if isinstance(dropped, str) and dropped:
                result.excluded.append(dropped)
            continue
        source = entry.get("source")
        entry_id = entry.get(id_field)
        if not isinstance(source, str):
            result.sourceless.append(SourcelessEntry(origin, entry_id))
            continue
        stem = origin.file.stem
        if source in SOURCE_PRIORITY and stem in fan_sources and stem not in enabled:
            result.skipped[stem] = result.skipped.get(stem, 0) + 1
            continue
        if source not in enabled:
            result.skipped[source] = result.skipped.get(source, 0) + 1
            if isinstance(entry_id, str) and entry_id:
                known = result.skipped_index.get(entry_id)
                if known is None or source_rank(source) < source_rank(known) or (
                    source_rank(source) == source_rank(known) and source < known
                ):
                    result.skipped_index[entry_id] = source
            continue
        if not isinstance(entry_id, str) or not entry_id:
            result.invalid_id.append(InvalidIdEntry(origin, source))
            continue
        groups.setdefault(entry_id, []).append(Candidate(origin, source, dict(entry)))

    for entry_id, candidates in groups.items():
        ordered = sorted(candidates, key=_sort_key)
        result.selected[entry_id] = ordered[0]
        if len(ordered) > 1:
            result.conflicts.append(
                IdConflict(
                    entry_id,
                    (ordered[0].source, ordered[0].origin),
                    tuple((c.source, c.origin) for c in ordered[1:]),
                )
            )
    result.conflicts.sort(key=lambda conflict: conflict.entry_id)
    return result


def load_components(
    enabled: Collection[str],
    specs: Mapping[ComponentCategory, CategorySpec] | None = None,
    *,
    variant_plan: VariantLoadPlan | None = None,
    exclusions: Collection[Exclusion] = (),
) -> tuple[dict[ComponentCategory, dict[str, ComponentBase]], LoadReport]:
    """Wczytuje komponenty wszystkich kategorii z ``CATEGORY_SPECS``.

    Args:
        enabled: Aktywne źródła (pole ``source`` wpisów).
        specs: Opcjonalna tabela kategorii (domyślnie ``CATEGORY_SPECS``).
        variant_plan: Co dociągnąć ze źródeł modułów wariantów (``core/variants``) spoza
            ``enabled``; reszta danych tych źródeł pozostaje nieaktywna. Domyślnie nic.
        exclusions: Komponenty wyłączone z gry (``assets/excluded_components.json``);
            pomijane w każdej kategorii na każdym zestawie treści.

    Raises:
        DataValidationError: Gdy wybrany wpis nie przechodzi walidacji modelu.
    """
    active_specs = CATEGORY_SPECS if specs is None else specs
    tables: dict[ComponentCategory, dict[str, ComponentBase]] = {}
    report = LoadReport()
    fan_sources = known_source_ids() - set(SOURCE_PRIORITY)
    for category, spec in active_specs.items():
        category_enabled: Collection[str] = enabled
        entries: Iterable[tuple[EntryOrigin, Mapping[str, object]]] = (
            iter_entries_with_origin(spec.directory) if spec.directory.is_dir() else ()
        )
        if variant_plan is not None and variant_plan.sources_for(category):
            # Moduły wariantów (core/variants): erraty nadpisują wpisy oficjalne w miejscu,
            # nowe komponenty i całe talie wchodzą pod własnymi id.
            category_enabled = {*enabled, *variant_plan.own_sources_for(category)}
            entries = variant_plan.overlay(
                category, entries, enabled, report.variant_replaced, report.variant_entries
            )
        selection = select_entries(
            entries,
            category_enabled,
            spec.id_field,
            fan_sources,
            category=category,
            exclusions=exclusions,
        )
        table: dict[str, ComponentBase] = {}
        per_source: dict[str, int] = {}
        for entry_id in sorted(selection.selected):
            candidate = selection.selected[entry_id]
            try:
                table[entry_id] = build_component(candidate.entry, spec)
            except ValidationError as exc:
                raise DataValidationError(
                    category, candidate.origin.file, entry_id, str(exc)
                ) from exc
            per_source[candidate.source] = per_source.get(candidate.source, 0) + 1
        tables[category] = table
        report.loaded[category] = per_source
        report.skipped[category] = selection.skipped
        report.skipped_index[category] = selection.skipped_index
        report.sourceless[category] = selection.sourceless
        report.invalid_id[category] = selection.invalid_id
        report.conflicts[category] = selection.conflicts
        report.excluded[category] = selection.excluded
    return tables, report
