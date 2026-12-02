/* The lobby room (RULES.md 44.5a-44.5b): who sits where and what the host may change. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useLobbyRole } from "@/domains/network/setupSync";
import { useSetupStore } from "../useSetupStore";
import Step_Players from "./Step_Players";

const LINK = "http://10.147.17.5:8000";

function setup(role: Partial<ReturnType<typeof useLobbyRole.getState>>) {
  useLobbyRole.setState({
    active: true,
    isGuest: false,
    mySlot: 0,
    owners: ["host", "m1", null],
    ownerNames: [null, "Ania", null],
    links: [LINK],
    lobbyName: "Friday game",
    hostName: "Olek",
    listed: true,
    ...role,
  });
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <Step_Players factions={[]} factionById={new Map()} />
    </QueryClientProvider>,
  );
}

const card = (n: number) => within(screen.getByRole("article", { name: `Player ${n}` }));

describe("Step_Players as a lobby room", () => {
  const fetchMock = vi.fn((_path: string, _init?: RequestInit) =>
    Promise.resolve(new Response("{}", { status: 200 })),
  );

  beforeEach(() => {
    fetchMock.mockClear();
    vi.stubGlobal("fetch", fetchMock);
    useSetupStore.getState().reset();
    useSetupStore.getState().setPlayerCount(3);
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    useLobbyRole.setState({ active: false, isGuest: false, mySlot: null, owners: [], links: [] });
  });

  it("shows the lobby name, the host and the taken seats", () => {
    setup({});
    expect(screen.getByRole("heading", { level: 1, name: "Friday game" })).toBeVisible();
    expect(screen.getByText(/Hosted by Olek/)).toBeVisible();
    expect(screen.getByText(/2 \/ 3 players/)).toBeVisible();
    expect(card(2).getByText("Ania · joined")).toBeVisible();
  });

  it("lets the host fill an open seat with a bot", () => {
    setup({});
    expect(card(3).getByText("Open seat")).toBeVisible();
    fireEvent.click(card(3).getByRole("button", { name: "Add a bot as Player 3" }));
    expect(useSetupStore.getState().slots[2].controlType).toBe("BOT");
    expect(card(3).queryByText("Open seat")).toBeNull();
  });

  it("lets the host remove a guest", async () => {
    setup({});
    fireEvent.click(card(2).getByRole("button", { name: "Remove Ania from the lobby" }));
    await waitFor(() =>
      expect(fetchMock.mock.calls.map(([path]) => path)).toContain("/bot/lobby/kick/m1"),
    );
  });

  it("gives a guest no host tools", () => {
    setup({ isGuest: true, mySlot: 1, links: [] });
    expect(screen.queryByRole("button", { name: /Remove|Add a bot/ })).toBeNull();
    expect(screen.queryByRole("region", { name: "Invite friends" })).toBeNull();
    expect(screen.getByRole("button", { name: "← Leave lobby" })).toBeVisible();
  });

  it("offers invites only while a seat is open", () => {
    setup({});
    const invites = screen.getByRole("region", { name: "Invite friends" });
    expect(within(invites).getByRole("button", { name: `Copy ${LINK}` })).toBeVisible();
    fireEvent.click(card(3).getByRole("button", { name: "Add a bot as Player 3" }));
    expect(screen.queryByRole("region", { name: "Invite friends" })).toBeNull();
  });
});
