/*
 * T-0879: units dropped on the active system join the flight plan by themselves; nothing the
 * player picked is lost while other legs open and close.
 */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import { FlightPlanList } from "./FlightPlanList";
import { MoveRouteBox } from "./MoveRouteBox";
import { useFlightPlan } from "./useFlightPlan";
import { pickKey, type DraftPick, type MoveRouteData, type MoveRouteShip } from "./routeTypes";

const mocks = vi.hoisted(() => ({
  routes: {} as Record<string, unknown>,
  fetching: false,
  moveBatch: vi.fn(async () => {}),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({ playerData: [], tiles: {} }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useMoveRoute: (_faction: string | null, from: string | null) => ({
    data: from === null ? undefined : mocks.routes[from],
    fetchStatus: mocks.fetching ? "fetching" : "idle",
    isPlaceholderData: false,
    isError: false,
  }),
  useBoardEditor: () => ({ moveBatch: mocks.moveBatch }),
}));
// The second Hil Colish flight asks for its routes again.
vi.mock("@/api/fetchJson", () => ({
  fetchJson: (url: string) =>
    Promise.resolve(mocks.routes[new URL(url, "http://x").searchParams.get("from_position") ?? ""]),
}));

const ship = (over: Partial<MoveRouteShip> = {}): MoveRouteShip => ({
  baseType: "carrier",
  count: 2,
  capacity: 4,
  reachable: true,
  alone: true,
  withShips: [],
  bonusOptions: [],
  bonusMax: 1,
  reason: "",
  ...over,
});
const route = (from: string, over: Partial<MoveRouteData> = {}): MoveRouteData => ({
  active: "000",
  route: [from, "000"],
  reason: "",
  alternatives: [],
  waypoints: [],
  ships: [ship()],
  cargo: [{ position: from, zone: "space", baseType: "infantry", count: 9, capacityUsed: 1 }],
  riftNodes: [],
  riftRolls: false,
  bonuses: [],
  ...over,
});

function Box() {
  const flight = useFlightPlan();
  const plan = useAppStore((s) => s.movePlan);
  const flying = useAppStore((s) => s.flyingLegs);
  return (
    <>
      <MoveRouteBox
        faction="sol"
        sources={["201", "212"]}
        hue="red"
        gravityDrive={false}
        tempesta={false}
        embedded
      />
      <FlightPlanList legs={[...flying, ...plan]} />
      <p>{`${flight.ships} ships, ${flight.cargo} cargo from ${flight.systems}`}</p>
      <p role="status">{flight.blocker ?? "ready"}</p>
      <button type="button" onClick={() => void flight.fly()}>
        Fly
      </button>
    </>
  );
}

const pick = (from: string, count: number, over: Partial<DraftPick> = {}): DraftPick => ({
  kind: "ship",
  position: from,
  zone: "space",
  baseType: "carrier",
  count,
  max: count,
  ...over,
});
const drop = (from: string, ...picks: DraftPick[]) =>
  useAppStore
    .getState()
    .openMoveDraftWith(from, "sol", Object.fromEntries(picks.map((p) => [pickKey(p), p])));
const plan = () =>
  useAppStore
    .getState()
    .movePlan.map((l) => [l.from, ...Object.values(l.picks).map((p) => `${p.count} ${p.baseType}`)]);
const clickSystem = (position: string) =>
  act(() => useAppStore.getState().routePick!.onPick(position));

describe("MoveRouteBox: dropped units and the flight plan", () => {
  beforeEach(() => {
    mocks.routes = { "201": route("201"), "212": route("212") };
    mocks.fetching = false;
    mocks.moveBatch.mockClear();
    act(() => {
      useAppStore.getState().clearMovePlan();
      useAppStore.setState({ gravityDrive: false, tempesta: false, imperator: false });
    });
  });
  afterEach(() => act(() => useAppStore.getState().clearMovePlan()));

  it("stages a drop once, also in StrictMode", () => {
    render(<Box />, { wrapper: StrictMode });
    act(() => drop("201", pick("201", 1)));
    expect(plan()).toEqual([["201", "1 carrier"]]);
    expect(useAppStore.getState().moveDraft).toBeNull();
  });

  it("a draft that is already there when the panel mounts is staged once", () => {
    act(() => drop("201", pick("201", 1)));
    render(<Box />);
    expect(plan()).toEqual([["201", "1 carrier"]]);
  });

  it("keeps two fast drops from two systems, before any route is known", () => {
    mocks.fetching = true;
    const view = render(<Box />);
    act(() => {
      drop("201", pick("201", 1));
      drop("212", pick("212", 2));
    });
    expect(plan()).toEqual([]);
    // Nothing can fly or be skipped meanwhile: the units already count.
    expect(screen.getByText("3 ships, 0 cargo from 2")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Looking for the route");
    mocks.fetching = false;
    view.rerender(<Box />);
    expect(plan()).toEqual([
      ["212", "2 carrier"],
      ["201", "1 carrier"],
    ]);
    expect(screen.getByRole("status")).toHaveTextContent("ready");
  });

  it("keeps three fast drops from three systems", () => {
    mocks.routes["106"] = route("106");
    mocks.fetching = true;
    const view = render(<Box />);
    act(() => {
      drop("201", pick("201", 1));
      drop("212", pick("212", 2));
      drop("106", pick("106", 1));
    });
    expect(screen.getByText("4 ships, 0 cargo from 3")).toBeInTheDocument();
    mocks.fetching = false;
    view.rerender(<Box />);
    expect(plan().sort()).toEqual([
      ["106", "1 carrier"],
      ["201", "1 carrier"],
      ["212", "2 carrier"],
    ]);
  });

  it("merged cargo never goes above what stands there", () => {
    mocks.routes["201"] = route("201", {
      cargo: [{ position: "201", zone: "space", baseType: "infantry", count: 3, capacityUsed: 1 }],
    });
    render(<Box />);
    const infantry = pick("201", 2, { kind: "cargo", baseType: "infantry" });
    act(() => drop("201", pick("201", 1), infantry));
    act(() => drop("201", infantry));
    expect(plan()).toEqual([["201", "1 carrier", "3 infantry"]]);
  });

  it("a hand-picked leg that was set aside does not stage itself when it comes back", () => {
    mocks.routes["201"] = route("201", {
      ships: [ship({ alone: false, bonusOptions: [["gravity_drive"]] })],
    });
    render(<Box />);
    clickSystem("201");
    act(() => useAppStore.getState().bumpDraftPick(pick("201", 0, { max: 2 }), 1));
    clickSystem("212");
    expect(plan()).toEqual([]);
    // Complete by now, but the player still decides when it joins the plan.
    mocks.routes["201"] = route("201");
    clickSystem("212");
    expect(useAppStore.getState().moveDraft?.from).toBe("201");
    expect(screen.getByRole("status")).toHaveTextContent("ready");
    expect(plan()).toEqual([]);
  });

  it("a second drop from the same system joins its leg, never above what stands there", () => {
    render(<Box />);
    act(() => drop("201", pick("201", 1)));
    act(() => drop("201", pick("201", 1)));
    expect(plan()).toEqual([["201", "2 carrier"]]);
    act(() => drop("201", pick("201", 1)));
    expect(plan()).toEqual([["201", "2 carrier"]]);
  });

  it("an illegal drop stays open, holds Fly with its reason and survives a drop elsewhere", () => {
    render(<Box />);
    const infantry = pick("201", 5, { kind: "cargo", baseType: "infantry" });
    act(() => drop("201", pick("201", 1), infantry));
    expect(plan()).toEqual([]);
    expect(screen.getByRole("status")).toHaveTextContent(
      "Units from 201: Too little capacity: the cargo needs 5, the ships carry 4.",
    );
    act(() => drop("212", pick("212", 1)));
    expect(plan()).toEqual([["212", "1 carrier"]]);
    expect(useAppStore.getState().moveDraft?.from).toBe("201");
    fireEvent.click(screen.getByRole("button", { name: "Fly" }));
    expect(mocks.moveBatch).not.toHaveBeenCalled();
  });

  it("a ship whose boost is off is not thrown away and flies once the boost is on", () => {
    mocks.routes["201"] = route("201", {
      ships: [ship({ alone: false, bonusOptions: [["gravity_drive"]] })],
    });
    render(<Box />);
    act(() => drop("201", pick("201", 1)));
    expect(screen.getByRole("status")).toHaveTextContent("needs Gravity Drive");
    act(() => useAppStore.setState({ gravityDrive: true }));
    expect(screen.getByRole("status")).toHaveTextContent("ready");
  });

  it("an unreachable drop keeps its units and says why", () => {
    mocks.routes["201"] = route("201", { ships: [ship({ reachable: false, alone: false, reason: "too far" })] });
    render(<Box />);
    act(() => drop("201", pick("201", 1)));
    expect(screen.getByText("1 ships, 0 cargo from 1")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("cannot reach: too far");
  });

  it("opening another system stages a complete pick and keeps an unfinished one", () => {
    render(<Box />);
    clickSystem("201");
    act(() => useAppStore.getState().bumpDraftPick(pick("201", 0, { max: 2 }), 1));
    clickSystem("212");
    expect(plan()).toEqual([["201", "1 carrier"]]);
    act(() =>
      useAppStore
        .getState()
        .bumpDraftPick(pick("212", 0, { kind: "cargo", baseType: "infantry", max: 9 }), 1),
    );
    clickSystem("201");
    expect(useAppStore.getState().moveDraft?.from).toBe("201");
    expect(screen.getByText("1 ships, 1 cargo from 2")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Units from 212 are not in the plan yet");
    clickSystem("201");
    expect(useAppStore.getState().moveDraft?.from).toBe("212");
  });

  it("a row says its free cargo space, and a click on it opens the leg", () => {
    render(<Box />);
    act(() => drop("201", pick("201", 1)));
    fireEvent.click(screen.getByText("4 free cargo slots - click to load"));
    const { moveDraft, movePlan } = useAppStore.getState();
    expect(moveDraft).toMatchObject({ from: "201", legId: movePlan[0].id });
  });

  it("flies exactly what is picked, with one request", async () => {
    render(<Box />);
    act(() => {
      drop("201", pick("201", 1));
      drop("212", pick("212", 2));
    });
    fireEvent.click(screen.getByRole("button", { name: "Fly" }));
    await waitFor(() => expect(plan()).toEqual([]));
    expect(mocks.moveBatch).toHaveBeenCalledTimes(1);
    const [, legs] = mocks.moveBatch.mock.calls[0] as unknown as [
      string,
      { fromPosition: string; ships: { count: number }[] }[],
    ];
    expect(legs.map((l) => [l.fromPosition, l.ships[0].count]).sort()).toEqual([
      ["201", 1],
      ["212", 2],
    ]);
  });

  describe("drops made while a flight request is running", () => {
    type SentLeg = { fromPosition: string; ships: { count: number }[] };
    const left: Record<string, number> = {};
    const stands = (from: string, carriers: number, over: Partial<MoveRouteShip> = {}) => {
      left[from] = carriers;
      mocks.routes[from] = route(from, {
        ships: carriers > 0 ? [ship({ count: carriers, ...over })] : [],
      });
    };
    /** Holds every request; ``done`` first takes the ships off the "board", like the server. */
    const hold = () => {
      const pending: { done: () => void; refuse: () => void }[] = [];
      mocks.moveBatch.mockImplementation(((_faction: string, legs: SentLeg[]) =>
        new Promise<void>((resolve, reject) => {
          pending.push({
            done: () => {
              for (const l of legs) stands(l.fromPosition, left[l.fromPosition] - l.ships[0].count);
              resolve();
            },
            refuse: () => reject(new Error("422")),
          });
        })) as never);
      return pending;
    };
    const sent = () =>
      (mocks.moveBatch.mock.calls as unknown as [string, SentLeg[]][]).map(([, legs]) =>
        legs.map((l) => [l.fromPosition, l.ships[0].count]).sort(),
      );
    const fly = () => fireEvent.click(screen.getByRole("button", { name: "Fly" }));
    const settle = (fn: () => void) =>
      act(async () => {
        fn();
        await Promise.resolve();
      });
    afterEach(() => mocks.moveBatch.mockReset());

    it("one batch: drops from the same and another system stay for the next Fly", async () => {
      stands("201", 3);
      stands("212", 1);
      const pending = hold();
      render(<Box />);
      act(() => drop("201", pick("201", 1)));
      fly();
      expect(sent()).toEqual([[["201", 1]]]);
      act(() => drop("201", pick("201", 1)));
      act(() => drop("212", pick("212", 1)));
      expect(screen.getByText("3 ships, 0 cargo from 2")).toBeInTheDocument();
      fly(); // a second press meanwhile sends nothing
      expect(sent()).toHaveLength(1);
      await settle(pending[0].done);
      expect(plan().sort()).toEqual([
        ["201", "1 carrier"],
        ["212", "1 carrier"],
      ]);
      expect(screen.getByText("2 ships, 0 cargo from 2")).toBeInTheDocument();
      fly();
      expect(sent()[1]).toEqual([
        ["201", 1],
        ["212", 1],
      ]);
    });

    it("the whole stack dropped again counts only what did not fly", async () => {
      stands("201", 3);
      const pending = hold();
      render(<Box />);
      act(() => drop("201", pick("201", 2)));
      fly();
      act(() => drop("201", pick("201", 3)));
      await settle(pending[0].done);
      expect(plan()).toEqual([["201", "1 carrier"]]);
    });

    it("nothing is left open when everything dropped again has flown", async () => {
      stands("201", 2);
      const pending = hold();
      render(<Box />);
      act(() => drop("201", pick("201", 2)));
      fly();
      act(() => drop("201", pick("201", 2)));
      await settle(pending[0].done);
      expect(plan()).toEqual([]);
      expect(useAppStore.getState().moveDraft).toBeNull();
    });

    it("the open leg closes when it was sent, a newer one stays open", async () => {
      stands("201", 2);
      stands("212", 1);
      const pending = hold();
      render(<Box />);
      clickSystem("201");
      act(() => useAppStore.getState().bumpDraftPick(pick("201", 0, { max: 2 }), 1));
      fly();
      expect(useAppStore.getState().moveDraft).toBeNull();
      clickSystem("212");
      await settle(pending[0].done);
      expect(useAppStore.getState().moveDraft).toMatchObject({ from: "212", picks: {} });
      expect(plan()).toEqual([]);
    });

    it("a refused flight returns, together with the later drop from the same system", async () => {
      stands("201", 3);
      stands("212", 1);
      const pending = hold();
      render(<Box />);
      act(() => drop("201", pick("201", 1)));
      act(() => drop("212", pick("212", 1)));
      fly();
      act(() => drop("201", pick("201", 1)));
      await settle(pending[0].refuse);
      expect(plan().sort()).toEqual([
        ["201", "2 carrier"],
        ["212", "1 carrier"],
      ]);
    });

    /** Every entry the store holds: open draft, waiting drafts, staged and flying legs. */
    const entries = () => {
      const s = useAppStore.getState();
      return [...(s.moveDraft ? [s.moveDraft] : []), ...s.waitingDrafts, ...s.movePlan, ...s.flyingLegs]
        .map((l) => [l.from, ...Object.values(l.picks).map((p) => p.count)])
        .sort();
    };
    const editRow = (from: string) =>
      fireEvent.click(screen.getByRole("button", { name: `Edit the leg from ${from}` }));

    it.each([
      ["accepted", 1],
      ["refused", 2],
    ] as const)("a leg reopened during an %s flight is there once", async (answer, count) => {
      stands("201", 3);
      const pending = hold();
      render(<Box />);
      act(() => drop("201", pick("201", 1)));
      fly();
      act(() => drop("201", pick("201", 1)));
      editRow("201");
      await settle(answer === "accepted" ? pending[0].done : pending[0].refuse);
      expect(entries()).toEqual([["201", count]]);
      expect(useAppStore.getState().moveDraft).toMatchObject({ from: "201" });
      expect(screen.getByText(`${count} ships, 0 cargo from 1`)).toBeInTheDocument();
      expect(screen.getByRole("status")).toHaveTextContent("ready");
      fly();
      expect(sent()[1]).toEqual([["201", count]]);
    });

    it.each([
      ["accepted", 1],
      ["refused", 2],
    ] as const)("a waiting edit of a staged leg is there once after an %s flight", async (answer, count) => {
      stands("201", 3);
      stands("212", 1);
      const pending = hold();
      render(<Box />);
      act(() => drop("201", pick("201", 1)));
      fly();
      act(() => drop("201", pick("201", 1)));
      editRow("201");
      // Too much cargo for one carrier: the edit cannot be staged and waits behind 212.
      act(() =>
        useAppStore
          .getState()
          .bumpDraftPick(pick("201", 0, { kind: "cargo", baseType: "infantry", max: 9 }), 9),
      );
      clickSystem("212");
      expect(useAppStore.getState().waitingDrafts).toHaveLength(1);
      expect(plan()).toHaveLength(1);
      await settle(answer === "accepted" ? pending[0].done : pending[0].refuse);
      expect(entries()).toEqual([
        ["201", count, 9],
        ["212"],
      ]);
    });

    it("a row that is flying cannot be edited or removed", async () => {
      stands("201", 2);
      const pending = hold();
      render(<Box />);
      act(() => drop("201", pick("201", 1)));
      expect(screen.getByRole("button", { name: "Edit the leg from 201" })).toBeInTheDocument();
      fly();
      expect(screen.getByRole("listitem")).toBeInTheDocument();
      expect(screen.queryByRole("button", { name: /the leg from 201/ })).toBeNull();
      expect(screen.queryByText(/click to load/)).toBeNull();
      await settle(pending[0].done);
    });

    describe("Hil Colish has flown, the second flight has not", () => {
      const start = () => {
        stands("201", 1, { movesSeparately: true });
        stands("212", 3);
        const pending = hold();
        render(<Box />);
        act(() => drop("201", pick("201", 1)));
        act(() => drop("212", pick("212", 2)));
        act(() => useAppStore.getState().setSeparateMoveOrder("before"));
        fly();
        return pending;
      };

      it("a refused second flight comes back once, with a new route", async () => {
        const pending = start();
        await settle(pending[0].done);
        await waitFor(() => expect(sent()).toHaveLength(2));
        // The board changed once more: the old route must not be sent again.
        mocks.routes["212"] = { ...(mocks.routes["212"] as MoveRouteData), route: ["212", "105", "000"] };
        await settle(pending[1].refuse);
        await waitFor(() => expect(plan()).toEqual([["212", "2 carrier"]]));
        expect(entries()).toEqual([["212", 2]]);
        expect(useAppStore.getState().separateMoveOrder).toBeNull();
        fly();
        const legs = (mocks.moveBatch.mock.calls[2] as unknown as [string, { route: string[] }[]])[1];
        expect(legs.map((l) => l.route)).toEqual([["212", "105", "000"]]);
      });

      it("a second flight without a route comes back once and says why", async () => {
        const pending = start();
        mocks.routes["212"] = route("212", { route: null, reason: "Blocked now.", ships: [] });
        await settle(pending[0].done);
        await waitFor(() => expect(useAppStore.getState().flyingLegs).toEqual([]));
        expect(sent()).toEqual([[["201", 1]]]);
        expect(useAppStore.getState().moveDraft?.from).toBe("212");
        expect(entries().map(([from]) => from)).toEqual(["212"]);
        expect(plan()).toEqual([]);
      });
    });

    it("the before / after choice is kept by a refusal and goes with the separate leg", async () => {
      stands("201", 1, { movesSeparately: true });
      stands("212", 1);
      const pending = hold();
      render(<Box />);
      act(() => drop("201", pick("201", 1)));
      act(() => drop("212", pick("212", 1)));
      act(() => useAppStore.getState().setSeparateMoveOrder("after"));
      fly();
      await settle(pending[0].refuse);
      expect(entries()).toEqual([
        ["201", 1],
        ["212", 1],
      ]);
      expect(useAppStore.getState().separateMoveOrder).toBe("after");
      fireEvent.click(screen.getByRole("button", { name: "Remove the leg from 201" }));
      expect(useAppStore.getState().separateMoveOrder).toBeNull();
    });

    it("two batches (Hil Colish first): drops during each of them are kept", async () => {
      stands("201", 1, { movesSeparately: true });
      stands("212", 3);
      stands("106", 1);
      const pending = hold();
      render(<Box />);
      act(() => drop("201", pick("201", 1)));
      act(() => drop("212", pick("212", 1)));
      act(() => useAppStore.getState().setSeparateMoveOrder("before"));
      fly();
      act(() => drop("212", pick("212", 1)));
      await settle(pending[0].done);
      await waitFor(() => expect(sent()).toEqual([[["201", 1]], [["212", 1]]]));
      act(() => drop("106", pick("106", 1)));
      await settle(pending[1].done);
      await waitFor(() => expect(useAppStore.getState().flyingLegs).toEqual([]));
      expect(sent()).toHaveLength(2);
      expect(plan().sort()).toEqual([
        ["106", "1 carrier"],
        ["212", "1 carrier"],
      ]);
    });
  });
});
