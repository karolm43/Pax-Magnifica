# PAX 1.1 rulings (our own)

Official TI4 has `docs/rules_tirules/` (tirules2.com). PAX 1.1 has no such corpus, so we write one. These
rulings apply **only in a PAX 1.1 game** (`decks.content_set == "pax-1.1"`; `pax-1.0` saves are rejected);
an official game never reads them. User decision 2026-12-07; texts from the Black Spectrum Beta 0.1 update,
user decision 2026-12-16.

Authority order inside a PAX game: card text in `assets/` (PAX entry) → `docs/rules_pax/` → `docs/rules_tirules/`
(for everything PAX did not change) → `docs/rules/R<NN>.md` (our summary; R67 = PAX).

## Files

Same names as `docs/rules_tirules/`: `C_<component>.md` (e.g. `C_relics.md`), `F_<faction>.md`, `R_<mechanic>.md`.
One `##` heading per card (the card's PAX name), optional `###` for a sub-topic.

## A point

```
- [A] <ruling, one sentence, English>
  src: card relics/<id>; tirules C_relics.md#<Heading>
```

- **Class** (first token):
  - `[A]` the official ruling carried over: the PAX card keeps the official text (or only numbers / an addition
    that does not touch this point). `src` must cite the official ruling's file and heading.
  - `[B]` analogy: no ruling for this card, but an official ruling for a component that works the same way.
    `src` cites that ruling and a one-line "why the same".
  - `[C?]` proposed new ruling: a new interaction nobody ruled on. Written with a one-line reasoning; it is
    **not** in force until reviewed. After review it becomes `[C]` (orchestrator decision, the card text
    decides it) or `[U]` (user decision, `src` includes `user 2026-MM-DD`).
- **`src`** (second line, mandatory, `; `-separated):
  - `card <category>/<id>` — a PAX entry in `assets/data/<category>/` (`<id>` = the entry's alias/id).
  - `tirules <file>#<heading>` — an existing file and `##` heading of `docs/rules_tirules/`.
  - `rules R<NN>.md §<n>` — our summary section.
  - `ticket T-<nnnn>` — a decision recorded in a ticket.
  - `user <date>` — the user's decision.
  - `absol-faq <heading>` — a heading of `docs/rules_pax/SOURCE_absol_faq.md` (transcript of the Absol mod's own
    rule changes and FAQ). For Absol components it is an official source and ranks above `[B]`/`[C]`/`[U]`: an
    Absol FAQ answer is `[A]`; a user decision that contradicts it goes back to the user. Read it before drafting
    any Absol area.
- A point without a `src` that resolves is not a ruling. Never state a TI4 rule from memory.
- **Style (user decision 2026-12-07):** players read these points in the Rules browser (T-0188), so every
  ruling sentence is checked with the `humanizer` skill (`.agents/skills/humanizer/SKILL.md`) in the neutral
  reference register of the tirules: short plain sentences, active voice, no dashes, no stock AI words, no
  staging. The check never changes a rule's meaning, a card name, a number or a `src` line; class tags and `src`
  stay as they are.

## Open questions

Each file ends with `## Open questions`: numbered questions for the user, each naming the `[C?]` points it
would settle. Answers turn `[C?]` into `[U]`.

## Coverage

Guard: `tests/test_pax_ruling_coverage.py` (T-0209). Like tirules, every `[A]`, `[B]`, `[C]`, `[U]` point needs a
test or an explicit status. `[C?]` points are not coded and need neither.

- **Point id:** `<file>/<heading slug>/<index>`, e.g. `C_relics/dominus-orb/2`. The slug is the tirules one
  (trailing type parenthesis dropped, ASCII); the index counts every point of the section in file order,
  `[C?]` included, so promoting a `[C?]` keeps its id and inserting a point renumbers the ones after it.
- **A test** cites points with `@pax_ruling("<id>")` (import it from `tests/test_pax_ruling_coverage.py`).
- **No test yet:** an entry in `tests/pax_rulings_status.json` with `status` `covered-by-flow` (name the flow
  test), `not-engine` (the point has no engine path to prove) or `todo`, plus a `reason`.
- **Every `src` token** of an in-force point must resolve: `card`, `tirules`, `rules`, `ticket`, `absol-faq`,
  `user`. A `tirules` heading may drop the type parenthesis or the `o `/`x ` half marker.
- `## Open questions` and `## Implementation gaps` hold no points; a `⚠️ ASSUMPTION` bullet is not a point.
