---
id: T-0723
title: Lore guide and humanizer record the user's verdict - old official lore is the model, punchlines must earn their place, a sample before every bulk run
status: done
owner: scribe
scope: docs
created: 2026-12-19
---

## Goal

Any future lore writer reads in `docs/LORE_STYLE.md` that the user rejected the LORE-1 rewrites of the
official-game lore and kept the older captions, that the Discordant Stars rewrites were accepted, that a
punchline ending is fine but every LORE-1 punchline was the same bad kind (a narrator's wink, comment or
restatement), and that no lore ticket writes a whole set before the user has approved a sample. The humanizer
skill stops waving that kind of ending through.

## Context

- User decisions 2026-12-19 (director session, Polish):
  - "odrzucilem caly lore do base game prawie ... wszystko co napisaly ostatnie tickety jest zle; dla DS wzialem
    bo jest lepiej, ale starszy content w cardLore byl lepszy".
  - "te puenty to nie jest cos zlego, ale wszystkie byly zle" - punchlines are allowed; the ones written were all bad.
  - "daj zawsze, zebym dostal probke przed pisaniem wszystkich lorow" - always a sample to the user before a bulk run.
- What happened, from git: `frontend/src/entities/lore/cardLore.ts` at `7091eadd` equals `0238ec7e`
  (2026-12-17, before T-0691..T-0693) except 3 changed lines and ~95 entries that did not exist before. The
  official-content rewrites in `5a1be0e8` (T-0691), `0633893b` (T-0692) and `8e8a583d` (T-0693) were rejected;
  `dsCardLore.ts` keeps the rewrites of T-0688..T-0690.
- Measurement by the director (heuristic: last sentence of at most 12 words and under 60% of the sentence
  before it), over entries with 2+ sentences: official flavour in `assets/` (325 texts) 25% end on such a short
  beat; our `cardLore.ts` 21%; `dsCardLore.ts` 21%; `paxLore.ts` 33%. Official short endings carry something:
  a character's line or reaction, or a new fact (`"The Muaat reject your proposal."`,
  `Magmus hated everything about him.`, `Still, she found the posturing...amusing.`). The rejected ones only
  comment on the scene (`The walker stood up.`, `Dividends, first.`, `"Billing it as a survey."`).
- Why the humanizer did not catch them (director finding 2026-12-19): it flags one-line closers
  (`.agents/skills/humanizer/SKILL.md:87`), but its "Pax Magnifica Lore Mode" switches the check off for lore:
  `SKILL.md:536` passes "a short deflating last beat" and `SKILL.md:546` calls "an observer's dry last word" the
  official voice and "not a §2 closer". The guide's section 3 also opens with the punchline form, so writers
  used it as the default. The reviewer was Opus judging Opus text (same-family preference bias).
- Guide sections to touch: section 3 (`docs/LORE_STYLE.md:195`), section 5 anti-patterns (`:793`), checklist
  item 8 (`:1021`), section 7 process (`:1031-1077`). Ticket rules: `docs/tickets/README.md` (the LORE-1
  exception paragraph near the top).

## Steps

1. `docs/LORE_STYLE.md` - add after the intro, before section 1, a short "User verdict 2026-12-19" paragraph:
   the official-game entries in `cardLore.ts` as they stand at `7091eadd` are the house reference for official
   content; the LORE-1 rewrites of official content were rejected; the DS rewrites stay. Quote two or three
   current `cardLore.ts` entries the user kept as examples of the wanted voice (quote exactly).
2. `docs/LORE_STYLE.md` section 3 - keep the punchline form, state it is one form among several and not the
   default; many official entries simply stop on the strongest image.
3. `docs/LORE_STYLE.md` section 5 - new anti-pattern "Empty closer": a short last sentence that only comments,
   winks, restates or tags the faction (the three rejected examples above), set against official short endings
   that add a fact, a consequence or a character's own words. Rule: a punchline stays when it adds something the
   scene has not shown yet; it is cut when it only tells the reader how to feel about what they just read.
   Also: punchline endings must not become the house shape - read the set and vary.
