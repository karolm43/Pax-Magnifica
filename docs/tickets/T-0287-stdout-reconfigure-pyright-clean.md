---
id: T-0287
title: stdout UTF-8 reconfigure that both mypy and Pylance accept
status: done
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

Opening the CLI files in the editor shows no red Pylance error, and the CLIs still print UTF-8 on Windows.

## Context

- `src/audit/text_vs_code.py:848-849` — `if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(...)`.
  mypy narrows on `hasattr`, so ruff and mypy are green; pyright/Pylance does not narrow `TextIO` and
  reports `Cannot access attribute "reconfigure" for class "TextIO"` (reportAttributeAccessIssue).
- Same pattern hidden behind `# type: ignore`: `tests/rulings.py:249` (`[union-attr]`) and
  `scripts/kiro_memories.py:37` (`[attr-defined]`).
- `src/arena/__main__.py:56-60` uses `getattr(...)` and is fine; leave it.
- Fix that satisfies both checkers: `import io` and `if isinstance(sys.stdout, io.TextIOWrapper):
  sys.stdout.reconfigure(...)`, keeping each call's current arguments (`kiro_memories` keeps
  `errors="replace"`).
- mypy strict stays the QA contract; pyright is used only to confirm this one error is gone.

## Steps

1. `src/audit/text_vs_code.py` — replace the `hasattr` guard with the `isinstance(sys.stdout, io.TextIOWrapper)` guard.
2. `tests/rulings.py` — same guard; drop the `# type: ignore[union-attr]`.
3. `scripts/kiro_memories.py` — same guard; drop the `# type: ignore[attr-defined]`.

## Done when

- No `reconfigure` call in these three files needs `hasattr` or `# type: ignore`.
- ruff and mypy green on the three files; pyright reports no `reconfigure` error on them.
- `uv run python -m tests.rulings arborec` still prints normally.

## QA

```bash
uv run ruff check src/audit/text_vs_code.py tests/rulings.py scripts/kiro_memories.py
uv run mypy src/audit/text_vs_code.py tests/rulings.py scripts/kiro_memories.py
uv run pytest -q tests/test_text_vs_code.py
uv run python -m tests.rulings arborec
npx --yes pyright src/audit/text_vs_code.py tests/rulings.py scripts/kiro_memories.py
```

The pyright run may still report `import pytest` unresolved (it runs outside the venv); only the
`reconfigure` errors must be gone.

## Out of scope

- `src/arena/__main__.py`; adding pyright to the QA gate; any other Pylance warnings.

## Result

Status: done (reviewer APPROVE; orchestrator re-ran the QA block, all green).

### Changed files

- `src/audit/text_vs_code.py` — added `import io`; `hasattr(sys.stdout, "reconfigure")` → `isinstance(sys.stdout, io.TextIOWrapper)` (`main`, line ~850).
- `tests/rulings.py` — added `import io`; `sys.stdout.reconfigure(...)  # type: ignore[union-attr]` → guarded `isinstance` block in `main` (line ~251).
- `scripts/kiro_memories.py` — added `import io`; `sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]` → guarded `isinstance` block in `main` (line ~39), `errors="replace"` kept.
- No other file touched; `src/arena/__main__.py` left alone.

Every call keeps its original arguments. No `hasattr`/`# type: ignore` remains on a `reconfigure` call in the three files (verified by grep: only the three guarded calls, one per file).

### QA

| Command | Outcome |
| --- | --- |
| `uv run ruff check src/audit/text_vs_code.py tests/rulings.py scripts/kiro_memories.py` | `All checks passed!` (exit 0) |
| `uv run mypy src/audit/text_vs_code.py tests/rulings.py scripts/kiro_memories.py` | `Success: no issues found in 3 source files` (exit 0) |
| `uv run pytest -q tests/test_text_vs_code.py` | `8 passed in 27.97s` (exit 0) — re-run after restoring the anti-vacuity revert |
| `uv run python -m tests.rulings arborec` | exit 0, 55 lines printed; UTF-8 intact (`Ω`, `ł`, typographic dashes render) |
| `npx --yes pyright src/audit/text_vs_code.py tests/rulings.py scripts/kiro_memories.py` | `0 errors, 0 warnings, 0 informations` (exit 0) — no unresolved-import noise this run, pyright picked up `.venv` |

Skipped: nothing. Frontend QA not applicable (no frontend file changed).

### Anti-vacuity

Pure refactor with unchanged runtime behaviour (same `reconfigure` call, only the guard type narrows), so the acceptance check is pyright, not a new pytest. Verified pyright actually observes the change by temporarily reverting all three guards with the edit tool:

1. Reverted state (`hasattr` back in `text_vs_code.py`, `# type: ignore` back in the other two), pyright exit 1:
   `src/audit/text_vs_code.py:850:20 - error: Cannot access attribute "reconfigure" for class "TextIO"` / `Attribute "reconfigure" is unknown (reportAttributeAccessIssue)` → `1 error, 0 warnings, 0 informations`.
   The other two files stayed clean in that run only because the restored `# type: ignore` comments suppressed the same error there — the ignore was masking the identical pyright error the ticket names.
2. Restored state (final): `0 errors, 0 warnings, 0 informations`, plus ruff/mypy/pytest/rulings all green as tabled above.

Revert done by editing only the three files; no `git stash`/`checkout`/`reset`.

### Open questions

None.
