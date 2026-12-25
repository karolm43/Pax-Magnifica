# One notice, reactions in the Decisions panel, a readable Activity

Status: AGREED, decisions Q1-Q8 (user, 2026-12-24).
Settles the open points of `reaction-windows.md` section 2b. Timing of the windows stays as in `docs/rules/R54.md` 54.10-54.17; the only change in the engine's windows is section 3a.

## Problem

- The reaction banner at the top writes its height to `--banner-slot-h` (`ReactionBannerShell.tsx:41`); battle (`BattleOverlay.module.css:15`), invasion
  (`InvasionOverlay.module.css:11`), agenda, technology and every window slot start below it, so the scene shrinks and moves.
- One event shows in 2-4 places. A breakthrough: 3D dice, result toast (7 s), portrait scene (7 s), Activity.
- An agent of another player gives no notice at all, only a line in Activity.
- Activity names many components without a description on hover, and names the wrong agent for Ssruu.

## Two places, two jobs

- **The notice (top) informs.** It never waits for an answer and has no button that decides anything.
- **The Decisions panel asks.** Everything that needs a click is there.

## 1. The notice

1. One place: top centre, under the top bar, above every scene. It reserves no space: nothing moves or shrinks because of it.
2. One sentence: who, what, where, result; a small picture of the card when there is one. The full card text on hover; hover also keeps it open.
3. It lasts about 5 s and leaves by itself. No chip stays behind.
4. All effects of one play are one notice (agent + drawn card, breakthrough + Fracture roll).
5. One notice at a time, each at least 2 s. With more than 3 waiting, the newest comes at once with "+N in Activity".
6. Other players: system activated, exploration, agent, commander, hero, action card, breakthrough, a roll outside combat, the result of a reaction window.
   Yourself: only what you did not know before the click (a drawn card, a roll).
7. Only in Activity: movement, payments, trade, votes, passes.
8. A refused action uses the same place and keeps its warning look. A private message ("your card came back") too, only for its owner.
9. A result never shows before the 3D dice have landed (`diceGate`).

| Today | After |
|---|---|
| Reaction and Sabotage banner | Decisions panel |
| "Window open now" rows for the same cards | merged into the reaction |
| "Window closed" rows | removed; Hold returns to the window |
| Window result (4 s), revealed cards (6 s + chip), table roll toast (7 s + OK) | the notice |
| Relic reveal scene | stays as it is (user: it is important); not repeated in the notice |
| Hero, breakthrough, Fracture, Custodians scenes | stay |
| Exploration window of the explorer | always for a person (T-0929, 2026-12-25): Draw for each planet, the card stays open with what became of it, one Done; a bot seat / covered seat keeps the automatic flow |
| Phase / turn band (about 2 s) | stays |

## 2. The Decisions panel

1. Every reaction (map, battle, invasion, agenda, Sabotage) is a decision there. The banner and `--banner-slot-h` go away.
2. One decision is open, the others are one-line rows under it, clickable. Order: Sabotage, other timed reactions, mandatory decisions, trade offers,
   optional ones.
3. An open reaction never folds to the pill because another window is open (changes the rule in `AGENTS.md` "Window layout"). In a battle the panel is already
   docked in the centre column. A timed decision stays visible above the relic scene; plain notices wait until that scene ends.
4. A reaction shows without hovering: what happened, the open card, the names of the other playable cards, "If you pass". Card text on hover.
5. **Skip** shows the next card and stays on this computer: the server hears nothing. **Pass** ends the window for you. Skip on the last card is Pass.
6. One card per window. After a play: "<card> waits for its turn", the other cards are greyed out with "can be played after it".
7. When the window opens again, the first line says why ("<player> played <card>, you can react again"). Skipped cards are back; muted ones are not.
8. Nothing to play (network only; in solo such a window closes at once): a small row with what happened, "You have nothing to play", Pass and More time.
   Only its owner sees it.
