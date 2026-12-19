# Greedy PAX check (T-0726)

Read-only audit. Step 1 is static code reading; Step 2 ran the arena at HEAD `8e020d4c` (see
"Step 2 runs" below). This audit changed no code, weights or rules files.

Greedy scores every candidate from `legal_actions` (`src/engine/algorithms/greedy.py:47`, one-ply
lookahead `:116-150`) with `evaluate.evaluate` (`src/engine/evaluate.py:217-227`). The 13 terms are
`victory_points`, `objective_progress`, `planets`, `exhausted_planets`, `fleet`, `ground_forces`,
`technologies`, `command_tokens`, `trade_goods`, `commodities`, `action_cards`, `relics`,
`relic_fragments` (`evaluate.py:178-192`); a missing weight is 0 (`evaluate.py:198-204`). Greedy
weights (`assets/config/engine_config.json:33-45`): VP 100, objective_progress 20, planets 2,
exhausted_planets -1, fleet 0.3, ground_forces 0.15, technologies 3, command_tokens 2, trade_goods 1,
commodities 0.5, action_cards 1, relics 8, relic_fragments 1.

Reach detail (corrected per the director note 2026-12-19): arena seats are autonomous by default
(`src/arena/config.py:279-280`, `src/arena/match.py:412-413`), and `src/engine/legal.py:146` sets
`reacts = reactions or auto`, so an autonomous seat is offered reaction card plays and reaction
promissory notes even though `simulate.Table.iter_seats` (`src/engine/simulate.py:85`) passes no
`reactions` flag. Only `--no-autonomy` (passive seats) never sees reaction-only candidates.
Reaction plays come from `legal.py:146-150`, `legal_components.py:289-290`,
`legal_tactical.py:348-352`.

## Step 1 - static map

Counts and ids are from the PAX manifest (`assets/config/pax.json`; category block line in the table).
`FUZZ_NOT_YET_COVERED` is the dict at `tests/engine/fuzz.py:127-175`.

Weights in parentheses are `algorithm_params.greedy` (`engine_config.json:33-45`).

