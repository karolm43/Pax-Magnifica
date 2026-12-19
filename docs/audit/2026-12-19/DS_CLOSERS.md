# Discordant Stars lore: empty closers (T-0724)

Scan of `frontend/src/entities/lore/dsCardLore.ts` (447 entries) against `docs/LORE_STYLE.md` section 5
"Empty closer" and checklist item 8. Every entry's last sentence was read; 113 end on a sentence of nine words
or fewer, and the longer endings were read as well. An item is listed when its last sentence (or last clause)
only comments on the scene, winks at the reader, restates what came before or tags the faction. Punchlines
that add a fact, a consequence or a character's words are not listed.

Line numbers are as of commit `b2f4ce2a`. "Cut" removes the closer and leaves the sentence before it as the
ending; "Fold" rewrites only the last sentence. Items marked **SAMPLE** are the 10 the user judges first
(section 7 sample gate); the rest follow the user's notes on them.

## List

| # | Key (line) | Kind, faction | Current ending (exact) | Fix | New ending |
|---|---|---|---|---|---|
| 1 | `lanefir_mech` (456) **SAMPLE** | unit, Lanefir Remnants | "The walker stood up." | Cut | ...the pilot read aloud, as the fragment burned in the Troubadour's chest. |
| 2 | `corporate_entity` (364) **SAMPLE** | ability, Veldyr Sovereignty | "Dividends, first.*" | Cut (the notice keeps its closing `*`) | Notice posted on the embassy door: *This Branch Office is now open. Diplomatic matters, second floor.* |
| 3 | `glory` (320) **SAMPLE** | ability, Kjalengard | "\"Ours by spring,\" she told the skald, who was writing a different kind of note." | Fold: drop the relative clause | "Ours by spring," she told the skald. |
| 4 | `gheminabt` (253) **SAMPLE** | breakthrough, Ghemina Raiders | "The twins argued all the way home over whose shot had made the kill." | Cut | ...the raid was over, and the enemy fleet was still turning to face where they had been. |
| 5 | `bentorbt` (245) **SAMPLE** | breakthrough, Bentor Conglomerate | "The clerks are still there." | Cut | Each went home with a find, and each left a Bentor clerk behind on its site to handle the paperwork. |
| 6 | `rohdhnacommander` (97) **SAMPLE** | leader, Roh'Dhna Mechatronics | "Operations still argues about what it was doing." | Cut | The assembly line stopped for exactly four seconds while B-Unit 205643a watched the new megafoundry come online. |
| 7 | `nokarhero` (92) **SAMPLE** | leader, Nokar Sellships | "Not one of them asked who was paying." | Cut | When Starsails called in his debts, every moon on the rim with a machine shop started turning out hulls. |
| 8 | `olradinagent` (93) **SAMPLE** | leader, Olradin League | "Every commune came out of it richer, and the council auditors are still working out how Baggil Wildpaw did it." | Fold: the leader's name moves into the fact, the auditors' wink goes | Baggil Wildpaw had arranged the whole chain, and every commune came out of it richer. |
| 9 | `lizhoagent` (75) **SAMPLE** | leader, Li-Zho Dynasty | "The captain is still looking for the pilots." | Cut | ...by the time Vasra Ivo sent the captain a copy. The fighters were already on the deck. |
| 10 | `gheminaherolord` (46) **SAMPLE** | leader, Ghemina Raiders | "The Lady's flagship was in orbit, and everyone present had heard about the Lady." | Fold: drop the explaining clause | The Lady's flagship was in orbit. |
| 11 | `bentorcommander` (21) | leader, Bentor Conglomerate | "Supplies are limited. Supplies have always been limited." | Cut the second sentence | ...curated for you personally by C.M.O. Ranc. Supplies are limited. |
| 12 | `fortune_seekers` (288) | ability, Bentor Conglomerate | "\"Found nothing,\" the field agent reported from the dig. \"Billing it as a survey.\"" | Cut the second quoted line | "Found nothing," the field agent reported from the dig. |

Notes:

- Items 1, 2 and 12 are the three examples `LORE_STYLE.md` section 5 names; they are listed so the sweep applies
  them, and two of them are in the sample.
- Item 12 after the cut is a single short line. If the user finds it too thin, the alternative is a new last
  sentence written under section 7, which is outside this ticket's "endings only" scope; tell me and I will
  propose one.
- The sample spreads over 9 factions (Ghemina twice: one cut, one fold) and 4 kinds (leader, ability,
  breakthrough, unit). Leaders dominate because most empty closers sit in the leader map.

## Read and kept off the list

These endings were close calls. Each adds something the scene had not shown, so they stay unless the user
strikes them in:

| Key (line) | Ending | Why it stays |
|---|---|---|
| `dslaneb` (207) | "\"Good riddance,\" the engineer said." | A character's words; weak, but item 8 exempts dialogue. |
| `vadenagent` (102) | "The governor took it as a compliment." | The governor's reaction is a new fact, like `distinguished` ("Magmus hated everything about him."). |
| `vadenhero` (104) | "Debtors who remember it tend to pay early." | A consequence of the Clanboyevoy. |
| `celdauribt` (246) | "...and each of them had insisted on choosing a different gun." | Adds a fact about the ship (mixed armament). |
| `valor` (321) | "...the skalds began arguing over how many verses it was worth." | Shows the Valor reckoning; a consequence. |
| `war_stories` (335) | "He went back to the beginning anyway." | The old soldier's act, not a comment. |
| `tnelisbt` (271) | "The guns had been in the walls the whole time." | The reveal the entry turns on. |
| `dslizhb` (209) | "The charts were correct, and the frigate was also here." | The reveal the entry turns on. |
| `kjalengardagent` (57) | "...and complained afterwards about the camera angles." | Adds that the enemy bought a seat and lost. |
| `mirveda_flagship` (460) | "The enemy commander stopped counting them in the third hour." | Adds duration and scale. |
| `florzencommander` (39) | "...the Unseen Hand relaxed a single tentacle." | Reveals who acted. |
| `freesystems_mech` (430) | "...because the shuttle was full." | One-sentence entry; the clause is the whole joke. |
