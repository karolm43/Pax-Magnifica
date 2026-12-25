/**
 * Contextual micro-helps (tutorial Layer 4): the short texts behind the small `?` buttons in
 * the HUD. Conceptual only - no numbers from cards (those live in the game data and the rules
 * browser). Each help may link to a chapter of the How to play guide.
 */
import type { ChapterId } from "./tutorialContent";

export type MicroHelp = {
  /** Short topic name, used in the button's accessible name ("Help: <topic>"). */
  topic: string;
  title: string;
  /** 2-5 short lines, rendered as bullets. */
  lines: string[];
  /** How to play chapter opened by "Learn more". */
  chapter?: ChapterId;
};

export const MICRO_HELPS = {
  commandPools: {
    topic: "Command tokens",
    title: "Command tokens (T / F / S)",
    lines: [
      "Tactic pool (T): spend one to activate a system; some abilities also spend them. On your turn, drag the T onto a system and choose Activate system in the menu.",
      "Fleet pool (F): limits how many non-fighter ships you may have in each system. These tokens are not spent.",
      "Strategy pool (S): spend one to follow the secondary ability of another player's Strategy Card.",
      "In the status phase you gain two command tokens and may redistribute the tokens on your command sheet.",
    ],
    chapter: "economy",
  },
  tradeGoods: {
    topic: "Trade goods and commodities",
    title: "Trade goods & commodities",
    lines: [
      "Trade goods can be spent as resources or influence.",
      "Commodities have no value to you until you trade them to another player, where they become that player's trade goods.",
      "Your commodity value (the number after the slash) is the maximum number of commodities you can hold.",
    ],
    chapter: "economy",
  },
  tacticalAction: {
    topic: "Tactical action",
    title: "Tactical action",
    lines: [
      "The steps run in order: movement, Space Cannon offense, space combat, invasion, production. Steps with nothing to resolve are skipped.",
      "Movement: drag ships onto the system. While you drag them, right-click fighters or ground forces to take them along; the strip at the pointer shows the free cargo space.",
      "The main button resolves the current step and moves on to the next one.",
      "Undo activation takes the token back while nothing has moved yet.",
      "End action now skips the remaining steps, unless something is still unresolved (e.g. a mandatory space combat).",
    ],
    chapter: "tactical",
  },
  secondary: {
    topic: "Strategy Card secondary",
    title: "Secondary ability",
    lines: [
      "When a player resolves a Strategy Card's primary ability, every other player may resolve its secondary ability.",
      "Following usually costs one command token from your strategy pool; the cost line below shows what this one costs you.",
      "You may decline: choose Don't follow and nothing is spent.",
      "Players decide in turn order, starting with the player to the left of the active player.",
    ],
    chapter: "strategic",
  },
  wheel: {
    topic: "Your actions",
    title: "Your actions",
    lines: [
      "On your turn you do one action: activate a system, play your strategy card, or use a component action.",
      "A gold rim means the button works now. Point at a grey one to read why it does not.",
      "Transactions are no action: make them at any moment of your turn.",
      "The seal in the middle passes, or ends your turn once your action is done.",
      "Reactions sets which reaction windows open for you.",
    ],
    chapter: "strategic",
  },
  strategyPick: {
    topic: "Choosing a strategy card",
    title: "Choosing a strategy card",
    lines: [
      "Click a card to read it; Confirm choice in its window takes it.",
      "The number on the card is your initiative: lower numbers act earlier in the action phase.",
      "You play the primary ability once this round; the other players may then use the secondary.",
      "Trade goods lying on a card go to the player who takes it.",
    ],
    chapter: "strategic",
  },
  mapLenses: {
    topic: "Zoom and map lenses",
    title: "Zoom and map lenses",
    lines: [
      "Ctrl and the mouse wheel zoom at the pointer. Drag the empty map to move it.",
      "Fit shows the whole board; 100% shows it at full size.",
      "The buttons below mark planet traits, technology skips, attachments, Space Cannon range and control on the map.",
    ],
  },
  handTools: {
    topic: "Undo, Hold and Boosts",
    title: "Undo, Hold and Boosts",
    lines: [
      "Undo takes back your own last step, while nobody else has acted since.",
      "Hold is for a missed moment: it returns the game to an earlier step to play a card from your hand there.",
      "Boosts lists other players' agents you may ask for right now, with a payment if you like.",
      "Point at a button to see why it is grey.",
    ],
  },
  battle: {
    topic: "Combat",
    title: "How combat works",
    lines: [
      "Combat is fought in rounds until only one side has units left, or one side retreats.",
      "At the start of each round a player may announce a retreat.",
      "Each unit rolls its combat dice; every result equal to or higher than its combat value is a hit.",
      "Each player assigns the hits they receive to their own units, which are destroyed.",
      "A unit with Sustain Damage may take one hit without being destroyed.",
    ],
    chapter: "combat",
  },
} as const satisfies Record<string, MicroHelp>;

export type MicroHelpId = keyof typeof MICRO_HELPS;
