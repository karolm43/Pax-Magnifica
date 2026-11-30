"""Które frakcje mają pełną implementację w silniku (moduł ``core/hooks/factions/<frakcja>.py``).

Frakcja „zrobiona” = ma własny moduł hooków (kontrakt frakcji: testy rulingów i scenariusze
``tests/factions``, strażniki ``test_ruling_coverage`` i ``test_flow_coverage``). Reszta grywalnych
frakcji działa w grze bez swoich zdolności. Lista zasila znacznik w kreatorze (tymczasowy, do
usunięcia po komplecie frakcji) i losowanie frakcji (najpierw zrobione).
"""

from __future__ import annotations

import importlib.util
import pkgutil
from functools import cache

# One hook module serving several playable faction ids (variants of one family): the module name
# is the family, the ids are the variants (Council Keleres, RULES.md 62.25).
MODULE_VARIANTS: dict[str, tuple[str, ...]] = {
    "keleres": ("keleresa", "keleresm", "keleresx"),
    # The Firmament becomes the Obsidian mid-game (RULES.md 62.30).
    "firmament": ("firmament", "obsidian"),
}


def faction_ids(module: str) -> tuple[str, ...]:
    """Playable faction ids served by the hook module ``module`` (usually just ``module``)."""
    return MODULE_VARIANTS.get(module, (module,))


@cache
def implemented_modules() -> frozenset[str]:
    """Names of the faction hook modules (``core/hooks/factions/<module>.py``)."""
    # Bez importu pakietu (ten rejestruje hooki wszystkich frakcji) - tylko lista modułów.
    spec = importlib.util.find_spec("src.core.hooks.factions")
    paths = list(spec.submodule_search_locations or []) if spec is not None else []
    return frozenset(m.name for m in pkgutil.iter_modules(paths) if not m.name.startswith("_"))


@cache
def implemented_factions() -> frozenset[str]:
    """Identyfikatory frakcji z modułem hooków (moduł = id albo rodzina wariantów)."""
    return frozenset(fid for module in implemented_modules() for fid in faction_ids(module))


def is_implemented(faction_id: str) -> bool:
    return faction_id in implemented_factions()
