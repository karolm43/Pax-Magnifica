import { StrictMode } from "react";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { EMPTY_GUIDE_WORLD, type GuideWorld } from "./guides/types";
import { MilestoneTips } from "./MilestoneTips";
import { useDiceGate } from "@/domains/dice/diceGate";
import { useMainTabStore } from "@/domains/navigation/mainTabStore";
import { useTutorialStore } from "./tutorialStore";

const idle: GuideWorld = { ...EMPTY_GUIDE_WORLD, phase: "action", setupPending: false, myTurn: false };
let world: GuideWorld = idle;
vi.mock("./guides/useGuideWorld", () => ({ useGuideWorld: () => world }));

const initial = useTutorialStore.getState();
const s = () => useTutorialStore.getState();
const card = (name: string) => screen.queryByRole("dialog", { name });

beforeEach(() => {
  localStorage.clear();
  world = idle;
  useMainTabStore.setState({ current: "map" });
  useTutorialStore.setState(
    {
      ...initial,
      tour: null,
      tourOffered: false,
      tipsDisabled: false,
      seenTips: [],
      pulseTarget: null,
      pulseTargets: [],
    },
    true,
  );
});

describe("MilestoneTips (live guide)", () => {
  it("resumes the guide after a blocking scene without marking it seen", () => {
    world = { ...idle, phase: "strategy", myTurn: true, myCardPicked: false };
    render(<MilestoneTips />);
    act(() => useDiceGate.getState().setScene(true));
    try {
      expect(card("Pick a Strategy Card")).toBeNull();
    } finally {
      act(() => useDiceGate.getState().setScene(false));
    }
    expect(card("Pick a Strategy Card")).toBeInTheDocument();
    expect(s().seenTips).not.toContain("strategy-pick");
  });

  it("a guide of the map waits while another page is open and is back at the same step", () => {
    const moving = { ...idle, myTurn: true, myCardPicked: true, tacticTokens: 3, activeSystem: "101", tacticalStep: "MOVEMENT", moving: true };
    world = moving;
    const { rerender } = render(<StrictMode><MilestoneTips /></StrictMode>);
    const now = () => document.querySelector("li[data-current]")?.textContent;
    const step = now();
    expect(step).toBeTruthy();
    expect(card("Your first tactical action")).toBeInTheDocument();

    act(() => useMainTabStore.setState({ current: "objectives" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    // What the screen reports there must not move the guide on or end it.
    world = { ...idle, myTurn: true, myCardPicked: true };
    rerender(<StrictMode><MilestoneTips /></StrictMode>);
    world = moving;
    rerender(<StrictMode><MilestoneTips /></StrictMode>);
    act(() => useMainTabStore.setState({ current: "map" }));
    expect(now()).toBe(step);
    expect(s().seenTips).toEqual([]);
  });

  it("shows nothing when no moment is happening", () => {
    render(<MilestoneTips />);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("shows the battle guide with its steps and ticks the first off after a round", () => {
    world = { ...idle, inCombat: true, combatRound: 1 };
    const { rerender } = render(<MilestoneTips />);
    expect(card("Your first battle")).toBeInTheDocument();
    expect(screen.getByText(/Roll for your units/)).toBeInTheDocument();

    world = { ...idle, inCombat: true, combatRound: 1, screen: ["battle-assign"] };
    rerender(<MilestoneTips />);
    // The last step waits for the roll it points at: only the two seen steps are listed.
    const steps = screen.getAllByRole("listitem");
    expect(steps).toHaveLength(2);
    expect(steps[0]).toHaveAttribute("data-done");
    expect(steps[1]).toHaveAttribute("data-current");
  });

  it("Show me opens the guide of the moment even if it was seen or tips are off", () => {
    world = { ...idle, inCombat: true, combatRound: 1 };
    useTutorialStore.setState({ seenTips: ["combat"], tipsDisabled: true });
    render(<MilestoneTips />);
    expect(card("Your first battle")).toBeNull();
    expect(s().moment).toBe("combat");
    act(() => s().askGuide("combat"));
    expect(card("Your first battle")).toBeInTheDocument();
  });

  it("rings every place the board waits for, for as long as the step lasts", () => {
    const box = { top: 100, left: 100, width: 50, height: 50, right: 150, bottom: 150, x: 100, y: 100, toJSON: () => ({}) };
    const places = ["p1", "p2"].map((id, i) => {
      const place = document.createElement("div");
      place.dataset.searchKey = `planet:${id}`;
      place.dataset.searchScope = "map";
      place.getBoundingClientRect = () => ({ ...box, left: 100 + 200 * i });
      place.getClientRects = () => [box] as unknown as DOMRectList;
      return document.body.appendChild(place);
    });
    world = { ...idle, pick: { systems: [], planets: ["p1", "p2"], selected: false } };
    render(<MilestoneTips />);
    expect(document.querySelectorAll("[data-open-frame]")).toHaveLength(2);
    places.forEach((place) => place.remove());
  });
  it("Got it marks the guide seen for good", async () => {
    const user = userEvent.setup();
    world = { ...idle, inCombat: true, combatRound: 1 };
    const { rerender } = render(<MilestoneTips />);
    await user.click(screen.getByRole("button", { name: "Got it" }));
    expect(s().seenTips).toEqual(["combat"]);
    rerender(<MilestoneTips />);
    expect(card("Your first battle")).toBeNull();
  });

  it("auto-marks the guide seen once its moment is over", async () => {
    world = { ...idle, inCombat: true, combatRound: 1 };
    const { rerender } = render(<MilestoneTips />);
    expect(card("Your first battle")).toBeInTheDocument();
    world = { ...idle, inCombat: false, combatRound: 2 };
    rerender(<MilestoneTips />);
    await waitFor(() => expect(card("Your first battle")).toBeNull());
    expect(s().seenTips).toEqual(["combat"]);
  });

  it("shows the ground-combat step of the invasion with a realistic world", () => {
    world = {
      ...idle,
      phase: "action",
      myTurn: true,
      myCardPicked: true,
      tacticalStep: "INVASION",
      invasionPhase: "GROUND_COMBAT",
      landing: 1,
    };
    render(<MilestoneTips />);
    expect(card("Take a planet")).toBeInTheDocument();
    expect(screen.getByText(/The planet is defended, so ground combat follows/)).toBeInTheDocument();
    expect(screen.getByText(/The planet is defended/).closest("li")).toHaveAttribute("data-current");
  });

  it("points at the pass confirmation while the dialog is open", () => {
    const box = { top: 400, left: 700, width: 130, height: 40, right: 830, bottom: 440, x: 700, y: 400, toJSON: () => ({}) };
    const confirm = document.createElement("button");
    confirm.setAttribute("data-tutorial-id", "pass-confirm");
    confirm.getBoundingClientRect = () => box;
    document.body.appendChild(confirm);
    world = {
      ...idle,
      phase: "action",
      myTurn: true,
      myCardPicked: true,
      myCardPlayed: true,
      tookAction: true,
      tacticTokens: 0,
      passed: false,
      screen: ["pass-confirm"],
    };
    render(<MilestoneTips />);
    expect(card("Pass")).toBeInTheDocument();
    expect(document.querySelector("[data-variant]")).not.toBeNull();
    confirm.remove();
  });

  it("is suppressed with tips disabled or during the tour, without marking seen", () => {
    world = { ...idle, inCombat: true, combatRound: 1 };
    useTutorialStore.setState({ tipsDisabled: true });
    const { rerender } = render(<MilestoneTips />);
    expect(screen.queryByRole("dialog")).toBeNull();

    useTutorialStore.setState({ tipsDisabled: false, tourShown: true });
    rerender(<MilestoneTips />);
    expect(screen.queryByRole("dialog")).toBeNull();

    // A tour that runs but draws no callout (its region is not on screen) leaves the guide.
    useTutorialStore.setState({ tourShown: false, tour: { chapter: "board", step: 2 } });
    rerender(<MilestoneTips />);
    expect(card("Your first battle")).toBeInTheDocument();

    useTutorialStore.setState({ tourShown: true });
    rerender(<MilestoneTips />);
    expect(screen.queryByRole("dialog")).toBeNull();

    useTutorialStore.setState({ tourShown: false, tour: null });
    rerender(<MilestoneTips />);
    expect(card("Your first battle")).toBeInTheDocument();
    expect(s().seenTips).toEqual([]);
  });

  it("status phase: scoring, waiting for the others, tokens, the speaker", () => {
    world = { ...idle, phase: "status.scoring", statusStep: "SCORE_OBJECTIVES", myTurn: true };
    const { rerender } = render(<MilestoneTips />);
    expect(card("Status phase")).toBeInTheDocument();
    expect(screen.getByText(/Score an objective you meet now/)).toBeInTheDocument();

    world = { ...idle, phase: "status.scoring", statusStep: "SCORE_OBJECTIVES", myTurn: false };
    rerender(<MilestoneTips />);
    expect(screen.getByText(/One player scores at a time/).closest("li")).toHaveAttribute(
      "data-current",
    );

    world = { ...idle, phase: "status.scoring", statusStep: "SCORE_OBJECTIVES", myTurn: false, statusScored: true };
    rerender(<MilestoneTips />);
    expect(screen.getByText(/You have scored; the others are still scoring/).closest("li")).toHaveAttribute(
      "data-current",
    );

    world = { ...idle, phase: "status.scoring", statusStep: "REDISTRIBUTE", myTurn: false };
    rerender(<MilestoneTips />);
    expect(screen.getByText(/Split all your command tokens/).closest("li")).toHaveAttribute(
      "data-current",
    );

    world = { ...idle, phase: "status.scoring", statusStep: "COMPLETE", myTurn: false };
    rerender(<MilestoneTips />);
    expect(screen.getByText(/ends by itself once nothing is pending/).closest("li")).toHaveAttribute(
      "data-current",
    );
  });

  it("agenda phase: the speaker, the voter and the waiting table", () => {
    world = {
      ...idle,
      phase: "agenda.voting",
      agendaStep: "REVEAL",
    };
    const { rerender } = render(<MilestoneTips />);
    expect(card("Agenda phase")).toBeInTheDocument();
    expect(screen.getByText(/The speaker reads the top agenda/)).toBeInTheDocument();

    world = { ...idle, phase: "agenda.voting", agendaStep: "VOTE", agendaVoter: true, agendaVotePlanets: 2 };
    rerender(<MilestoneTips />);
    expect(screen.getByText(/Choose an outcome/).closest("li")).toHaveAttribute(
      "data-current",
    );

    // One click at a time: the planets, then the vote.
    world = { ...idle, phase: "agenda.voting", agendaStep: "VOTE", agendaVoter: true, agendaVotePlanets: 2, agendaOutcomeChosen: true };
    rerender(<MilestoneTips />);
    expect(screen.getByText(/Choose the planets that pay/).closest("li")).toHaveAttribute(
      "data-current",
    );

    world = {
      ...idle,
      phase: "agenda.voting",
      agendaStep: "VOTE",
      agendaVoter: true,
      agendaVotePlanets: 2,
      agendaOutcomeChosen: true,
      agendaPlanetsPicked: 2,
    };
    rerender(<MilestoneTips />);
    expect(screen.getByText(/^Press Cast N votes\.$/).closest("li")).toHaveAttribute(
      "data-current",
    );

    world = { ...idle, phase: "agenda.voting", agendaStep: "VOTE", agendaVoter: false };
    rerender(<MilestoneTips />);
    expect(screen.getByText(/Waiting for the voter/).closest("li")).toHaveAttribute(
      "data-current",
    );

    world = { ...idle, phase: "agenda.voting", agendaStep: "TIEBREAK" };
    rerender(<MilestoneTips />);
    expect(screen.getByText(/A tie, or no votes at all/).closest("li")).toHaveAttribute(
      "data-current",
    );

    world = { ...idle, phase: "agenda.voting", agendaStep: "COUNTED" };
    rerender(<MilestoneTips />);
    expect(screen.getByText(/The votes are counted/).closest("li")).toHaveAttribute(
      "data-current",
    );

    world = { ...idle, phase: "agenda.voting", agendaStep: "RESOLVED" };
    rerender(<MilestoneTips />);
    expect(screen.getByText(/a law with For or Elect stays in play/).closest("li")).toHaveAttribute(
      "data-current",
    );

    world = { ...idle, phase: "strategy", agendaStep: null };
    rerender(<MilestoneTips />);
    expect(card("Agenda phase")).toBeNull();
    expect(s().seenTips).toContain("agenda");
  });

  it("the other first moments have a guide too", () => {
    const cases: [GuideWorld, string][] = [
      [{ ...idle, phase: "action", transactionPartner: "p2" }, "A deal"],
      [{ ...idle, phase: "action", reactionWindow: true }, "A reaction window"],
      [{ ...idle, phase: "action", holdCards: 1 }, "A missed moment"],
      [{ ...idle, phase: "action", researchOffer: true }, "A technology"],
      [{ ...idle, phase: "action", leaderUnlocked: true }, "A leader unlocked"],
      [{ ...idle, phase: "action", fragmentGained: true }, "Relic fragments"],
    ];
    for (const [next, title] of cases) {
      world = next;
      const { unmount } = render(<MilestoneTips />);
      expect(card(title), title).toBeInTheDocument();
      unmount();
      useTutorialStore.setState({ seenTips: [] });
    }
  });
});
