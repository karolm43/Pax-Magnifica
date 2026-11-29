/**
 * Treść okna „How to play” (samouczek). Ogólny przebieg gry i obsługa ekranu — bez liczb
 * z kart (te są w grze i w przeglądarce zasad). Teksty widoczne dla gracza po angielsku.
 * Każdy rozdział = krótkie akapity + punkty; `hint` to wyróżniona wskazówka „w tej grze”.
 */

export type ChapterId =
  | "goal"
  | "screen"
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
      "Every faction plays differently. Open your player area to read your abilities, leaders, and starting technology.",
    ],
    hint: 'The "What now?" section of the phase panel (top left) always tells you what to do next. Click "Learn more" in it to jump to the matching chapter here.',
  },
  {
    id: "screen",
    title: "The screen",
    intro: "Everything happens on the galaxy map. Panels around it show your options.",
    points: [
      "Map: drag to pan, scroll or press + / - to zoom, and press 0 to fit the board. Click a system or planet to inspect it.",
      "Turn panel: your Strategy Card and turn buttons (Activate system, Pass, Component, Transaction, End turn).",
      "Hand (bottom): your action cards, promissory notes, and secret objectives. Click a card to read it.",
      "Map toolbar: lenses (planet traits, tech skips, Space Cannon range), Event log, How to play, and Settings.",
      "Number keys 1–8 open each player's area; G shows objectives and points; ? lists all shortcuts.",
      "Chat (bottom left) lets you message everyone or whisper to one player.",
      '"What now?" (in the phase panel, top left) tells you what to do at any moment. Click its header to fold it to one line.',
    ],
    hint: "Whenever you choose a planet or system, click one of the highlighted targets on the map.",
  },
  {
    id: "round",
    title: "A game round",
    intro: "The game runs in rounds. Each round has four phases, always in this order:",
    points: [
      "1. Strategy phase: everyone picks a Strategy Card, which sets turn order.",
      "2. Action phase: players take turns, one action at a time, until everyone passes.",
      "3. Status phase: score objectives, gain new command tokens, and ready your cards.",
      "4. Agenda phase: the Galactic Council votes on new laws. This phase begins only after someone takes the Custodians token from Mecatol Rex.",
    ],
    hint: "The speaker (shown on the turn panel) picks first in the strategy phase and advances the game to the next phase when everyone is done.",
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
    points: [
      "Tactical action: activate a system to move ships into it, fight, invade planets, and build units.",
      "Strategic action: use the primary ability of your Strategy Card. You must do this before you can pass.",
      'Component action: play an action card or use any ability marked "Action".',
      "Pass: you take no more turns this round. Passed players can still follow secondaries and play some reaction cards.",
    ],
    hint: "After your action, press End turn to pass play to the next player.",
  },
  {
    id: "tactical",
    title: "Tactical action",
    intro:
      "Press Activate system and click a system to place a command token from your tactic pool there. You cannot activate a system that already has one of your tokens this round.",
    points: [
      "Movement: drag ships that can reach the system into it. Ships with capacity can carry fighters and ground forces.",
      "Space Cannon: units with SPACE CANNON in range may fire at the ships that arrived.",
      "Space combat: if another player has ships there, you fight.",
      "Invasion: bombard, then land ground forces on planets. Win ground combat to take control.",
      "Production: if you have a space dock or other PRODUCTION unit there, build new units.",
    ],
    hint: "The tactical panel on the map walks you through these steps one by one. Press Next step to move on.",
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
    hint: "All dice roll on the 3D dice table on screen, and the engine counts the hits.",
  },
  {
    id: "status",
    title: "Status phase",
    intro: "A short bookkeeping phase that the game mostly handles for you.",
    points: [
      "Score objectives: at most one public and one secret objective that you qualify for right now.",
      "The game reveals a new public objective and deals an action card to each player.",
      "Command tokens are removed from the board. You gain new tokens and may redistribute all of them between your tactic, fleet, and strategy pools.",
      "Exhausted planets and cards ready, damaged units are repaired, and Strategy Cards return to the table.",
    ],
    hint: "The status window shows only the choices you need to make: what to score and where to place your tokens.",
  },
  {
    id: "agenda",
    title: "Agenda phase",
    intro: "The Galactic Council votes on two agendas each round, one after the other.",
    points: [
      "Starting to the left of the speaker, each player votes for an outcome by exhausting planets for their influence, or abstains.",
      "Laws stay in play and change the rules; directives take effect once and are discarded.",
      "Some action cards can be played during the vote, before or after the agenda is revealed.",
      "The speaker breaks ties.",
    ],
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
      "Action cards: drag a card from your hand onto the table to play it. Only cards you can legally play right now can be picked up.",
      "Reaction cards: the game prompts you automatically at the right moment.",
      "Promissory notes: your faction's favors. Trade them in a transaction; other players may play yours.",
      "Secret objectives: score them in the status phase (or during combat or the action phase if the card says so).",
    ],
  },
  {
    id: "online",
    title: "Playing online",
    intro: "One player hosts the game on their computer; the others join with a link.",
    points: [
      "The host opens a network game from the main menu and sends each player their personal invite link.",
      "Each player sees only their own hand and secret objectives.",
      "The game saves automatically; the host can resume it later from Load game.",
      "Bots can fill empty seats and play on their own.",
    ],
    hint: "Found a problem? Use Bug in the top bar to save a report with the current game state.",
  },
];

export function chapterById(id: ChapterId): Chapter {
  return CHAPTERS.find((c) => c.id === id) ?? CHAPTERS[0];
}