9. "Pass this combat", "Pass <agent> this round" and "Ask me only when it concerns me" are in one menu, "Don't ask me...". Dragging a card from the hand stays.

## 3. Several plays in one window

The engine does points 1-4 already (`core/queued_plays.py`, R54.17; `docs/rules_tirules/R_abilities.md:36-37,70-73`); only their screen is new.

1. Everybody picks in secret. Nobody sees that somebody played, not even a count.
2. When the window closes, one play resolves: "when" before "after", then initiative from the active player (action phase) or speaker order (agenda).
3. The window opens again, so the others can react to the new state. Then the next play.
4. A play that is no longer legal returns to the hand; its owner reads why.

### 3a. Taking a waiting play back (Q8, user's yes 2026-12-24; this part is new in the engine)

Today a waiting play resolves by itself as soon as it is legal and its owner cannot stop it. By the rules a player decides when their turn in the window
comes (`R_abilities.md:36,70-73`), so the queue binds more than the table does.

1. Until its turn comes, the owner can take the play back. The card returns to the hand at once and, while the window is open, they may play another
   one or the same with other choices.
2. When the window opens again after somebody's card, the owner is asked: what has just happened, "Your <card> is next", **Keep** or **Take back**.
3. No answer in time means Keep. "More time" works as in every window. In solo the window waits for the answer, also when nobody has another card.
4. Private: other clients see neither the question, nor Keep, nor Take back, and none of them changes the length of a network window.
5. Once the play is on the table (from the start of its own Sabotage window) it cannot be taken back. Taking back is not a Pass: only a real Pass is a decline
   under `R_abilities.md:72-73`. No ruling describes a take back or forbids it (rulings check 2026-12-24); the source is this decision.
6. Time to decide (network): a window that opens again after a play resolved lasts at least 6 s, in combat and outside it (today the draw can give 3 s
   in combat and 4 s outside). The floor holds in every such window, whether or not somebody has a play waiting: a longer window only for them would
   reveal the card. Clicks of all eligible players still close it early; Keep and Take back count as such a click, and a pass made by the engine does
   not. First windows keep their draw. The owner can also take the play back during the Sabotage window of the play before theirs.
7. `R54.md` 54.11 and 54.17 get the entries before the code; new endpoint with `actor`, an API scenario, a payload test for a third player.

## 4. Activity

1. Every named component has its description on hover. Missing today: relics and faction abilities (always), leaders and breakthroughs named by an
   `ability_used` / `effect` fact, strategy cards (secondary, exhausted, readied), agendas in the headline and in vote outcomes, units in many facts.
2. A copied agent is named as the one that was used: "Ssruu (as Captain Mendosa)", like the decision window does (`offers.py:82-94`). Today the feed records only the
   copied id, on both paths (`saar.py:486-488` through `activity.py:2130-2133`; `faction_components.py:179-181`). The hover shows both cards.
3. No empty lines such as "used a component" or "State updated" for anything the current game can produce.
4. A guard test fails when a component is named without a description.

## Implementation and testing decisions

- The notice reads the Activity facts, as `CardRevealBanner` does today, and uses the same sentence builder: one source of text for both.
- Privacy: a queued play, a Skip and "nothing to play" never reach another client. A test compares what a third player receives with and without them.
- `diceGate`, `useDecisionOffers`, `DecisionFrame` and `windowStory.ts` are reused.
- Frontend tests by ARIA role. A test for: order of decisions, Skip sends no request, last Skip passes once, notice merging and the "+N" case.
- The e2e layout check asserts that the battle has the same position and size with and without a reaction.
- `AGENTS.md` (window layout), `docs/UI_DECISIONS.md` (e) and `R54.md` (names of the UI parts) are updated in the ticket that changes the code.

## Out of scope

- Length of the windows (except the 6 s floor of 3a), who is asked, order of resolution.
- Bots taking a waiting play back.
- The look of the relic, hero, breakthrough, Fracture and Custodians scenes.
- Phones.
