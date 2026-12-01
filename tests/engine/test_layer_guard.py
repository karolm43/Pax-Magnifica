"""Strażnik warstwy bota (RULES.md 65.1, 65.5): ``src/engine`` nie zna ``api/`` ani zegara.

Zależności idą tylko w dół (``api/`` → ``engine/`` → ``core/``), a czas i losowość przychodzą
z zewnątrz (wstrzykiwany ``now``, ziarno), więc decyzje bota są powtarzalne.
"""

from __future__ import annotations

import ast
from pathlib import Path

from src import config

ENGINE = config.PROJECT_ROOT / "src" / "engine"
FORBIDDEN_MODULES = (
    "src.api",
    "fastapi",
    "time",  # the clock is injected (``now``)
    "datetime",
    "secrets",
    "uuid",  # ids from entropy
    "os",  # environment / process state
    "src.core.board_edit",  # God-Mode edits are forbidden in bot logic (src/engine/CLAUDE.md)
)
# Module-level ``random`` functions share one global, unseeded generator.
_GLOBAL_RANDOM = frozenset({
    "random", "randint", "randrange", "choice", "choices", "shuffle", "sample", "uniform",
    "gauss", "getrandbits", "seed",
})


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
            # ``from src.core import board_edit`` imports the module ``src.core.board_edit``.
            found.update(f"{node.module}.{alias.name}" for alias in node.names)
    return found


def _unseeded_random(path: Path) -> list[str]:
    """Calls that draw from entropy: ``random.Random()`` without a seed, ``SystemRandom``,
    and the module-level functions (``random.choice`` ...)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            if func.value.id != "random":
                continue
            name = func.attr
        elif isinstance(func, ast.Name) and func.id in ("Random", "SystemRandom"):
            name = func.id
        else:
            continue
        if name == "Random" and not node.args and not node.keywords:
            found.append(f"line {node.lineno}: Random() without a seed")
        elif name == "SystemRandom" or name in _GLOBAL_RANDOM:
            found.append(f"line {node.lineno}: random.{name}")
    return found


def test_engine_does_not_import_api_clock_or_entropy() -> None:
    offenders = {
        str(path.relative_to(ENGINE)): sorted(
            name for name in _imports(path)
            if any(name == m or name.startswith(f"{m}.") for m in FORBIDDEN_MODULES)
        )
        for path in ENGINE.rglob("*.py")
    }
    assert {k: v for k, v in offenders.items() if v} == {}


def test_engine_uses_no_unseeded_randomness() -> None:
    offenders = {
        str(path.relative_to(ENGINE)): _unseeded_random(path) for path in ENGINE.rglob("*.py")
    }
    assert {k: v for k, v in offenders.items() if v} == {}


def test_unseeded_random_detector_flags_entropy(tmp_path: Path) -> None:
    sample = tmp_path / "bad.py"
    sample.write_text(
        "import random\nfrom random import Random\n"
        "a = random.Random()\nb = random.choice([1])\nc = Random()\nd = random.Random(3)\n"
        "e = random.SystemRandom()\n",
        encoding="utf-8",
    )

    assert len(_unseeded_random(sample)) == 4


def test_engine_has_modules_to_guard() -> None:
    assert (ENGINE / "actions.py").is_file() and (ENGINE / "legal.py").is_file()
