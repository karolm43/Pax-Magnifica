"""Bot algorithms: one module per algorithm, exposed by name in both executor modes.

Importing this package imports every module in it (``pkgutil``); each module registers itself
with ``compute.register_algorithm`` on import. Dropping a new file into this package is the only
step needed for the live runner, the arena and the tests to see the algorithm.

One broken file must not take the others down: an import error (syntax error, missing name, a
failing module-level call) is logged with the module name and remembered, while the rest keeps
loading. ``compute`` reports that remembered error when the failed name is requested.
"""

from __future__ import annotations

import importlib
import logging
import pkgutil

log = logging.getLogger(__name__)

_IMPORT_ERRORS: dict[str, str] = {}


def load_algorithms() -> None:
    """Imports every algorithm module; a module that fails is logged and skipped.

    Safe to call more than once: ``importlib`` returns already-imported modules from its cache,
    so no algorithm registers twice.
    """
    for info in pkgutil.iter_modules(__path__):
        if info.name.startswith("_"):
            continue
        _import_module(info.name)


def _import_module(name: str) -> None:
    module = f"{__name__}.{name}"
    try:
        importlib.import_module(module)
    except Exception as exc:  # one broken user file must not hide the other algorithms
        _IMPORT_ERRORS[name] = f"{type(exc).__name__}: {exc}"
        log.exception(
            "Bot algorithm module %s failed to import; other algorithms keep working", module
        )


def import_errors() -> dict[str, str]:
    """Failed algorithm modules (module name -> short error), for diagnostics and ``compute``."""
    return dict(_IMPORT_ERRORS)


load_algorithms()
