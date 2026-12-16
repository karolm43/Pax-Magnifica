"""Czyste modele i stałe treści reguł TI4 dla przeglądarki Zasad (Rules_Browser).

Warstwa ``core`` zgodna ze złotą zasadą architektury (ARCHITEKTURA_KODU.md §1):
całe parsowanie, grupowanie i mapowanie linków zrzutu ``docs/rules_tirules/`` to
CZYSTE funkcje bez importów FastAPI/HTTP. Ten moduł definiuje modele danych
(frozen dataclassy), stałe modułu oraz czyste funkcje: skanowanie i parsowanie
tematów (``list_topic_slugs``/``parse_title``/``group_of``), mapowanie linków
(``map_link``/``is_dane_ruling``), budowę indeksu i odczyt treści tematu
(``load_index``/``load_topic``) oraz filtrowanie i wyznaczanie aktywnej pozycji
(``filter_entries``/``active_slugs``).

Modele są niemutowalne (``frozen=True``), bo treść reguł jest tylko do odczytu i
nie dotyka ``GameState`` — router API wyłącznie ją serwuje, nie commituje stanu.

PAX games additionally overlay our own rulings (``docs/rules_pax/``, same slug as the
dump file) through ``load_topic(..., pax_dir=...)`` / ``load_index(..., pax_dir=...)``:
a ``##`` heading present in the PAX file replaces that official section, PAX-only
headings are appended, and the class tags / ``src:`` lines / ``[C?]`` points / working
notes never reach a player. An official game passes no ``pax_dir`` and reads the dump
untouched.
"""

from __future__ import annotations

import re
from collections.abc import Container, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

#: Mapowanie prefiksu pliku na klucz grupy indeksu (Req 2.2). Kolejność grup
#: w indeksie wynika z ``RULE_PREFIXES`` (Reguły → Frakcje → Komponenty).
_PREFIX_TO_GROUP: dict[str, str] = {
    "R_": "rules",
    "F_": "factions",
    "C_": "components",
}

#: Dopasowanie nagłówka poziomu 1 (jedno ``#`` + co najmniej jedna spacja/tab,
#: dalej tekst tytułu w grupie 1). Flaga ``MULTILINE`` pozwala wyłapać nagłówek
#: nie na pierwszej linii pliku; wymóg braku kolejnego ``#`` bezpośrednio po
#: pierwszym (``[ \t]``) odrzuca ``##``..``######`` (tylko poziom ``# ``).
_H1_RE: re.Pattern[str] = re.compile(r"^#[ \t]+(.+?)[ \t]*$", re.MULTILINE)

# --- Stałe modułu -------------------------------------------------------

#: Prefiksy plików tematów w kolejności grup: Reguły, Frakcje, Komponenty.
#: ``R_`` → reguły, ``F_`` → noty frakcji, ``C_`` → noty komponentów (Req 2.2).
RULE_PREFIXES: tuple[str, ...] = ("R_", "F_", "C_")

#: Dopasowanie URL tirules2.com (z opcjonalnym ``www.`` i trailing slash) do slug
#: tematu. Grupa 1 to Topic_Slug, np. ``R_movement`` (Req 4.1). Klasa znaków slug
#: ograniczona do ``[A-Za-z0-9_]`` — bez separatorów ścieżki, więc odwzorowanie
#: nie wpuszcza prób path-traversal.
TIRULES_URL_RE: re.Pattern[str] = re.compile(
    r"^https?://(?:www\.)?tirules2\.com/([A-Za-z0-9_]+)/?$"
)

#: Marker pozycji noty będącej rulingiem Dane Beltramiego w zrzucie (Req 7.4).
DANE_MARKER: str = "_[Dane ruling]_"

# --- PAX 1.0 rulings overlay (``docs/rules_pax/``) ----------------------
#
# PAX games read their own rulings (``docs/rules_pax/``, same file names as the dump);
# an official game never touches these files. Each PAX point carries internal metadata
# that players must not see: a class tag (``[A]``/``[B]``/``[C]``/``[U]``, ``[C?]`` = not
# in force) and a ``src:`` line. ``[C?]`` points, ``## Open questions`` and
# ``## Implementation gaps`` are working notes and are dropped entirely.

#: ``##`` heading of a topic file (level 2 only).
_H2_RE: re.Pattern[str] = re.compile(r"^##[ \t]+(.+?)[ \t]*$")

#: Start of a Markdown list item, with its leading whitespace (group 1).
_LIST_ITEM_RE: re.Pattern[str] = re.compile(r"^([ \t]*[-*+][ \t]+)")

#: Class tag opening a PAX point — stripped, the point itself stays.
_POINT_TAG_RE: re.Pattern[str] = re.compile(r"^([ \t]*[-*+][ \t]+)\[(?:A|B|C|C\?|U)\][ \t]+")

#: A tagged PAX point: class tag (group 1) and its text (group 2).
_POINT_RE: re.Pattern[str] = re.compile(
    r"^[ \t]*[-*+][ \t]+\[(A|B|C|C\?|U)\][ \t]+(.*)$"
)

#: The carry-over point: a PAX card keeps the official rulings, so the section says so
#: instead of restating them (``## Book of Latvinia``). Such a point is dropped; when it
#: was the section's only in-force point the official section is shown unchanged and
#: unmarked (user decision 2026-12-07). In a mixed section the official body comes first,
#: then the PAX points (reviewer decision 2026-12-07).
PAX_CARRY_OVER_RE: re.Pattern[str] = re.compile(
    r"^All official rulings apply unchanged\b"
)