| # | PAX-only family (manifest) | Engine action kind(s) that play it | Legal / action code | In FUZZ_NOT_YET_COVERED? | Evaluation term(s) changed on resolve (weight), or **invisible** |
|---|---|---|---|---|---|
| 1 | **Plots** - `genericcards`, 5 plot cards (`pax.json:122`; `core/plots.py:25-32`) | No dedicated action. Placed/revealed by Firmament hooks through `offer_accept` (plot choice form); Plots Within Plots uses `status_score` with `objective_kind="plot"` and `objective_claim` | `legal.py:434-448` (`_offers` -> `actions.py:143`); `legal.py:668-671` (`actions.py:210-211`); `legal.py:675-680` (`actions.py:219`); placement `core/plots.py:73-99`, reveal `:144-152` | Not listed (`offer_accept`, `status_score`, `objective_claim` are absent from `fuzz.py:127-175`) | **invisible** - no term reads `player.plots` or `objectives.plot_scored` (`evaluate.py:178-192`); foreign-secret score gives no VP and stays outside `scored_secrets`/`objectives.scored` (`core/objectives.py:598-611`, `:601`; `core/objective_events.py:276-284`; `core/status_phase.py:194-198`) |
| 2 | **Absol laws** - `agendas` 60-card deck (`pax.json:45`, `:475`; laws in play `decks.agenda_laws`, `game_state.py:537-545`) | Agenda flow kinds: `agenda_reveal`, `agenda_vote`, `agenda_abstain`, `agenda_decide`, `agenda_confirm`, `agenda_rider`, `agenda_discard`, `agenda_continue`; law token / Nexus spend: `law_token_spend` | `legal.py:772-811` (`actions.py:227-263`); `legal.py:712-769`; `legal.py:154-179` + `:126` (`actions.py:266-270`); handlers `actions.py:470-511`; law logic `core/law_tokens.py:230-359` | Only `agenda_discard` (`fuzz.py:146`); `agenda_reveal/vote/abstain/decide/confirm/rider/continue` and `law_token_spend` are not listed | **partly visible** - no term reads `decks.agenda_laws` / `agenda_law_tokens` (`evaluate.py:178-192`); votes that exhaust planets move `exhausted_planets` (-1; `evaluate.py:78-96`; an exhausted planet still counts its printed stats in `planets`, `:68-71`); `law_token_spend` tokens are not the command-token pools counted by `command_tokens` (`evaluate.py:138-145`; `core/law_tokens.py:3-11`). Specific law effects can move other terms through hooks |
| 3 | **Absol ministers** - 8 `minister_*` laws in the agenda deck (`core/hooks/agendas_pax_2.py:103-111, 152-167`; `pax.json:45`) | Same agenda kinds (`agenda_vote` / `agenda_decide` / `agenda_confirm` / `agenda_continue`); minister clauses fire automatically from hooks (free secondaries, windows, offers) | `legal.py:772-811`; `actions.py:227-263`; hooks `core/hooks/agendas_pax_2.py:95-712`, `core/hooks/agendas_laws.py:503-634`; `card_amounts.py:153-231` | Not listed (only `agenda_discard` at `fuzz.py:146`; no minister-specific kind exists) | **partly visible** - no term reads minister ownership (`agenda_laws` value read by `_owner`, `agendas_pax_2.py:95-111`; not in `evaluate.py:178-192`); agenda votes that exhaust planets move `exhausted_planets` (-1; `evaluate.py:78-96`); side effects of individual ministers may change terms |
| 4 | **PAX relics** - `relics` 26 entries, 28-relic PAX deck + Shard copies (`pax.json:233`, `:409`, `:465`, `:537`; `docs/rules/R67.md:66-109`) | `relic_play` (ACTION relic), `relic_use` (at-any-time relic), `relic_forge` (3 fragments -> relic); combat dice relics `relic_reroll`, `relic_adjust` (only under `reactions=True`/auto) | `legal_components.py:129-162`, `:165-173`, `:377-436`, `:283-291`; `actions_components.py:56/64/72/184/191`; core `core/relic_cards.py:21-77`, `core/relic_forge.py:154-176` | `relic_forge` (`fuzz.py:150`), `relic_reroll` (`:161`), `relic_adjust` (`:162`); `relic_play` / `relic_use` are **not** listed | `relics` (8) and `relic_fragments` (1): forge purges 3 fragments into 1 relic (`core/relic_forge.py:174-176`), net weight 8 - 3 = +5; `planets` (2) counts relic pseudo-planets (`evaluate.py:72-74`); `fleet` (0.3) / `ground_forces` (0.15) count relic units (Plenary Orbital, Tyrant's Lament) (`evaluate.py:107-129`); `victory_points` (100) for Shard gained/lost (`core/hooks/relics_passive.py:81-90`) and Silver Flame (`core/hooks/relics_pax_b.py:1592`); play/use itself keeps the relic |
| 5 | **Breakthroughs** - `breakthroughs`, 3 PAX cards (`pax.json:107`: `bsp_firmamentbt`, `bsp_obsidianbt`, `bsp_xxchabt`; R67.2 `docs/rules/R67.md:42`) | No dedicated action for the 3 PAX breakthroughs: their texts have no `ACTION` (assets `assets/data/breakthroughs/black_spectrum.json`), they are passive hooks. They are **unlocked** by `expedition_perform` (gain_breakthrough) or an action card. `faction_component_play` with `component_kind="breakthrough"` exists for a breakthrough that registers an ACTION/window (`faction_components.py:263-270, 350-352`) but the PAX three are `passive` | Unlock: `core/expeditions.py:165-188`, `:232` (via `legal_components.py:483-498`); passive hooks `core/hooks/factions/firmament.py:1689-1860`, `core/hooks/factions/xxcha.py:906-938`; generic kind `legal_components.py:192-205`, `:294-310`, `actions_components.py:87-90` | `expedition_perform` (`fuzz.py:156`) covers the unlock; `faction_component_play` is not listed; `breakthroughs` as passive have no kind | **invisible** - no term reads `breakthrough_unlocked`, `breakthrough_flipped`, `breakthrough_exhausted`, `breakthrough_tg` (`game_state.py:899-904`; absent from `evaluate.py:178-192`). Sowing/Reaping can move player trade goods to/from `breakthrough_tg`, which changes `trade_goods` only when the player's own TG move (`core/breakthrough.py:48-61`) |
| 6 | **Expeditions / Thunder's Edge / The Fracture** - `thunders_edge` is an enabled official source in both content sets (`assets/enabled_sources.json:8`; R67.1 `docs/rules/R67.md:11-13`), listed because the ticket Goal names it; PAX-only exploration cards are row 10 | `expedition_perform` (end of turn, one slice), `thunders_edge_place` (mandatory placement after all 6 slices), `fracture_ingress` (mandatory ingress placement) | `legal_components.py:483-498` (`actions_components.py:131`), `:447-461` (`actions_components.py:144`), `:464-477` (`actions_components.py:152`); `legal.py:617-618`, `:117-120`; core `core/expeditions.py:191-233, 285-343` | **Yes, all three**: `expedition_perform` (`fuzz.py:156`), `thunders_edge_place` (`:157`), `fracture_ingress` (`:158`) | Mixed: `expedition_perform` payment spends `trade_goods` (3 TG slice), `action_cards` (2 cards) (`core/expeditions.py:124-146`; weights `trade_goods` 1, `action_cards` 1) and exhausts planets -> `exhausted_planets` (-1; `evaluate.py:78-96`, while `planets` keeps the printed stats); breakthrough/ingress claim **invisible**; `thunders_edge_place` places the planet, infantry and control (`expeditions.py:329-342`) -> `planets` (2), `ground_forces` (0.15) change; `fracture_ingress` invisible |
| 7 | **PAX action cards** - `action_cards` 14 entries (`pax.json:29`, `:385`; 11 unique / 14 cards R67.2 `R67.md:44`) | `action_card_play`; ACTION-window cards through `action_card_plays`, reaction cards only through `reaction_card_plays` (`reactions=True`/auto) | `legal_tactical.py:343-375`, `:355-366`; `legal.py:643` and `:149`; `actions_tactical.py:270-274`; core `core/action_cards.py:105-203`, `:337/357` (card leaves hand), reaction flag `:133` | Not listed (`action_card_play` absent from `fuzz.py:127-175`) | `action_cards` (1) loses 1 when the card leaves hand (`core/action_cards.py:337,357`; `evaluate.py:160-163`); effect-dependent terms otherwise (e.g. Salvage/Bribery/Tactical Bombardment touch `trade_goods`/`fleet`). Only `tactical` (Tactical Bombardment) has `trigger=action`; the other PAX cards are reaction-only, offered to an autonomous arena seat (default) when a reaction window makes them legal (`legal.py:146-150`), never to `--no-autonomy` seats |
| 8 | **PAX promissory notes** - `promissory_notes` 15 notes + 10 Alliance reminders (`pax.json:182`; `R67.md:43`) | `promissory_play`: ACTION notes via `_promissory_actions`, reaction notes via `_promissory_reactions` (latter only `reactions=True`/auto) | `legal_components.py:208-221`, `:354-367`, `:289` (`actions_components.py:93-99`); `legal.py:123`, `:289`; `core/promissory_play.py:442-531`, reaction flag `:462` | **Yes**: `promissory_play` (`fuzz.py:152`) | Holding/transfer **invisible** (no term counts notes, `evaluate.py:178-192`); effects are term-dependent: Support for the Throne moves `victory_points` (`core/hooks/promissory_pax.py:1521,1528,1581`), Trade Convoys/commodities -> `commodities`/`trade_goods`, Military Support infantry -> `ground_forces` |
| 9 | **Absol Political Secret** - `absol_<color>_ps` (`pax.json:182`; `R67.md:48`) | `promissory_play` as a reaction note (When you cast votes); its vote clause is handled inside `agenda_vote` via the foreign-planet cap, not a separate kind | `legal_components.py:354-367`, `:289`; `core/hooks/agendas_pax_2.py:1026-1090`; `legal.py:734-738`; `core/agenda_phase.py:796-837, 1048-1065`; `actions.py:231-236` | `promissory_play` is in the dict (`fuzz.py:152`); offered to an autonomous arena seat only inside an agenda vote window (`legal.py:146-150`), never to a `--no-autonomy` seat | **partly visible** - casting votes exhausts planets, which moves `exhausted_planets` (-1; `evaluate.py:78-96`; `planets` keeps the printed resources+influence, `:68-71`); no VP in `record_foreign_secret`/vote path; the note returns to the giver and no term reads notes (`evaluate.py:178-192`) |
| 10 | **PAX exploration cards** - `explores` 8 cards, 3 unique (`pax.json:112`, `:399`; `R67.md:45`) | `exploration_draw`, `exploration_choose`, `exploration_resolve`, `exploration_finish` | `legal.py:314-315`; `legal_tactical.py:1671-1706`; `actions_tactical.py:243-264`; core PAX handlers `core/exploration.py:455-524, 849-866, 1002-1011` | `exploration_draw` (`fuzz.py:135`), `exploration_choose` (`:136`); `exploration_resolve` / `exploration_finish` are **not** listed | `trade_goods` (1), `commodities` (0.5) for Abandoned Warehouses (`core/exploration.py:510-524`); `fleet` (0.3) / `ground_forces` (0.15) for Freelancers production grant (`:455-484`) and Demilitarized Zone unit move (`:1002-1011`) |
| 11 | **PAX technologies** - `technologies` 48 entries (`pax.json:310`; R67.2 `R67.md:39`) | Acquire: `strategy_secondary` (research payloads) or `offer_accept` (research offer). Use: `technology_ability` (free ability), `component_action` (ACTION tech), `faction_component_play` (faction tech with window/action) | `legal.py:367-411` (`actions.py:101`), `legal.py:451-486` (`actions.py:143`); `legal_components.py:233-255` (`actions_components.py:116`), `:313-326` (`actions_components.py:104`), `:192-205` (`actions_components.py:87`) | `technology_ability` (`fuzz.py:153`), `component_action` (`:154`); `strategy_secondary`, `offer_accept`, `faction_component_play` are not listed | `technologies` (3) +1 per researched tech (`evaluate.py:132-135`); tech effects may change other terms; using a tech does not remove it (no term change for `technology_ability` / `component_action` except the effect) |
| 12 | **PAX units / mechs** - `units` 21 entries (8 mechs + upgrades + 2 relic units; `pax.json:360`; `R67.md:40`) | Production: `tactical_produce` / `strategy_secondary` Construction payload; placement/deploy via `offer_accept` / `faction_component_play`; movement `tactical_move`; upgrade research via `strategy_secondary`/`offer_accept` | `legal_tactical.py:957-1070` (`actions_tactical.py:91`), `legal.py:274-277`, `:601-645`; `legal.py:434-448`; `legal_components.py:192-205`; `core/combat.py:68-118` (breakthrough-gated units) | Not listed (`tactical_produce`, `strategy_secondary`, `offer_accept`, `faction_component_play` are absent from `fuzz.py:127-175`) | `fleet` (0.3) and `ground_forces` (0.15) - printed cost of ships/ground units on board (`evaluate.py:107-129`); building spends resources (exhausted planets move `exhausted_planets` (-1), `evaluate.py:78-96`, while `planets` keeps printed stats, `:68-71`) or `trade_goods` if paid with TG |
| 13 | **PAX leaders** - `leaders` 22 entries (`pax.json:129`; `R67.md:41`) | `faction_component_play` with `component_kind="leader"` (ACTION hero/agent or window agent/commander); passive unlock and passive abilities run automatically | `legal_components.py:192-205`, `:294-310` (`actions_components.py:84-90`); `core/faction_components.py:348, 479-480, 551-623`; unlock/usage `core/leaders.py` | Not listed (`faction_component_play` absent from `fuzz.py:127-175`) | **invisible** as state - no term reads leaders, unlock or exhausted state (`evaluate.py:178-192`); per-card effects may change terms (e.g. placed units -> `ground_forces`, gain TG -> `trade_goods`) |
| 14 | **PAX public & secret objectives** - `public_objectives` 31 + `secret_objectives` 21 (`pax.json:200`, `:261`; `R67.md:37-38`) | `status_score` (`objective_kind="public"` / `"secret"`), `objective_claim` (action/agenda-phase event objectives), `setup_secret` (setup choice) | `legal.py:648-672` (`actions.py:205-213`), `legal.py:675-680` (`actions.py:216-220`), `legal.py:340-352` (`actions.py:71`); handlers `actions.py:460-469`; core `core/status_phase.py:178-198`, `core/objectives.py` | Not listed (`status_score`, `objective_claim`, `setup_secret` absent from `fuzz.py:127-175`) | `victory_points` (100) on score (`evaluate.py:29-32`); `objective_progress` (20) for revealed unscored coded objectives (`evaluate.py:35-54`); uncoded PAX objectives count 0 (`evaluate.py:45-46`) |
| 15 | **PAX map tiles** - `systems` 24 + `planets` 27 (`pax.json:153`, `:284`; R67.15 `R67.md:768-782`) | Normal tactical/invasion actions (`tactical_activate`, `tactical_move`, `tactical_produce`, `invasion_*`); legendary/planet abilities via `component_action` or `faction_component_play` | `legal.py:601-645`; `legal_tactical.py:245-303`, `:681-1070`; `actions_tactical.py:40-237`; `legal_components.py:258-275`; `actions_components.py:109-118` | `invasion_*` partly (`fuzz.py:138-143`), `component_action` (`:154`); `tactical_activate`/`move`/`produce` and `faction_component_play` not listed | `planets` (2) - resources+influence of controlled planets (`evaluate.py:57-75`); `fleet` (0.3) / `ground_forces` (0.15) for units there (`evaluate.py:107-129`); legendary planet abilities via effects |

Legend: **invisible** = the family's own resolution changes no term in `evaluate.TERMS`
(`src/engine/evaluate.py:178-192`); greedy only takes it through generator order / continuation
pick or a term-changing side effect. "Not listed" in column 5 means the kind is absent from
`FUZZ_NOT_YET_COVERED` (`tests/engine/fuzz.py:127-175`), so the fuzzer is expected to reach it in
random PAX games.

### Step 1 summary

- 15 families mapped; 3 are invisible to evaluation directly: plots, breakthroughs and leader
  state. Three are partly visible only through planet exhaustion: Absol laws, Absol ministers and
  Absol Political Secret (agenda votes move `exhausted_planets` -1; their law/token/minister/note
  state is still unmeasured). Two families are mixed (their payment or effect touches a term, while
  the component itself or part of it is invisible): PAX promissory notes and expeditions / Thunder's
  Edge. The shipped weights price relics 8 and fragments 1 (`engine_config.json:44-45`), so forging
  three fragments into one relic scores 8 - 3 = +5.
- All three expedition kinds and 9 other component kinds are listed in `FUZZ_NOT_YET_COVERED`;
  the high-frequency PAX kinds `action_card_play`, `faction_component_play`, `agenda_vote`,
  `status_score`, `exploration_resolve` are not listed.
- Arena seats are autonomous by default (`src/arena/config.py:279-280`,
  `src/arena/match.py:412-413`), so `legal.py:146` does offer reaction-only PAX action cards (all
  but Tactical Bombardment), reaction promissory notes (including Absol Political Secret) and
  combat relic dice (`relic_reroll`, `relic_adjust`) whenever an autonomous seat's reaction window
  makes them legal; only `--no-autonomy` (passive seats) never sees them. What remains rare is the
  trigger itself (agenda phase, combat dice relic, the right held reaction card in a window).

## Step 2 runs - plain greedy, 3p PAX, 2 base seeds, 5-round cap

- HEAD: `8e020d4c` (T-0727, T-0728 and T-0733 already committed; no modified file under `src/`,
  `assets/` or `tests/`).
- Command: `uv run python -m src.arena --bots greedy --content pax --players 3 --games 2 --seed 301
  --max-rounds 5 --jobs 4 --save-games --out fuzz_reports/greedy/pax_check` (`--bots greedy` seats
  all three players with the shipped defaults `explore=0.0`, `novelty=0.0` from
  `assets/config/engine_config.json`).
- Wall time: **2069.4 s (34 min 29 s)**, exit 0 (cap 40 min). 6 matches (2 base seeds x 1
  line-up x 3 seat rotations; one contestant, so each rotation keeps the same faction line-up:
  seed 301 mahact/crimson/cabal, seed 302 nekro/xxcha/mentak; the 3 rotations repeat the same game
  with seats shifted, so the per-seed counts are identical across rotations).
- Output: report `fuzz_reports/greedy/pax_check/arena_2g3p_seed301_20261219-174807.json`; saves
  `fuzz_reports/greedy/pax_check/games/match_seed301-s0-r{0,1,2}.db` and
  `match_seed302-s0-r{0,1,2}.db`. Backing outputs: arena log `fuzz_reports/greedy/pax_check_run.log`,
  per-kind chosen/legal counts `fuzz_reports/greedy/pax_check_counts.json`, and the Step 3 facts
  `fuzz_reports/greedy/final_stats.json`.
- Outcome: 6/6 matches `ok` and `valid`, 0 invalid, 0 ended by victory (all 6 at the round cap:
  seed 301 455 steps, seed 302 528 steps, 6 rounds each); greedy 18 seats, 6 wins (33.3%, fair
  33.3%), avg VP 2.50; 2949 decisions, avg 1986.8 ms, p95 10931.0 ms, max 35092.9 ms; fallbacks 0,
  errors 0, rejected generated/composed 0 (no 422-equivalent rejections); no stalls, no step-limit
  hits. No agenda phase ever started: `custodians_removed` stayed False (Mecatol Rex never
  controlled), and `status_phase.finish_status` skips the agenda phase to the next round unless the
  Custodians token was removed (`src/core/status_phase.py:646-647`); the round cap ends after the
  fifth status phase (`src/core/status_phase.py:630-633`).
- Count method: `fuzz_reports/greedy/analyze_pax_check.py` (helper under the git-ignored
  `fuzz_reports/greedy/`) reads each saved SQLite snapshot stream, replays the arena's seat
  iteration (`simulate.Table.iter_seats` -> `legal_actions(observe(...))`) on every pre-state, and
  tags the accepted next-snapshot label as the chosen kind. Sanity: 2949 chosen decisions
  reconstructed = the report's 2949 decisions; 0 anomalies (every chosen kind was in a seat's legal
  list). "legal decisions" = distinct decisions where a candidate of the kind existed; "legal
  candidates" = candidate count; "legal, not chosen" = legal decisions minus decisions that chose
  that kind.
