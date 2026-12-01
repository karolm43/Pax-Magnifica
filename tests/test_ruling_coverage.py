"""Strażnik: każdy ruling i każde zdanie karty audytowanej frakcji ma test (decyzja użytkownika
2026-11-16, ``tests/rulings.py``).

Dla każdej frakcji z modułem ``core/hooks/factions/<frakcja>.py`` spoza ``UNAUDITED``:

- każdy punkt ``docs/rules_tirules/F_<frakcja>.md`` i każde zdanie tekstu komponentu ma test
  oznaczony ``@ruling("<ID>")`` albo wpis w ``tests/rulings_status.json`` z powodem;
- wpis ``requires`` robi się czerwony, gdy wszystkie wymagane elementy są już w silniku;
- każde ID w ``@ruling`` i w statusach istnieje (literówka / nieaktualne ID = błąd).

``UNAUDITED`` to dług z chwili wprowadzenia strażnika: lista może TYLKO maleć. Nowa frakcja
nie trafia na nią - od pierwszego commita musi mieć komplet testów rulingów.

Kontrakt ogólny (decyzja użytkownika 2026-11-17, ``tests/rulings.general_contract``): to samo dla
``C_<typ>.md`` (karty i komponenty ogólne) i ``R_<temat>.md`` (zasady ogólne). Dług audytu z chwili
wprowadzenia: ``tests/rulings_debt.json`` - wpis ``R_movement`` (cały plik) albo
``C_agendas/minister-of-war`` (sekcja karty). Lista może TYLKO maleć; karta, która dostanie hook
po wprowadzeniu strażnika, od razu wymaga testów rulingów swojej sekcji. Status ``gap`` w
``rulings_status.json`` = ruling sprawdzony, silnik go NIE spełnia (opis luki do naprawy).
"""

from __future__ import annotations

import ast
import importlib
import inspect
import json
import pkgutil
import textwrap
from collections.abc import Callable
from pathlib import Path

from src.core import faction_support, rules_hooks
from src.core.hooks import factions as faction_pkg
from src.core.registry import StaticDataRegistry
from tests.rulings import (
    RULING_ATTR,
    faction_contract,
    general_contract,
    general_files,
    general_rulings,
)

TESTS_DIR = Path(__file__).resolve().parent
STATUS_FILE = TESTS_DIR / "rulings_status.json"
DEBT_FILE = TESTS_DIR / "rulings_debt.json"
ASSERT_BASELINE_FILE = TESTS_DIR / "rulings_assert_baseline.json"

# Rozmiar długu ogólnego przy wprowadzeniu strażnika (2026-11-17): zmniejszaj przy każdym audycie.
GENERAL_DEBT_LIMIT = 87

# Frakcje zaimplementowane przed strażnikiem, jeszcze nie przeaudytowane (tylko USUWAĆ).
UNAUDITED: frozenset[str] = frozenset()


def implemented_factions() -> list[str]:
    # A module may serve several variant ids (Keleres - ``faction_support.MODULE_VARIANTS``).
    return sorted(
        fid
        for m in pkgutil.iter_modules(faction_pkg.__path__) if not m.name.startswith("_")
        for fid in faction_support.faction_ids(m.name)
    )


def audited_factions() -> list[str]:
    return [f for f in implemented_factions() if f not in UNAUDITED]


def marked_ids() -> dict[str, list[str]]:
    """``{ID: [testy]}`` ze wszystkich modułów testów używających ``@ruling``."""
    found: dict[str, list[str]] = {}
    for path in sorted(TESTS_DIR.rglob("test_*.py")):
        if "@ruling(" not in path.read_text(encoding="utf-8"):
            continue
        module_name = ".".join(path.relative_to(TESTS_DIR.parent).with_suffix("").parts)
        module = importlib.import_module(module_name)
        for name, value in vars(module).items():
            for ruling_id in getattr(value, RULING_ATTR, ()):
                found.setdefault(ruling_id, []).append(f"{module_name}::{name}")
    return found


def statuses() -> dict[str, dict[str, object]]:
    raw = json.loads(STATUS_FILE.read_text(encoding="utf-8"))
    return {k: v for k, v in raw.items() if not k.startswith("_")}


def _status_for(ruling_id: str, table: dict[str, dict[str, object]]) -> str | None:
    """Klucz statusu pasujący do ID (dokładny albo sekcja ``…/*``)."""
    if ruling_id in table:
        return ruling_id
    section = ruling_id.rsplit("/", 1)[0] + "/*"
    return section if section in table else None


def _ready(requirement: str, covered: frozenset[str], factions: list[str]) -> bool:
    kind, _, name = requirement.partition(":")
    if kind == "faction":
        return name in factions
    return requirement in covered


