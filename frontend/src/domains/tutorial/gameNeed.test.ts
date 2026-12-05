import { describe, expect, it } from "vitest";
import type { GameState, PlayerData, WaitReason } from "@/entities/data/types";
import type { OpenWindow } from "./domSignals";
import {
  gameNeed,
  offerAllowed,
  ownTurnFree,
  type NeedDocument,
  type NeedViewer,
} from "./gameNeed";

const player = (
  id: string,
  color: string,
  extra: Partial<PlayerData> = {},
): PlayerData =>
  ({
    discordId: id,
    color,
    faction: "sol",
    controlType: "HUMAN",
    tookActionThisTurn: false,
    passed: false,
    ...extra,
  }) as unknown as PlayerData;

const PLAYERS = [
  player("p1", "blue"),
  player("p2", "red"),
  player("bot", "green", { controlType: "BOT", faction: "letnev" }),
];

const state = (patch: Partial<GameState> = {}): GameState =>
  ({
    phase: "action",
    activePlayer: "blue",
    activeTurnPlayer: "blue",
    turnStartedAt: null,
    winner: null,
    agenda: null,
    activeSystem: null,
    tacticalStep: null,
    activeCombat: null,
    pendingWindow: null,
    setup: null,
    ...patch,
  }) as unknown as GameState;

const doc = (patch: Partial<NeedDocument> = {}): NeedDocument => ({
  gameState: state(),
  playerData: PLAYERS,
  strategyCards: [],
  waitReasons: [],
  ...patch,
});

const LOCAL: NeedViewer = { playerId: null, controlAll: true, passed: false };
const NETWORK: NeedViewer = { playerId: "p1", controlAll: false, passed: false };

const reason = (patch: Partial<WaitReason> & { playerId: string }): WaitReason => ({
  playerId: patch.playerId,
  reasonCode: patch.reasonCode ?? "turn",
  summary: patch.summary ?? "taking a turn",
  blocking: patch.blocking ?? true,
});