- Not run: the second contestant `explorer=greedy:explore=0.3` named in `## Context` (director
  note). The orchestrator brief named the plain greedy command and the 34.5 min run used most of
  the 40-min cap; the two-setting comparison is left as an open question.

### Action-kind counts (all 6 saved games, PAX-relevant kinds from Step 1)

| kind | chosen | legal decisions | legal candidates | legal but not chosen |
|---|---:|---:|---:|---:|
| `expedition_perform` | 3 | 438 | 2055 | 435 |
| `action_card_play` | 69 | 345 | 798 | 276 |
| `faction_component_play` | 30 | 81 | 156 | 51 |
| `offer_accept` | 63 | 168 | 441 | 105 |
| `exploration_resolve` | 57 | 60 | 84 | 3 |
| `exploration_finish` | 51 | 54 | 54 | 3 |
| `exploration_draw` | 9 | 15 | 30 | 6 |
| `status_score` | 33 | 33 | 39 | 0 |
| `objective_claim` | 3 | 3 | 3 | 0 |
| `tactical_produce` | 9 | 12 | 177 | 3 |
| `strategy_secondary` | 147 | 147 | 1290 | 0 |
| `agenda_reveal`, `agenda_vote`, `agenda_abstain`, `agenda_decide`, `agenda_confirm`, `agenda_rider`, `agenda_discard`, `agenda_continue`, `law_token_spend` | 0 | 0 | 0 | 0 |
| `relic_play`, `relic_use`, `relic_forge`, `relic_reroll`, `relic_adjust` | 0 | 0 | 0 | 0 |
| `thunders_edge_place`, `fracture_ingress` | 0 | 0 | 0 | 0 |
| `promissory_play` | 0 | 0 | 0 | 0 |
| `technology_ability`, `component_action` | 0 | 0 | 0 | 0 |
| `exploration_choose` | 0 | 0 | 0 | 0 |