def test_kazdy_ruling_i_zdanie_karty_ma_test(registry: StaticDataRegistry) -> None:
    marks = marked_ids()
    table = statuses()
    missing: list[str] = []
    for faction in audited_factions():
        for ruling_id, text in faction_contract(registry, faction).items():
            if ruling_id in marks or _status_for(ruling_id, table) is not None:
                continue
            missing.append(f"{ruling_id}  — {text[:90]}")
    assert not missing, (
        "Rulingi / zdania kart bez testu (dodaj test z @ruling albo status z powodem w "
        "tests/rulings_status.json):\n" + "\n".join(missing)
    )


def test_statusy_requires_nadal_niespelnione(registry: StaticDataRegistry) -> None:
    covered = rules_hooks.covered_components()
    factions = implemented_factions()
    ready: list[str] = []
    for key, entry in statuses().items():
        requires = entry.get("requires")
        if not requires and not entry.get("na") and not entry.get("gap"):
            raise AssertionError(f"{key}: status needs 'na' (reason), 'gap' or 'requires'.")
        if isinstance(requires, list) and all(_ready(str(r), covered, factions) for r in requires):
            ready.append(f"{key} (requires {requires} - already implemented, write the test)")
    assert not ready, "\n".join(ready)


def test_id_w_testach_i_statusach_istnieja(registry: StaticDataRegistry) -> None:
    known: set[str] = set()
    for faction in implemented_factions():
        known |= set(faction_contract(registry, faction))
    for stem in general_files():
        known |= set(general_rulings(stem))
    unknown = [f"@ruling {i} ({', '.join(t)})" for i, t in marked_ids().items() if i not in known]
    for key in statuses():
        prefix = key[:-1] if key.endswith("/*") else None
        exists = any(i.startswith(prefix) for i in known) if prefix else key in known
        if not exists:
            unknown.append(f"status {key}")
    assert not unknown, "Nieznane ID rulingów:\n" + "\n".join(unknown)


def test_lista_unaudited_tylko_maleje() -> None:
    """Na liście wolno trzymać tylko frakcje, które istnieją (usunięta frakcja = usuń wpis)."""
    assert UNAUDITED <= set(implemented_factions())
    assert len(UNAUDITED) <= 9  # stan z 2026-11-16; zmniejszaj przy każdej przeaudytowanej


# ================================================================ kontrakt ogólny (C_ i R_)


def general_debt() -> list[str]:
    raw = json.loads(DEBT_FILE.read_text(encoding="utf-8"))
    return list(raw["debt"])


def _in_debt(ruling_id: str, debt: frozenset[str]) -> bool:
    stem, section = ruling_id.split("/")[:2]
    return stem in debt or f"{stem}/{section}" in debt


def test_kazdy_ruling_kart_i_zasad_ma_test(registry: StaticDataRegistry) -> None:
    marks = marked_ids()
    table = statuses()
    covered = rules_hooks.covered_components()
    debt = frozenset(general_debt())
    missing: list[str] = []
    for stem in general_files():
        for ruling_id, text in general_contract(registry, stem, covered).items():
            if ruling_id in marks or _status_for(ruling_id, table) or _in_debt(ruling_id, debt):
                continue
            missing.append(f"{ruling_id}  — {text[:90]}")
    assert not missing, (
        "Rulingi kart / zasad bez testu (dodaj test z @ruling albo status z powodem w "
        "tests/rulings_status.json):\n" + "\n".join(missing)
    )


def test_dlug_ogolny_tylko_maleje(registry: StaticDataRegistry) -> None:
    """Wpisy długu istnieją, są wymagane i nie powtarzają się; rozmiar nie rośnie."""
    debt = general_debt()
    assert len(debt) == len(set(debt)), "Powtórzony wpis w tests/rulings_debt.json."
    assert len(debt) <= GENERAL_DEBT_LIMIT, "Dług audytu rulingów może tylko maleć."
    covered = rules_hooks.covered_components()
    required: set[str] = set()
    for stem in general_files():
        for ruling_id in general_contract(registry, stem, covered):
            stem_, section = ruling_id.split("/")[:2]
            required |= {stem_, f"{stem_}/{section}"}
    stale = [entry for entry in debt if entry not in required]
    assert not stale, "Nieaktualne wpisy długu (usuń z tests/rulings_debt.json):\n" + "\n".join(
        stale
    )


