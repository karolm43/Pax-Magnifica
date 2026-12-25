import type { MainTab } from "@/domains/navigation/mainTabStore";
import { TUTORIAL_TARGETS as T, type TutorialTargetId } from "./targets";

/** Where the screen has to be for a step: the board, the areas under it, or another tab. */
export type TourPlace = "board" | "areas" | Exclude<MainTab, "map">;

/** Things a step lets the player do (watched in `tourTasks.ts`). None of them touches the game. */
export type TourTaskId =
  | "zoom"
  | "dossier"
  | "lens"
  | "area"
  | "back"
  | "search"
  | "card"
  | "lore"
  | "chronicle"
  | "clean";

/** One stop of the screen tour. */
export type TourStep = {
  id: string;
  /** Region to spotlight; with a list, the first one on screen wins (fallbacks in order). */
  target: TutorialTargetId | TutorialTargetId[];
  title: string;
  body: string;
  /** Ringed as well, when it is on screen. */
  also?: TutorialTargetId[];
  /** Makes sense on the player's own turn: until then the tour offers other chapters. */
  needsTurn?: boolean;
  /** Default: the board. The tour goes there by itself. */
  place?: TourPlace;
  /** "Try it": ticked off when the player does it. Next works without it. */
  task?: { id: TourTaskId; label: string };
};

export type TourChapterId =
  | "board"
  | "around"
  | "pieces"
  | "turn"
  | "cards"
  | "tabs"
  | "story"
  | "table"
  | "status"
  | "agenda";

export type TourChapter = {
  id: TourChapterId;
  title: string;
  /** One line for the list of chapters in the guide. */
  summary: string;
  steps: TourStep[];
};

/** Resolves a target id to its visible element, or null (injected so helpers stay testable). */
export type TargetFinder = (id: TutorialTargetId) => HTMLElement | null;