43 action kinds appeared in at least one legal list; the absent rows above never appeared as a
candidate in any of the 2949 decisions. Per rotation (per saved match): seed 301
`expedition_perform` 1 chosen of 69 legal decisions (297 candidates), `faction_component_play` 1 of
14 (14), `action_card_play` 8 of 30 (72), `offer_accept` 0 of 30 (68), `exploration_resolve` 10 of
11 (18), `status_score` 7 of 7 (8), `tactical_produce` 0 of 0; seed 302 `expedition_perform` 0 of
77 (388), `faction_component_play` 9 of 13 (38), `action_card_play` 15 of 85 (194), `offer_accept`
21 of 26 (79), `exploration_resolve` 9 of 9 (10), `status_score` 4 of 4 (5), `tactical_produce` 3
of 4 (59).

### Facts from the saves used by Step 3

- Factions: seed 301 = mahact, crimson, cabal; seed 302 = nekro, xxcha, mentak. Neither firmament,
  obsidian nor any other faction was seated.
- Component usage: `expedition_perform` chose only the `secret` slice once per seed-301 rotation
  (`state.expeditions.claims == {"secret": "p3"}` in every seed-301 save). `faction_component_play`
  chose `xxchaagent` (PAX variant of Ggrocuto Rinn: leader state `None->exhausted` 1 and
  `unlocked->exhausted` 3 per seed-302 rotation), `nekroagent` (official leader, 5 per seed-302
  rotation) and `crimsonbt` (official Thunder's Edge breakthrough, exhausted once per seed-301
  rotation). `status_score` chose 33 public objective scores: 30 PAX in-place objective variants
  (`lead` 9, `sway_council` 6, `galvanize` 9, `develop` 3, `diversify` 3) and 3 official
  `push_boundaries`.
