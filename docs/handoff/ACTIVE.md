## Stan
Orchestrator session 2026-12-16 done: T-0622..T-0630, T-0596 and T-0629 committed (reviewer APPROVE, QA green); only the PROGRESS Block 86 entry is uncommitted. Session ended by user request — start the next block in a fresh session.

## Zrobione
- Committed: T-0622 6455fff8, T-0630 4db584af, T-0626 38ccc697, T-0628 c1cdde10, T-0627 121d43e4, T-0624 062546e7, T-0623 3cd7fe91, T-0625 a2999003, T-0596 81fa0c5a (designer, 2 attempts, Opus shot check OK), T-0629 030174f2 (full non-engine suite 11333 passed, ruff+mypy src tests clean), plus a8a04a57 (BOM strip).
- PROGRESS Block 86 entry written by scribe, uncommitted in `docs/PROGRESS.md`.

## Do zrobienia
- Designer lane, one at a time (Opus; ask user /usage first): T-0566 -> T-0567 -> T-0568 -> T-0570 -> T-0571 -> T-0572 -> T-0607 -> T-0608 -> T-0582 -> T-0586 -> T-0587 -> T-0590 -> T-0609 -> T-0618 -> T-0631; every brief cites `docs/UI_DECISIONS.md` (f).
- Builders: T-0569 (after T-0567, T-0568), T-0588 (after T-0572) -> T-0589 (after T-0569).
- Then T-0574 re-sweep, T-0257 nights — never together. T-0619/T-0620 stay blocked (user writes briefings from `docs/briefing/drafts/`).
- Backend restart needed before manual play (T-0625 web-data fields).
- Director residuals, not ticketed: T-0596 Winnu 1366 "More below" cue sits over the first tech card text; ~130 px empty under ship chips in the home column at 1920 (secret column sets height); `VariantStageOneCard` duplicates ObjectiveDetailsCard because its lookup is static-only (make it variant-aware); `.homeStatus` reserves 2 lines only; `zoom` falls back in old Firefox.
- Nits: T-0627 minFontSize test does not pin `--text-data >= 12px`; T-0626 `docs/briefing/README.md` lacks one line that the file name must match the frontmatter faction; T-0624 setupSync parity test hardcodes GUEST_FIELDS; T-0629 `test_tickets` now tolerates a BOM (utf-8-sig).

## Decyzje
- Orchestrator never writes files with PowerShell `Set-Content -Encoding utf8` (adds BOM) — use `[IO.File]::WriteAllText`.
- Opus shot check is the real visual gate; SubQ reviewer missed a band covering text.

## Otwarte pytania
- Proposal: reviewer brief says "do not judge screenshots, code only" — user asked about this, not yet decided.
- ⚠️ ASSUMPTION: /usage asked once before each designer start (not sourced to a note).

## Pliki
docs/handoff/ACTIVE.md
docs/PROGRESS.md (uncommitted Block 86 entry)
docs/tickets/QUEUE.md (read only)
