# Two blocks open, two sessions in parallel (updated 2026-12-07, midday)

Two orchestrator sessions run at the same time on this tree. **Session A (animations) owns `frontend/`**;
**session B (PAX) owns `src/`, `tests/`, `assets/` and PAX tickets.** Neither touches the other's files; each
stages only its own files by explicit path (never `git add .`), and runs `git status` before every commit.
Shared files: `docs/PROGRESS.md` (append only, re-read right before writing) and this file (edit only your own
section).

## A. Faction animations - units and heroes only (session A closed; next animation session starts here)

**Start a NEW session from this section.** Fresh Claude limit: the user allows several designers at once.

Committed 2026-12-07: `0288b20e` (T-0163, T-0165-T-0168), `b76154f2` (T-0169 shots on hull), `358e4d03`
(T-0164 Orchestra, T-0162 Lyra Keen + Ipswitch), `f2cae4c6` (R64/LORE rows), `7f75dd88` (T-0160/T-0161 accepted,
scope rule), `d0c5e3b1` (T-0170 Saturn Engine entrance, T-0171 `/dev/units/wall`, T-0173 dreadnought death +
heavy-death scaffold). All accepted by the user.

To do, in order:
1. **T-0174 war sun death** and **T-0175 flagship death** - two `designer`s in parallel. Each edits only its own
   `frontend/src/domains/battle/deaths/{WarSunDeath,FlagshipDeath}.*`; the scaffold contract is in T-0173
   `## Result`. Preview `/dev/units?view=death` (heavy row has the slots). Show frames to the user, commit.
2. **T-0172 Ipswitch "ships taken" fact - rework** (`builder`): the uncommitted diff is in the tree (mentak.py,
   Mentak/activity tests, KeyMoments keyMoments/heroBattleFx/signatureMoments, describeActivity + new
   `describeActivity.mentak.test.tsx`). Reviewer found a HIGH bug: any hero's later note now replays its hero
   scene (7+ heroes). Findings and the fix direction are in the ticket "Review findings". Send the builder the
   ticket, re-run `reviewer`, then commit. These backend files sit next to session B's work: stage by path only.

Decisions (user, 2026-12-07):
- Units and heroes only; tone rule `docs/ANIMATIONS.md`. Mechs and flagships never get special animations;
  only the flagship death (scope rule in `docs/ANIMATIONS.md`). Cronos/Tallin Hollow readying is not drawn.
- Heavy deaths: dreadnought, war sun, flagship - each a different animation, ~2.45 s (`DYING_MS` unchanged);
  small ships keep the flash. Map removal unchanged. Dreadnought blast phase ~0.76 s accepted.
- Far-relay shot looks (Exotrireme II ram, Exile II breach, Corsair blind spot, Prototype War Sun II slag rain)
  stay off the shooter by design.
- Tools: `/dev/units/wall` (all previews on one page), `npm run fx:geometry`, `npm run fx:sheets`.
## B. PAX - card batches (session B, running)

**2026-12-07 afternoon:** builders T-0126 and T-0119 run in parallel (split file ownership: agendas vs
promissory/production/tech/faction hooks; both append to R67). Builders run targeted tests only; the full suite,
ruff and mypy run once at the end (user decision: long tests last). Read-only in parallel: `reviewer` on T-0116 and
T-0130, `rulings` report for the Tyrant's Lament / Plenary Orbital immunity ticket (not written yet).

**The 00:52 night run produced nothing:** T-0116 and T-0130 are still `review`, T-0119 and T-0126 still `open`,
no new PAX commits. Start from `docs/tickets/QUEUE.md`, then in order:

1. T-0116 independent review: run `reviewer` on `98c3eee^..b399f469` (T-0116 files), fix findings via
   `builder`, close.
2. T-0130 independent review (`cbf34d96`, small), close.
3. T-0126 (13 heavy Absol agendas) and T-0119 (15 promissory notes): big batches, DeepSeek `builder`, one at a
   time, `reviewer` after each.
4. New ticket: per-unit immunity for Tyrant's Lament (all anomaly effects; action cards; own faction abilities
   and technologies) and Plenary Orbital (opponent's action cards). Rulings check first.
5. Small follow-ups in QUEUE.md "Follow-ups".

Earlier decisions and open questions (T-0125 decision 13 Nexus Sovereignty / Mallice; T-0116 and T-0125
"Decisions for review"): `git show c15e7f18:docs/handoff/ACTIVE.md` sections "Decyzje" and "Otwarte pytania".

Rules for session B: DeepSeek workers only (`builder`, `reviewer`, `rulings`, `scribe`), no `designer`. Every
card ticket gets a `rulings` report first. Backend QA per AGENTS.md; skip `tests/engine` unless touched. A UI pop-up
a card needs is a separate ticket for later, not a frontend edit now (session A owns `frontend/`).

## Tree

- Root debris (untracked): `own.patch`, `paxdump.txt`, `paxdump2.txt`, `tmp_pax_debug.py` - builder debris,
  delete after a glance; `tmp_cmd_scan.py`, `tmp_cmd_scan2.py` belong to another session - leave them.
- `frontend/test-results/` stills and sheets are not committed.