describe("gameNeed", () => {
  it("is null when nobody waits", () => {
    expect(gameNeed(doc(), LOCAL, [])).toBeNull();
  });

  it("a turn for the viewer is a turn need, a wait inside a window is a decision", () => {
    const turn = gameNeed(doc({ waitReasons: [reason({ playerId: "p1" })] }), LOCAL, []);
    expect(turn?.kind).toBe("turn");
    expect(turn?.key).toContain("turn");

    const decision = gameNeed(
      doc({ waitReasons: [reason({ playerId: "p1", reasonCode: "assign_hits" })] }),
      LOCAL,
      [],
    );
    expect(decision?.kind).toBe("decision");
  });

  it("waits for another player, non-blocking reasons and a passed reaction are no need", () => {
    expect(
      gameNeed(doc({ waitReasons: [reason({ playerId: "p2" })] }), NETWORK, []),
    ).toBeNull();
    expect(
      gameNeed(doc({ waitReasons: [reason({ playerId: "p1", blocking: false })] }), LOCAL, []),
    ).toBeNull();
    expect(
      gameNeed(
        doc({ waitReasons: [reason({ playerId: "p1", reasonCode: "react" })] }),
        { ...LOCAL, passed: true },
        [],
      ),
    ).toBeNull();
    expect(
      gameNeed(
        doc({ waitReasons: [reason({ playerId: "p1", reasonCode: "react" })] }),
        LOCAL,
        [],
      )?.kind,
    ).toBe("decision");
  });

  it("a window on screen is a decision, and a new window is a new key", () => {
    const windows: OpenWindow[] = [{ key: "dialog:secondary", asks: true }];
    const first = gameNeed(doc(), LOCAL, windows);
    expect(first?.kind).toBe("decision");
    const second = gameNeed(doc(), LOCAL, [{ key: "dialog:combat", asks: true }]);
    expect(second?.key).not.toBe(first?.key);
  });

  it("a new turn, pick or battle changes the key", () => {
    const first = gameNeed(doc({ waitReasons: [reason({ playerId: "p1" })] }), LOCAL, []);
    const nextTurn = gameNeed(
      doc({ gameState: state({ activePlayer: "red", activeTurnPlayer: "red" }), waitReasons: [reason({ playerId: "p1" })] }),
      LOCAL,
      [],
    );
    expect(nextTurn?.key).not.toBe(first?.key);

    const moved = gameNeed(
      doc({
        gameState: state({ activeSystem: "26", tacticalStep: "MOVEMENT" }),
        waitReasons: [reason({ playerId: "p1" })],
      }),
      LOCAL,
      [],
    );
    expect(moved?.key).not.toBe(first?.key);
  });

  it("the speaker's next-phase button after everybody picked pauses the tour; a non-speaker is free", () => {
    const picked = (speaker: string) =>
      doc({
        gameState: state({ phase: "strategy", strategyPickCount: 1 }),
        strategyCards: [{ picked_by: "p1" }],
        waitReasons: [reason({ playerId: speaker, reasonCode: "speaker" })],
      });
    // (b) the viewer is the speaker: the game waits for the Next phase button.
    const speakerNeed = gameNeed(picked("p1"), NETWORK, []);
    expect(speakerNeed?.kind).toBe("decision");
    expect(offerAllowed(picked("p1"), NETWORK, [], speakerNeed)).toBe(false);
    // ... and pauses the tour until the action phase begins.
    const action = doc({ strategyCards: [{ picked_by: "p1" }] });
    expect(gameNeed(action, NETWORK, [])).toBeNull();
    expect(offerAllowed(action, NETWORK, [], null)).toBe(true);
    // (b) another player is the speaker: nothing is asked of this viewer.
    expect(gameNeed(picked("p2"), NETWORK, [])).toBeNull();
    expect(offerAllowed(picked("p2"), NETWORK, [], null)).toBe(true);
  });

  it("the viewer's own Strategy Card pick is a need before the document's wait reasons arrive", () => {
    const picking = doc({
      gameState: state({ phase: "strategy", activePlayer: "blue", activeTurnPlayer: "blue" }),
    });
    expect(gameNeed(picking, LOCAL, [])?.kind).toBe("turn");
    expect(
      gameNeed(
        doc({
          ...picking,
          strategyCards: [{ picked_by: "p1" }],
        }),
        LOCAL,
        [],
      ),
    ).toBeNull();
  });

  it("local play sees every human seat; a bot seat is never the viewer", () => {
    expect(
      gameNeed(doc({ waitReasons: [reason({ playerId: "p2" })] }), LOCAL, [])?.kind,
    ).toBe("turn");
    expect(
      gameNeed(doc({ waitReasons: [reason({ playerId: "bot" })] }), LOCAL, []),
    ).toBeNull();
    expect(
      gameNeed(doc({ waitReasons: [reason({ playerId: "p2" })] }), NETWORK, []),
    ).toBeNull();
  });

  it("every way the player can owe something is a need that blocks the offer", () => {
    const combat = {
      system: "26",
      unitHolder: "blue",
      round: 1,
      participantColors: ["blue", "red"],
    };
    const cases: [string, NeedDocument][] = [
      [
        "my Strategy Card pick",
        doc({
          gameState: state({ phase: "strategy" }),
          waitReasons: [reason({ playerId: "p1" })],
        }),
      ],
      [
        "my turn, already acted",
        doc({
          playerData: [
            player("p1", "blue", { tookActionThisTurn: true }),
            player("p2", "red"),
          ],
          waitReasons: [reason({ playerId: "p1" })],
        }),
      ],
      [
        "an answer in a window",
        doc({ waitReasons: [reason({ playerId: "p1", reasonCode: "secondary" })] }),
      ],
      [
        "a battle",
        doc({
          gameState: state({ activeCombat: combat as never }),
          waitReasons: [reason({ playerId: "p1", reasonCode: "combat" })],
        }),
      ],
      [
        "a choice on the board",
        doc({ waitReasons: [reason({ playerId: "p1", reasonCode: "decide" })] }),
      ],
    ];
    for (const [what, document] of cases) {
      const need = gameNeed(document, LOCAL, []);
      expect(need, what).not.toBeNull();
      expect(offerAllowed(document, LOCAL, [], need), what).toBe(false);
      expect(need?.key, what).not.toBe(
        gameNeed(document, LOCAL, [{ key: "dialog", asks: true }])?.key,
      );
    }
  });

  it("nothing is needed after the game, during setup without a prompt, or for a spectator", () => {
    expect(
      gameNeed(doc({ gameState: state({ winnerId: "p1" }) }), LOCAL, [
        { key: "dialog", asks: true },
      ]),
    ).toBeNull();
    expect(
      gameNeed(doc({ gameState: state({ phase: "setup.players" }) }), LOCAL, []),
    ).toBeNull();
    expect(
      gameNeed(doc({ playerData: [] }), NETWORK, [{ key: "dialog", asks: true }]),
    ).toBeNull();
  });
});

