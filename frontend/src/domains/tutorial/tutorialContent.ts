/**
 * Treść okna „How to play” (samouczek). Ogólny przebieg gry i obsługa ekranu — bez liczb
 * z kart (te są w grze i w przeglądarce zasad). Teksty widoczne dla gracza po angielsku.
 * Każdy rozdział = krótkie akapity + punkty; `hint` to wyróżniona wskazówka „w tej grze”.
 */

import type { TourChapterId } from "./tourSteps";

export type ChapterId =
  | "goal"
  | "tour"
  | "screen"
  | "tabs"
  | "pieces"
  | "shortcuts"
  | "lore"
  | "round"
  | "strategy"
  | "action"
  | "tactical"
  | "strategic"
  | "combat"
  | "status"
  | "agenda"
  | "economy"
  | "cards"
  | "online";

export type Chapter = {
  id: ChapterId;
  title: string;
  intro: string;
  points: string[];
  hint?: string;
  /** Chapters of the screen tour that show this on screen ("Show me"). */
  tours?: TourChapterId[];
};

export const CHAPTERS: Chapter[] = [
  {
    id: "goal",
    title: "Goal of the game",
    intro:
      "You lead one of the great factions of the galaxy. The first player to reach the victory point goal (usually 10 points) wins.",
    points: [
      "Most points come from objectives: public objectives everyone can score, and secret objectives only you know.",
      "To score them, you expand, build fleets, research technology, trade, negotiate, and fight.",
      "Every faction plays differently. Open the Player tab to read your abilities, leaders, and technologies.",
    ],
    hint: 'The "What now?" section under the players (left) always tells you what to do next. Click "Learn more" in it to jump to the matching chapter here.',
  },
  {
    id: "tour",
    title: "Tour of the screen",
    intro:
      "Short chapters that show you the screen itself: where things are and how to use them. Play them in any order, as often as you like.",
    points: [
      "Some steps ask you to try something. What they ask for never changes the game.",
      "Close the tour at any time; you are then back where you started.",
    ],
  },
  {
    id: "screen",
    title: "The screen",
    intro: "Everything happens on the galaxy map. Panels around it show your options.",
    points: [
      "Map: drag it to move around, or scroll with the wheel. Hold Ctrl and turn the wheel to zoom, or press + and -. Press 0 to fit the board to the window.",
      "Systems: rest the pointer on a system, planet, unit or token to see its card. Right-click a system to see all its details.",
      "Players (left): the phase, the round, whom the game waits for and why, everyone in turn order with their points, and What now?, a short hint for this moment.",
      "Your actions (bottom right): the buttons for your turn. A gold rim means the button works now; point at a grey one to read why it does not. Your Strategy Card lies at the bottom left.",
      "Hand (bottom): your cards, and Undo, Hold and Boosts.",
      "Top bar: search, what you can spend, your command tokens and units, the pages and the menu.",
      "Menu (top right): whose seat you play, Settings, Chat, Rules, Bug, Sound and the theme. The host finds Invites and the host tools there; those tools repair the table and ignore the rules.",
      "Decision windows can be dragged by their title. Double-click the title to put a window back.",
    ],
    hint: "Whenever you choose a planet or system, click one of the highlighted targets on the map.",
    tours: ["board", "turn"],
  },
  {
    id: "tabs",
    title: "Pages and panels",
    intro: "The pages at the top right show the same game in four ways. The menu next to them holds the tools.",
    points: [
      "Map: the board, with the objectives and every player's area under it.",
      "Objectives: the race for points, every objective with everyone's progress, and where each player's points come from.",
      "Objectives also has the laws, the Strategy Cards nobody holds, and the decks with their discard piles.",
      "Player: one player's faction sheet, leaders, command tokens and cards, followed by the advisor. It opens on you; the row at the top shows the others.",
      "Players: all players next to each other.",
      "Search: finds planets, units, technologies and cards by name and takes you to them.",
      "Next to the board: zoom and the map lenses. In the menu: this guide, the tour, the list of shortcuts, Settings and the Chronicle of the Empire. Unit decals previews other markings and colours for the units.",
      "Activity (right): what just happened. The full log (L) has the whole game, with search and filters.",
      "Player clocks lie on the map if the game uses them.",
    ],
    hint: "The arrow in the head of the players' list and of Activity folds that panel to a tab at the edge of the screen. Click the tab to open it.",
    tours: ["tabs", "around"],
  },
  {
    id: "pieces",
    title: "Moving pieces",
    intro: "Command tokens and ships are moved by hand, as on a real table.",
    points: [
      "Activate: on your turn, drag a token from your tactic pool onto a system and choose Activate system in the menu. The tactic token in the top bar works too, or press Activate system and click the system, then choose Activate system.",
      "Move: drag ships onto the active system, or click a glowing system and choose units from it. Ctrl + click selects units from several stacks.",
      "Cargo: while you drag ships, right-click fighters or ground forces in the same system to take one along. Shift + right-click, or Ctrl while you move over them, takes as many as fit.",
      "The strip at the pointer shows how much cargo space is left.",
      "Flight plan: moves are collected in the tactical window, and nothing moves until you press Fly.",
      "Esc puts down what you are holding.",
    ],
    hint: "Changed your mind? Use Undo activation or Undo movement in the tactical window, or Undo in the hand bar.",
    tours: ["pieces"],
  },
  {
    id: "shortcuts",
    title: "Shortcuts",
    intro: "These keys work on the Map tab while no window is open and you are not typing.",
    points: [
      "1 to 8: the area of the player in that seat. The same key again: back to the map. With Shift: that player's field on the board.",
      "[ and ]: the previous and the next player's area.",
      "G: objectives and points. B or Home: back to the map.",
      "+ and -: zoom. Ctrl + wheel: zoom at the pointer. 0: fit the board to the window.",
      "Y, T, A, P, O: the lenses for planet traits, technology specialties, attachments, Space Cannon range and control.",
      "/ or Ctrl + F: search the board. Enter and Shift + Enter: next and previous match.",
      "H: clean view, only the board. Esc: close a panel or put down a selection. ?: the list of shortcuts.",
    ],
    tours: ["around"],
  },
  {
    id: "lore",
    title: "Lore and sound",
    intro: "The game tells its own story while you play.",
    points: [
      "Many cards, planets, systems and units have a short story in italics. Open the card or rest the pointer on it.",
      "Lore on the faction sheet (Player tab) opens the full story of that faction.",
      "Say in your field next to the board lets your faction speak. Everyone sees the line.",
      "Activity lists everything that happened. The Chronicle of the Empire tells it as a story, round by round.",
      "Sound has separate volumes for music, faction voices, battle effects and the interface.",
      "Theme in the menu changes the colours of the interface.",
    ],
    hint: "Faction animations can be shortened or turned off in Settings, under Display.",
    tours: ["story", "table"],
  },
  {
    id: "round",
    title: "A game round",
    intro:
      "The game runs in rounds. A round starts with three phases, and the agenda phase joins them once the Custodians token has left Mecatol Rex.",
    points: [
      "1. Strategy phase: everyone picks a Strategy Card, which sets turn order.",
      "2. Action phase: players take turns, one action at a time, until everyone passes.",
      "3. Status phase: score objectives, gain new command tokens, and ready your cards.",
      "4. Agenda phase (after the Custodians token is taken): the Galactic Council votes on new laws.",
    ],
    hint: "The speaker (marked in the players' list) picks first in the strategy phase. Nobody ends a phase by hand: once everyone is done, the next phase starts by itself.",
  },
  {
    id: "strategy",
    title: "Strategy phase",
    intro:
      "Starting with the speaker and going clockwise, each player picks a Strategy Card from the Strategy Card table.",
    points: [
      "The number on the card is your initiative: lower numbers go first in the action phase.",
      "Each card has a primary ability only you can use, and a secondary ability other players may follow.",
      "Cards nobody picks gain a trade good, making them more valuable next round.",
      "In games with fewer players, each player picks more than one card; the table shows how many.",
    ],
    hint: "Read each card's primary and secondary abilities on the table before you pick.",
  },
  {
    id: "action",
    title: "Action phase",
    intro:
      "In initiative order, each player takes one action, then play passes to the next player. This repeats until everyone has passed.",
    tours: ["turn"],
    points: [
      "Tactical action: activate a system to move ships into it, fight, invade planets, and build units.",
      "Strategic action: use the primary ability of your Strategy Card. You must do this before you can pass.",
      'Component action: play an action card or use any ability marked "Action".',
      "Expedition, if the button is there: claim one part of the expedition at the end of your turn.",
      "Pass: you take no more turns this round. Passed players can still follow secondaries and play some reaction cards.",
    ],
    hint: "After your action, press End turn to pass play to the next player.",
  },
  {
    id: "tactical",
    title: "Tactical action",
    intro:
      "Drag a command token from your tactic pool onto a system to activate it, or press Activate system and click the system, then choose Activate system in the menu. You cannot activate a system that already has one of your tokens this round.",
    points: [
      "Movement: drag ships that can reach the system into it. Ships with capacity can carry fighters and ground forces: right-click them while you hold the ships.",
      "Space Cannon: units with SPACE CANNON in range may fire at the ships that arrived.",
      "Space combat: if another player has ships there, you fight.",
      "Invasion: bombard, then land ground forces on planets. Win ground combat to take control.",
      "Production: if you have a space dock or other PRODUCTION unit there, build new units.",
    ],
    hint: "The tactical window on the map leads you through these steps. Press Fly to move your ships and Next step to go on.",
    tours: ["pieces"],
  },
  {
    id: "strategic",
    title: "Strategy Cards & secondaries",
    intro:
      "When a player uses a Strategy Card's primary ability, every other player may follow its secondary ability.",
    points: [
      "Following a secondary usually costs one command token from your strategy pool.",
      "A window asks each player in turn whether to follow.",
      "The active player cannot end their turn until everyone has decided.",
    ],
  },
  {
    id: "combat",
    title: "Combat",
    intro: "Combat runs in rounds until only one side has units left, or one side retreats.",
    points: [
      "Each unit rolls one die (some roll more). Any result equal to or higher than its combat value is a hit.",
      "Each player assigns incoming hits to their own units, which are destroyed.",
      "Units with Sustain Damage can absorb one hit without being destroyed; they are repaired in the status phase.",
      "Before space combat begins, Anti-Fighter Barrage can shoot down fighters.",
      "At the start of a round, a player may announce a retreat to an adjacent system that has no enemy ships and contains their own units or planet.",
    ],
    hint: "Click a roll button to throw the dice at once, or hold it to shake them first; the game counts the hits. Hide closes the battle window so that you can look at the map, and the combat goes on.",
  },
  {
    id: "status",
    title: "Status phase",
    intro:
      "A short bookkeeping phase that the game mostly handles for you. Players score one at a time, in initiative order.",
    points: [
      "Score objectives: at most one public and one secret objective that you qualify for right now. Then press Done scoring, or Score nothing.",
      "The speaker reveals a new public objective for everybody; then the game deals an action card to each player.",
      "Command tokens are removed from the board. You gain new tokens and may redistribute all of them between your tactic, fleet, and strategy pools; press Confirm.",
      "Exhausted planets and cards ready, damaged units are repaired, and the Strategy Cards go back to the table.",
      "The next round then starts by itself, or the agenda phase once the Custodians token is gone.",
    ],
    hint: "The status window shows only the choices you need to make: what to score and where to place your tokens.",
    tours: ["status"],
  },
  {
    id: "agenda",
    title: "Agenda phase",
    intro:
      "Once the Custodians token has left Mecatol Rex, every round ends with the Galactic Council. The window opens by itself.",
    points: [
      "The speaker reveals the top agenda; everyone reads its outcomes. Two agendas are resolved in one phase.",
      "Voting starts to the left of the speaker and the speaker votes last. Exhaust planets to cast votes equal to their influence; all your votes go to one outcome, or you abstain.",
      "The outcome with the most votes resolves. On a tie, or with no votes at all, the speaker decides.",
      "After the count players may still play reaction cards; then the speaker presses Resolve the outcome.",
      "A law with a For or Elect outcome stays in play and changes the rules; everything else is discarded.",
      "Planets stay exhausted between the two agendas. In the Council you may still trade (one transaction with each player per agenda).",
    ],
    hint: 'On an "Elect Planet" agenda the planet is chosen only on the board: the Council folds to a bar and the valid planets light up.',
    tours: ["agenda"],
  },
  {
    id: "economy",
    title: "Resources, influence & tokens",
    intro: "Planets power your economy. Spending a planet exhausts it until the status phase.",
    points: [
      "Resources (left number) pay for units and technology.",
      "Influence (right number) pays for command tokens and provides votes in the Council.",
      "Trade goods can be spent as either resources or influence.",
      "Command tokens: tactic tokens activate systems, fleet tokens limit non-fighter ships per system, and strategy tokens pay for secondaries.",
      "Technology: research with the Technology Strategy Card. Colored prerequisites come from technologies you already own.",
    ],
    hint: 'When you pay, the payment window offers "Auto", or you can choose planets yourself.',
  },
  {
    id: "cards",
    title: "Cards in your hand",
    intro: "Your hand holds cards other players cannot see.",
    points: [
      "Action cards: drag a card from your hand onto the play zone, or click it and press Play. Only cards you can legally play right now can be picked up.",
      "Reaction cards: the game prompts you automatically at the right moment.",
      "Promissory notes: your faction's favors. Trade them in a transaction; other players may play yours.",
      "Secret objectives: score them in the status phase (or during combat or the action phase if the card says so).",
      "Missed the moment for a card? Hold in the hand bar goes back to an earlier step and plays it there, unless dice were rolled, cards were drawn or the phase changed since.",
    ],
    tours: ["cards"],
  },
  {
    id: "online",
    title: "Playing online",
    intro: "One player hosts the game on their computer; the others join its lobby.",
    points: [
      "Play in the main menu shows the lobbies in your network. Create one as the host, or join one from the list.",
      "A lobby that is not in the list can be joined by its address or with the link the host sends you.",
      "Each player sees only their own hand and secret objectives.",
      "The game saves automatically; the host can resume it later from Load game.",
      "Bots can fill empty seats and play on their own.",
      "You see where the others point on the map and which ships or command token they hold. Settings, under Display, has one switch for their hands and one for yours.",
      "Chat (bottom left) reaches everyone. Choose a player there to whisper; the others see that you whisper, but not what.",
      "Reactions, next to your actions, lets the game pass for you outside your turn.",
    ],
    tours: ["table"],
    hint: "Found a problem? Press Bug in the menu to save a report with a screenshot and the current game.",
  },
];

export function chapterById(id: ChapterId): Chapter {
  return CHAPTERS.find((c) => c.id === id) ?? CHAPTERS[0];
}