#: A PAX point that is not in force yet (``[C?]``) — dropped with its continuation lines.
_NOT_IN_FORCE_RE: re.Pattern[str] = re.compile(r"^[ \t]*[-*+][ \t]+\[C\?\][ \t]")

#: A PAX ``src:`` line (internal citation) — dropped.
_SRC_LINE_RE: re.Pattern[str] = re.compile(r"^[ \t]*src[ \t]*:")

#: A paragraph of internal notes in the PAX files — ``Serves: <component>``,
#: ``Official rulings dropped: <why>``, ``Reasoning: <why>`` — dropped with its wrapped
#: continuation lines.
_PAX_METADATA_RE: re.Pattern[str] = re.compile(
    r"^[ \t]*(?:Serves[ \t]*:|Official rulings dropped[ \t]*:|Reasoning[ \t]*:)"
)

#: The reasoning tail of a PAX point (``… Reasoning: <why>``) — internal, never shown.
_PAX_REASONING_RE: re.Pattern[str] = re.compile(r"\s+Reasoning[ \t]*:.*$")

#: A ticket id quoted in PAX text (``T-0185``) — internal, never shown.
_TICKET_ID_RE: re.Pattern[str] = re.compile(r"\s*\bT-\d{4}\b")

#: A ``card <category>/<id>`` reference inside a ``src:`` line.
_SRC_CARD_RE: re.Pattern[str] = re.compile(r"\bcard[ \t]+([a-z_]+)/([A-Za-z0-9_]+)")

#: Typographic dashes and quotes normalised away when headings are matched — the dump
#: writes ``Nano–Forge``/``The Prophet’s Tears`` where the PAX files write ASCII.
_DASH_RE: re.Pattern[str] = re.compile("[\u2010\u2011\u2012\u2013\u2014\u2212]")
_QUOTE_RE: re.Pattern[str] = re.compile("[\u2018\u2019\u02bc]")

#: PAX sections that are our working notes, never shown to players.
_PAX_DROPPED_SECTIONS: frozenset[str] = frozenset(
    {"open questions", "implementation gaps"}
)

#: Prefix of the PAX title line (``# PAX 1.0 Leaders`` / ``# PAX 1.1 Leaders``). It is
#: metadata, not part of the readable title: the index shows ``Leaders`` among the component
#: topics, with the PAX seal.
_PAX_TITLE_PREFIX_RE: re.Pattern[str] = re.compile(r"^PAX[ \t]+\d+\.\d+[ \t]+")


# --- Modele danych (frozen dataclassy, bez zależności HTTP) -------------


@dataclass(frozen=True)
class TopicIndexEntry:
    """Pojedyncza pozycja indeksu tematów (Topic_Index).

    Attributes:
        slug: Topic_Slug — nazwa pliku bez ``.md`` (np. ``R_movement``).
        title: Tytuł z pierwszego nagłówka ``# `` albo slug jako fallback
            (Req 2.4/2.5).
        group: Klucz grupy: ``"rules"`` | ``"factions"`` | ``"components"``.
        pax_only: ``True`` for a topic that exists only in the PAX corpus (a PAX game
            shows it in its normal group, marked with the PAX seal).
    """

    slug: str
    title: str
    group: str
    pax_only: bool = False


@dataclass(frozen=True)
class TopicGroup:
    """Grupa tematów w indeksie (Reguły / Frakcje / Komponenty).

    Attributes:
        group: Klucz grupy (``"rules"`` | ``"factions"`` | ``"components"``).
        label: Etykieta po polsku: ``"Reguły"`` | ``"Frakcje"`` | ``"Komponenty"``.
        entries: Krotka pozycji należących do grupy (niemutowalna).
    """

    group: str
    label: str
    entries: tuple[TopicIndexEntry, ...]


@dataclass(frozen=True)
class PaxHeadingMark:
    """A topic heading whose rulings come from the PAX corpus (PAX game only).

    Attributes:
        heading: The heading text exactly as it appears in the merged ``markdown``
            (``## <heading>``), so the client can mark that heading.
        category: Component category of the section's first ``card`` source
            (``relics``, ``units``, …), or ``None`` when the section cites no card
            (a general or a mechanic section).
        component_id: Component id (front ``alias``) of that same source, or
            ``None`` when the section cites no card.
    """

    heading: str
    category: str | None = None
    component_id: str | None = None


@dataclass(frozen=True)
class TopicContent:
    """Treść pojedynczego tematu gotowa do renderowania na froncie.

    Attributes:
        slug: Topic_Slug (nazwa pliku bez ``.md``).
        title: Tytuł z pierwszego nagłówka ``# `` albo slug jako fallback.
        group: Klucz grupy (``"rules"`` | ``"factions"`` | ``"components"``).
        markdown: Surowa treść pliku ``.md`` do renderowania po stronie klienta.
        is_empty_note: ``True`` dla tematu F/C bez not poza nagłówkiem i blockquote
            źródła (Req 7.3); zawsze ``False`` dla grupy Reguły.
        pax_headings: Headings whose body comes from ``docs/rules_pax/`` (empty for an
            official topic, so an official page is byte-for-byte the dump file).
    """

    slug: str
    title: str
    group: str
    markdown: str
    is_empty_note: bool
    pax_headings: tuple[PaxHeadingMark, ...] = ()


