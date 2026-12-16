"""Guard: every ticket in ``docs/tickets`` keeps the harness contract.

The orchestrator writes tickets, the workers implement them, so a malformed
ticket silently derails a whole block. This guard checks the parts a worker
relies on: frontmatter fields, id/filename agreement, allowed statuses, the
required sections in order, at least one real QA command, and a ``## Result``
on every finished ticket.

It also protects the parts that derail a live block: a ``## QA`` path that does
not exist (unless declared ``+`` in ``## Steps`` as a file the ticket creates),
a ``blocked`` ticket with no ``## Question``, a ``review`` ticket that still
carries one, and more than one ``## Result`` heading.

Path checks run for executable statuses only (``open``, ``in-progress``,
``blocked``); ``review`` and ``done`` are history. ``## Steps`` paths are not
checked: a step may name a file owned by an open prerequisite ticket.

Keep it cheap: no YAML dependency, only the flat ``key: value`` frontmatter that
``docs/tickets/README.md`` documents.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

TICKET_DIR = Path(__file__).resolve().parents[1] / "docs" / "tickets"
TEMPLATE = TICKET_DIR / "_TEMPLATE.md"
REPO = TICKET_DIR.parents[1]

STATUSES = frozenset({"open", "in-progress", "review", "blocked", "done"})
OWNERS = frozenset({"builder", "designer", "orchestrator", "scribe", "rulings"})
SCOPES = frozenset({"backend", "frontend", "rules", "docs", "mixed"})
FIELDS = ("id", "title", "status", "owner", "scope", "created")
HEADINGS = ("## Goal", "## Context", "## Steps", "## Done when", "## QA", "## Out of scope")
QA_COMMANDS = ("uv run ", "npx ", "npm ", "git ")
EXECUTABLE = frozenset({"open", "in-progress", "blocked"})

ID_RE = re.compile(r"^T-\d{4}$")
FILENAME_RE = re.compile(r"^(T-\d{4})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
RESULT_RE = re.compile(r"^## Result\b", re.MULTILINE)
PATH_RE = re.compile(
    r"(?<![\w/])(\+)?((?:src|tests|frontend/src|docs|assets)/[^\s`'\"()\[\],;]+?\.(?:py|ts|tsx|json|md))"
)
PLACEHOLDER_CHARS = frozenset("<>{}*")



def _ticket_files() -> list[Path]:
    return sorted(path for path in TICKET_DIR.glob("T-*.md") if path.is_file())


def _split_frontmatter(path: Path) -> tuple[dict[str, str], str]:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if not lines or lines[0] != "---":
        raise ValueError(f"{path.name}: frontmatter must start on line 1")
    try:
        end = lines.index("---", 1)
    except ValueError as exc:
        raise ValueError(f"{path.name}: frontmatter is never closed") from exc

    fields: dict[str, str] = {}
    for number, line in enumerate(lines[1:end], start=2):
        key, separator, value = line.partition(":")
        if not separator:
            raise ValueError(f"{path.name}:{number}: expected 'key: value'")
        fields[key.strip()] = value.strip()
    return fields, "\n".join(lines[end + 1 :])


def _sections(body: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in body.splitlines():
        if line.startswith("## "):
            current = line.strip()
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    return {heading: "\n".join(lines).strip() for heading, lines in sections.items()}


def _common_errors(path: Path, fields: dict[str, str], body: str) -> list[str]:
    errors: list[str] = []

    for field in FIELDS:
        if not fields.get(field):
            errors.append(f"{path.name}: missing frontmatter field '{field}'")

    ticket_id = fields.get("id", "")
    if ticket_id and not ID_RE.match(ticket_id):
        errors.append(f"{path.name}: id '{ticket_id}' is not T-<four digits>")

    status = fields.get("status", "")
    if status and status not in STATUSES:
        errors.append(f"{path.name}: status '{status}' is not one of {sorted(STATUSES)}")

    owner = fields.get("owner", "")
    if owner and owner not in OWNERS:
        errors.append(f"{path.name}: owner '{owner}' is not one of {sorted(OWNERS)}")

    scope = fields.get("scope", "")
    if scope and scope not in SCOPES:
        errors.append(f"{path.name}: scope '{scope}' is not one of {sorted(SCOPES)}")

    created = fields.get("created", "")
    if created:
        try:
            date.fromisoformat(created)
        except ValueError:
            errors.append(f"{path.name}: created '{created}' is not YYYY-MM-DD")

    positions = [body.find(f"{heading}\n") for heading in HEADINGS]
    missing = [
        heading for heading, position in zip(HEADINGS, positions, strict=True) if position < 0
    ]
    if missing:
        errors.append(f"{path.name}: missing sections {missing}")
    elif positions != sorted(positions):
        errors.append(f"{path.name}: required sections are out of order")

    qa = _sections(body).get("## QA", "")
    if qa and not any(line.strip().startswith(QA_COMMANDS) for line in qa.splitlines()):
        errors.append(f"{path.name}: '## QA' lists no runnable command")

    return errors


def _declared_new_files(body: str) -> set[str]:
    """Paths marked ``+path`` in ``## Steps``: created by this ticket."""
    steps = _sections(body).get("## Steps", "")
    return {match.group(2) for match in PATH_RE.finditer(steps) if match.group(1)}


