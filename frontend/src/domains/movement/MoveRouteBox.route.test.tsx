/*
 * T-0879: the route preview through the real query - a failed, paused or late answer must never
 * put another source's route on the open leg or lose its units.
 */
import { act, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider, onlineManager } from "@tanstack/react-query";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import { MoveRouteBox } from "./MoveRouteBox";
import { useFlightPlan } from "./useFlightPlan";
import { pickKey, type DraftPick, type MoveRouteData } from "./routeTypes";

type Answer = { from: string | null; ok: (route: MoveRouteData) => void; fail: () => void };
const mocks = vi.hoisted(() => ({ asked: [] as unknown[] }));
const asked = mocks.asked as Answer[];
vi.mock("@/api/fetchJson", () => ({
  fetchJson: (url: string) =>
    new Promise((ok, reject) => {
      mocks.asked.push({
        from: new URL(url, "http://x").searchParams.get("from_position"),
        ok,
        fail: () => reject(new Error("no answer")),
      });
    }),
}));
vi.mock("@/api/useBoardEditor", async () => ({
  useMoveRoute: (
    await vi.importActual<typeof import("@/api/boardQueries")>("@/api/boardQueries")
  ).useMoveRoute,
  useBoardEditor: () => ({ moveBatch: vi.fn() }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({ playerData: [], tiles: {} }),
}));

/** One ship type per source, so a foreign route would show at once. */
const route = (from: string, baseType: string): MoveRouteData => ({
  active: "000",
  route: [from, "000"],
  reason: "",
  alternatives: [],
  waypoints: [],
  ships: [
    {
      baseType,
      count: 1,
      capacity: 0,
      reachable: true,
      alone: true,
      withShips: [],
      bonusOptions: [],
      bonusMax: 1,
      reason: "",
    },
  ],
  cargo: [],
  riftNodes: [],
  riftRolls: false,
  bonuses: [],
});

function Box() {
  const flight = useFlightPlan();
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
      <output aria-label="blocker">{flight.blocker ?? "ready"}</output>
    </>
  );
}

const drop = (from: string, baseType: string) => {
  const pick: DraftPick = {
    kind: "ship",
    position: from,
    zone: "space",
    baseType,
    count: 1,
    max: 1,
  };
  act(() => useAppStore.getState().openMoveDraftWith(from, "sol", { [pickKey(pick)]: pick }));
};
const plan = () =>
  useAppStore
    .getState()
    .movePlan.map((l) => [l.from, ...Object.values(l.picks).map((p) => p.baseType)])
    .sort();
const draft = () => useAppStore.getState().moveDraft;
const draftPicks = () => Object.values(draft()?.picks ?? {}).map((p) => p.baseType);
const request = async (from: string, nth = 0) => {
  await waitFor(() => expect(asked.filter((a) => a.from === from).length).toBeGreaterThan(nth));
  return asked.filter((a) => a.from === from)[nth];
};
/** Lets the query library deliver what it has (it batches notifications on a timer). */
const flush = () => act(() => new Promise<void>((resolve) => setTimeout(resolve, 20)));

let client: QueryClient;
beforeEach(() => {
  asked.length = 0;
  act(() => useAppStore.getState().clearMovePlan());
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <Box />
    </QueryClientProvider>,
  );
});
afterEach(() => {
  act(() => {
    onlineManager.setOnline(true);
    useAppStore.getState().clearMovePlan();
  });
});

it("a failed route request keeps the pick, blocks Fly and recovers", async () => {
  drop("212", "cruiser");
  (await request("212")).fail();
  await flush();
  expect(draft()).toMatchObject({ from: "212", route: null });
  expect(draftPicks()).toEqual(["cruiser"]);
  expect(screen.getByLabelText("blocker")).toHaveTextContent("Units from 212: Looking for the route");
  act(() => void client.invalidateQueries());
  (await request("212", 1)).ok(route("212", "cruiser"));
  await waitFor(() => expect(plan()).toEqual([["212", "cruiser"]]));
  expect(screen.getByLabelText("blocker")).toHaveTextContent("ready");
});

it("a failed refresh does not put the old answer on a new drop", async () => {
  drop("212", "cruiser");
  (await request("212")).ok(route("212", "destroyer"));
  await flush();
  act(() => void client.invalidateQueries());
  drop("212", "cruiser");
  (await request("212", 1)).fail();
  await flush();
  expect(draft()?.route).toBeNull();
  expect(draftPicks()).toEqual(["cruiser"]);
});

it("a paused (offline) request does not lend the previous source's route", async () => {
  // The leg from 201 stays open (its ship is gone), so its route is the "previous data".
  drop("201", "carrier");
  (await request("201")).ok({ ...route("201", "destroyer"), route: null, reason: "No route." });
  await flush();
  act(() => onlineManager.setOnline(false));
  drop("212", "cruiser");
  await flush();
  expect(draft()).toMatchObject({ from: "212", route: null });
  expect(draftPicks()).toEqual(["cruiser"]);
  act(() => onlineManager.setOnline(true));
  (await request("212")).ok(route("212", "cruiser"));
  await waitFor(() => expect(plan()).toEqual([["212", "cruiser"]]));
});

it("the late answer for an older leg does not touch the open one", async () => {
  drop("201", "carrier");
  const older = await request("201");
  drop("212", "cruiser");
  const newer = await request("212");
  older.ok(route("201", "carrier"));
  await flush();
  expect(draft()).toMatchObject({ from: "212", route: null });
  expect(draftPicks()).toEqual(["cruiser"]);
  newer.ok(route("212", "cruiser"));
  await waitFor(() => expect(plan()).toContainEqual(["212", "cruiser"]));
  // The older leg opens again and asks once more for the board as it is now.
  (await request("201", 1)).ok(route("201", "carrier"));
  await waitFor(() =>
    expect(plan()).toEqual([
      ["201", "carrier"],
      ["212", "cruiser"],
    ]),
  );
});
