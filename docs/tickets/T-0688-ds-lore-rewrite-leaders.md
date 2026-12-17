---
id: T-0688
title: Discordant Stars leader lore rewritten from scratch in the official card voice (Opus + humanizer)
status: done
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

Opening a Discordant Stars agent, commander or hero in the Codex or a PAX game shows a caption that could sit on a
printed TI4 leader card next to Berekar Berekon or Adjudicator Ba'al: one moment, one telling detail, a line
someone would actually say. Today the DS leader lore reads as stacked proper nouns and characters reciting their
own personality.

## Context

- **Writer: `builder` on Opus** - the orchestrator passes `model: "claude-agent/opus#medium"`. Load the
  `humanizer` skill first. Read `docs/LORE_STYLE.md` (T-0687) in full before writing a single entry; it is the
  only style authority. User request 2026-12-17 (block LORE-1, freeze exception): "you may throw everything out
  if you judge it bad".
- **Rewrite from scratch.** The director's and T-0687's verdict is that the current DS leader text is not worth
  editing. Do not paraphrase the old entry; read the facts, then write new. Keeping an old entry is allowed only
  when it already passes every checklist question in `docs/LORE_STYLE.md`.
- File: `frontend/src/entities/lore/dsCardLore.ts`, the `leader` map (lines 13-119 today, ~103 entries:
  agent / commander / hero, Ghemina has two heroes). The trailing `// Name (Faction)` comment tells who it is.
- Facts per leader: the DS asset leader item (`assets/data/leaders/ds.json`, and `blue_reverie.json` for the
  Blue Reverie reworks: name, title, ability text) and the faction entry in
  `frontend/src/entities/lore/dsFactionLore.ts` (read only; the user's curated lore and quotes; names of people
  and places come from here). Bentor `redacted` blocks stay unrevealed. The lore must not contradict the ability
  and must not restate it in rules words.
- **Names fixed by the user 2026-12-17:** the Mortheus hero is **Bayan** (as in `assets/data/leaders/ds.json`);
  "Bayari" is a typo. Fix the one string `quoteAuthor: "Bayari, Deep Magenta"` in `dsFactionLore.ts` to
  `"Bayan, Deep Magenta"` (the only allowed change in that file). The Ol'radin ore-crusher saboteur is
  **Typp Half-Ear** (`dsFactionLore.ts`), not "Knak Halfear" as in the current `olradincommander` entry.
  General rule (user 2026-12-17): when a card and `dsFactionLore.ts` spell a name differently, the faction lore
  wins - **Krill Drakkon** (not Kwill), **Kenn Tucc** (not Ken). Trailing `// card name` comments stay as they are.
- No quotas. Do not count words, speech shares or shapes; T-0684 did and the prose got worse. Vary form because
  the moment asks for it, judged by reading against official neighbours (`cardLore.ts` `leader` map, entries
  whose provenance is `official` in `uv run python scripts/lore_provenance.py --file cardLore --kind leader --provenance official --ids`).
- Work faction by faction (3 leaders together, so a faction's agent, commander and hero do not repeat one
  another), then read the whole map once top to bottom for cross-faction tics (same opener, same closer, same
  simile shape) and fix them.
- Guard: `frontend/src/entities/lore/dsCardLore.test.ts` (coverage: every DS component has lore). Keys, the
  trailing comments and the map structure stay exactly as they are; only string values change.
