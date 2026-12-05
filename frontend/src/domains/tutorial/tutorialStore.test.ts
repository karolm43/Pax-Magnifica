import { beforeEach, describe, expect, it } from "vitest";
import { useTutorialStore } from "./tutorialStore";

const initial = useTutorialStore.getState();

beforeEach(() => {
  localStorage.clear();
  useTutorialStore.setState(
    { ...initial, tour: null, tourDone: [], tourOffered: false, tourSeenGames: [], tipsDisabled: false, seenTips: [], pulseTarget: null },
    true,
  );
});

const s = () => useTutorialStore.getState();

describe("tutorialStore — tour", () => {
  it("offers the tour on the first visit to a game only", () => {
    s().offerTourIfFirstVisit("g1");
    expect(s().tourOffered).toBe(true);
    s().endTour("g1");
    expect(s().tourOffered).toBe(false);
    expect(JSON.parse(localStorage.getItem("tutorial:tour-seen") ?? "[]")).toEqual(["g1"]);
    s().offerTourIfFirstVisit("g1");
    expect(s().tourOffered).toBe(false);
    s().offerTourIfFirstVisit("g2");
    expect(s().tourOffered).toBe(true);
  });

  it("starts at step 0, moves, and ends", () => {
    s().startTour();
    expect(s().tour).toEqual({ chapter: "board", step: 0 });
    s().setTourStep(3);
    expect(s().tour?.step).toBe(3);
    s().setTourStep(-2);
    expect(s().tour?.step).toBe(0);
    s().endTour();
    expect(s().tour).toBeNull();
    s().setTourStep(2);
    expect(s().tour).toBeNull();
  });

  it("remembers finished chapters and goes on with the first unfinished one", () => {
    s().startTour();
    s().markChapterDone();
    s().markChapterDone();
    expect(s().tourDone).toEqual(["board"]);
    expect(JSON.parse(localStorage.getItem("tutorial:tour-done") ?? "[]")).toEqual(["board"]);
    s().endTour("g1");
    s().startTour();
    expect(s().tour?.chapter).toBe("around");
    s().startTour("board");
    expect(s().tour).toEqual({ chapter: "board", step: 0 });
  });

  it("ends with the game page", () => {
    s().setTourReady(true);
    s().startTour("tabs");
    s().setTourReady(false);
    expect(s().tour).toBeNull();
    expect(s().tourReady).toBe(false);
  });

  it("Skip all disables the offer and the milestone tips persistently", () => {
    s().offerTourIfFirstVisit("g1");
    s().skipAll("g1");
    expect(s().tipsDisabled).toBe(true);
    expect(s().tourOffered).toBe(false);
    expect(localStorage.getItem("tutorial:tips-off")).toBe("1");
    s().offerTourIfFirstVisit("g2");
    expect(s().tourOffered).toBe(false);
  });

  it("Restart tour re-enables tips, forgets seen tips and starts the tour", () => {
    s().markTipSeen("combat");
    s().startTour();
    s().markChapterDone();
    s().skipAll("g1");
    s().restartTour();
    expect(s().tipsDisabled).toBe(false);
    expect(s().seenTips).toEqual([]);
    expect(s().tourDone).toEqual([]);
    expect(s().tour).toEqual({ chapter: "board", step: 0 });
    expect(localStorage.getItem("tutorial:tips-off")).toBe("0");
  });

  it("Restart tour offers the tour again in a game where it was already offered", () => {
    s().offerTourIfFirstVisit("g1");
    s().endTour("g1");
    expect(s().tourSeenGames).toEqual(["g1"]);
    s().offerTourIfFirstVisit("g1");
    expect(s().tourOffered).toBe(false);

    s().restartTour();
    expect(s().tourSeenGames).toEqual([]);
    expect(JSON.parse(localStorage.getItem("tutorial:tour-seen") ?? "null")).toEqual([]);
    // The restarted tour runs first; the offer comes back in the same game afterwards.
    s().endTour();
    s().offerTourIfFirstVisit("g1");
    expect(s().tourOffered).toBe(true);
  });

  it("Settings switch turns Skip all back on and off", () => {
    s().skipAll("g1");
    expect(s().tipsDisabled).toBe(true);
    s().setTipsEnabled(true);
    expect(s().tipsDisabled).toBe(false);
    expect(localStorage.getItem("tutorial:tips-off")).toBe("0");
    s().setTipsEnabled(false);
    expect(s().tipsDisabled).toBe(true);
    expect(localStorage.getItem("tutorial:tips-off")).toBe("1");
  });
});

describe("tutorialStore — tips and pulse", () => {
  it("remembers each seen guide once, under the key the old tips used", () => {
    s().markTipSeen("combat");
    s().markTipSeen("combat");
    expect(s().seenTips).toEqual(["combat"]);
    expect(JSON.parse(localStorage.getItem("tutorial:tips-seen") ?? "[]")).toEqual(["combat"]);
  });

  it("pulses and clears a target", () => {
    s().pulse("hand");
    expect(s().pulseTarget).toBe("hand");
    expect(s().pulseTargets).toEqual([{ kind: "region", id: "hand" }]);
    s().clearPulse();
    expect(s().pulseTarget).toBeNull();
    expect(s().pulseTargets).toEqual([]);
  });

  it("Show me can ring several targets, board places included", () => {
    s().pulseMany([
      { kind: "system", id: "26" },
      { kind: "planet", id: "titan" },
    ]);
    expect(s().pulseTarget).toBeNull();
    expect(s().pulseTargets).toHaveLength(2);
    s().pulseMany([{ kind: "planet", id: "titan" }, { kind: "region", id: "map" }]);
    expect(s().pulseTarget).toBe("map");
  });

  it("the training game starts with the live guides unseen and tips on", () => {
    s().markTipSeen("strategy-pick");
    s().setTipsEnabled(false);
    expect(s().seenTips).toEqual(["strategy-pick"]);
    expect(s().tipsDisabled).toBe(true);

    s().beginTrainingGame();

    expect(s().seenTips).toEqual([]);
    expect(s().tipsDisabled).toBe(false);
    expect(JSON.parse(localStorage.getItem("tutorial:tips-seen") ?? "null")).toEqual([]);
    expect(localStorage.getItem("tutorial:tips-off")).toBe("0");
  });
});