@dataclass(frozen=True)
class LinkTarget:
    """Wynik Link_Mapper — cel hiperłącza z treści tematu.

    Rozróżnia odnośnik wewnętrzny (Internal_Link, nawigacja po lokalnych tematach)
    od zewnętrznego (External_Link, adres spoza lokalnego zrzutu). Dokładnie jedno
    z pól (``slug`` dla internal, ``url`` dla external) jest ustawione zależnie od
    ``kind`` — konstruuj przez fabryki ``internal`` / ``external``.

    Attributes:
        kind: ``"internal"`` albo ``"external"``.
        slug: Topic_Slug dla odnośnika wewnętrznego (``None`` dla zewnętrznego).
        url: Oryginalny URL dla odnośnika zewnętrznego (``None`` dla wewnętrznego).
    """

    kind: Literal["internal", "external"]
    slug: str | None = None
    url: str | None = None

    @classmethod
    def internal(cls, slug: str) -> LinkTarget:
        """Tworzy Internal_Link wskazujący lokalny temat o danym slug."""
        return cls(kind="internal", slug=slug, url=None)

    @classmethod
    def external(cls, url: str) -> LinkTarget:
        """Tworzy External_Link zachowujący oryginalny URL."""
        return cls(kind="external", slug=None, url=url)


# --- Czyste funkcje: skanowanie i parsowanie tematów -------------------


def list_topic_slugs(rules_dir: Path) -> list[str]:
    """Zwraca slugi wszystkich plików tematów, posortowane deterministycznie.

    Skanuje katalog ``rules_dir`` w poszukiwaniu plików ``.md`` o prefiksach
    ``R_``/``F_``/``C_`` (patrz ``RULE_PREFIXES``) i zwraca ich slugi — nazwy bez
    rozszerzenia ``.md`` (np. ``R_movement``). Pliki pomocnicze zrzutu
    (``INDEX.md``, ``SOURCE.md``) nie mają tych prefiksów, więc są pomijane.

    Funkcja jest czysta: jedynym efektem ubocznym jest odczyt listy plików z
    przekazanego katalogu; nie czyta stanu globalnego ani nie importuje HTTP.

    Args:
        rules_dir: Katalog zrzutu reguł (``config.RULES_DIR``).

    Returns:
        Posortowana alfabetycznie (deterministycznie) lista slugów tematów.
        Pusta lista, gdy katalog nie istnieje lub nie zawiera plików tematów.
    """
    if not rules_dir.is_dir():
        return []
    slugs = [
        path.stem
        for path in rules_dir.glob("*.md")
        if path.name.startswith(RULE_PREFIXES)
    ]
    return sorted(slugs)


def parse_title(markdown: str, slug: str) -> str:
    """Wyznacza tytuł tematu z treści Markdown albo z fallbackiem na slug.

    Tytuł to tekst pierwszego nagłówka poziomu ``# `` (jedno ``#`` + spacja).
    Gdy treść nie zawiera takiego nagłówka, tytułem jest sam ``slug``
    (Req 2.4/2.5, 3.3).

    Args:
        markdown: Surowa treść pliku tematu.
        slug: Topic_Slug tematu — fallback przy braku nagłówka ``# ``.

    Returns:
        Tekst pierwszego nagłówka ``# `` (przycięty z białych znaków) albo slug.
    """
    match = _H1_RE.search(markdown)
    if match is None:
        return slug
    return match.group(1).strip()


def group_of(slug: str) -> str:
    """Mapuje prefiks slug na klucz grupy indeksu.

    ``R_`` → ``"rules"``, ``F_`` → ``"factions"``, ``C_`` → ``"components"``
    (Req 2.2).

    Args:
        slug: Topic_Slug tematu (np. ``R_movement``, ``F_arborec``).

    Returns:
        Klucz grupy: ``"rules"`` | ``"factions"`` | ``"components"``.

    Raises:
        ValueError: Gdy slug nie zaczyna się od żadnego ze znanych prefiksów
            ``RULE_PREFIXES`` — sygnał, że temat nie należy do zrzutu reguł.
    """
    for prefix, group in _PREFIX_TO_GROUP.items():
        if slug.startswith(prefix):
            return group
    raise ValueError(f"Slug outside the rules dump (unknown prefix): {slug!r}")


# --- Czyste funkcje: mapowanie linków i klasyfikacja rulingu Dane -------


def map_link(url: str, known_slugs: Container[str]) -> LinkTarget:
    """Odwzorowuje URL z treści tematu na cel nawigacji (Link_Mapper).

    URL postaci ``https://www.tirules2.com/<slug>`` (z opcjonalnym ``www.`` i
    opcjonalnym trailing slash — oba obsługuje ``TIRULES_URL_RE``) jest mapowany na
    Internal_Link wskazujący lokalny temat WTEDY i TYLKO WTEDY, gdy wydobyty slug
    należy do ``known_slugs`` (Req 4.1). W każdym innym przypadku — URL spoza
    tirules2.com albo tirules2.com ze slug nieznanym lokalnie — zwracany jest
    External_Link zachowujący oryginalny ``url`` bez zmian (Req 4.3).

    Funkcja jest czysta: nie czyta dysku ani stanu globalnego; zbiór znanych slugów
    przekazywany jest jawnie jako ``known_slugs`` (np. z ``list_topic_slugs``).

    Args:
        url: Oryginalny URL hiperłącza z treści tematu.
        known_slugs: Kontener znanych lokalnych slugów (sprawdzenie przez ``in``);
            typowo zbiór zwrócony przez ``list_topic_slugs``.

    Returns:
        ``LinkTarget.internal(slug)`` gdy URL pasuje do tirules2.com, a slug jest
        znany lokalnie; w przeciwnym razie ``LinkTarget.external(url)`` z oryginalnym
        adresem.
    """
    match = TIRULES_URL_RE.match(url)
    if match is not None:
        slug = match.group(1)
        if slug in known_slugs:
            return LinkTarget.internal(slug)
    return LinkTarget.external(url)


