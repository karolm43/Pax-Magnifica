"""Router przeglądarki Zasad (Rules_Browser): offline'owy zrzut reguł TI4.

Cienka warstwa HTTP zgodna ze złotą zasadą architektury (ARCHITEKTURA_KODU.md §1):
całe parsowanie, grupowanie i mapowanie treści żyje w czystych funkcjach
``core.rules_content``; router jedynie je woła, buduje DTO i mapuje wyjątki
domenowe na kody HTTP.

Treść reguł jest TYLKO DO ODCZYTU i nie dotyka ``GameState`` — w odróżnieniu od
routerów mutujących (np. ``tactical``) ten router NIE wywołuje
``ctx.service.replace_state`` / ``broadcast`` / commitu. Zależność ``get_ctx``
pozostaje w sygnaturze wyłącznie dla spójności wzorca (i ewentualnego cache'u w
przyszłości). Decyzja projektowa: patrz nota w design.md (sekcja Overview).
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query

from src import config
from src.api.context import AppContext, get_ctx
from src.api.schemas import RulesIndexResponse, TopicContentDTO
from src.core import rules_content, variants

router = APIRouter(prefix="/rules", tags=["rules"])


def _pax_dir(content_set: str | None) -> Path | None:
    """PAX rulings directory for the requested content set, or ``None`` when official.

    ``content_set`` is the game's content set (``official`` / ``pax-1.0``). Omitted or
    ``official`` reads the dump untouched; any other supported set overlays
    ``docs/rules_pax/``; an unsupported value is a client bug and maps to HTTP 422 (like
    an unknown content set elsewhere in the API).

    Args:
        content_set: The query parameter as received (``None`` when not sent).

    Returns:
        ``config.RULES_PAX_DIR`` for a non-official content set, ``None`` otherwise.

    Raises:
        HTTPException: 422 when the value is not a supported content set.
    """
    if content_set is None:
        return None
    try:
        resolved = variants.validate_content_set(content_set)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return None if resolved == variants.OFFICIAL else config.RULES_PAX_DIR


@router.get("", response_model=RulesIndexResponse)
async def get_rules_index(
    content_set: str | None = Query(default=None),
    ctx: AppContext = Depends(get_ctx),
) -> RulesIndexResponse:
    """Zwraca pełny indeks tematów pogrupowany (Reguły → Frakcje → Komponenty).

    Woła czystą funkcję ``load_index`` nad ``config.RULES_DIR`` i opakowuje wynik
    w DTO. Endpoint tylko do odczytu — nie commituje ani nie broadcastuje stanu.

    ``?content_set=pax-1.0`` adds the topics that exist only in the PAX corpus; an
    official game (no parameter) gets the dump index unchanged.
    """
    groups = rules_content.load_index(config.RULES_DIR, _pax_dir(content_set))
    return RulesIndexResponse.from_core(groups)


@router.get("/{slug}", response_model=TopicContentDTO)
async def get_topic(
    slug: str,
    content_set: str | None = Query(default=None),
    ctx: AppContext = Depends(get_ctx),
) -> TopicContentDTO:
    """Zwraca treść pojedynczego tematu o danym slug.

    Słownikuje slug przez ``load_topic`` (walidacja względem realnych plików —
    ochrona przed path-traversal). Wyjątki domenowe rdzenia mapuje na HTTP:
    ``FileNotFoundError`` → 404 (nieznany temat, Req 6.3), ``ValueError`` → 422
    (slug spoza zrzutu reguł). Endpoint tylko do odczytu.

    ``?content_set=pax-1.0`` merges the PAX rulings of the same slug into the page
    (headings taken from PAX are listed in ``pax_headings``); without the parameter the
    official page is served byte-for-byte.
    """
    try:
        topic = rules_content.load_topic(
            config.RULES_DIR, slug, _pax_dir(content_set)
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=f"Topic not found: {slug}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return TopicContentDTO.from_core(topic)
