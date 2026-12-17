---
id: T-0696
title: LORE_STYLE.md gains an "Openings" passage - printed leader cards rarely open on the leader's name
status: done
owner: scribe
scope: docs
created: 2026-12-17
---

## Goal

A writer working from `docs/LORE_STYLE.md` sees that printed TI4 flavour mostly opens on speech or on a scene,
and that the character enters later or by title. Today the guide does not say this, and the T-0688 DS leader map
opens on "<Name> verb-ed ..." in about half of its entries.

## Context

- User note 2026-12-17 (T-0688 checkpoint): DS leader lore opens on the leader's name far more often than the
  printed cards. Measured on the leader maps (orchestrator, `docs/handoff/ACTIVE.md`): official 15/90 open on the
  name and 35/90 on a quote; ours (`dsCardLore.ts` `leader`) 51/103 on the name and 12/103 on a quote.
- Guide: `docs/LORE_STYLE.md` §2 "The official voice" (lines 46-143), §4 "Leader" (lines 338-359), §6 checklist
  (lines 958-979), §7 process (lines 980+).
- Official examples: `uv run python scripts/lore_provenance.py --file cardLore --kind leader --provenance official --ids`
  lists the official leader ids; read their values in `frontend/src/entities/lore/cardLore.ts` `leader` map.
- **No quota** (T-0684 lesson, user decision): describe the pattern with examples; do not prescribe a share,
  a count or a ratio. The figures above may appear once as the reason for the passage, not as a target.

## Steps

1. `docs/LORE_STYLE.md` §2 - add an "Openings" passage: printed leader cards (and flavour in general) mostly open
   on someone speaking or on the scene; the named character arrives later, by title, or only in the signature.
   Quote 3-4 official openings verbatim (from `cardLore.ts`, provenance `official`) and 2 of our T-0688 openings
   as the contrast ("Name verb-ed ..."), with a short rewrite of each.
2. `docs/LORE_STYLE.md` §4 Leader - one line pointing to the passage.
3. `docs/LORE_STYLE.md` §6 checklist - one question: "Would this opening sit among the printed openings of the same
   kind, or does it start with the name like its neighbours do?"
4. `docs/LORE_STYLE.md` §7 - the whole-map read for each LORE-1 ticket (T-0689..T-0695) also checks openings
   across the map.

## Done when

- The passage exists with verbatim official examples and our contrast pairs; no numbers presented as a target.
- `uv run pytest -q tests/test_tickets.py` green.

## QA

```bash
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Any lore file under `frontend/`; other sections of the guide beyond the four edits above.

## Result

Only `docs/LORE_STYLE.md` changed. No frontend file was edited.

1. §2: the old "How official lines open" paragraph said most printed lines open on a named person. That
   contradicts the measured leader figures, so the new "**Openings.**" passage replaces it and keeps its
   valid parts: event under way, time hinge, and "almost never a setting or a faction summary", now with
   ids, plus `winnuagent` as printed name-first usage. Verbatim official openings (each id checked against
   `lore_provenance.py --provenance official --ids`): `muaathero` (scene, then the leader), `winnuhero`
   (someone else speaks first), `yssarilagent` (the leader is never named), `hacancommander` (only the
   listener is named), with a pointer to `keleresagent` for the signature case. Contrast pairs from the
   T-0688 `dsCardLore.ts` leader map: `vadenagent` (rewritten scene first) and `tnelisagent` (rewritten
   speech first). Both rewrites keep every fact of the original. The 51/103 and 15/90 figures appear once,
   as the reason for the passage. No target is set.
2. §4 Leader: one "Openings:" line after the pitfalls, pointing to §2.
3. §6: question 13 has the ticket's wording. The intro sentence now says "questions 9 and 13 need the
   entries around it", because 13 also needs the neighbours.
4. §7: new step 9 adds a last read of how each entry opens, across the whole map, for the LORE-1 tickets
   T-0689..T-0695.

Note: T-0697 rewrites the DS leader openings, so the two quoted `dsCardLore.ts` lines will no longer match
the file afterwards. The passage labels them "from the T-0688 map" so the dates stay clear, as §5 already
does for its anti-patterns.

QA: `uv run pytest -q tests/test_tickets.py`: 6 passed. Per instructions, e2e and the full suite were not
run.