def is_dane_ruling(line: str) -> bool:
    """Rozstrzyga, czy pozycja noty jest rulingiem Dane Beltramiego (Req 7.4).

    Zwraca prawdę wtedy i tylko wtedy, gdy ``line`` zawiera marker ``DANE_MARKER``
    (``_[Dane ruling]_``) jako podciąg — zgodnie ze sposobem oznaczania rulingów Dane
    w zrzucie ``docs/rules_tirules/``. Marker bywa dodany na końcu pozycji listy, więc
    sprawdzamy przynależność podciągu, nie równość.

    Args:
        line: Pojedyncza pozycja noty (linia Markdown) do sklasyfikowania.

    Returns:
        ``True`` gdy pozycja zawiera ``DANE_MARKER``, inaczej ``False``.
    """
    return DANE_MARKER in line


# --- Czyste funkcje: filtrowanie indeksu i wyznaczanie aktywnej pozycji -

# Uwaga: poniższe funkcje są WZORCEM REFERENCYJNYM dla frontendowych
# odpowiedników (`useRulesSearch` — filtrowanie; oznaczanie aktywnego tematu w
# `TopicIndexPanel`). Trzymanie reguły w czystej funkcji rdzenia gwarantuje jedno
# źródło prawdy spójne między backendem a frontem (Req 5.2/5.4/5.6, 9.4).


def filter_entries(
    entries: Sequence[TopicIndexEntry], query: str
) -> list[TopicIndexEntry]:
    """Filtruje pozycje indeksu po podciągu w tytule lub slug (bez wielkości liter).

    Zapytanie jest najpierw przycinane z wiodących i końcowych białych znaków, a
    następnie sprowadzane do małych liter. Pozycja pasuje wtedy i tylko wtedy, gdy
    przetworzone zapytanie jest podciągiem tytułu LUB slug pozycji (oba także
    sprowadzone do małych liter) — dopasowanie jest case-insensitive (Req 5.2).

    Gdy zapytanie po przycięciu jest puste (pusty łańcuch albo same białe znaki),
    zwracany jest PEŁNY zbiór pozycji w PIERWOTNEJ kolejności — bez filtrowania
    (Req 5.4/5.6).

    Funkcja jest czysta: nie modyfikuje wejścia ani stanu globalnego; zwraca nową
    listę zachowującą kolejność wejścia (pozycje pasujące w tej samej kolejności,
    w jakiej występują w ``entries``).

    Args:
        entries: Sekwencja pozycji indeksu do przefiltrowania (kolejność istotna).
        query: Surowy tekst zapytania z pola wyszukiwania (0–200 znaków).

    Returns:
        Nowa lista pozycji pasujących do zapytania, w kolejności z ``entries``; dla
        zapytania pustego po trim — pełny zbiór w pierwotnej kolejności.
    """
    needle = query.strip().lower()
    if not needle:
        # Puste zapytanie po trim → pełny indeks w pierwotnej kolejności (Req 5.4/5.6).
        return list(entries)
    return [
        entry
        for entry in entries
        if needle in entry.title.lower() or needle in entry.slug.lower()
    ]


def active_slugs(
    entries: Sequence[TopicIndexEntry], open_slug: str | None
) -> dict[str, bool]:
    """Wyznacza flagę aktywności dla każdej pozycji indeksu (Req 9.4).

    Zwraca mapowanie ``slug -> bool``, w którym wartość ``True`` ma DOKŁADNIE jedna
    pozycja — ta, której slug równa się ``open_slug`` — o ile ``open_slug`` występuje
    w ``entries``. Wszystkie pozostałe pozycje mają ``False``. Gdy ``open_slug`` jest
    ``None`` albo nie odpowiada żadnej pozycji, wszystkie wartości są ``False`` (brak
    otwartego tematu → brak aktywnej pozycji).

    Mapowanie (zamiast pojedynczego slug) jest wygodnym wzorcem dla warstwy UI:
    panel indeksu odczytuje ``aktywne[slug]`` dla każdej renderowanej pozycji, a
    niezmiennik „dokładnie jedna aktywna" (Property 13) jest tu wprost sprawdzalny.

    Funkcja jest czysta: nie modyfikuje wejścia; dla powtórzonych slugów ostatnia
    pozycja nadpisuje wcześniejsze wpisy w mapie (indeks z założenia ma unikalne
    slugi — jedna pozycja na plik).

    Args:
        entries: Sekwencja pozycji indeksu.
        open_slug: Slug aktualnie otwartego tematu albo ``None``, gdy żaden nie jest
            otwarty.

    Returns:
        Mapowanie ``slug -> bool`` z dokładnie jedną wartością ``True`` dla
        ``open_slug`` obecnego w ``entries``; w przeciwnym razie same ``False``.
    """
    return {entry.slug: entry.slug == open_slug for entry in entries}


# --- Czyste funkcje: budowa indeksu i odczyt treści tematu --------------