describe("ownTurnFree", () => {
  it("is the viewer's own action-phase turn before they acted", () => {
    expect(ownTurnFree(doc(), LOCAL)).toBe(true);
    expect(
      ownTurnFree(doc({ gameState: state({ activePlayer: "red", activeTurnPlayer: "red" }) }), NETWORK),
    ).toBe(false);
    expect(ownTurnFree(doc({ gameState: state({ activeSystem: "26" }) }), LOCAL)).toBe(false);
    expect(
      ownTurnFree(doc({ playerData: [player("p1", "blue", { tookActionThisTurn: true })] }), LOCAL),
    ).toBe(false);
    expect(ownTurnFree(doc({ gameState: state({ phase: "strategy" }) }), LOCAL)).toBe(false);
  });
});

describe("offerAllowed", () => {
  it("shows without a need, but not before the Strategy Card is picked", () => {
    expect(offerAllowed(doc(), LOCAL, [], null)).toBe(true);
    expect(
      offerAllowed(
        doc({
          gameState: state({ phase: "strategy" }),
          strategyCards: [],
        }),
        LOCAL,
        [],
        null,
      ),
    ).toBe(false);
    expect(
      offerAllowed(
        doc({
          gameState: state({ phase: "strategy", strategyPickCount: 1 }),
          strategyCards: [{ picked_by: "p1" }],
        }),
        LOCAL,
        [],
        null,
      ),
    ).toBe(true);
    expect(
      offerAllowed(
        doc({
          gameState: state({ phase: "strategy", strategyPickCount: 2 }),
          strategyCards: [{ picked_by: "p1" }],
        }),
        LOCAL,
        [],
        null,
      ),
    ).toBe(false);
  });

  it("shows on the viewer's untouched turn, but not once they acted or a window opened", () => {
    const need = { key: "wait:p1:turn", kind: "turn" as const };
    expect(offerAllowed(doc(), LOCAL, [], need)).toBe(true);
    expect(
      offerAllowed(doc({ gameState: state({ activeSystem: "26" }) }), LOCAL, [], need),
    ).toBe(false);
    const window: OpenWindow = { key: "dialog", asks: true };
    expect(offerAllowed(doc(), LOCAL, [window], null)).toBe(false);
    expect(
      offerAllowed(doc({ gameState: state({ pendingWindow: { isComplete: false } as never }) }), LOCAL, [], need),
    ).toBe(false);
  });

  it("is hidden during setup and after the game", () => {
    expect(offerAllowed(doc({ gameState: state({ setup: {} as never }) }), LOCAL, [], null)).toBe(false);
    expect(offerAllowed(doc({ gameState: state({ winnerId: "p1" }) }), LOCAL, [], null)).toBe(false);
  });
});
