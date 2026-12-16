---
id: T-0615
title: Faction briefing - markdown format, parser, GET endpoint and source guard
status: open
owner: builder
scope: mixed
created: 2026-12-15
---

## Goal

Every faction can have a written briefing (how you play it, what makes it different, rules and edge cases to remember,
traps) kept as one markdown file per faction. The server serves it as structured data, and a guard proves that every
"rule to remember" points at a real ruling. This ticket builds the format, the parser, the endpoint and the guard;
the content comes in T-0616, T-0619 and T-0620.

## Context

- User request 2026-12-15: after setup each player gets a briefing about their faction - important things, how it
  works, edge cases, rules. User answers: a window after the intro plus on demand; content = written text + data,
  written by `scribe` from the rulings and reviewed by the user; official factions with `F_*.md` first, DS later.
- Rulings authority: `docs/rules_tirules/F_<name>.md`, `C_*.md`, `R_*.md`; components are `## <Heading>` sections
  with bullets (e.g. `docs/rules_tirules/F_creuss.md:14` `## Slipstream`, `F_hacan.md:62` `## Auto–Factories
  (Breakthrough)` with an en dash). Heading matching must reuse the dash/quote normalisation of
  `src/core/rules_content.py:115` and `:513` (do not write a second normaliser).
- Precedent for docs read by the server: `src/config.py:24` `RULES_DIR`, `src/api/routers/rules.py:24,68`
  (`rules_content.load_index(config.RULES_DIR, ...)`). Find how the release bundle ships `docs/rules_tirules` (grep
  the release / packaging script for `rules_tirules`) and ship `docs/briefing` the same way.
- Faction id -> file: `docs/briefing/<faction_id>.md`; fallback `<short_name lower>.md` (Keleres variants
  `keleresm/x/a` share `keleres.md`; `FactionDef.short_name` at `src/core/models.py:143`). Faction id -> ruling file
  is free per bullet (the tag names the file), e.g. `ghost` uses `F_creuss`.
- Endpoint is read-only static data: no `actor` needed (same as `GET /factions/{id}`, `src/api/routers/game.py:275`;
  `tests/test_actor_guard.py` covers mutating routes only - confirm it stays green).

### Format (`docs/briefing/<faction_id>.md`)

```markdown
---
faction: ghost
---
# The Ghosts of Creuss
> One-line identity, at most 160 characters.

## How you play
- 3 to 5 bullets: the game plan and what to aim for in the first rounds.

## Your edge
- 2 to 5 bullets: the components that make the faction different, each naming the component in *italics*.

## Rules to remember
- 3 to 8 bullets, each ending with a source tag [F_creuss#Slipstream].

## Watch out
- 2 to 4 bullets: common mistakes and what opponents do against you; a source tag is optional.
```

Source tag = `[<file stem>#<exact ## heading>]`, file in `docs/rules_tirules/` (or `docs/rules_pax/` for PAX-only
points); the heading must exist in that file (normalised compare).

## Steps

1. `+docs/briefing/README.md` - the format above, the tag rule, "English, plain words, no rule without a tag in
   Rules to remember, no numbers that are not in `assets/`".
2. `src/config.py` - `BRIEFING_DIR = PROJECT_ROOT / "docs" / "briefing"`.
3. `+src/core/faction_briefing.py` - frozen dataclasses (`BriefingItem(text, source_file, source_heading)`,
   `BriefingSection(key, heading, items)`, `FactionBriefing(faction, title, tagline, sections)`);
   `parse_briefing(text) -> FactionBriefing` (raises `ValueError` with the line on a format error);
   `load_briefing(directory, faction_id, short_name) -> FactionBriefing | None`; `resolve_source(rules_dirs, file,
   heading) -> bool`. Pure, no HTTP. Inline `*italics*` stay as markdown in `text` (the frontend renders them).
4. `src/api/schemas/setup.py` - mirror DTOs; `src/api/routers/game.py` - `GET /factions/{faction_id}/briefing`
   (404 "No briefing for that faction yet." when missing or faction unknown).
5. `+tests/test_faction_briefing.py` - parser on an inline sample (sections in order, item counts, tags split,
   en-dash heading resolves via the shared normaliser, bad tag / missing section -> `ValueError`); endpoint 200 for a
   temp briefing dir (monkeypatch `config.BRIEFING_DIR`), 404 for none, Keleres variant falls back to `keleres.md`;
   GUARD: every `docs/briefing/*.md` except `README.md` parses, its `faction` is a known faction id or short name,
   and every tag resolves - this test runs over the real folder (zero files today = trivially green).
6. Release packaging file found in Context - add `docs/briefing` next to `docs/rules_tirules`.
7. `docs/README.md` - one index line for `docs/briefing/`.

## Done when

- `GET /factions/ghost/briefing` returns the structured briefing once a file exists; 404 otherwise.
- `tests/test_faction_briefing.py` green; anti-vacuity: a sample with a wrong heading tag must fail the guard.

## QA

```bash
uv run pytest -q tests/test_faction_briefing.py tests/test_api.py tests/test_actor_guard.py
uv run ruff check src/core/faction_briefing.py src/config.py src/api/schemas/setup.py src/api/routers/game.py tests/test_faction_briefing.py
uv run mypy src/core/faction_briefing.py src/config.py src/api/schemas/setup.py src/api/routers/game.py tests/test_faction_briefing.py
```

## Out of scope

- Briefing content (T-0616, T-0619, T-0620), any frontend (T-0617, T-0618), DS factions.
- New route: the orchestrator tells the user to restart the backend before manual play.
