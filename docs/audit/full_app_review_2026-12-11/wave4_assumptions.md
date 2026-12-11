# Full app review T-0342 — wave 4: open assumptions (list only)

HEAD (`git rev-parse --short HEAD` at research time): `c980dad0`

> Tree note: during this research a parallel session committed `c980dad0` (was `0f95b307` at start),
> and `src/core/card_hold.py`, `src/core/queued_plays.py` and the three play routers carried
> uncommitted changes (T-0353 attempt 2). Line numbers for items 9a/9b are therefore working-tree
> lines; all other line numbers were read from the files as they stood at `c980dad0`.

Scope (ticket step 4): list only — no decisions, no recommendations beyond "needs user ruling".
For each item: (1) exact source text, (2) what the code does today (implementing file:line and the
test that pins it, if any), (3) which source is missing, (4) which component's sign-off it blocks.

---

## 1. Minister of Policy — short deck (`docs/rules_pax/C_agendas.md:389`)

1. Exact text (`C_agendas.md:389-390`):
   > "- [C] ⚠️ ASSUMPTION: a deck too short for players + 1 cards falls back to the normal one-card draw, with a status-log entry and an Activity note (the card text does not cover a shortage)."
   > "src: card agendas/absol_minspolicy; ticket T-0198"
2. Code today: `src/core/hooks/agendas_pax_2.py:497-507` — when `len(pool) < _policy_pool_size(state)`
   (players + 1, `:464-466`), `_policy_deal_inputs` offers a single `fallback` choice
   ("The deck cannot deal players + 1 action cards - the normal draw happens"); `:560-567`
   `policy_deal` records the ability note "cannot deal players + 1 action cards (deck too short):
   the normal draw happens" and returns without dealing. No test pins the fallback branch (grep for
   "deck too short" / "minister-of-policy/2" in `tests/` finds none); `tests/pax_rulings_status.json:656-659`
   keeps point `C_agendas/minister-of-policy/2` at `todo`, "⚠️ ASSUMPTION on a deck too short for
   players + 1 cards, pending the user's decision (T-0198)". The normal (full-deck) deal is pinned by
   `tests/factions/test_flows_absol.py:1128` `test_minister_policy_deals_the_status_phase_action_cards`.
3. Missing source: the card text (`agendas/absol_minspolicy`) is silent on a shortage; the official
   tirules rulings describe the official one-card draw and are recorded as dropped
   (`C_agendas.md:385`).
4. Blocks: sign-off of `agendas:minister_policy` (PAX `absol_minspolicy`), point
   `C_agendas/minister-of-policy/2`. Needs user ruling.

## 2. Research Grant Reallocation — may decline (`docs/rules_pax/C_agendas.md:545`, T-0197)

1. Exact text (`C_agendas.md:545-546`):
   > "- [C] ⚠️ ASSUMPTION (the card text has no "may"): the elected player may still choose to research nothing, forfeiting only their own free research. Open question for the user (T-0197)."
   > "src: card agendas/absol_grant; ticket T-0197"
2. Code today: `src/core/hooks/agendas_pax.py:761-764` — `grant_reallocation` returns silently when
   `research_offer.chosen_tech(params)` is `None`, with the comment "A research window always
   carries a "no technology" answer … declining only forfeits this free research."
   No test pins the decline path; `tests/pax_rulings_status.json:849-852` keeps point
   `C_agendas/research-grant-reallocation/3` at `todo` ("no test yet").
