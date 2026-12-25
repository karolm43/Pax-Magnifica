/**
 * The tutorial's "What now?" hint - a PURE function of game state -> a short instruction for the
 * player at the screen. No numeric rules: only "what to do now and where to click". Details
 * (the `chapter`) open in the How to play window (`tutorialContent.ts`); `targetId` names the
 * screen region the hint talks about ("Show me" pulses it).
 */
import type { ChapterId } from "./tutorialContent";
import { TUTORIAL_TARGETS, type TutorialTargetId } from "./targets";
import { endReasonText, type EndReason } from "@/domains/victory/endReason";

export type CoachContext = {
  phase: string;
  /** Starting setup (secret objectives, Custodians) is in progress before the first round. */
  setupPending: boolean;
  winner: boolean;
  /** Why the game ended (PT-19); absent/unknown = a neutral "game has ended" line. */
  endReason?: EndReason | null;
  /** Victory-point goal and round counters for the end-reason sentence. */
  vpsToWin?: number;
  round?: number;
  maxRounds?: number | null;
  /** Whose turn it is (display name); null = no player has the turn. */
  turnName: string | null;
  /** The turn belongs to the player at the screen. */
  myTurn: boolean;
  /** The player at the screen (`player_id`), null before the game loads. */
  myId: string | null;
  /** The player whose turn it is is a bot. */
  turnIsBot: boolean;
  /** The player at the screen already has a Strategy Card this round. */
  myCardPicked: boolean;  /** The player at the screen already played (exhausted) their Strategy Card. */
  myCardPlayed: boolean;
  passed: boolean;
  tookAction: boolean;
  activeSystem: string | null;
  tacticalStep: string | null;
  inCombat: boolean;
  /** An open timing window (e.g. a secondary) and whether the player at the screen decides now. */
  windowOpen: boolean;
  myDecision: boolean;
  /** The open window is the held end-of-turn (TURN/END) window (T-0863): options to resolve. */
  turnEndWindowOpen?: boolean;
  /** The end of my turn has begun and no window is left: only an expedition holds it (T-0881). */
  turnEndedEarly?: boolean;
  isSpeaker: boolean;
  canAdvancePhase: boolean;
  /** In this Move ships step the player has held a ship with cargo space. */
  cargoShipHeld: boolean;
  /** Status phase step (`SCORE_OBJECTIVES` | `REVEAL_OBJECTIVE` | `REDISTRIBUTE` | `COMPLETE`), or null outside it. */
  statusStep: string | null;
  /** Agenda phase step (`REVEAL` | `VOTE` | `TIEBREAK` | `COUNTED` | `RESOLVED` | `COMPLETE`). */
  agendaStep: string | null;
  /** The player at the screen is the one voting now. */
  agendaVoter: boolean;
  /** The player at the screen already voted (or abstained, or cannot vote). */
  agendaVoted: boolean;
  /** The agenda's outcome is a planet ("Elect Planet"), chosen on the board. */
  agendaPlanetVote: boolean;
};

export type CoachHint = {
  title: string;
  lines: string[];
  chapter: ChapterId;
  /** The player at the screen has something to do (panel highlight). */
  act: boolean;
  /** Screen region the hint talks about; "Show me" pulses it. Absent = nothing to point at. */
  targetId?: TutorialTargetId;
};

const TACTICAL: Record<string, Omit<CoachHint, "act">> = {
  ACTIVATION: {
    title: "Tactical action: activate",
    lines: [
      "Drag a command token from your tactic pool onto a system, or click the system, then choose Activate system in the menu to activate it.",
    ],
    chapter: "tactical",
    targetId: TUTORIAL_TARGETS.activateSystem,
  },
  MOVEMENT: {
    title: "Tactical action: move",
    lines: [
      "Drag ships onto the active system, or click a glowing system and choose units from it.",
      "While you drag ships, right-click fighters or ground forces to take them along.",
      "Dropped ships go straight into the flight plan. Add ships from other systems, then press Fly once.",
    ],
    chapter: "tactical",
    targetId: TUTORIAL_TARGETS.tacticalAction,
  },
  SPACE_CANNON: {
    title: "Tactical action: Space Cannon",
    lines: ["Units with SPACE CANNON in range may fire at the ships that moved in. Roll, or skip to the next step."],
    chapter: "combat",
    targetId: TUTORIAL_TARGETS.tacticalAction,
  },
  SPACE_COMBAT: {
    title: "Tactical action: space combat",
    lines: ["If two players have ships in the active system, they fight. Follow the battle window round by round."],
    chapter: "combat",
    targetId: TUTORIAL_TARGETS.battle,
  },
  INVASION: {
    title: "Tactical action: invasion",
    lines: [
      "Land ground forces from your ships on planets in the active system (click the planet).",
      "Defenders fight back in ground combat; win to take control of the planet.",
    ],
    chapter: "tactical",
    targetId: TUTORIAL_TARGETS.tacticalAction,
  },
  PRODUCTION: {
    title: "Tactical action: production",
    lines: [
      "If you have units with PRODUCTION here (such as a space dock), add the units you want to build.",
      "Pay with resources by exhausting planets, then finish the action and press End turn.",
    ],
    chapter: "economy",
    targetId: TUTORIAL_TARGETS.tacticalAction,
  },
};

