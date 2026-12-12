import { describe, expect, it } from "vitest";
import { promptKey, pruneDismissed, visibleAvailableNow, waitingDecisions, type AvailableNow } from "./AbilityPrompts";
import { bannerCoversPlayer } from "@/domains/game-shell/components/BottomHandDock/reactionPlayables";

const row = (component_id: string, over: Partial<AvailableNow> = {}): AvailableNow => ({
  player_id: "p1",
  kind: "leader",
  component_id,
  name: component_id,
  text: "",
  ...over,
});

describe("pruneDismissed", () => {
  it("„Not now” trzyma, dopóki zdolność jest dostępna", () => {
    const dismissed = new Set([promptKey(row("sardakkhero"))]);
    expect(pruneDismissed(dismissed, [row("sardakkhero")])).toBe(dismissed);
  });

  it("po zamknięciu okna zdolność może wyskoczyć znowu w następnym", () => {
    const dismissed = new Set([promptKey(row("sardakkhero"))]);
    expect(pruneDismissed(dismissed, [row("letnevagent")]).size).toBe(0);
  });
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
      hidesFor: (playerId) => bannerCoversPlayer(state, "p1", playerId),
    });
    expect(visible.map((r) => r.component_id)).toEqual(["theirs"]);
  });

  it("without a covering banner nothing changes; dismissed and network seat still apply", () => {
    const kept = visibleAvailableNow(rows, {
      dismissed: new Set(),
      mySeat: null,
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
});

describe("waitingDecisions (pastylka „+N” przy oknie fazy, U3)", () => {
  it("liczy oferty, zdolności „Available now” i zaproszenia do stołu", () => {
    expect(waitingDecisions({ offers: 2, moments: 1, invites: 1 })).toBe(4);
  });

  it("bez decyzji zero - pastylka się nie pokazuje", () => {
    expect(waitingDecisions({ offers: 0, moments: 0, invites: 0 })).toBe(0);
  });
});