3. Missing source: the card text has no "may" ("The elected player researches any 1 non-faction
   technology", `assets/data/agendas/absol.json` `absol_grant`); no tirules ruling covers declining
   (the bullet itself cites only the card and T-0197).
4. Blocks: sign-off of `agendas:grant_reallocation` (PAX `absol_grant`), point
   `C_agendas/research-grant-reallocation/3`. Needs user ruling (T-0197).

## 3. Search Warrant — several control-token holders (`docs/rules_pax/C_agendas.md:560`)

1. Exact text (`C_agendas.md:560-561`):
   > "- [C] ⚠️ ASSUMPTION: when several players hold a control token on this card, they are asked in initiative order from the speaker; the earliest gets first refusal and a card not taken passes to the next holder."
   > "src: card agendas/absol_warrant; ticket T-0198"
2. Code today: `src/core/hooks/agendas_pax_3.py:853-856` `_warrant_takers` returns holders in
   `strategy_phase.speaker_order` (initiative from the speaker); `:874-902` `_warrant_return`
   (its docstring at `:879-882` repeats the assumption) queues the first holder, and `:929-974`
   `_warrant_take` offers each untaken card to the next holder (`holders[1:]`, `:961-971`).
   Test: `tests/test_pax_agendas_3.py:1168-1190`
   `test_search_warrant_every_token_holder_may_take_the_returned_secret` (docstring quotes the
   assumption) — but `tests/pax_rulings_status.json:873-876` still lists point
   `C_agendas/search-warrant/5` as `todo` / "no test yet; ⚠️ ASSUMPTION … pending the user's
   decision (T-0198)", i.e. the test is not registered against the point.
3. Missing source: the card text names only "a player whose control token is on this card" (singular,
   indefinite); the tirules Search Warrant rulings (`docs/rules_tirules/C_agendas.md:318-322`) cover
   the reveal/`Drive the Debate` cases, not the asking order or first-refusal passing.
4. Blocks: sign-off of `agendas:warrant` (PAX `absol_warrant`), point
   `C_agendas/search-warrant/5`. Needs user ruling.

## 4. Sh'val, Harbinger — who is "the defender" (`docs/rules_pax/C_leaders.md:393`)

1. Exact text (`C_leaders.md:393-395`):
   > "- ⚠️ ASSUMPTION: when two other players have ground forces in the active system, the N'orr player chooses which one is "the defender"; the card and `F_norr.md` name only one defender. Behaviour kept; user question open (T-0202)."
2. Code today: `src/core/hooks/factions/sardakk.py:880-899` `pax_hero_inputs` offers one `defender`
   choice among every other player with combat-capable ground forces in the active system
   (`_pax_hero_defenders`, `:846-864`); `:1010-1019` `tekklar_conditioning_pax` produces the hits
   against that single chosen defender only. No test with two candidate defenders was found; the
   pinning tests are single-defender setups (`tests/test_pax_leaders_b.py:720,748,780,808`).
   The bullet carries no point id (`docs/rules_pax/README.md:65`: "a `⚠️ ASSUMPTION` bullet is not
   a point"); `sh-val-harbinger/1`-`6` in `tests/pax_rulings_status.json:1533-1558` do not name the
   two-defender choice.
3. Missing source: the card text says "the defender's ground forces" (singular); `F_norr.md`
   (tirules, Sh'val) names only one defender and is silent on two other players with ground forces.
   The alternatives (hits to each such player; planet owner only) have no ruling.
4. Blocks: sign-off of `leaders:sardakkhero` (PAX `bsp_sardakkhero`). Needs user ruling (T-0202).

## 5. Integrated Economy — ground force in an adjacent system (`docs/rules_pax/C_technology.md:225`)

1. Exact text (`C_technology.md:225-226`):
   > "- ⚠️ ASSUMPTION: the card names only the system, so a produced GROUND FORCE placed in an adjacent system goes onto a planet the player controls in that system; with no controlled planet there only ships may be placed."
   > "src: card technologies/bsp_ie; tirules C_technology.md#Integrated Economy; ticket T-0206 (user decision pending)"
2. Code today: `src/core/production.py:1141-1171` `integrated_economy_destinations` lists, per
   adjacent system, `planets` = planets the player controls there; `:1269-1283` `validate_adjacent`
   rejects a ground force whose `zone` is not a planet controlled by the player
   ("choose a planet you control there"); placement at `:1893-1900`. Test:
   `tests/test_pax_tech_generic_b.py:605-625`
   `test_pax_integrated_economy_ground_force_needs_a_planet_you_control_there` pins exactly this
   rejection and the controlled-planet placement — but `tests/pax_rulings_status.json:3231-3234`
   still lists point `C_technology/integrated-economy/6` as `todo` / "no test yet" (the test carries
   no `@pax_ruling` tag for `/6`).
3. Missing source: the card names only the system (no planet/zone rule for a ground force); the
   tirules Integrated Economy rulings do not cover the adjacent ground-force placement. The
   alternatives (space area; placement illegal without a controlled planet) have no ruling.
4. Blocks: sign-off of `technologies:ie` (PAX `bsp_ie`), point `C_technology/integrated-economy/6`.
   Needs user ruling (T-0206).

## 6. Enervate — several puppeted players (`docs/rules_pax/F_firmament.md:45`)

1. Exact text (`F_firmament.md:45-46`):
   > "- [C?] ⚠️ ASSUMPTION: with several puppeted players their strategic actions resolve one at a time, in the order of the plot's control tokens; the next puppeted player starts when the previous borrowed card's secondary ability window has closed, because two primary abilities can never be open at once."
   > "src: card genericcards/bsp_enervate; rules R62.md §62.30; ticket T-0201; user decision pending"
2. Code today: `src/core/hooks/firmament_pax.py:660-670` `enervate_reveal_trigger` queues the
   puppeted players (from `fm.puppeted`, i.e. plot-token order) into `ENERVATE_QUEUE`;
   `:633-651` `_enervate_advance` starts one borrowed primary at a time; `:683-691` `enervate_next`
   advances on `SECONDARY_CLOSED` of the borrowed card. Test:
   `tests/test_pax_gate_plots.py:338-374`
   `test_enervate_resolves_one_borrowed_action_per_puppeted_player` pins one-at-a-time and
   next-after-secondary-close. The `[C?]` bullet is not an in-force point
   (`tests/pax_rulings_status.json:4016-4027` lists only `enervate/1`-`3`, all `todo`).
3. Missing source: the card text ("each other player may resolve its secondary ability") and
   `R62.md §62.30` do not order several borrowed primaries; no tirules ruling covers back-to-back
   borrowed strategic actions. The alternatives (one batch; Obsidian chooses the order) have no ruling.
4. Blocks: sign-off of `genericcards:enervate` (PAX `bsp_enervate`, Firmament plot). Needs user
   ruling (T-0201, "user decision pending" in the bullet).

## 7. Summit with 0 command tokens in reinforcements

1. Exact texts:
   - `docs/rules/R53.md:254`: "- `summit` (Summit) - same window; 2 command tokens from reinforcements to pools chosen by the player (R_command_tokens: player chooses pool; limit = reinforcements, so with 1 token gets 1; 0 = card unplayable)."
   - `src/core/hooks/reactions_misc.py:364-366`: "# Brak żetonów w rezerwie = wymagany wybór bez opcji (karta bez skutku nie jest zagrywalna)." / "need = max(amount, 1)".
   - `docs/handoff/ACTIVE.md:30` ("Otwarte pytania"): "Summit z 0 command tokens w reinforcements odrzucany jako unplayable (`docs/rules/R53.md:254`, `src/core/hooks/reactions_misc.py:364-366`) — analogia `R_action_cards/notes/9`, brak rulingu Summit; blokuje: decyzja usera."
2. Code today: `src/core/hooks/reactions_misc.py:350-351` `_summit_amount` =
   `min(_SUMMIT_TOKENS, reinforcements)`; `:365-366` inputs still demand `max(amount, 1)` options;
   `:378-380` `summit_effect` raises `ValueError("You have no command tokens in your
   reinforcements.")` when `amount < 1`, so the card is unplayable at 0. Test:
   `tests/test_reactions_misc.py:345-351` `test_summit_ogranicony_rezerwa` asserts 1 token works
   (playable, gains the 1) and 0 tokens → not playable.
3. Missing source: the tirules `## Summit` heading (`docs/rules_tirules/C_action_cards.md:536-537`)
   holds no rulings; the card text ("Gain 2 command tokens.", `assets/data/action_cards/action_cards.json:944`)
   is silent on 0 reinforcements. The only support recorded is the analogy in ACTIVE.md to
   `R_action_cards/notes/9` (cf. `docs/rules_tirules/R_action_cards.md:34`, a card targeting a
   specific number of objects cannot be played if they do not exist) — no Summit-specific ruling.
4. Blocks: sign-off of `action_cards:summit` playability at 0 reinforcements. Needs user ruling
   (ACTIVE.md: "blokuje: decyzja usera").

## 8. Magen Defense Grid — who assigns the hit (internal text conflict in `docs/rules_pax/C_technology.md`)

1. Exact texts at HEAD:
   - `C_technology.md:84-85`: "- [U] The start-of-ground-combat hits come one per PLANETARY SHIELD unit on the planet, and the technology's owner picks which opposing ground force takes each hit (type and damage state); only that chosen unit may cancel the hit with SUSTAIN DAMAGE."
   - `C_technology.md:88-89`: "- [A] The card's owner picks any opposing ground force, a damaged one included, and only that chosen ground force may cancel the hit with SUSTAIN DAMAGE, and only if it is undamaged."
   Historical conflict recorded in the 2026-12-08 audit: `docs/rules_pax/audit_2026-12-08/raw_B_leaders_notes_relics_tech_units_firmament.md:149` states an earlier line 84 said the hit owner assigns, against line 88 (from tirules Magen ΩΩ) saying the Magen owner picks (audit `REPORT.md:83-88`, item K10; H36 at `REPORT.md:397-402`). The recorded user decision is `docs/rules_pax/audit_2026-12-08/DECISIONS.md:20`: "K10 | Magen Defense Grid, who assigns the hit | **b** The Magen owner chooses which ground force the hit goes to (as the card says)."
2. Code today follows option **b** (Magen owner picks): `src/core/hooks/technologies_pax.py:368-387`
   `magen_hit_inputs` (one target field per hit, "answered by the technology's owner"), `:401-429`
   `magen_hits` passes `chooser=player_id` (the technology's owner) to `battle.add_start_hits`
   so the target's owner only decides Sustain Damage. Test:
   `tests/test_pax_tech_generic_a.py:724-754`
   `@pax_ruling("C_technology/magen-defense-grid/2")`
   `test_pax_magen_owner_picks_which_ground_force_takes_each_hit`, plus `:757-…` typed-target test.
   At HEAD the two corpus bullets above agree on the picker (both: the technology/card owner);
   the earlier hit-owner wording is no longer in the file.
3. Missing/conflicting source (as recorded): the PAX card text says "produce 1 hit and assign it to
   1 of your opponent's ground forces" (`assets/data/technologies/black_spectrum.json:166`, per
   audit K10) and tirules Magen ΩΩ (cited at `:88`) likewise has the player choose — the only
   conflicting text was the corpus's own earlier line 84. Whether the two current bullets fully
   agree (picker, damaged-target and Sustain conditions) is for the director to confirm; this wave
   only lists the texts and the K10 record.
4. Blocks: sign-off of `technologies:md` (PAX `bsp_md`), point `C_technology/magen-defense-grid/2`.
   Needs user/director ruling on the residual text state (the K10 decision itself is already
   recorded in `DECISIONS.md:20`).

## 9. Orchestrator-recorded item (a) — T-0353: a queued play is externally indistinguishable from a pass

1. Exact text (orchestrator decision 2026-12-12, as recorded for this wave): "a queued play is
   externally indistinguishable from a pass" — T-0353, pending director review. The same claim
   appears in the working-tree code comments (`src/core/queued_plays.py:133`, routers below).
2. Code today (working tree, uncommitted T-0353 attempt 2): `src/core/queued_plays.py:130-146`
   `mark_answered` joins the player to `pause.passed` and settles quick ("A queued play must be
   externally indistinguishable from that player's pass", `:133-136`); the routers commit a queued
   play under the pass label — `src/api/routers/action_cards.py:143-151`,
   `src/api/routers/promissory.py:105-113`, `src/api/routers/faction_components.py:175`
   (`reaction-pause:pass:<player_id>`). Related pinning tests: `tests/test_activity.py:2792,2808,2854`
   (pass facts indistinguishable) and the T-0353 step-10 API tests listed in
   `docs/tickets/T-0353-queued-plays-review-fixes.md:136-148`.
3. Missing source: no rules text quoted in the ticket or the code comments settles that the public
   record of a queued play must be the pass label (as opposed to a quiet/neutral label); the
   decision is recorded as the orchestrator's (2026-12-12), pending director review.
4. Blocks: T-0353 queued-plays sign-off (protective-pause queueing for action cards, promissory
   notes and faction components). Needs director ruling (per the orchestrator record).

## 10. Orchestrator-recorded item (b) — cancelled held queued play does not re-open a pause

1. Exact text (recorded for this wave): "cancelled held queued play does not re-open a pause
   (`src/core/card_hold.py` ~456-467), open for director."
2. Code today (working tree): `src/core/card_hold.py:458-469` `cancel_in_place` clears
   `held_play`, returns and discards the card — it never calls `_drop_queued_pause_key`
   (`:396-405`), unlike `resolve` (`:424` and `:430`), which drops the key so `sync` can open the
   post-resolution pause. Callers: Sabotage `src/core/hooks/reactions_sabotage.py:58-69` and
   component cancel `src/core/card_hold.py:252-274`. The key itself is put back by
   `src/core/queued_plays.py:415-419` (`_remember_window` while the resolution waits in the hold;
   docstring `:340-348`: while remembered, `sync` will not open a pause for the window).
   No test pinning "cancelled queued held play re-opens (or not) a pause" was found (grep
   `cancel_in_place` in `tests/` finds only `tests/rulings_general/test_rulings_ac_eco_planets.py:781`,
   an unrelated Sabotage use).
3. Missing source: no ruling text covers the cancelled-queued-play case — whether the window's
   next pause should open after a Sabotage/component cancellation of a queued (held) play, or
   stay closed as after a returned play (`queued_plays.py:409-411`).
4. Blocks: sign-off of Sabotage/component cancellation of queued action cards
   (`action_cards:sabo1`-`sabo4` via `card_hold.cancel_in_place`) and of T-0353 step 5
   (hold → effect → next pause ordering). Open for director.

---

## Separate list A — other ⚠️ ASSUMPTION in code named for this wave

- `src/core/hooks/factions/keleres.py:119` — `TRIBUNI_TECHS = 2  # RULES.md 16a (⚠️ ASSUMPTION: the reference card is not in the assets)`; used at `:258` and `:277` (`amount = min(TRIBUNI_TECHS, len(options))`); pinned only self-referentially by `tests/factions/test_keleres.py:172` (`field["min"] == field["max"] == keleres.TRIBUNI_TECHS`); tirules `docs/rules_tirules/F_keleres.md:8-9` states the timing and the one-unique case but no count, while `docs/rules/R16.md:32-34` claims "UP TO 2 … ✅ VERIFIED (tirules)" and `:46` records a user decision of exactly 2 (2026-11-30) — blocks `abilities:the_tribuni` sign-off; needs user ruling.

## Separate list B — other ⚠️ in top-level `docs/rules_pax/*.md` (grep "ASSUMPTION" / "ZAŁOŻENIE")

Scope note: top-level `docs/rules_pax/*.md` only; the `audit_2026-12-08/` subfolder mentions the same
items and is not a corpus file. Grep for `ZAŁOŻENIE` in `docs/rules_pax/` returned no matches.

- `docs/rules_pax/F_firmament.md:272` — repeat of item 6 in `## Implementation gaps`: "Enervate: the order of several puppeted players' strategic actions (one at a time, the next after the previous card's secondary window closes) is an ⚠️ ASSUMPTION (`## Enervate`, T-0201 open question), not a reviewed ruling." (same assumption as item 6, not a separate one)
- `docs/rules_pax/README.md:65` — meta-definition only, not an open assumption: "`## Open questions` and `## Implementation gaps` hold no points; a `⚠️ ASSUMPTION` bullet is not a point."

No other `⚠️ ASSUMPTION` bullets exist in the top-level `docs/rules_pax/*.md` files beyond items 1-6.