def _path_errors(path: Path, status: str, body: str) -> list[str]:
    if status not in EXECUTABLE:
        return []

    qa = _sections(body).get("## QA", "")
    declared = _declared_new_files(body)
    errors: list[str] = []
    for match in PATH_RE.finditer(qa):
        created, ref = match.group(1), match.group(2)
        if created or ref in declared:
            continue
        if any(char in ref for char in PLACEHOLDER_CHARS):
            continue
        if not (REPO / ref).exists():
            errors.append(
                f"{path.name}: '## QA' names a missing file {ref} "
                "(mark it '+path' in '## Steps' if this ticket creates it)"
            )
    return errors


def _question_errors(path: Path, status: str, body: str) -> list[str]:
    question = _sections(body).get("## Question", "")
    if status == "blocked" and not question:
        return [f"{path.name}: a blocked ticket needs a non-empty '## Question'"]
    if status == "review" and question:
        return [f"{path.name}: answer the '## Question' before moving to review"]
    return []


def _result_errors(path: Path, body: str) -> list[str]:
    headings = RESULT_RE.findall(body)
    if len(headings) > 1:
        return [
            f"{path.name}: {len(headings)} '## Result' headings; keep one "
            "and put later rounds under it as '### Attempt 2 - <reason>'"
        ]
    return []


def _ticket_errors(path: Path) -> list[str]:
    try:
        fields, body = _split_frontmatter(path)
    except ValueError as error:
        return [str(error)]

    errors = _common_errors(path, fields, body)
    status = fields.get("status", "")
    errors.extend(_path_errors(path, status, body))
    errors.extend(_question_errors(path, status, body))
    errors.extend(_result_errors(path, body))

    match = FILENAME_RE.match(path.name)
    if match is None:
        errors.append(f"{path.name}: filename must be T-<four digits>-<kebab-slug>.md")
    elif match.group(1) != fields.get("id"):
        errors.append(f"{path.name}: filename id and frontmatter id differ")

    if fields.get("status") == "done" and not _sections(body).get("## Result"):
        errors.append(f"{path.name}: a done ticket needs a non-empty '## Result'")

    return errors


def test_ticket_ids_are_unique() -> None:
    ids: list[str] = []
    for path in _ticket_files():
        try:
            fields, _ = _split_frontmatter(path)
        except ValueError:
            continue
        ids.append(fields.get("id", ""))

    duplicates = sorted({ticket_id for ticket_id in ids if ids.count(ticket_id) > 1})
    assert not duplicates, f"duplicate ticket ids: {duplicates}"


def test_tickets_follow_the_contract() -> None:
    errors: list[str] = []
    for path in _ticket_files():
        errors.extend(_ticket_errors(path))
    assert not errors, "\n".join(errors)


def test_template_is_well_formed() -> None:
    assert TEMPLATE.is_file(), "docs/tickets/_TEMPLATE.md is missing"
    fields, body = _split_frontmatter(TEMPLATE)
    errors = _common_errors(TEMPLATE, fields, body)
    assert not errors, "\n".join(errors)


def _write_ticket(
    directory: Path,
    *,
    status: str,
    steps: str = "1. `tests/test_tickets.py` - untouched",
    qa: str = "```bash\nuv run pytest -q tests/test_tickets.py\n```",
    result: str = "",
    question: str = "",
) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "T-9999-guard-case.md"
    path.write_text(
        f"""---
id: T-9999
title: Guard case
status: {status}
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

x

## Context

x

## Steps

{steps}

## Done when

x

## QA

{qa}

## Out of scope

x
{question}
{result}
""",
        encoding="utf-8",
    )
    return path


def test_qa_path_must_exist_or_be_declared_in_steps(tmp_path: Path) -> None:
    ghost = "tests/test_ghost_guard_case.py"
    sharp_qa = f"```bash\nuv run pytest -q {ghost}\n```"

    missing = _write_ticket(tmp_path / "missing", status="open", qa=sharp_qa)
    errors = _ticket_errors(missing)
    assert any("missing file" in error and ghost in error for error in errors)

    declared = _write_ticket(
        tmp_path / "declared", status="open", steps=f"1. `+{ghost}` - new", qa=sharp_qa
    )
    assert not [error for error in _ticket_errors(declared) if "missing file" in error]

    historical = _write_ticket(
        tmp_path / "done", status="done", qa=sharp_qa, result="\n## Result\n\nx\n"
    )
    assert not [error for error in _ticket_errors(historical) if "missing file" in error]


def test_blocked_needs_a_question_and_review_forbids_it(tmp_path: Path) -> None:
    blocked = _write_ticket(tmp_path / "blocked", status="blocked")
    assert any("## Question" in error for error in _ticket_errors(blocked))

    question = "\n## Question\n\nWhich one?\n"
    asked = _write_ticket(tmp_path / "asked", status="blocked", question=question)
    assert not [error for error in _ticket_errors(asked) if "## Question" in error]

    reviewed = _write_ticket(tmp_path / "reviewed", status="review", question=question)
    assert any("## Question" in error for error in _ticket_errors(reviewed))


def test_only_one_result_heading(tmp_path: Path) -> None:
    one = _write_ticket(tmp_path / "one", status="done", result="\n## Result\n\nx\n")
    assert not _result_errors(one, one.read_text(encoding="utf-8"))

    two = _write_ticket(
        tmp_path / "two",
        status="done",
        result="\n## Result\n\nx\n\n## Result\n\ny\n",
    )
    assert _result_errors(two, two.read_text(encoding="utf-8"))