- PAX ids vs in-place errata: the PAX manifest overlays many categories as in-place replacements
  (`variant_replaced` in the registry covers `public_objectives`, `secret_objectives`,
  `technologies`, `leaders`, `explores`, `action_cards`, `promissory_notes`, `relics`, `units`,
  `breakthroughs`), so saves keep the official id for replaced cards. The classification here uses
  the registry's PAX id set per category (manifest id + replacement target), not only `bsp_` /
  `absol_` prefixes.
- PAX secret objectives: variants `lsc`, `sb`, `mlp`, `dp`, `btgk`, `btv`, `ans` were legal at
  `setup_secret` and held (`eh`, `mlp`, `btgk`); no secret objective was scored (`scored_secrets`
  only official `pe`).
- PAX technologies gained (in-place variants): `dxa`, `pi`, `sar` (seed 301); `dxa`, `gls`, `ps`
  (seed 302 p1), `gls` (p2), `ps`, `st` (p3). Non-PAX techs gained in the same saves: `bs`, `det`,
  `dd2`, `vax`, `vay`. No `technology_ability` / `component_action` candidate was ever legal.
- PAX exploration cards resolved: `aw4` (Abandoned Warehouses (4)) chosen `convert` on Rigelii in
  seed 301 and `resolve` on Faunus in seed 302 (12 legal Rigelii candidates + 3 Faunus); `frln2`
  (Freelancers (2)) chosen `produce` on Lazulrex twice per seed-302 rotation (6 legal candidates).
  Other drawn exploration cards were non-PAX (`pw`, `lf3`, `mo1`, `cm1`, `cm3`, `exp1`, `exp3`,
  `hrf1`, `hrf6`, `crf4`, `crf7`, `crf8`, `irf3`, `dv1`, `biotic`, `vfs2`).