def test_dlug_ogolny_bez_przeaudytowanych_wpisow(registry: StaticDataRegistry) -> None:
    """Wpis długu, którego wszystkie rulingi mają już test albo status, trzeba usunąć."""
    marks = marked_ids()
    table = statuses()
    covered = rules_hooks.covered_components()
    pending: dict[str, int] = dict.fromkeys(general_debt(), 0)
    for stem in general_files():
        for ruling_id in general_contract(registry, stem, covered):
            if ruling_id in marks or _status_for(ruling_id, table):
                continue
            section = "/".join(ruling_id.split("/")[:2])
            for entry in (stem, section):
                if entry in pending:
                    pending[entry] += 1
    done = [entry for entry, left in pending.items() if left == 0]
    assert not done, (
        "Przeaudytowane - usuń z tests/rulings_debt.json i zmniejsz GENERAL_DEBT_LIMIT:\n"
        + "\n".join(done)
    )


# ============================================ ratchets: per-ruling pending, assertions, `na`


def pending_rulings_limit() -> int:
    """Baseline of still-uncovered rulings inside the debt entries (may only shrink)."""
    raw = json.loads(DEBT_FILE.read_text(encoding="utf-8"))
    return int(raw["pending_rulings"])


def _pending_rulings(
    registry: StaticDataRegistry, marks: dict[str, list[str]], table: dict[str, dict[str, object]]
) -> int:
    """Number of rulings in debt entries that have neither a test nor a status."""
    debt = frozenset(general_debt())
    covered = rules_hooks.covered_components()
    pending = 0
    for stem in general_files():
        for ruling_id in general_contract(registry, stem, covered):
            if ruling_id in marks or _status_for(ruling_id, table):
                continue
            if not _in_debt(ruling_id, debt):
                continue
            pending += 1
    return pending


def test_dlug_ogolny_pending_tylko_maleje(registry: StaticDataRegistry) -> None:
    """Per-ruling pending count (not whole files): auditing part of a file moves the needle."""
    pending = _pending_rulings(registry, marked_ids(), statuses())
    assert pending <= pending_rulings_limit(), (
        f"Pending rulings grew: {pending} > {pending_rulings_limit()} "
        "(auditing rulings must lower the total, not raise it)"
    )


def assertion_baseline() -> frozenset[str]:
    """Known ``@ruling`` tests that delegate their assertions to an aliased helper."""
    raw = json.loads(ASSERT_BASELINE_FILE.read_text(encoding="utf-8"))
    return frozenset(raw["delegates"])


def ruling_tests() -> dict[str, Callable[..., object]]:
    """``{module::name: function}`` of every pytest test marked with ``@ruling``."""
    found: dict[str, Callable[..., object]] = {}
    for path in sorted(TESTS_DIR.rglob("test_*.py")):
        if "@ruling(" not in path.read_text(encoding="utf-8"):
            continue
        module_name = ".".join(path.relative_to(TESTS_DIR.parent).with_suffix("").parts)
        module = importlib.import_module(module_name)
        for name, value in vars(module).items():
            if not name.startswith("test") or not getattr(value, RULING_ATTR, ()):
                continue
            if inspect.isfunction(value):
                found[f"{module_name}::{name}"] = value
    return found


def _has_assertion(fn: Callable[..., object]) -> bool:
    """Whether a test function asserts directly (``assert`` or ``pytest.raises``)."""
    try:
        tree = ast.parse(textwrap.dedent(inspect.getsource(fn)))
    except (OSError, TypeError):
        return True  # source not available (compiled/builtin) — give it the benefit of the doubt
    body = tree.body[0]
    for node in ast.walk(body):
        if isinstance(node, ast.Assert):
            return True
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr == "raises":
                return True
    return False


def test_ruling_ma_assertion() -> None:
    """A ``@ruling`` tag is not proof: the test must assert something directly."""
    baseline = assertion_baseline()
    offenders = [
        name for name, fn in ruling_tests().items()
        if name not in baseline and not _has_assertion(fn)
    ]
    assert not offenders, (
        "@ruling tests without a direct assertion (add an assert/pytest.raises, or move the "
        "test to tests/rulings_assert_baseline.json only if it delegates):\n" + "\n".join(offenders)
    )


def _test_ref_exists(ref: str) -> bool:
    """Whether ``"module::name"`` resolves to an actual test function."""
    module_name, _, name = ref.partition("::")
    if not module_name or not name:
        return False
    try:
        module = importlib.import_module(module_name)
    except ImportError:
        return False
    return callable(getattr(module, name, None))


def test_na_statusy_maja_powod() -> None:
    """Every ``na`` status carries a non-empty reason; an optional ``test`` ref must resolve."""
    problems: list[str] = []
    for key, entry in statuses().items():
        if "na" not in entry:
            continue
        reason = entry.get("na")
        if not isinstance(reason, str) or not reason.strip():
            problems.append(f"{key}: 'na' must be a non-empty reason string")
            continue
        test_ref = entry.get("test")
        if test_ref is not None and not _test_ref_exists(str(test_ref)):
            problems.append(f"{key}: test ref {test_ref!r} does not resolve to a test function")
    assert not problems, "\n".join(problems)