4. `docs/LORE_STYLE.md` checklist item 8 - extend: "...and if it ends on a short punchline, does that line add a
   fact, a consequence or a character's words, rather than comment on the scene?"
5. `docs/LORE_STYLE.md` section 7 - (a) LORE-1 is closed (T-0694, T-0695 cancelled by the user 2026-12-19); no
   ticket rewrites official-game entries in bulk without the user asking. (b) Replace "early calibration" with a
   hard **user sample gate**: every lore ticket first writes about 10 entries spread over its scope, stops
   (`status: blocked`, `## Question`), and the user approves or rejects them; the rest is written only after
   approval, with the user's notes applied. (c) Writer and reviewer come from different model families.
6. `.agents/skills/humanizer/SKILL.md` Lore Mode - narrow the two exemptions: line 536 keeps "the last line of
   dialogue that turns the scene" and a short last beat that adds a fact; line 546 keeps the flat report of
   something absurd; both state that a short last sentence that only comments, winks, restates or tags the
   faction is a §2 closer in lore too. Add "empty closers" to "Patterns that apply to lore in full". Touch
   nothing outside the Lore Mode section.
7. `docs/tickets/README.md` - rewrite the LORE-1 exception paragraph: lore prose tickets follow the user sample
   gate of `LORE_STYLE.md` section 7; writer and reviewer are from different model families (the Opus-reviews-Opus
   rule of 2026-12-17 is retired); the user's verdict on the sample is final.
8. Keep everything English, straight quotes, no em dashes (the guide's punctuation rule, `:1083`).

## Done when

- The places above say what Steps 1-7 describe; every quoted entry matches its file byte for byte (`rg -F`).
- No lore file is touched.

## QA

```bash
uv run pytest -q tests/test_tickets.py
git diff --stat
```

## Out of scope

- `frontend/src/entities/lore/**` (T-0724 handles the DS endings).
- Humanizer sections outside "Pax Magnifica Lore Mode (TI4)"; other README sections.

## Result

Changed `docs/LORE_STYLE.md` (User verdict 2026-12-19; section 3 punchline-is-one-form note; section 5 Empty closer
anti-pattern; checklist item 8; section 7 LORE-1 closure, user sample gate, model families),
`.agents/skills/humanizer/SKILL.md` (Lore Mode only: narrowed the §2 and understatement exemptions and added
empty closers to the lore-in-full patterns), and `docs/tickets/README.md` (LORE-1 exception paragraph only).
No lore file was touched. `.agents/skills/humanizer/SKILL.md` is listed in `.gitignore`, so it was edited in
place and does not appear in `git diff --stat`.

Quoted entries, all verified with `rg -F` (the endings quoted from `lanefir_mech`, `corporate_entity` and
`fortune_seekers` are substrings of their entries):

- `frontend/src/entities/lore/cardLore.ts:734` - `ghost_ship`
- `frontend/src/entities/lore/cardLore.ts:716` - `distinguished`
- `frontend/src/entities/lore/cardLore.ts:735` - `ghost_squad`
- `frontend/src/entities/lore/dsCardLore.ts:456` - `lanefir_mech` ("The walker stood up.")
- `frontend/src/entities/lore/dsCardLore.ts:364` - `corporate_entity` ("Dividends, first.")
- `frontend/src/entities/lore/dsCardLore.ts:288` - `fortune_seekers` ("Billing it as a survey.")
- `frontend/src/entities/lore/cardLore.ts:697` - `const_rider` ("Ciel was furious.")
- `frontend/src/entities/lore/cardLore.ts:726` - `fire_team` ("Backup had arrived.")
- `frontend/src/entities/lore/cardLore.ts:716` - `distinguished` ("Magmus hated everything about him.")
- `frontend/src/entities/lore/cardLore.ts:819` - `veto` ("The Muaat reject your proposal.")

QA: `uv run pytest -q tests/test_tickets.py` passed; `git diff --stat` shows `docs/LORE_STYLE.md` and
`docs/tickets/README.md` (plus files from a parallel session, untouched). Skipped: no code or lore files changed,
so no backend/frontend test suite was run.