- PAX action cards: all 14 are in the action-card deck at the end of the saves; four PAX variants
  were in players' hands across snapshots (`dh1`, `const_rider`, `dh2`, `bribery`), but none of the
  798 legal `action_card_play` candidates and none of the 69 chosen plays was a PAX card.
- PAX promissory notes: `promissory_play` was never legal; `promissory_notes_in_play` stayed empty;
  PAX variant notes (`red_ps`, `red_sftt`) sat in hands. Only `red_an` ever left a hand (not a
  played note).
- PAX relics: no player ever gained a relic (`relics` empty in every snapshot); `relic_forge` never
  legal. Seed 301 p1 held 2 industrial fragments (`irf4`, `irf1`; 3 needed); seed 302 p3 held 3
  fragments of three different types (`irf3` industrial, `hrf6` hazardous, `crf4` cultural), which
  `relic_forge.validate` refuses (`src/core/relic_forge.py:145-150`). PAX relic ids were in the
  relic deck.
- PAX units/mechs: seated factions' PAX unit entries are `cabal_spacedock2`, `mahact_infantry2`,
  `mentak_mech` (plus generic `infantry2` / `spacedock2`). No player owned the matching upgrade or
  built a mentak mech (`units_by_player`: mentak has no `mech`; the `mech` units of mahact, nekro
  and xxcha are their official faction mechs), and the PAX relic units (`plenaryorbital`,
  `tyrantslament`) never appeared.