export const TOUR_CHAPTERS: TourChapter[] = [
  {
    id: "board",
    title: "The board",
    summary: "Pan, zoom, look at systems, switch on lenses.",
    steps: [
      {
        id: "map",
        target: T.map,
        title: "The galaxy",
        body: "This is the board, with Mecatol Rex in the centre. Drag it to move around, or scroll with the wheel.",
      },
      {
        id: "zoom",
        target: T.mapToolbar,
        title: "Zoom",
        body: "Hold Ctrl and turn the wheel to zoom at the pointer. The + and - keys and these buttons zoom too. Press 0 to fit the board to the window.",
        task: { id: "zoom", label: "Zoom in or out" },
      },
      {
        id: "systems",
        target: [T.ownSystem, T.map],
        title: "Systems and planets",
        body: "Rest the pointer on a system, planet, unit or token to see its card. Right-click a system to open a window with all its details.",
        task: { id: "dossier", label: "Right-click a system" },
      },
      {
        id: "lenses",
        target: T.mapLenses,
        title: "Map lenses",
        body: "Lenses mark what you are looking for: planet traits (Y), technology specialties (T), attachments (A), Space Cannon range (P) and who controls each system (O).",
        task: { id: "lens", label: "Press Y" },
      },
      {
        id: "picking",
        target: T.map,
        title: "Choosing on the board",
        body: "When the game needs a system or a planet from you, the ones you can choose light up on the board. Click one to choose it.",
      },
    ],
  },
  {
    id: "around",
    title: "Getting around",
    summary: "Visit the players' areas, come back to the map, search.",
    steps: [
      {
        id: "field",
        target: T.ownField,
        title: "The players' fields",
        body: "Every player has a field next to the board; this one is yours. Click the part with the name to visit that player's area under the board. Keys 1 to 8 do the same, seat by seat.",
        task: { id: "area", label: "Press 1 or click a name" },
      },
      {
        id: "seats",
        target: T.seatBar,
        place: "areas",
        title: "The seat bar",
        body: "From here you can reach every player and the objectives (G). The [ and ] keys go to the previous and the next player. With Shift, a number shows that player's field on the board instead.",
      },
      {
        id: "back",
        target: [T.backToMap, T.seatBar],
        place: "areas",
        title: "Back to the map",
        body: "Press B or Home, or click Back to map. You return to the spot on the board that you left.",
        task: { id: "back", label: "Press B" },
      },
      {
        id: "search",
        target: T.search,
        title: "Search the board",
        body: "Type the name of a planet, unit, technology or card. Enter jumps to the first match and then to the next one; Shift + Enter goes back.",
        task: { id: "search", label: "Press /" },
      },
      {
        id: "folded",
        target: T.phasePanel,
        also: [T.eventLog],
        title: "More room for the board",
        body: "The arrow in the head of the players' list and of Activity folds that panel to a tab at the edge of the screen; click the tab to open it. While you look at the areas, the side panels step aside by themselves.",
      },
    ],
  },
  {
    id: "pieces",
    title: "Your pieces",
    summary: "Tokens, ships and cargo in your hand, and how to undo.",
    steps: [
      {
        id: "stores",
        target: T.economy,
        title: "Your stores",
        body: "What you can spend: resources, influence, trade goods and commodities. Your command tokens, and your units on the board, stand next to them. Point at a number to read it in words.",
      },
      {
        id: "tokens",
        target: [T.commandPools, T.economy],
        title: "Command tokens",
        body: "Tactic tokens activate systems. Fleet tokens limit how many ships, not counting fighters, you may have in one system. Strategy tokens pay for the secondary abilities of other players' Strategy Cards.",
      },
      {
        id: "activate",
        target: [T.tacticPool, T.commandPools, T.activateSystem],
        also: [T.activateSystem],
        needsTurn: true,
        title: "Activate a system",
        body: "On your turn in the action phase, drag a token from your tactic pool onto a system to activate it, then choose Activate system in the menu. You can also drag the tactic token in the top bar, or press Activate system and click the system, then choose Activate system.",
      },
      {
        id: "ships",
        target: [T.ownSystem, T.map],
        needsTurn: true,
        title: "Move your ships",
        body: "Then drag ships onto the active system, or click a glowing system and choose units from it. Ctrl + click selects units from several stacks.",
      },
      {
        id: "cargo",
        target: [T.ownSystem, T.map],
        needsTurn: true,
        title: "Take cargo along",
        body: "While you drag ships, right-click fighters or ground forces in the same system to take one along. Shift + right-click, or Ctrl while you move over them, takes as many as fit. The strip at the pointer shows the free cargo space.",
      },
      {
        id: "plan",
        target: [T.tacticalNext, T.ownSystem, T.map],
        needsTurn: true,
        title: "The flight plan",
        body: "A dropped ship does not move at once: it goes into the flight plan in the tactical window, with ships from other systems too. Press Fly once to send them all. The window then leads you through combat, invasion and production.",
      },
      {
        id: "undo",
        target: [T.undo, T.hand],
        title: "Undo",
        body: "Undo in the hand bar takes back your last step. It works until someone else acts, dice roll or cards are drawn. The tactical window has its own undo for the activation and the movement.",
      },
    ],
  },
  {
    id: "turn",
    title: "Your turn",
    summary: "What to do now, your actions, deals and missed moments.",
    steps: [
      {
        id: "phase",
        target: T.phasePanel,
        title: "The players",
        body: "Here you see the phase, the round, whom the game waits for and why. Below are all players in turn order, with their Strategy Cards and points; click one to visit their area.",
      },
      {
        id: "coach",
        target: [T.coach, T.phasePanel],
        title: "What now?",
        body: "A short hint about what you can do at this moment. Show me marks the place on the screen, and Learn more opens the guide.",
      },
      {
        id: "strategy",
        target: [T.strategyCardChoice, T.ownStrategyCard],
        title: "Your Strategy Card",
        body: "In the strategy phase, click a card on the table to read it and press Confirm choice to take it. Its number decides when you act: lower numbers go first. In the action phase it lies at the bottom left; click it and press Play.",
      },
      {
        id: "turn",
        target: T.turnControls,
        needsTurn: true,
        title: "Your actions",
        body: "In the action phase you take one action each turn: activate a system, play your Strategy Card, play an action card or use Component. The button in the middle then ends your turn. You can pass once your Strategy Card is played.",
      },
      {
        id: "deals",
        target: [T.transaction, T.turnControls],
        also: [T.reactions],
        title: "Deals and reactions",
        body: "Transaction opens the trading table and does not use up your action. Reactions decides when the game should pass for you outside your turn.",
      },
      {
        id: "hold",
        target: [T.hold, T.hand],
        title: "Missed the moment?",
        body: "Hold goes back to an earlier step in which one of your cards could be played, and plays it there. Boosts, next to it, lists other players' agents that could help you now.",
      },
    ],
  },
  {
    id: "cards",
    title: "Cards",
    summary: "Read and play the cards in your hand, see every technology.",
    steps: [
      {
        id: "hand",
        target: [T.handTabs, T.hand],
        title: "Your hand",
        body: "Action cards, objectives, promissory notes, relics and technologies each have a tab here. The arrow on the right folds the hand.",
      },
      {
        id: "read",
        target: T.hand,
        title: "Read a card",
        body: "Open a tab with cards, then click one to read it. If it cannot be played now, the card tells you why.",
        task: { id: "card", label: "Open a card from any tab" },
      },
      {
        id: "play",
        target: [T.playableCard, T.hand],
        title: "Play a card",
        body: "Drag the card onto the play zone that appears above the hand. Only cards that can be played now can be picked up. When one of your reaction cards fits, the game asks you.",
      },
      {
        id: "secrets",
        target: [T.handObjectives, T.hand],
        title: "Secret objectives",
        body: "Your secret objectives lie in the Objectives tab, next to the public ones. Most are scored in the status phase. If you meet one earlier that can be scored at once, a message above the hand offers it.",
      },
      {
        id: "notes",
        target: [T.handNotes, T.hand],
        title: "Promissory notes",
        body: "Give your own notes to other players in a transaction. A note works for the player who received it, never for its owner.",
      },
      {
        id: "techs",
        target: T.techTable,
        title: "Technologies",
        body: "Every technology in the game and who has it, from any page. Click one to read its card. A grey emblem with a line through it is an exhausted copy.",
      },
    ],
  },
  {
    id: "tabs",
    title: "The pages",
    summary: "Objectives, Player and Players.",
    steps: [
      {
        id: "tabs",
        target: T.mainTabs,
        title: "Four pages",
        body: "Map is the table. The other pages show the same game sorted by topic, and you can open them at any time.",
      },
      {
        id: "objectives",
        target: T.objectivesTab,
        place: "objectives",
        title: "Objectives",
        body: "The race for points on the left, and on the right every objective with everyone's progress and where each player's points come from. The same lies under the board: press G on the map.",
      },
      {
        id: "decks",
        target: T.tableDecks,
        place: "objectives",
        title: "Decks and discard piles",
        body: "How many cards every deck still has, with its discard pile under it. Click a discard pile to see the cards in it. Above them lie the laws and the Strategy Cards nobody holds.",
      },
      {
        id: "sheet",
        target: T.factionSheet,
        place: "player",
        title: "Player: your faction sheet",
        body: "Your abilities, units, leaders and command tokens, laid out as on a real table. The label on a unit says how many you could build now; point at it to see the limit.",
      },
      {
        id: "playmat",
        target: T.playmatCards,
        place: "player",
        title: "Your cards on the table",
        body: "Below the sheet lie your technologies, Strategy Card, planets, cards in play and hand. Click a card to read it in full.",
      },
      {
        id: "advisor",
        target: T.advisor,
        place: "player",
        title: "The advisor",
        body: "Tips worked out from the board, a comparison with the other players, what you can build, and the strength of your army. The row at the top of this tab shows the same for any other player.",
      },
      {
        id: "players",
        target: T.playersTab,
        place: "players",
        title: "Players",
        body: "Everyone next to each other, with planets, technologies, units and tokens. You see how many cards the others hold, but not which ones.",
      },
    ],
  },
  {
    id: "story",
    title: "The story",
    summary: "Lore, faction voices, the event log and the chronicle.",
    steps: [
      {
        id: "lore-cards",
        target: [T.ownSystem, T.map],
        title: "Stories on the cards",
        body: "Many cards end with a short story in italics. Planets, systems and units have them too: rest the pointer on one to read it.",
      },
      {
        id: "lore",
        target: [T.loreButton, T.factionSheet],
        place: "player",
        title: "The story of your faction",
        body: "Lore opens the full story of the faction on the sheet. Choose another player at the top of this tab to read theirs.",
        task: { id: "lore", label: "Open Lore" },
      },
      {
        id: "say",
        target: [T.say, T.ownField],
        title: "Faction voices",
        body: "Say lets your faction speak one of its lines. Everyone sees it above your field and in the chat.",
      },
      {
        id: "events",
        target: [T.eventLog, T.mapToolbar],
        title: "Activity",
        body: "What just happened, newest first. The full log (L) keeps the whole game by round and turn, with search and filters. Folded, its tab says how many entries are new.",
      },
      {
        id: "chronicle",
        target: [T.chronicle, T.menu],
        title: "Chronicle of the Empire",
        body: "The same events told as a story, with one chapter for each round. Open the menu and press Chronicle.",
        task: { id: "chronicle", label: "Open the Chronicle" },
      },
    ],
  },
  {
    id: "table",
    title: "At the table",
    summary: "Other players' hands, chat, settings, clean view, bug reports.",
    steps: [
      {
        id: "hands",
        target: T.map,
        title: "Hands over the board",
        body: "In a network game you see where the others point, and the ships or the command token they hold. They see yours too. Cards are never shown.",
      },
      {
        id: "chat",
        target: T.chat,
        title: "Chat and whispers",
        body: "Write to everyone, or choose one player to whisper. The others see that you whisper, but not what.",
      },
      {
        id: "sound",
        target: [T.sound, T.menu],
        title: "Sound",
        body: "Sound in the menu sets the volume of the music, faction voices, battle effects and interface separately, or skips to the next track.",
      },
      {
        id: "settings",
        target: [T.settings, T.menu],
        title: "Settings and theme",
        body: "Both are in the menu. In Settings, the Display tab turns your hand and the others' hands on or off, puts your seat on your side of the screen and offers colour-blind friendly colours.",
      },
      {
        id: "clean",
        target: [T.mainTabs, T.map],
        title: "Clean view",
        body: "H hides the interface, so that only the board is left. Press H again or Esc to bring it back. It also comes back when the game needs your decision.",
        task: { id: "clean", label: "Press H" },
      },
      {
        id: "bug",
        target: [T.bugReport, T.menu],
        title: "Found a problem?",
        body: "Bug in the menu takes a screenshot and saves a report together with the current game. Rules opens the rules of the game.",
      },
      {
        id: "guide",
        target: [T.guide, T.menu],
        title: "Help is always here",
        body: "How to play in the menu opens the guide to the game, and Tour of the screen lists the chapters of this tour. Press ? to see all keyboard shortcuts.",
      },
    ],
  },
  {
    id: "status",
    title: "Status phase",
    summary: "Score objectives, take new command tokens, ready everything.",
    steps: [
      {
        id: "panel",
        target: [T.statusPanel, T.phasePanel],
        title: "The end of the round",
        body: "When everyone has passed, the round ends in the status phase. The window on the left runs its eight steps and shows what is left for you.",
      },
      {
        id: "score",
        target: [T.statusObjectives, T.objectives],
        title: "Score objectives",
        body: "Score at most one public and one secret objective you meet. The window lists what you can score now; press Done scoring when you are ready, or Score nothing.",
      },
      {
        id: "tokens",
        target: [T.statusTokens, T.commandPools],
        title: "New command tokens",
        body: "Every player gains two command tokens and splits all of them between the tactic, fleet and strategy pools. Steppers change the split; Confirm ends your placement.",
      },
      {
        id: "next",
        target: [T.phasePanel],
        title: "The phase moves on by itself",
        body: "Cards ready and units are repaired. Nobody clicks a button: once nothing is pending the next phase (or a new round) begins by itself, with an info notice.",
      },
    ],
  },
  {
    id: "agenda",
    title: "Agenda phase",
    summary: "The Council, the vote, the count and the laws.",
    steps: [
      {
        id: "when",
        target: [T.mecatolRex, T.map],
        title: "When the Council opens",
        body: "The agenda phase joins the round once the Custodians token has left Mecatol Rex, here in the middle of the board. The Council window then opens by itself after the status phase.",
      },
      {
        id: "laws",
        target: [T.objectives, T.objectivesTab],
        title: "The laws in play",
        body: "Laws stay in play and change the rules for everyone. They are listed with the objectives (press G) and on the Objectives page.",
      },
      {
        id: "card",
        target: [T.agendaCard, T.agendaWindow, T.phasePanel],
        title: "The agenda",
        body: "The speaker reveals the top card of the agenda deck; each outcome stands on one side of it. Everyone reads them before the vote.",
      },
      {
        id: "vote",
        target: [T.agendaSeats, T.agendaCast, T.phasePanel],
        title: "The vote",
        body: "Exhaust planets to cast votes equal to their influence; all your votes go to one outcome. The speaker votes last and decides a tie or a vote nobody cast.",
      },
      {
        id: "outcome",
        target: [T.agendaOutcomes, T.agendaCard, T.agendaWindow],
        title: "The result",
        body: "The outcome with the most votes resolves after a reaction window, and the speaker moves the table on. A law with For or Elect stays in play; everything else is discarded.",
      },
    ],
  },
];

