"""Hooki frakcji — jeden moduł na frakcję (RULES.md 61, plan ``docs/archive/PLAN_FRAKCJE.md``).

Moduł ``<frakcja>.py`` rejestruje WSZYSTKIE komponenty frakcji: zdolności, technologie frakcyjne,
liderów (efekty + warunki odblokowania), przełom, promissory note i jednostki frakcyjne z polem
``ability``. Teksty z assetów, reguła w ``docs/rules/R62.md`` zanim trafi do kodu. Nowa frakcja =
nowy moduł + import poniżej + ``tests/factions/test_<frakcja>.py``.
"""

from src.core.hooks.factions import (
    arborec,
    argent,
    bastion,
    cabal,
    crimson,
    deepwrought,
    empyrean,
    firmament,
    ghost,
    hacan,
    jolnar,
    keleres,
    l1z1x,
    letnev,
    mahact,
    mentak,
    muaat,
    naalu,
    naaz,
    nekro,
    nomad,
    ralnel,
    saar,
    sardakk,
    sol,
    titans,
    winnu,
    xxcha,
    yin,
    yssaril,
)

__all__ = [
    "arborec", "argent", "bastion", "cabal", "crimson", "deepwrought", "empyrean", "firmament",
    "ghost",
    "hacan", "jolnar", "keleres", "l1z1x", "letnev", "mahact", "mentak", "muaat",
    "naalu", "naaz", "nekro", "nomad", "ralnel",
    "saar", "sardakk",
    "sol", "titans",
    "winnu", "xxcha", "yin", "yssaril",
]