- PAX breakthroughs: only official `crimsonbt` (exhausted once) and cabal's unlock occurred; xxcha
  (the only seated faction with a PAX breakthrough variant `xxchabt`) never unlocked it, and
  firmament/obsidian were not seated.
- PAX map tiles: seed 301 places 7 PAX tiles (`d105`, `d106`, `d107`, `d109`, `d111`, `d119`,
  `d122`) of 24 and p3 owns PAX planets `debrbrae` + `dorvok` (d111, pos 205) and `etirv` (d107,
  pos 104); seed 302 places 8 (`d100`, `d108`, `d113`, `d115`, `d116`, `d119`, `d121`, `d122`) and
  p2 owns `vioss` (d108, pos 303). Frontier exploration happened on `debrbrae`, `dorvok`, `etirv`,
  `vioss` (PAX planets).

## Step 3 - verdicts and candidate fixes

Headline: in 5-round plain greedy PAX games, greedy used the PAX in-place variants it met through
normal actions (PAX public objectives, PAX technologies, PAX exploration cards `aw4` / `frln2`, the
PAX leader `xxchaagent`, PAX map tiles), but never reached plots, Absol laws, Absol ministers, PAX
relics, PAX breakthroughs, PAX action cards, PAX promissory notes, Absol Political Secret, PAX
units or the Thunder's Edge placement kinds. Two reach facts drive most "never legal" rows: (a) no
save ever removed the Custodians token / controlled Mecatol, so no agenda phase started
(`custodians_removed` False; `status_phase.py:646-647`); (b) no relic was gained and fragment sets
never formed a valid same-type triple (`core/relic_forge.py:145-150`).

