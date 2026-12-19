# Triage Labels

Custodian Engine tracks work through ticket frontmatter `status` in `docs/tickets/T-<nnnn>-<slug>.md` rather than GitHub labels:

| Canonical Role | Custodian Engine Mapping |
| --- | --- |
| `needs-triage` | Unqueued request / raw bug report in `bug_reports/` or conversation |
| `needs-info` | `status: blocked` with `## Question` (or unresolved `⚠️ ASSUMPTION`) |
| `ready-for-agent` | `status: open` in `docs/tickets/QUEUE.md` (validated by `tests/test_tickets.py`) |
| `ready-for-human` | `status: blocked` awaiting user decision in `## Question` |
| `wontfix` | Out of scope / closed without ticket (note reason in reply or spec) |