export function coachHint(c: CoachContext): CoachHint {
  if (c.winner) {
    return {
      title: "The game is over",
      lines: [
        `${endReasonText(c.endReason, { vpsToWin: c.vpsToWin, round: c.round, maxRounds: c.maxRounds })} Check the victory screen and the epilogue.`,
      ],
      chapter: "goal",
      act: false,
    };
  }
  if (c.setupPending || c.phase.startsWith("setup")) {
    return {
      title: "Game setup",
      lines: [
        "Choose your starting secret objectives in the setup window.",
        "Check the map to see your starting fleet and nearby systems.",
      ],
      chapter: "goal",
      act: true,
      targetId: TUTORIAL_TARGETS.phasePanel,
    };
  }
  if (c.inCombat) {
    return {
      title: "Battle!",
      lines: [
        "Each round both sides roll one die per unit; a roll equal to or above the unit's combat value is a hit.",
        "Assign hits to your units (Sustain Damage lets a unit absorb one). At the start of a round you may announce a retreat.",
      ],
      chapter: "combat",
      act: true,
      targetId: TUTORIAL_TARGETS.battle,
    };
  }
  if (c.phase === "action" && c.turnEndWindowOpen) {
    return {
      title: "End of turn",
      lines: c.myDecision
        ? [
            "Use or decline each effect on screen. Nothing is lost: the turn waits for your answers.",
            "After the last one the turn passes on, unless an expedition is still possible.",
          ]
        : ["Players are using or declining their end-of-turn effects."],
      chapter: "action",
      act: c.myDecision,
      targetId: TUTORIAL_TARGETS.turnControls,
    };
  }
  if (c.windowOpen && c.myDecision) {
    return {
      title: "Your decision",
      lines: [
        "Another player's card or action gives you a choice (for example, a Strategy Card secondary).",
        "Respond in the prompt on screen to continue.",
      ],
      chapter: "strategic",
      act: true,
      targetId: TUTORIAL_TARGETS.secondaryDecision,
    };
  }
  if (c.canAdvancePhase) {
    // T-0276: the phase advances by itself; there is no speaker button to press any more.
    if (c.phase.startsWith("agenda")) {
      return {
        title: "The agenda phase is ending",
        lines: [
          "Both agendas are resolved and every planet is readied.",
          "Nothing is pending - the next round starts by itself.",
        ],
        chapter: "agenda",
        act: false,
        // T-0289: the speaker's buttons (`agenda-action`) are gone at COMPLETE - pulse the card.
        targetId: TUTORIAL_TARGETS.agendaCard,
      };
    }
    return {
      title: "The phase is ending",
      lines: ["Everyone is done - the next phase starts by itself."],
      chapter: "round",
      act: false,
      targetId: TUTORIAL_TARGETS.phasePanel,
    };
  }
  if (!c.myTurn && c.turnName && c.phase !== "status.scoring" && !c.phase.startsWith("agenda")) {
    return {
      title: c.turnIsBot ? `${c.turnName} (bot) is playing` : `${c.turnName}'s turn`,
      lines: [
        "Watch the map and Activity to see what they do.",
        "Meanwhile, plan your next move: check objectives (G) and your cards.",
      ],
      chapter: "round",
      act: false,
      targetId: TUTORIAL_TARGETS.eventLog,
    };
  }
  if (c.phase === "strategy") {
    return c.myCardPicked
      ? {
          title: "Strategy phase",
          lines: ["You have your Strategy Card. Wait for the others to pick theirs."],
          chapter: "strategy",
          act: false,
          targetId: TUTORIAL_TARGETS.strategyCards,
        }
      : {
          title: "Pick a Strategy Card",
          lines: [
            "Click a card to read it, then press Confirm choice. Lower initiative numbers act first.",
            "Each card has a strong primary ability (for you) and a secondary others may follow.",
          ],
          chapter: "strategy",
          act: true,
          targetId: TUTORIAL_TARGETS.strategyCards,
        };
  }
  if (c.phase === "action") {
    if (c.activeSystem) {
      const step = TACTICAL[c.tacticalStep ?? "MOVEMENT"] ?? TACTICAL.MOVEMENT;
      return { ...step, act: true };
    }
    if (c.windowOpen) {
      return {
        title: "Waiting for others",
        lines: ["Other players are deciding (e.g. whether to follow your secondary). Then press End turn."],
        chapter: "strategic",
        act: false,
        targetId: TUTORIAL_TARGETS.turnControls,
      };
    }
    if (c.turnEndedEarly) {
      return {
        title: "Finish your turn",
        lines: ["No end-of-turn effects are left. Go on an expedition if one is still possible, or press Finish turn to hand over."],
        chapter: "action",
        act: true,
        targetId: TUTORIAL_TARGETS.endTurn,
      };
    }
    if (c.passed || c.tookAction) {
      return {
        title: "End your turn",
        lines: [
          c.passed
            ? "You passed. Press End turn to hand over."
            : "Action done. Press End turn to pass play.",
        ],
        chapter: "action",
        act: true,
        targetId: TUTORIAL_TARGETS.endTurn,
      };
    }
    return {
      title: "Your turn: take one action",
      lines: [
        "Tactical: drag a command token onto a system, or press Activate system and click it, then choose Activate system, to move, fight, invade and build.",
        "Strategic: play your Strategy Card.",
        "Component: drag an action card from your hand, or click Component for abilities.",
        c.myCardPlayed
          ? "Or Pass if you are done for this round."
          : "You can Pass only after you have played your Strategy Card.",
      ],
      chapter: "action",
      act: true,
      targetId: TUTORIAL_TARGETS.turnControls,
    };
  }
  if (c.phase.startsWith("status")) {
    if (c.statusStep === "SCORE_OBJECTIVES") {
      if (c.myTurn) {
        return {
          title: "Status phase: score objectives",
          lines: [
            "Score any objective whose requirements you meet right now (at most one public and one secret).",
            'Then press Done scoring - or Score nothing if you have none.',
          ],
          chapter: "status",
          act: true,
          targetId: TUTORIAL_TARGETS.statusObjectives,
        };
      }
      return {
        title: "Status phase: scoring",
        lines: [
          `${c.turnName ?? "Another player"} scores objectives now; players score one at a time in initiative order.`,
          "The status window shows whose turn it is; yours comes in its turn.",
        ],
        chapter: "status",
        act: false,
        targetId: TUTORIAL_TARGETS.statusPanel,
      };
    }
    if (c.statusStep === "REVEAL_OBJECTIVE") {
      return c.isSpeaker
        ? {
            title: "Status phase: new objective",
            lines: ["You are the speaker: press Reveal to turn the new public objective over for everybody."],
            chapter: "status",
            act: true,
            targetId: TUTORIAL_TARGETS.statusReveal,
          }
        : {
            title: "Status phase: new objective",
            lines: ["The speaker reveals the next public objective; it turns over for everybody at once."],
            chapter: "status",
            act: false,
            targetId: TUTORIAL_TARGETS.statusPanel,
          };
    }
    if (c.statusStep === "READ_OBJECTIVE") {
      return {
        title: "Status phase: new objective",
        lines: ["Read the new public objective, then press Continue. It closes only on your screen."],
        chapter: "status",
        act: true,
        targetId: TUTORIAL_TARGETS.statusContinue,
      };
    }
    if (c.statusStep === "REDISTRIBUTE") {
      return {
        title: "Status phase: command tokens",
        lines: [
          "Every player gains new command tokens and splits all of them between the tactic, fleet and strategy pools.",
          "Place yours with the steppers, then press Confirm.",
        ],
        chapter: "status",
        act: true,
        targetId: TUTORIAL_TARGETS.statusTokens,
      };
    }
    if (c.statusStep === "COMPLETE") {
      // T-0276/T-0289: no button to press - the phase advances by itself once nothing is pending.
      return {
        title: "Status phase: done",
        lines: [
          "Cards are readied and units repaired; the Strategy Cards are returned.",
          "Nothing is pending - a new round, or the agenda phase, starts by itself.",
        ],
        chapter: "status",
        act: false,
        targetId: TUTORIAL_TARGETS.statusPanel,
      };
    }
    return {
      title: "Status phase",
      lines: [
        "Score objectives you meet (at most one public and one secret) in the status window.",
        "Then the speaker reveals a new objective and you place your new command tokens. The rest is automatic.",
      ],
      chapter: "status",
      act: true,
      targetId: TUTORIAL_TARGETS.statusPanel,
    };
  }
  if (c.phase.startsWith("agenda")) {
    if (c.agendaStep === "REVEAL") {
      return c.isSpeaker
        ? {
            title: "Agenda phase: reveal",
            lines: ["Press Reveal agenda in the Council window; read both outcomes aloud."],
            chapter: "agenda",
            act: true,
            targetId: TUTORIAL_TARGETS.agendaAction,
          }
        : {
            title: "Agenda phase: the agenda",
            lines: [
              "The speaker reveals the top agenda; read its two outcomes.",
              "Every player votes once, starting to the left of the speaker.",
            ],
            chapter: "agenda",
            act: false,
            targetId: TUTORIAL_TARGETS.agendaCard,
          };
    }
    if (c.agendaStep === "VOTE") {
      if (c.agendaVoter) {
        return {
          title: "Your vote",
          lines: c.agendaPlanetVote
            ? [
                'Press "Choose a planet on the map" and click the planet there, then the planets that pay.',
                "Press Cast N votes, or Abstain.",
              ]
            : [
                "Choose an outcome, then the planets whose influence pays for your votes.",
                "Press Cast N votes, or Abstain.",
              ],
          chapter: "agenda",
          act: true,
          targetId: c.agendaPlanetVote
            ? TUTORIAL_TARGETS.agendaMapPick
            : TUTORIAL_TARGETS.agendaCast,
        };
      }
      return {
        title: "Agenda phase: voting",
        lines: [
          c.agendaVoted
            ? "Your vote is in; the seats show the votes each player holds."
            : "Another player is voting; the seats show the votes each player holds.",
          "You may still trade in the Council or play a reaction card.",
        ],
        chapter: "agenda",
        act: false,
        targetId: TUTORIAL_TARGETS.agendaSeats,
      };
    }
    if (c.agendaStep === "TIEBREAK") {
      return c.isSpeaker
        ? {
            title: "Break the tie",
            lines: ["Click the winning outcome beside the agenda card. This is not a vote."],
            chapter: "agenda",
            act: true,
            targetId: TUTORIAL_TARGETS.agendaOutcomes,
          }
        : {
            title: "The speaker decides",
            lines: ["A tie, or no votes at all: the speaker picks the outcome. Watch the card."],
            chapter: "agenda",
            act: false,
            targetId: TUTORIAL_TARGETS.agendaOutcomes,
          };
    }
    if (c.agendaStep === "COUNTED") {
      return c.isSpeaker
        ? {
            title: "The votes are counted",
            lines: [
              "The outcome is on the card. Players may still play reaction cards.",
              "Press Resolve the outcome once nobody reacts.",
            ],
            chapter: "agenda",
            act: true,
            targetId: TUTORIAL_TARGETS.agendaAction,
          }
        : {
            title: "The votes are counted",
            lines: [
              "The speaker resolves the outcome once the reaction window closes.",
              "You may still play a reaction card now.",
            ],
            chapter: "agenda",
            act: false,
            targetId: TUTORIAL_TARGETS.agendaOutcomes,
          };
    }
    if (c.agendaStep === "RESOLVED") {
      return c.isSpeaker
        ? {
            title: "The outcome is in effect",
            lines: [
              "Press Next agenda, or Ready planets and finish after the last one.",
              "A law with For or Elect stays in play; the rest is discarded.",
            ],
            chapter: "agenda",
            act: true,
            targetId: TUTORIAL_TARGETS.agendaAction,
          }
        : {
            title: "The outcome is in effect",
            lines: [
              "The speaker moves on when every choice is made.",
              "Planets stay exhausted between the two agendas.",
            ],
            chapter: "agenda",
            act: false,
            targetId: TUTORIAL_TARGETS.agendaCard,
          };
    }
    if (c.agendaStep === "COMPLETE") {
      // T-0276/T-0289: the phase advances by itself - nobody ends it by hand.
      return {
        title: "The agenda phase is over",
        lines: [
          "Both agendas are resolved - the next round starts by itself, with the strategy phase.",
        ],
        chapter: "agenda",
        act: false,
        targetId: TUTORIAL_TARGETS.agendaCard,
      };
    }
    return {
      title: "Agenda phase",
      lines: [
        "The Galactic Council votes on two agendas. Exhaust planets to cast their influence as votes, or abstain.",
        "The winning outcome becomes law or takes effect at once.",
      ],
      chapter: "agenda",
      act: true,
      targetId: TUTORIAL_TARGETS.agendaCard,
    };
  }
  return {
    title: "How to play",
    lines: ["Open How to play for a tour of the game, the screen and each phase."],
    chapter: "goal",
    act: false,
  };
}