| # | family | verdict | evidence (count or file:line) | evaluation visibility |
|---|---|---|---|---|
| 1 | Plots | never legal in the sample | Firmament not seated in either line-up; `plot_scored` empty in all saves; `status_score` only `public`, `offer_accept` labels contain no plot | invisible (Step 1 row 1) |
| 2 | Absol laws | never legal in the sample | 0 legal decisions for all 8 agenda kinds + `law_token_spend`; `decks.agenda_laws` empty; no agenda phase (`custodians_removed` False, `status_phase.py:646-647`) | partly visible: vote planet exhaustion moves `exhausted_planets` (-1); law state/tokens invisible (row 2) |
| 3 | Absol ministers | never legal in the sample | same no agenda phase; 0 agenda decisions; no minister law/offer | partly visible: vote planet exhaustion moves `exhausted_planets` (-1); minister state invisible (row 3) |
| 4 | PAX relics | never legal in the sample | 0 legal decisions for `relic_play`, `relic_use`, `relic_forge`, `relic_reroll`, `relic_adjust`; no relic owned in any snapshot; fragments max 2 industrial (seed 301 p1) or 3 mixed (seed 302 p3) refused by `core/relic_forge.py:145-150` | visible (`relics` 8, `relic_fragments` 1; forge scores +5 when legal) |
| 5 | PAX breakthroughs | never legal in the sample | xxcha (only seated faction with PAX `xxchabt` variant) never unlocked it; firmament/obsidian not seated; only official `crimsonbt` unlocked/played | invisible state (row 5); side effects term-dependent |
| 6 | Expeditions / Thunder's Edge / The Fracture | legal but almost never chosen; placement kinds never legal | `expedition_perform` 3 chosen / 438 legal decisions / 2055 candidates (435 not chosen), only slice `secret` (`claims={'secret':'p3'}` seed 301; 0 chosen seed 302); `thunders_edge_place` and `fracture_ingress` 0 legal decisions | mixed: slice payment moves `trade_goods`/`action_cards` and `exhausted_planets` (-1) on planet exhaust; `secret` slice grant invisible to terms |
| 7 | PAX action cards | never legal in the sample | 0 of 798 `action_card_play` legal candidates and 0 of 69 chosen are PAX ids; 4 PAX variants held in hands (`dh1`, `const_rider`, `dh2`, `bribery`), all 14 in deck; reactions reachable by autonomous seats (`legal.py:146`) but no trigger offered them | visible (`action_cards` 1) on play |
| 8 | PAX promissory notes | never legal in the sample | `promissory_play` 0 legal decisions; `promissory_notes_in_play` empty; PAX variant notes (`red_ps`, `red_sftt`) in hands | holding invisible; effects term-dependent |
| 9 | Absol Political Secret | never legal in the sample | `promissory_play` 0 legal decisions; no agenda vote window (`custodians_removed` False); `red_ps` held in hand | partly visible: casting votes exhausts planets -> `exhausted_planets` (-1); note/VP state invisible (row 9) |
| 10 | PAX exploration cards | used | `aw4` chosen (convert Rigelii seed 301, resolve Faunus seed 302; 15 legal candidates); `frln2` chosen `produce` on Lazulrex twice seed 302 (6 legal candidates) | visible: TG/commodities (`aw4`), production grant units (`frln2`) |
| 11 | PAX technologies | used | PAX in-place variants gained: `dxa` (p1 both seeds), `pi` (seed 301 p1), `sar` (seed 301 p3), `gls` (seed 302 p1/p2), `ps` (seed 302 p1/p3), `st` (seed 302 p3); `strategy_secondary` chosen 147/147 legal decisions | visible (`technologies` 3 per tech) |
| 12 | PAX units / mechs | never legal in the sample (no PAX unit entry was in play) | seated PAX entries `cabal_spacedock2`, `mahact_infantry2`, `mentak_mech` never owned/built (mentak `mech` count 0; no matching upgrade tech); relic units never existed; `tactical_produce` 9 chosen / 12 legal decisions produced only non-PAX units | visible when built (fleet/ground forces); none reached |
| 13 | PAX leaders | used | PAX variant `xxchaagent` chosen 4 times per seed-302 rotation (`None->exhausted` 1, `unlocked->exhausted` 3; 51 legal candidate occurrences); official `nekroagent` chosen 5 per rotation | leader state invisible (row 13); side effects term-dependent |
| 14 | PAX public & secret objectives | used (public); secret variants legal but never scored | public PAX variants scored: `lead` 9, `sway_council` 6, `galvanize` 9, `develop` 3, `diversify` 3; `push_boundaries` 3 is official; secret PAX variants legal at `setup_secret` (`lsc`, `sb`, `mlp`, `dp`, `btgk`, `btv`, `ans`) and held, `scored_secrets` only official `pe` | `victory_points` 100 on score; uncoded objectives 0 progress |
| 15 | PAX map tiles | used | 7 PAX tiles placed seed 301 (`d105`...`d122`), 8 seed 302 (`d100`...`d122`); PAX planets owned/explored: seed 301 p3 `debrbrae` + `dorvok` (d111), `etirv` (d107); seed 302 p2 `vioss` (d108); frontier draws on those planets | visible (`planets` 2, `fleet`/`ground_forces`) |

### Candidate fixes (design values - all `⚠️ ASSUMPTION`)

- `⚠️ ASSUMPTION` - Agenda reach: in 5 rounds greedy never took Mecatol (`custodians_removed`
  False), so Absol laws, ministers and Political Secret were never tested. Record whether the
  T-0257 10-VP run removes the Custodians token; if greedy still never does, the agenda phase is
  barely visible to evaluation (only vote planet exhaustion moves `exhausted_planets`; law and
  minister state stay unread) and the fix is a weight/explore change, not a new mechanic.
- `⚠️ ASSUMPTION` - Exposure before weights: PAX action cards, promissory notes, relics and
  breakthroughs were never legal in 5 rounds (cards held, mixed fragment types, no unlock). Do not
  tune weights for them from this sample; a longer or explore-mode run must produce candidates
  first.
- `⚠️ ASSUMPTION` - Expeditions: `expedition_perform` is legal at almost every end of turn (438
  legal decisions) but chosen only 3 times, all the `secret` slice whose grant is invisible to the
  13 evaluation terms. If expeditions should be used, add a term/weight for slice rewards or a
  small cost allowance; weights are design values needing the user decision.
- `⚠️ ASSUMPTION` - Unrepresented states: plots, law/minister state (the only visibility is the
  generic `exhausted_planets` discount on vote exhaustion, not a value for the law), PAX
  breakthroughs, leader state and the Absol Political Secret note still have no evaluation term
  of their own (Step 1 rows 1-3, 5, 9, 13); the one PAX leader chosen (`xxchaagent`) got in
  through generator/continuation order, not because a term saw it. A PAX-state term would be new
  design (R65); ticket the director/user first.
- `⚠️ ASSUMPTION` - Watch list for the 10-VP run: all legal `status_score` decisions chose a score
  (33/33) and all 147 legal `strategy_secondary` decisions were accepted, so objectives and techs
  already attract greedy; measure the same counts there before changing weights.