export function tourChapter(id: TourChapterId): TourChapter {
  return TOUR_CHAPTERS.find((c) => c.id === id) ?? TOUR_CHAPTERS[0];
}

/** The chapter after this one; null after the last. */
export function nextTourChapter(id: TourChapterId): TourChapter | null {
  return TOUR_CHAPTERS[TOUR_CHAPTERS.findIndex((c) => c.id === id) + 1] ?? null;
}

export const placeOf = (step: TourStep): TourPlace => step.place ?? "board";

export function targetsOf(step: TourStep): TutorialTargetId[] {
  return [...(Array.isArray(step.target) ? step.target : [step.target])];
}

/** The first visible element among the step's targets (fallbacks in order), or null. */
export function resolveStep(step: TourStep, find: TargetFinder): HTMLElement | null {
  for (const id of targetsOf(step)) {
    const el = find(id);
    if (el) return el;
  }
  return null;
}

/**
 * Whether a step can be shown. A step of the place on screen needs its region there; one of
 * another place is expected to have it and is checked on arrival.
 */
export function stepAvailable(step: TourStep, here: TourPlace, find: TargetFinder): boolean {
  return placeOf(step) !== here || resolveStep(step, find) !== null;
}

/** The next step index from `from` in direction `dir` (exclusive) that can be shown, or null. */
export function nextAvailableStep(
  steps: TourStep[],
  from: number,
  dir: 1 | -1,
  available: (step: TourStep) => boolean,
): number | null {
  for (let i = from + dir; i >= 0 && i < steps.length; i += dir) {
    if (available(steps[i])) return i;
  }
  return null;
}

/** Chapters that only look around: they can be played while another player has the turn. */
export const needsTurn = (chapter: TourChapter) => chapter.steps.some((step) => step.needsTurn);

/** What to play while a chapter waits for the player's turn; null = all of it was played. */
export function meanwhileChapter(
  chapters: TourChapter[],
  waiting: TourChapterId,
  done: readonly TourChapterId[],
): TourChapter | null {
  return (
    chapters.find((c) => c.id !== waiting && !done.includes(c.id) && !needsTurn(c)) ?? null
  );
}