#: Etykiety grup po polsku dla indeksu (Req 2.2). Klucz → etykieta widoczna w UI.
_GROUP_LABELS: dict[str, str] = {
    "rules": "Rules",
    "factions": "Factions",
    "components": "Components",
}

#: Kolejność grup w indeksie (Req 2.3): Reguły → Frakcje → Komponenty. Wynika
#: wprost z kolejności prefiksów w ``RULE_PREFIXES`` zmapowanych przez ``group_of``.
_GROUP_ORDER: tuple[str, ...] = tuple(_PREFIX_TO_GROUP.values())


def _topic_path(rules_dir: Path, slug: str) -> Path:
    """Buduje ścieżkę pliku tematu z katalogu zrzutu i slug.

    Pomocnicza, wewnętrzna funkcja — sam slug jest wcześniej walidowany względem
    ``list_topic_slugs`` (patrz ``load_topic``), więc nie zawiera separatorów
    ścieżki ani ``..`` i nie wyprowadza poza ``rules_dir``.
    """
    return rules_dir / f"{slug}.md"


def _is_empty_note(markdown: str) -> bool:
    """Rozstrzyga, czy treść tematu F/C nie zawiera żadnej pozycji noty (Req 7.3).

    Zwraca ``True`` wtedy i tylko wtedy, gdy po usunięciu wiersza nagłówka ``# ``,
    wierszy blockquote źródła (zaczynających się od ``>``), nagłówków sekcji
    (``##``..``######`` — struktura, nie treść noty) oraz pustych wierszy nie pozostaje
    żaden wiersz treści. Dodanie dowolnej pozycji noty (pozycji listy lub akapitu)
    sprawia, że funkcja zwraca ``False`` (Property 10).

    Uwaga: wywoływana wyłącznie dla grup F/C — klasyfikację „zawsze fałsz dla Reguł"
    wymusza ``load_topic`` (grupa ``rules`` nigdy nie trafia tutaj).
    """
    for raw in markdown.splitlines():
        line = raw.strip()
        if not line:
            continue  # pusty wiersz — pomijamy
        if line.startswith("#"):
            continue  # nagłówek H1 lub sekcja (##..######) — struktura, nie nota
        if line.startswith(">"):
            continue  # blockquote źródła — zachowywany, nie jest notą
        return False  # dowolny inny niepusty wiersz = pozycja noty
    return True


# --- PAX 1.0 rulings overlay: pure merge helpers ------------------------


def list_pax_topic_slugs(pax_dir: Path | None) -> list[str]:
    """Slugs of the PAX ruling files in ``pax_dir``, sorted deterministically.

    Args:
        pax_dir: PAX rulings directory (``config.RULES_PAX_DIR``) or ``None``.

    Returns:
        Sorted slugs of the ``R_``/``F_``/``C_`` files, empty when the directory is
        missing (a packaged install without the PAX corpus) or holds no topics.
    """
    if pax_dir is None or not pax_dir.is_dir():
        return []
    return sorted(
        path.stem
        for path in pax_dir.glob("*.md")
        if path.name.startswith(RULE_PREFIXES)
    )


def _heading_key(text: str) -> str:
    """Normalises a heading for matching between the dump and the PAX files.

    The dump writes ``Nano–Forge``, ``JR–XS455–O`` and ``The Prophet’s Tears`` where the
    PAX files write ASCII. Dashes and quotes collapse to ASCII, whitespace collapses to
    single spaces, the comparison is case-insensitive and a leading ``The`` is ignored
    (the PAX file names the same card ``Quantumcore`` where the dump says
    ``The Quantumcore``).

    Args:
        text: Heading text without the ``##`` marker.

    Returns:
        The normalised key used to pair a PAX section with an official one.
    """
    key = _QUOTE_RE.sub("'", _DASH_RE.sub("-", text))
    key = " ".join(key.split()).casefold()
    if key.startswith("the "):
        key = key[4:]
    return key


def _split_sections(
    markdown: str,
) -> tuple[list[str], list[tuple[str, str, list[str]]]]:
    """Splits a topic file into its preamble and its ``##`` sections.

    Args:
        markdown: Raw topic file text (dump or PAX).

    Returns:
        ``(preamble_lines, sections)`` where each section is
        ``(heading_text, heading_line, body_lines)`` and ``body_lines`` excludes the
        heading itself.
    """
    preamble: list[str] = []
    sections: list[tuple[str, str, list[str]]] = []
    heading: str | None = None
    heading_line = ""
    body: list[str] = []
    for line in markdown.splitlines():
        match = _H2_RE.match(line)
        if match is not None:
            if heading is not None:
                sections.append((heading, heading_line, body))
            heading = match.group(1).strip()
            heading_line = line
            body = []
        elif heading is None:
            preamble.append(line)
        else:
            body.append(line)
    if heading is not None:
        sections.append((heading, heading_line, body))
    return preamble, sections


def _tidy(lines: Sequence[str]) -> list[str]:
    """Trailing-whitespace trim, collapse repeated blank lines, drop outer blanks."""
    out: list[str] = []
    for line in lines:
        stripped = line.rstrip()
        if not stripped and (not out or not out[-1]):
            continue
        out.append(stripped)
    while out and not out[-1]:
        out.pop()
    return out


def _first_card_ref(lines: Sequence[str]) -> tuple[str | None, str | None]:
    """First ``card <category>/<id>`` cited by the section's ``src:`` lines."""
    for line in lines:
        if _SRC_LINE_RE.match(line) is None:
            continue
        match = _SRC_CARD_RE.search(line)
        if match is not None:
            return match.group(1), match.group(2)
    return None, None


