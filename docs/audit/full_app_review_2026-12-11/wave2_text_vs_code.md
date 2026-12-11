# Wave 2 — text-vs-code leftovers (T-0342 step 2)

HEAD: `0f95b3077135ce4944824a1a62fe3002704d8467` (working tree dirty from a parallel
session; verdicts below describe the files as read on this tree). Read-only wave:
no code, test, ticket or status file changed; no test was run. Every verdict here
is a **suspect, not a finding** (precedent: `docs/audit/text_vs_code/SUMMARY.md:9-12`).

## 1. Packet verdicts for the two keys with no v2 row

### 1.1 `abilities:the_tribuni` — SUSPECT (split implementation)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| `abilities:the_tribuni` | suspect | "choose a Keleres hero that corresponds to an unused faction; take that faction's home system, command tokens, and control tokens" | `src/core/hooks/factions/keleres.py:266-283` registers `covers=abilities:the_tribuni` but implements technology choice, not the hero clause | The asset clause lives outside the hook system (`setup_service`); the registered effect implements a second, tirules-only mechanic under the same name. |

**Asset text.** `assets/data/abilities/other.json:114-118`: id `the_tribuni`, name
"The Tribunii", faction `keleres`, source `codex3`, permanentEffect "During setup,
choose a Keleres hero that corresponds to an unused faction; take that faction's
home system, command tokens, and control tokens. The unchosen Keleres heroes are
not used." No technology clause appears in the asset text.

**Rulings.** Two different sources describe two mechanics under this name:

- Hero/home: our own summary `docs/rules/R62.md:386` — "the variant chosen in the
  wizard IS the hero choice (each variant's data carries exactly one hero and its
  home system)"; mentor = faction whose `shortName` equals the variant-name suffix.
- Technologies: `docs/rules_tirules/F_keleres.md:6-9` (heading "The Tribunii"):
  chooses starting technology after all others; one unique technology means the
  Keleres starts with only one. `docs/rules/R16.md:32-34` adds "UP TO 2
  non-faction technologies OWNED by other players"; `docs/rules/R16.md:45-46` and
  `docs/rules/R62.md:386` record the user decision of 2026-11-30 fixing the amount
  at exactly 2 (fewer when fewer unique ones exist). The number 2 is **not** in the
  two tirules points (`F_keleres.md:8-9`) and not in the asset text; the code flags
  this itself at `src/core/hooks/factions/keleres.py:119`
  (`TRIBUNI_TECHS = 2  # RULES.md 16a (⚠️ ASSUMPTION: the reference card is not in the assets)`).

