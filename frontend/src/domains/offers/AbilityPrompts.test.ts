import { beforeEach, describe, expect, it } from "vitest";
import { promptKey, visibleAvailableNow, waitingDecisions, type AvailableNow } from "./AbilityPrompts";
import {
  reactionCoversPlayer,
  clearDismissedReactionKeys,
  dismissPromptKey,
  dismissReactionKey,
  dismissedPromptKeysFor,
  dismissedReactionKeysFor,
  pruneDismissedPromptKeys,
  pruneDismissedReactionKeys,
} from "@/domains/game-shell/components/BottomHandDock/reactionPlayables";

const row = (component_id: string, over: Partial<AvailableNow> = {}): AvailableNow => ({
  player_id: "p1",
  kind: "leader",
  component_id,
  name: component_id,
  text: "",
  ...over,
});

describe("visibleAvailableNow (T-0423 attempt 2: no duplicate with the banner)", () => {
  const rows = [
    row("berekar"),
    row("carth", { standing: true }),
    row("theirs", { player_id: "p2" }),
  ];

  it("hides the covered player's moment frame AND standing chip, keeps other owners", () => {
    const visible = visibleAvailableNow(rows, {
      dismissed: new Set(),
      mySeat: null,
      showAll: true,
      hidesFor: (playerId) => playerId === "p1",
    });
    expect(visible.map((r) => r.component_id)).toEqual(["theirs"]);
  });

  it("the desk gate: a banner deciding for p1+p2 hides only the desk player's rows", () => {
    const state = {
      reactionPause: { eligible: ["p1", "p2"], passed: [] },
      heldPlay: null,
      queuedPlays: [],
    };
    const visible = visibleAvailableNow(rows, {
      dismissed: new Set(),
      mySeat: null,
      showAll: true,
      hidesFor: (playerId) => reactionCoversPlayer(state, "p1", playerId),
    });
    expect(visible.map((r) => r.component_id)).toEqual(["theirs"]);
  });

  it("without a covering banner nothing changes; dismissed and network seat still apply", () => {
    const kept = visibleAvailableNow(rows, {
      dismissed: new Set(),
      mySeat: null,
      showAll: true,
      hidesFor: () => false,
    });
    expect(kept).toEqual(rows);
    const mineOnly = visibleAvailableNow(rows, {
      dismissed: new Set([promptKey(row("berekar"))]),
      mySeat: "p1",
      hidesFor: () => false,
    });
    expect(mineOnly.map((r) => r.component_id)).toEqual(["carth"]);
  });

  it("a seatless viewer (spectator / seatless host) sees no available-now rows (T-0514)", () => {
    for (const mySeat of ["", null]) {
      const visible = visibleAvailableNow(rows, {
        dismissed: new Set(),
        mySeat,
        hidesFor: () => false,
      });
      expect(visible).toEqual([]);
    }
  });
});

describe("per-game Not-now dismissals (T-0514)", () => {
  beforeEach(() => {
    clearDismissedReactionKeys();
  });

  it("a component dismissal in game A does not hide the prompt in game B", () => {
    dismissPromptKey("p1", promptKey(row("berekar")), "game-a");
    expect(dismissedPromptKeysFor("p1", "game-a")).toContain(promptKey(row("berekar")));
    expect(dismissedPromptKeysFor("p1", "game-b")).toEqual([]);
    // The DecisionCenter reads exactly this set before filtering rows:
    const visibleInB = visibleAvailableNow([row("berekar")], {
      dismissed: new Set(dismissedPromptKeysFor("p1", "game-b")),
      mySeat: "p1",
      hidesFor: () => false,
    });
    expect(visibleInB).toHaveLength(1);
    const visibleInA = visibleAvailableNow([row("berekar")], {
      dismissed: new Set(dismissedPromptKeysFor("p1", "game-a")),
      mySeat: "p1",
      hidesFor: () => false,
    });
    expect(visibleInA).toEqual([]);
  });

  it("a hand-card dismissal in game A does not hide the same card in game B", () => {
    dismissReactionKey("p1", "actions", "Sabotage", "game-a");
    expect(dismissedReactionKeysFor("p1", "game-a")).toContain("actions:Sabotage");
    expect(dismissedReactionKeysFor("p1", "game-b")).toEqual([]);
  });

  it("the two prune owners do not delete each other's dismissals (T-0514 attempt 2)", () => {
    const componentKey = promptKey(row("berekar"));
    dismissPromptKey("p1", componentKey, "game-a");
    dismissReactionKey("p1", "actions", "Sabotage", "game-a");
    // Hand owner prunes to its live hand keys - the component dismissal must survive:
    pruneDismissedReactionKeys("p1", ["actions:Sabotage"], "game-a");
    expect(dismissedPromptKeysFor("p1", "game-a")).toContain(componentKey);
    expect(dismissedPromptKeysFor("p1", "game-a")).toContain("actions:Sabotage");
    // Component owner prunes to its live component keys - the hand dismissal must survive:
    pruneDismissedPromptKeys("p1", [componentKey], "game-a", "component");
    expect(dismissedPromptKeysFor("p1", "game-a")).toContain(componentKey);
    expect(dismissedPromptKeysFor("p1", "game-a")).toContain("actions:Sabotage");
    // Each owner still prunes its OWN namespace when its window closes:
    pruneDismissedReactionKeys("p1", [], "game-a");
    expect(dismissedPromptKeysFor("p1", "game-a")).not.toContain("actions:Sabotage");
    expect(dismissedPromptKeysFor("p1", "game-a")).toContain(componentKey);
    pruneDismissedPromptKeys("p1", [], "game-a", "component");
    expect(dismissedPromptKeysFor("p1", "game-a")).toEqual([]);
  });

  it("changing the game clears the previous game's dismissals", () => {
    dismissPromptKey("p1", promptKey(row("berekar")), "game-a");
    // First dismissal activity in game B switches the active game:
    dismissPromptKey("p1", promptKey(row("carth")), "game-b");
    expect(dismissedPromptKeysFor("p1", "game-a")).toEqual([]);
    expect(dismissedPromptKeysFor("p1", "game-b")).toContain(promptKey(row("carth")));
  });
});

describe("waitingDecisions (pastylka „+N” przy oknie fazy, U3)", () => {
  it("liczy oferty, zdolności „Available now” i zaproszenia do stołu", () => {
    expect(waitingDecisions({ offers: 2, moments: 1, invites: 1 })).toBe(4);
  });

  it("bez decyzji zero - pastylka się nie pokazuje", () => {
    expect(waitingDecisions({ offers: 0, moments: 0, invites: 0 })).toBe(0);
  });
});