def _is_carry_over_point(line: str) -> bool:
    """A carry-over point: ``- [A] All official rulings apply unchanged …``."""
    match = _POINT_RE.match(line)
    if match is None:
        return False
    return match.group(1) == "A" and PAX_CARRY_OVER_RE.match(match.group(2)) is not None


def _player_text(line: str) -> str:
    """One player-facing line: no reasoning tail and no ticket id."""
    text = _PAX_REASONING_RE.sub("", line)
    text = _TICKET_ID_RE.sub("", text)
    return re.sub(r"[ \t]{2,}", " ", text).rstrip()


def _strip_pax_body(lines: Sequence[str]) -> list[str]:
    """Player-facing body of a PAX section: no class tags, no internal metadata.

    Removed: ``src:`` lines, the ``[C?]`` points that are not in force yet (with their
    continuation lines), the carry-over points, the ``Reasoning: …`` tails and the
    internal-note paragraphs (``Serves: …``, ``Official rulings dropped: …``, with their
    wrapped continuation lines). ``[A]``/``[B]``/``[C]``/``[U]`` points keep their text
    without the tag.

    Args:
        lines: Section body lines as written in the PAX file.

    Returns:
        The body with internal metadata removed and blank lines tidied.
    """
    kept: list[str] = []
    dropping = False
    for line in lines:
        stripped = line.strip()
        if not stripped:
            kept.append("")
            dropping = False
            continue
        if _SRC_LINE_RE.match(line):
            continue
        if _LIST_ITEM_RE.match(line) is not None:
            dropping = _NOT_IN_FORCE_RE.match(line) is not None
            if not dropping and not _is_carry_over_point(line):
                kept.append(_player_text(_POINT_TAG_RE.sub(r"\1", line)))
            continue
        if dropping:
            continue  # continuation of a point that is not in force
        if _PAX_METADATA_RE.match(line):
            dropping = True  # internal note: its wrapped second line goes too
            continue
        kept.append(_player_text(line))
    return _tidy(kept)


@dataclass(frozen=True)
class _PaxSection:
    """One player-facing PAX section (see ``_pax_sections``)."""

    heading: str
    body: list[str]
    category: str | None
    component_id: str | None
    has_carry_over: bool

    @property
    def carry_over_only(self) -> bool:
        """``True`` when the section only said the official rulings still apply."""
        return self.has_carry_over and not self.body


def _pax_sections(markdown: str) -> list[_PaxSection]:
    """Player-facing PAX sections in file order, with their card reference.

    Drops the working-note sections (``## Open questions``, ``## Implementation gaps``)
    and sections left empty once ``[C?]`` points and metadata are removed — except a
    carry-over section, which is kept with an empty body so the merge can leave the
    official section untouched.

    Args:
        markdown: Raw PAX topic file text.

    Returns:
        One ``_PaxSection`` per section that has player-facing content or is carry-over.
    """
    _, sections = _split_sections(markdown)
    out: list[_PaxSection] = []
    for heading, _line, body in sections:
        if _heading_key(heading) in _PAX_DROPPED_SECTIONS:
            continue
        stripped = _strip_pax_body(body)
        has_carry_over = any(_is_carry_over_point(line) for line in body)
        if not stripped and not has_carry_over:
            continue
        category, component_id = _first_card_ref(body)
        out.append(
            _PaxSection(
                heading=heading,
                body=stripped,
                category=category,
                component_id=component_id,
                has_carry_over=has_carry_over,
            )
        )
    return out


def _render_topic(
    preamble: Sequence[str], sections: Sequence[tuple[str, list[str]]]
) -> str:
    """Rebuilds a topic file from its preamble and ``(heading_line, body)`` sections."""
    parts: list[str] = []
    head = "\n".join(_tidy(preamble))
    if head:
        parts.append(head)
    for heading_line, body in sections:
        text = "\n".join(_tidy(body))
        line = heading_line.rstrip()
        parts.append(f"{line}\n\n{text}" if text else line)
    return "\n\n".join(parts) + "\n"


def _merge_with_pax(
    official: str, pax: str
) -> tuple[str, tuple[PaxHeadingMark, ...]]:
    """Overlays the PAX sections of a topic on the official dump text.

    A ``##`` heading present in both files replaces the official body with the PAX
    rulings of that card. When the PAX section also carries the
    ``All official rulings apply unchanged`` point the official body is kept first and
    only the points that add something follow it (``## Neuraloop``), because that point
    must never hide the dump's rulings. A PAX heading the dump lacks is appended in the
    PAX file's order and everything the PAX file does not mention keeps the official
    text. A carry-over-only section replaces nothing and is not marked.

    Args:
        official: Raw official topic file text.
        pax: Raw PAX topic file text for the same slug.

    Returns:
        ``(markdown, pax_headings)`` — the merged body and the headings to mark as PAX.
    """
    preamble, official_sections = _split_sections(official)
    pax_sections = _pax_sections(pax)
    by_key = {_heading_key(section.heading): section for section in pax_sections}

    merged: list[tuple[str, list[str]]] = []
    marks: list[PaxHeadingMark] = []
    official_keys = {_heading_key(heading) for heading, *_ in official_sections}

    for heading, heading_line, body in official_sections:
        replacement = by_key.get(_heading_key(heading))
        if replacement is None or replacement.carry_over_only:
            merged.append((heading_line, body))
            continue
        if replacement.has_carry_over:
            # Official rulings first, then only the PAX points that add to them.
            merged.append((heading_line, [*_tidy(body), "", *replacement.body]))
        else:
            merged.append((heading_line, replacement.body))
        marks.append(
            PaxHeadingMark(
                heading=heading,
                category=replacement.category,
                component_id=replacement.component_id,
            )
        )

    for section in pax_sections:
        if section.carry_over_only or _heading_key(section.heading) in official_keys:
            continue
        merged.append((f"## {section.heading}", section.body))
        marks.append(
            PaxHeadingMark(
                heading=section.heading,
                category=section.category,
                component_id=section.component_id,
            )
        )

    return _render_topic(preamble, merged), tuple(marks)