- **Reviewer: Opus in a fresh session, blind test** (user decision 2026-12-17; exception to the README "no
  review on Opus" rule, lore prose only - Muse Ember approved the failed T-0684 twice). The orchestrator builds
  the sample itself: ~20 random rewritten entries + ~10 official entries of the same kind (provenance
  `official`), shuffled, no ids, no labels; the answer key stays with the orchestrator. The reviewer gets only
  `docs/LORE_STYLE.md` and the shuffled list, and names every entry that would stand out on a printed card,
  with one line why. Every flagged entry of ours goes back to the writer; flagged official entries are noise
  and are noted, not acted on. A second round uses a fresh sample. No measurements. The same procedure applies
  to T-0689..T-0695.
- **User checkpoint (user decision 2026-12-17):** after this ticket passes review and is committed, the
  orchestrator stops and shows the user 10 entries (5 before -> after pairs + 5 more new ones) from
  `docs/audit/2026-12-17/lore/T-0688.md`. T-0689..T-0695 start only after the user's go-ahead; the user's
  notes go into `docs/LORE_STYLE.md` (scribe) before the next writer starts.

## Steps

1. Read `docs/LORE_STYLE.md`, then the official leader entries listed by the provenance command above.
2. `frontend/src/entities/lore/dsCardLore.ts` `leader` map - every value rewritten (or kept only if it passes the
   whole checklist), faction by faction, humanizer pass on each faction's three entries.
3. Whole-map read for repeated openers, closers and simile shapes across factions; fix.
4. `+docs/audit/2026-12-17/lore/T-0688.md` - ids kept unchanged (with one line why), and 8 before -> after pairs
   that show the change best.

## Done when

- Every DS leader entry passes the `docs/LORE_STYLE.md` checklist on the writer's read and the reviewer's
  sample; none of the DS failures quoted in the guide's anti-pattern section survives in any form.
- `dsCardLore.test.ts` green; keys and comments unchanged (`git diff` shows only string values in the
  `leader` map).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lore
npx vitest --run src/entities/lore
```

## Out of scope

- Every other map in `dsCardLore.ts` (T-0689, T-0690); `cardLore.ts`, `paxLore.ts`, `factionLore.ts`;
  `dsFactionLore.ts` except the one Bayan string above; lookup and coverage code.

## Result

Changed files:
- `frontend/src/entities/lore/dsCardLore.ts`: all 103 `leader` values rewritten from scratch, faction by faction,
  then a whole-map pass that removed a repeated "The admiral had..." opener, five "By <time>..." closers and
  pronouns guessed for leaders whose gender the sources do not give. None of the old entries was kept.
  `freesystemscommander` and `kortaliagent` use the guide's own section-5 fixes word for word.
- `frontend/src/entities/lore/dsFactionLore.ts`: `quoteAuthor: "Bayari, Deep Magenta"` -> `"Bayan, Deep Magenta"` (only change).
- `docs/audit/2026-12-17/lore/T-0688.md` (new): kept ids (none) and 8 before -> after pairs.

Facts used: card name, title and ability from `assets/data/leaders/ds.json`; people, places and customs from
`dsFactionLore.ts` (no Bentor `redacted` content: Hau, Benc and the Wayfinder are left out). No new named
people, worlds or institutions. Unnamed roles carry the signed quotes ("Federation picket commander", "border
survey log", "landing report, Gghurn Theta"). `olradincommander` no longer credits Knak Halfear with Typp
Half-Ear's sabotage.

QA (run in `frontend/`, this session):
- `npx tsc --noEmit -p tsconfig.app.json`: exit 0.
- `npx eslint src/entities/lore`: exit 0, no output.
- `npx vitest --run src/entities/lore`: 6 files, 36 tests passed (including `dsCardLore.test.ts` 5/5 and `dsFactionLore.test.ts` 3/3).
- `git diff -U0` on `dsCardLore.ts`: one hunk (`@@ -14,103 +14,103 @@` in `const leader`); a script confirmed that
  all 103 removed and added lines keep the same key prefix and trailing comment, with no other lines changed. The
  leader block has no em/en dashes, `--` or curly quotes.

### Anti-vacuity
Lore prose only. No behaviour changed and no test was added, so no anti-vacuity run applies. The existing
coverage guard `dsCardLore.test.ts` still passes.

Skipped: the blind Opus review and the user checkpoint belong to the orchestrator.

Attempt 1 open question (resolved in attempt 2 by the user decision of 2026-12-17: `dsFactionLore.ts` spelling
wins): Kwill/Krill Drakkon and Ken/Kenn Tucc.

### Attempt 2

Blind review flagged six sampled entries. All six were rewritten: `zealotshero`, `lanefircommander`,
`gledgehero`, `veldyragent`, `vadenagent`, `lanefirhero`.

I then read all 103 entries for the tics the reviewer named and rewrote the entries where they clustered:
- Deadline closers: `celdauriagent`, `celdaurihero`, `edynagent`, `florzenagent`, `gheminaherolady`, `ghotiagent`,
  `rohdhnahero`, `tneliscommander`, `vaylerianagent`, `veldyrhero`, `zealotsagent`, `bentorhero`. `axisagent`
  loses "by the end of the shift".
- Document read, flat act, quiet consequence: `mirvedaagent`, `nivynagent`, `cymiaecommander`.
- Trader's catch: `axishero`, `nokaragent`, `rohdhnacommander`, `vadenagent`. Only `axisagent` still uses "invoice";
  `kolleccagent` and the `bentorcommander` advertisement remain as the other merchant voices.
- Habit statements: `gledgehero`, `veldyragent`, `mykomentorihero`, `rohdhnacommander`.
- Counted-surplus endings: `ghotiagent`, `khraskcommander`, `lizhoagent`.

Several rewrites move toward the under-used registers. Dread: `nivynagent`, `ghotiagent`, `mykomentorihero`,
`cymiaecommander`, `zealotshero`. Zeal: `zealotsagent`. Warmth: `celdauriagent`, `celdaurihero`, `edynagent`,
`gledgehero`. Cold: `veldyrhero` (edict form), `axishero`, `tneliscommander`.

Name spellings (user decision 2026-12-17, `dsFactionLore.ts` wins; trailing `// card name` comments unchanged):
`nivynhero` now says "King Krill Drakkon", `bentorhero` "Kenn Tucc", `rohdhnahero` "Roh'vhin Dhna Mk4".
I checked every leader name used in the map against `dsFactionLore.ts`. Mismatches between card and faction lore:
- Kwill Drakkon (card) / Krill Drakkon (lore): lore spelling used.
- Ken Tucc (card) / Kenn Tucc (lore): lore spelling used.
- Roh'Vhin Dhna mk4 (card) / Roh'vhin Dhna Mk1..Mk4 (lore): lore spelling used. The lore is not consistent with
  itself either; it also writes "Roh'vhn Dhna Mk3" (line 1177).
- Title formatting only, no change needed: "Midir - Living Will" (card) / "Midir, The Living Will" (lore);
  "Ygegnad, The Thunder" (card) / "Ygegnad, the Thunder" (lore). Entries follow the lore.
- Bayari / Bayan: fixed in attempt 1.
- Not a leader name: the Augers lore text writes "Augurs" several times, while the faction name is "Augers".

Audit file: regenerated. The `khraskcommander` "after" text changed; the other seven pairs are unchanged.

QA (attempt 2, `frontend/`, this session): `npx tsc --noEmit -p tsconfig.app.json` exit 0; `npx eslint src/entities/lore`
exit 0; `npx vitest --run src/entities/lore` 6 files, 36 tests passed. The diff check still shows 103 -/+ lines in
one hunk of the `leader` map, every key and trailing comment identical, and no em/en dashes, `--` or curly quotes.

### Attempt 3

Blind round 2 flagged three entries, now rewritten:
- `veldyrhero`: now a signed quote ending " - Chairman Auberon Elyrin"; the title names who he is.
- `veldyragent`: "still singed" now belongs to Morden, and the signing is the last beat.
- `kolleccagent`: Dust buys the shard cheaply and sells it at a large markup, so the turn is clear.

Cross-entry tics:
- (a) `vadenagent` is now a scene with a narrator's closing line; `vadencommander` is a signed clan saying. Only `gledgehero` keeps the "title said" ending.
- (b) `mortheusagent` drops the double joke; `mortheuscommander` keeps the reflection.
- (c) `rohdhnacommander` no longer closes on "Then...".

The audit file is unchanged: none of these ids is among its 8 pairs.

QA (attempt 3, `frontend/`, this session): `npx tsc --noEmit -p tsconfig.app.json` exit 0;
`npx eslint src/entities/lore` exit 0; `npx vitest --run src/entities/lore` 6 files, 36 tests passed. The diff
against HEAD is 7 -/+ lines, all in the `leader` map; keys and trailing comments are identical, and there are no
em/en dashes, `--` or curly quotes.