**Registered code.** The hook carrying `covers=f"abilities:{TRIBUNI}"`
(`keleres.py:87`, registration at `:266-270`, label "The Tribunii: starting
technologies"):

- `tribuni_options` (`keleres.py:233-244`): non-faction technologies owned by other
  players that the Keleres does not own yet.
- `_tribuni_ready` (`:247-250`): waits until Deepwrought's starting research is done,
  then requires a non-empty option list.
- `tribuni_inputs` (`:253-263`): mandatory multi-pick of `min(TRIBUNI_TECHS, len(options))`
  in the TechnologyOverlay, no "Auto".
- `the_tribunii` (`:271-283`): validates the pick count and calls
  `technology.add_setup_technologies`; docstring cites "the-tribunii 2".

The asset (hero) clause is implemented elsewhere, not under this `covers` id:

- `src/core/setup_service.py:395-413` `variant_mentor` derives the mentor faction
  from the variant name suffix ("The Council Keleres - Mentak" → `mentak`).
- `setup_service.py:416-426` `_require_unused_mentors`: an explicit variant whose
  mentor is seated raises `ValueError` ("choose the hero of an unused faction (The
  Tribunii)"); called from `_resolve_factions` at `:367`; a randomly assigned
  Keleres switches to a variant with an unused mentor (`:429-443` `_fitting_variant`).
- Faction data gives each variant exactly one hero and its own home system:
  `assets/data/factions/keleres.json:4-6,22-25` (`keleresm`, homeSystem `94new`),
  `:66-68,85-88` (`keleresx`, `92new`), `:128-130,148-151` (`keleresa`, `93new`).

**Tests.**

- Technologies: `tests/factions/test_keleres.py:162-178` (`@ruling("abilities:the_tribuni#1",
  "F_keleres/the-tribunii/1")`: options are the other players' non-faction techs,
  min=max=2, no `auto`, wrong count rejected); `:181-187` (one unique technology →
  starts with that one); API flow `tests/factions/test_flows_keleres.py:42-52`
  (`@covers("abilities:the_tribuni")`, tech pick only).
- Hero/home: `tests/factions/test_keleres.py:190-218`
  (`test_tribunii_bohater_nieuzywanej_frakcji`, tagged `abilities:the_tribuni#1..#3`):
  mentor mapping per variant, `_resolve_factions` raises when the mentor is seated,
  never picks `keleresa` when Argent is seated, each variant's bundle contains
  exactly its one hero, and `faction.home_system` is truthy. The command/control
  **tokens** sub-clause has no Tribunii-specific assertion (asserted only as part of
  generic setup, if at all).

**Why suspect, not match and not missing.** Functionally both halves exist: hero/home/
unchosen via the setup wizard variant (`setup_service.py:416-426` +
`keleres.json`), technologies via the registered hook (`keleres.py:266-283`). But
(a) the component id's registered effect does the mechanic the asset text never
mentions, while the mechanic the asset text states has no `covers` registration —
exactly the v1 mismatch row (`docs/audit/text_vs_code/SUMMARY.md:47`); (b) the "2"
rests on R16 + a user decision, flagged `⚠️ ASSUMPTION` in code
(`keleres.py:119`); (c) the tokens sub-clause is untested for this ability. A packet
reader keying on `covers` will re-raise this suspect until the two halves are
documented as one component or split.

### 1.2 `agendas:arbiter` — MATCH (one data tickler, one trigger note)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| `agendas:arbiter` (official) | match | "At the end of the strategy phase, the owner of this card may discard this card to swap 1 of their strategy cards with 1 of another player's" | `src/core/hooks/agendas_laws.py:283-290`; ready at `:237-243`; shared swap at `:267-280` | Card removed on use (`:290`), per official text. |
| `agendas:arbiter` (PAX) | match | "gives each other player who voted for them 1 promissory note … may spend 1 command token … and up to 8 influence to swap 1 of their strategy cards with a strategy card that has an initiative value equal to or less than the influence spent" | `src/core/hooks/agendas_pax_2.py:844-854` (notes), `:938-996` (paid swap); amounts parsed from card text by `src/core/card_amounts.py:202-214` | Law stays in play, once per strategy phase (`agendas_pax_2.py:989`); `mapText` says "equal" where `text1` says "equal to or less" — code follows `text1`. |

**Asset text.** Official: `assets/data/agendas/base.json:139-146` (alias `arbiter`,
"Imperial Arbiter", `text1` = elected player gains the card; at end of strategy
phase owner may **discard this card** to swap 1-for-1; `mapText` `:145`).
PAX-changed: `assets/data/agendas/absol.json:238-244` (`absol_arbiter`; `text1`
adds the promissory-note gift and "spend 1 command token from their strategy pool
and up to 8 influence … initiative value equal to or less than the influence spent";
`mapText` `:243` says "equal to the influence spent"). PAX overlay maps
`absol_arbiter` to `arbiter` (`assets/config/pax.json:348`) and the PAX agenda deck
contains `arbiter` (`assets/config/pax.json:410`), so both sets register under key
`agendas:arbiter` — the PAX hook is `variant=PAX` (`agendas_pax_2.py:845,946`).

**Rulings.** Official: `docs/rules_tirules/C_agendas.md:153-155` — in a 3- or
4-player game the owner chooses which strategy cards are swapped. PAX:
`docs/rules_pax/C_agendas.md:286-293` — [A] owner chooses which of their strategy
cards is swapped (carried from tirules); [C] law stays in play, once per strategy
phase (T-0124); [C] paying with a planet of higher influence than declared is
legal and the influence actually spent caps the target initiative (T-0124).
Neighbouring rulings exercised via the shared swap: trade goods stay with the
original chooser (`docs/rules_tirules/C_agendas.md` via Political Stability,
`tirules.json:889`), Public Disgrace cannot be played on an Arbiter take
(`tirules.json:1130`).

**Registered code.**

- Official (`src/core/hooks/agendas_laws.py`): `_arbiter_ready` `:237-243`
  (strategy phase, owner, `strategy_phase.next_strategy_picker(state) is None`,
  owner holds a strategy card); `_arbiter_inputs` `:246-264` (every mine×theirs
  pair as one choice, full card names); `swap_strategy_cards` `:267-280` (validates
  both holdings, swaps); registration `:283-290` on
  `STRATEGY_CARD_CHOSEN`/`AFTER`, optional, effect swaps then `remove_law`.
- PAX (`src/core/hooks/agendas_pax_2.py`): `arbiter_elected` `:844-854` queues one
  note per voter in vote order via `agenda_tally.queue_notes`
  (`src/core/agenda_tally.py:436-445`, "if able"); `_arbiter_limits` `:866-868`
  delegates to `card_amounts.arbiter_swap_amounts` (`card_amounts.py:202-214`,
  numbers parsed from the card text, raises on bad data); `_arbiter_pax_ready`
  `:871-887` (official ready + not used this phase + can spend a strategy token +
  cheapest target inside the influence cap and payable); `_arbiter_inputs`
  `:890-935` (own card choice, declared influence 1..cap, target choice filtered
  by cap and payability, one payment block per amount, strategy-token input);
  `arbiter_swap` `:949-996` (validates 1..cap influence `:958-959`, target
  initiative ≤ declared `:960-963` and ≤ actually paid `:978-981`, spends token
  `:983-984`, applies payment `:985`, shared `swap_strategy_cards` `:986-988`,
  marks used for the phase `:989` — no `remove_law`, per the PAX ruling).

**Tests.** Official: `tests/rulings_general/test_rulings_agendas.py:783-808`
(`_arbiter_state`; trade goods stay with chooser at `:793-799`; owner-picks-all-pairs
at `:802-808`, `@ruling("C_agendas/imperial-arbiter/1")`);
`tests/rulings_general/test_rulings_ac_eco_planets.py:360-368` (Political Stability
investments stay on a taken card); `tests/test_agenda_effects.py:475-482` (full card
names in options). PAX: `tests/test_pax_agendas_2.py:639-649` (`_setup_arbiter`),
`:742-795` (`agendas:arbiter` case: official law discarded on use `:775`, PAX law
stays `:779`, strategy token + 1 influence paid `:781`), `:798-814` (notes given in
vote order).

**Ticklers (not code mismatches).** (i) "End of the strategy phase" is implemented
as "last strategy card just chosen": both registrations fire on
`STRATEGY_CARD_CHOSEN`/`AFTER` gated by `next_strategy_picker(state) is None`
(`agendas_laws.py:241,283`; `agendas_pax_2.py:938-939`). Functionally the last
pick; worth a director look only if any strategy-phase action can occur after the
last pick. (ii) PAX `mapText` ("equal to the influence spent",
`absol.json:243`) contradicts its own `text1` ("equal to or less", `:242`); code
follows `text1` (`agendas_pax_2.py:960-963`). Data inconsistency in `assets/`, not
a code defect.

## 2. Closure of the other v1 suspects

v1 deduped 17 rows to 11 components (`docs/audit/text_vs_code/SUMMARY.md:29-34`,
ranked table `:41-53`; same list in `docs/tickets/T-0285-…md:69-73`). Excluding the
two keys handled in §1, all nine are closed — by a fix ticket (T-0301/T-0302/T-0303/
T-0305, all frontmatter `status: done`) or by a v2 `match`. **None is still open.**

| v1 suspect | closing evidence |
| --- | --- |
| `action_cards:scramble` (missing) | **T-0301 done** (`docs/tickets/T-0301-…md:4`; Result `:88-113`: `battle.reroll_afb`, AFB window branch, flow scenario). Current code: `src/core/battle.py:1272` `afb_hits_pending`, `:1319` `reroll_afb`; `src/core/hooks/reactions_combat.py:347-351` emits the AFB window; `src/core/hooks/reactions_invasion.py:808,818-822` dispatches to `reroll_afb`. No v2 row (grep of `docs/audit/text_vs_code_v2/` finds none) — closure rests on T-0301. |
| `action_cards:fire_team` (mismatch) | **Closed-false**, §3. Corroborated by v2 `match`: `docs/audit/text_vs_code_v2/official/action_cards_6.md:3` (effect rejects an empty pick; inputs require ≥1 die). |
| `action_cards:f_researched` (mismatch, PAX read) | **v2 `match`**: `docs/audit/text_vs_code_v2/official/action_cards_5.md:3` (base cost 4 TG at `action_cards_economy.py:49`; effective need lowered only by a possible Sucaban discount). Ruling basis: `docs/rules/R62.md:42` (user decision 2026-11-14: may be played with fewer than 4 TG when a possible discount covers the gap). |
| `abilities:incursion` (mismatch) | **T-0305 done** (frontmatter `docs/tickets/T-0305-…md:4`; Result `:57-68`: single-choice input, effect flips exactly one). Current code: `src/core/hooks/factions/crimson.py:262` `incursion_inputs`, `:276-288` `incursion_flip` raises unless exactly one breach is named. (The Result body still says "Status: review" at `:53` — stale text inside a done ticket.) No v2 row found. |
| `units:deepwrought_mech` (mismatch) | **v2 `match`**: `docs/audit/text_vs_code_v2/official/deepwrought.md:3` (ready requires another activator + coexisting mech; transfer of mech and infantry to the home destination at `deepwrought.py:1035-1038` in the v2 packet's line numbering). |
| `leaders:nekrohero` (mismatch, PAX read) | **Closed-false**, §3. Corroborated by v2 `match`: `docs/audit/text_vs_code_v2/official/nekro_2.md:3` (tech choice required when techs exist, `nekro.py:895-897` in v2 numbering). |
| `leaders:nomadhero` (mismatch, PAX read) | **T-0302 done** (`docs/tickets/T-0302-…md:4`; Result `:79-92`: round-end purge hooks for Nomad Time Warp and Letnev Darktalon Treilla). Current code: `src/core/hooks/factions/nomad.py:549-552` (`time_warp_end` on `ROUND/END`, `purges_leader=HERO`). Also v2 `match`: `docs/audit/text_vs_code_v2/official/nomad.md:4`. |
| `abilities:reclamation` (mismatch, PAX read) | **T-0303 done** (`docs/tickets/T-0303-…md:4`; Result `:66-76`: pair-only options, single only when the other structure is unplaceable). Current code: `src/core/hooks/factions/winnu.py:208-238` (docstring `:211` "places BOTH structures … (user 2026-12-09)"). Also v2 `match`: `docs/audit/text_vs_code_v2/official/winnu.md:3`. |
| `units:absol_naaz_mech_space` (missing, PAX read) | **v2 `match`**: `docs/audit/text_vs_code_v2/official/naaz.md:3` (Absol id sits in `FLIP_SIDE_UNIT_IDS` at `combat.py:36`; clauses run under the official sibling id; data duplicate, `homebrewReplacesID "naaz_mech_space"`). Spot-checked by the v2 orchestrator: `docs/audit/text_vs_code_v2/SUMMARY.md:47-49`. |

## 3. Verified-false suspects of T-0285 — closed, do not reopen

Scope note: T-0285 spot-checked 5 of the 11 suspects; **3 were real**
(`scramble`, `nomadhero`, `reclamation`) and **2 false**
(`docs/tickets/T-0285-…md:74-77`). Only the two false ones are closed-false:

| key | why false (T-0285) | corroboration |
| --- | --- | --- |
| `action_cards:fire_team` | Form and effect guard require ≥1 die; zero dice is a no-op play (`T-0285:76-77`; `docs/audit/text_vs_code/SUMMARY.md:80`). | v2 `match`, `action_cards_6.md:3` (cites the verified-false spot-check explicitly). |
| `leaders:nekrohero` | `optional=True` covers only the no-tech case; effect raises when a matching tech exists (`T-0285:76`; `SUMMARY.md:79`). | v2 `match`, `nekro_2.md:3`. |

The three real ones (`scramble`, `nomadhero`, `reclamation`) are **not** in this
list; they were closed by T-0301/T-0302/T-0303 (§2), not declared false.

## 4. The 110 v1-unclear keys never re-reviewed in v2

Source: `docs/audit/text_vs_code_v2/SUMMARY.md:69-81` (recomputed: 380 distinct v1
`unclear` keys; v2 selector rebuilt 268; the 110 below were `unclear` in v1, are
absent from v2, and were never re-reviewed; alias pairs `hack_omega`/
`insider_omega` merged). Breakdown (`SUMMARY.md:83-214`):

| group | count | what it is |
| --- | --- | --- |
| `ruling:*` headings | 53 | Rulings-only packet rows: a ruling section title with no component heading, no card text, no code (`SUMMARY.md:85-88`, list `:90-142`). Names read as secret-objective titles ("Become a Martyr", "Iconoclast ΩΩ", …), including replaced Ω/ΩΩ variants. |
| `objectives:*` ids | 44 | Same rulings-only origin (`SUMMARY.md:144`, list `:146-189`). **Caution:** these ids do not string-match the canonical components (`objectives:become_a_legend` vs v2's `public_objectives:become_legend`, `official/public_objectives.md`) — dedupe must map by component, not by spelling. Three are `_omega` ids (`fight_with_precision_omega`, `make_an_example_of_their_world_omega`, `turn_their_fleets_to_dust_omega`). |
| Omega variants | 11 | Non-enabled content (`SUMMARY.md:191-203,213-214`): 3 action cards, 5 Yin leaders, 2 promissory notes, 1 technology. No Omega source is in `assets/enabled_sources.json:1-9` (base, pok, codex1–4, thunders_edge). |
| No component under this key | 2 | `action_cards:general` (general rulings bucket, no card text/code) and `leaders:solhero` (unclear only in `sol_rulings` packets; main sol packets verdict `match`) — `SUMMARY.md:205-211`. |

Why they are unclear: the v1 packet gaps in
`docs/audit/text_vs_code/SUMMARY.md:93-96` (rulings-only packets quote prose with
no component text and no code). Re-reviewing the headings as spelled would repeat
that gap; each key must first be mapped to its canonical component key
(`public_objectives:` / `secret_objectives:` / `leaders:` / …) and checked against
the v1 main-packet verdict and any v2 row. Only keys with no canonical match need
a fresh packet-style read.

### Proposed slicing — 6 tickets, each ≤25 keys

Owner for all slices: `scribe` (docs-only result files under a future
`docs/audit/text_vs_code_v3/**`); step 1 of every slice is the canonical-key
mapping + v1/v2 cross-check, step 2 is a packet read only for unmapped keys.
Boundaries are by the alphabetical lists in `SUMMARY.md:90-142` (ruling) and
`:146-189` (objectives).

| slice | keys | range (first … last) |
| --- | --- | --- |
| V3-1 | 22 `objectives:*` | `objectives:achieve_supremacy` … `objectives:galvanize_the_people` |
| V3-2 | 22 `objectives:*` | `objectives:hold_vast_reserves` … `objectives:unify_the_colonies` |
| V3-3 | 18 `ruling:*` | `ruling:Adapt New Strategies` … `ruling:Fight with Precision` |
| V3-4 | 18 `ruling:*` | `ruling:Fight with Precision Ω` … `ruling:Mine Rare Minerals` |
| V3-5 | 17 `ruling:*` | `ruling:Monopolize Production` … `ruling:Z'eu ΩΩ` |
| V3-6 | 13 (11 Omega + 2 no-component) | `action_cards:counterstroke_omega` … `technologies:yin_spinner_omega`, plus `action_cards:general`, `leaders:solhero` — expected outcome is classification only (disabled source / no component), no code read |

Total: 22+22+18+18+17+13 = 110 keys, none above the ~25-key cap. V3-6 should land
first or in parallel: its 2 no-component keys (`solhero` especially) calibrate how
much of V3-1..V3-5 is already covered under canonical keys.