def _readable_title_line(line: str) -> str:
    """Drops the internal ``PAX 1.0`` prefix from a PAX topic title line.

    ``# PAX 1.0 Leaders`` becomes ``# Leaders``: the seal already says the topic is PAX,
    and the index lists it among the official topics of its group. A title without the
    prefix (or a title that would become empty) stays untouched.

    Args:
        line: The ``# `` heading line of a PAX-only topic.

    Returns:
        The heading line with a leading ``PAX 1.0`` removed.
    """
    match = _H1_RE.match(line)
    if match is None:
        return line
    title = _PAX_TITLE_PREFIX_RE.sub("", match.group(1).strip())
    return f"# {title}" if title else line


def _pax_only_topic(markdown: str) -> tuple[str, tuple[PaxHeadingMark, ...]]:
    """Player-facing text of a PAX topic the dump does not have (``C_leaders``).

    The PAX preamble (authority order, source notes, class legend) is internal and is
    dropped; the ``# `` title (without its internal ``PAX 1.0`` prefix) and the ruling
    sections stay.

    Args:
        markdown: Raw PAX topic file text.

    Returns:
        ``(markdown, pax_headings)`` for the whole topic.
    """
    preamble, _sections = _split_sections(markdown)
    title_line = next((line for line in preamble if _H1_RE.match(line) is not None), None)
    head = [] if title_line is None else [_readable_title_line(title_line)]
    pax_sections = [section for section in _pax_sections(markdown) if not section.carry_over_only]
    merged = [(f"## {section.heading}", section.body) for section in pax_sections]
    marks = tuple(
        PaxHeadingMark(
            heading=section.heading,
            category=section.category,
            component_id=section.component_id,
        )
        for section in pax_sections
    )
    return _render_topic(head, merged), marks


def _pax_topic_path(pax_dir: Path | None, slug: str) -> Path | None:
    """PAX file for ``slug``, or ``None`` when it is not a topic of the PAX corpus.

    Only slugs that ``list_pax_topic_slugs`` reports are accepted — a ``README.md``, a
    ``SOURCE_*.md`` or a traversing slug (``..``, path separators) never names a topic,
    so the router answers 404 exactly as for the dump.

    Args:
        pax_dir: PAX rulings directory (``config.RULES_PAX_DIR``) or ``None``.
        slug: Topic slug requested by the client.

    Returns:
        The topic file, or ``None`` when the slug is not in the PAX corpus.
    """
    if pax_dir is None or slug not in list_pax_topic_slugs(pax_dir):
        return None
    return pax_dir / f"{slug}.md"


def load_index(rules_dir: Path, pax_dir: Path | None = None) -> list[TopicGroup]:
    """Buduje Topic_Index: pełną, rozłączną partycję plików tematów po grupach.

    Skanuje ``rules_dir`` (przez ``list_topic_slugs``), dla każdego slug czyta tytuł
    z pierwszego nagłówka ``# `` (``parse_title`` nad treścią pliku; fallback na slug)
    i przypisuje grupę po prefiksie (``group_of``). Zwraca listę grup w stałej
    kolejności Reguły → Frakcje → Komponenty (``_GROUP_ORDER``), każda z etykietą po
    polsku i krotką pozycji w deterministycznej kolejności slugów (Req 2.1–2.5, 2.3).

    Grupy bez pozycji są pomijane — w realnym zrzucie wszystkie trzy są niepuste, ale
    pominięcie pustej grupy zachowuje niezmiennik „każda pozycja indeksu ma swój plik"
    bez sztucznych, pustych nagłówków grup.

    Z ``pax_dir`` (gra PAX 1.0) indeks dostaje dodatkowo tematy, które istnieją tylko
    w korpusie PAX (np. ``R_absol_rules``, ``C_leaders``). Nie ma osobnej grupy PAX:
    taki temat trafia do grupy swojego prefiksu (``group_of``), z czytelnym tytułem
    bez wewnętrznego prefiksu ``PAX 1.0`` i flagą ``pax_only`` do znacznika w indeksie.
    Tytuły tematów wspólnych zostają zrzutowe, a temat nadpisany przez PAX to jedna
    pozycja.

    Funkcja jest czysta: jedyny efekt uboczny to odczyt katalogu i plików tematów z
    przekazanych katalogów; nie czyta stanu globalnego ani nie importuje HTTP.

    Args:
        rules_dir: Katalog zrzutu reguł (``config.RULES_DIR``).
        pax_dir: Katalog rulingów PAX (``config.RULES_PAX_DIR``) albo ``None`` dla gry
            oficjalnej.

    Returns:
        Lista ``TopicGroup`` w kolejności Reguły → Frakcje → Komponenty; każda grupa
        zawiera pozycje posortowane po slug. Pusta lista, gdy katalog nie zawiera
        żadnych plików tematów.
    """
    by_group: dict[str, list[TopicIndexEntry]] = {key: [] for key in _GROUP_ORDER}
    official_slugs = list_topic_slugs(rules_dir)
    for slug in official_slugs:
        group = group_of(slug)
        markdown = _topic_path(rules_dir, slug).read_text(encoding="utf-8")
        title = parse_title(markdown, slug)
        by_group[group].append(TopicIndexEntry(slug=slug, title=title, group=group))

    for slug in list_pax_topic_slugs(pax_dir):
        if slug in official_slugs:
            continue
        pax_path = _pax_topic_path(pax_dir, slug)
        if pax_path is None:  # pragma: no cover - list_pax_topic_slugs just found it
            continue
        group = group_of(slug)
        markdown, _marks = _pax_only_topic(
            pax_path.read_text(encoding="utf-8-sig")
        )
        title = parse_title(markdown, slug)
        by_group[group].append(
            TopicIndexEntry(slug=slug, title=title, group=group, pax_only=True)
        )

    # Budujemy grupy w stałej kolejności Reguły → Frakcje → Komponenty; pomijamy puste.
    return [
        TopicGroup(
            group=key,
            label=_GROUP_LABELS[key],
            entries=tuple(sorted(by_group[key], key=lambda entry: entry.slug)),
        )
        for key in _GROUP_ORDER
        if by_group[key]
    ]


def load_topic(
    rules_dir: Path, slug: str, pax_dir: Path | None = None
) -> TopicContent:
    """Czyta treść pojedynczego tematu i waliduje slug (ochrona przed path traversal).

    Slug jest akceptowany wyłącznie, gdy należy do zbioru realnych slugów zwróconych
    przez ``list_topic_slugs`` (zrzut) albo ``list_pax_topic_slugs`` (korpus PAX) — to
    odrzuca próby path-traversal (``..``, separatory ścieżki) oraz nazwy spoza korpusu,
    bo tylko pliki ``R_``/``F_``/``C_`` trafiają do tych list. ``README.md`` i
    ``SOURCE_*.md`` korpusu PAX nie są tematami. Dla nieznanego slug podnosi
    ``FileNotFoundError`` (Req 6.3, Property 9) — router API mapuje go na HTTP 404.

    Tytuł wyznacza ``parse_title`` (pierwszy nagłówek ``# `` lub slug jako fallback),
    grupę — ``group_of`` (prefiks). ``is_empty_note`` jest ustawiane tylko dla grup
    Frakcje/Komponenty (``_is_empty_note``); dla grupy Reguły zawsze ``False`` (Req 7.3).

    Z ``pax_dir`` (gra PAX 1.0) treść tematu jest scalona z rulingami PAX: najpierw
    oficjalne rulingi karty, potem punkty PAX, które coś dodają (bez tagów klas, linii
    ``src:``, uzasadnień i not wewnętrznych); nowe sekcje PAX są dopisane, a karta,
    której PAX nie zmienił, zostaje oficjalna i bez znacznika. Temat istniejący tylko
    w korpusie PAX dostaje czytelny tytuł bez wewnętrznego prefiksu ``PAX 1.0``. Bez
    ``pax_dir`` zwracana jest nietknięta treść zrzutu. Nagłówki z punktami PAX trafiają
    do ``pax_headings``.

    Funkcja jest czysta: jedyny efekt uboczny to odczyt listy plików i treści z
    przekazanych katalogów; nie importuje FastAPI/HTTP.

    Args:
        rules_dir: Katalog zrzutu reguł (``config.RULES_DIR``).
        slug: Topic_Slug żądanego tematu (nazwa pliku bez ``.md``).
        pax_dir: Katalog rulingów PAX (``config.RULES_PAX_DIR``) albo ``None`` dla gry
            oficjalnej.

    Returns:
        ``TopicContent`` z surowym ``markdown``, tytułem, grupą, flagą
        ``is_empty_note`` i nagłówkami PAX do oznaczenia.

    Raises:
        FileNotFoundError: Gdy ``slug`` nie odpowiada żadnemu realnemu tematowi w
            ``rules_dir`` ani w ``pax_dir`` (nieznany slug albo próba path-traversal).
    """
    pax_path = _pax_topic_path(pax_dir, slug)
    pax_headings: tuple[PaxHeadingMark, ...]
    if slug not in list_topic_slugs(rules_dir):
        if pax_path is None:
            raise FileNotFoundError(f"No topic with slug: {slug!r}")
        markdown, pax_headings = _pax_only_topic(
            pax_path.read_text(encoding="utf-8-sig")
        )
    else:
        markdown = _topic_path(rules_dir, slug).read_text(encoding="utf-8")
        pax_headings = ()
        if pax_path is not None:
            markdown, pax_headings = _merge_with_pax(
                markdown, pax_path.read_text(encoding="utf-8-sig")
            )

    title = parse_title(markdown, slug)
    group = group_of(slug)
    # Pusta nota dotyczy wyłącznie grup F/C; grupa Reguły zawsze ma is_empty_note=False.
    is_empty_note = group != "rules" and _is_empty_note(markdown)

    return TopicContent(
        slug=slug,
        title=title,
        group=group,
        markdown=markdown,
        is_empty_note=is_empty_note,
        pax_headings=pax_headings,
    )
