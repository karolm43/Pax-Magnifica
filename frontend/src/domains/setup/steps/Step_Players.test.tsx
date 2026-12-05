/* The lobby room (RULES.md 44.5a-44.5b): who sits where and what the host may change. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useLobbyRole } from "@/domains/network/setupSync";
import { useSettingsStore } from "@/state/appStore";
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
    // jsdom has no PointerEvent, which the switch dispatches.
    vi.stubGlobal("PointerEvent", MouseEvent);
    useSettingsStore.getState().updateSettings({ paxDefault: false, paxShardCopies: 3 });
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

  // T-0080: one PAX switch at game creation; Shard copies only when PAX is on.
  it("prefills the PAX switch and shard copies from the menu default", () => {
    useSettingsStore.getState().updateSettings({ paxDefault: true, paxShardCopies: 2 });
    useSetupStore.getState().reset();
    setup({});
    expect(screen.getByRole("switch", { name: "PAX" })).toBeChecked();
    const group = screen.getByRole("radiogroup", { name: "Shard of the Throne copies" });
    expect(within(group).getByRole("radio", { name: "2" })).toBeChecked();
  });

  it("shows the shard chips only with PAX on and writes them to the setup", async () => {
    setup({});
    expect(
      screen.queryByRole("radiogroup", { name: "Shard of the Throne copies" }),
    ).toBeNull();
    const user = userEvent.setup();
    await user.click(screen.getByRole("switch", { name: "PAX" }));
    expect(useSetupStore.getState().pax).toBe(true);
    const group = screen.getByRole("radiogroup", { name: "Shard of the Throne copies" });
    await user.click(within(group).getByRole("radio", { name: "1" }));
    expect(useSetupStore.getState().paxShardCopies).toBe(1);
  });

  it("keeps the PAX switch from a guest", () => {
    setup({ isGuest: true, mySlot: 1, links: [] });
    expect(screen.getByRole("switch", { name: "PAX" })).toHaveAttribute("data-disabled");
  });

  // T-0084: the guest sees the host's PAX choice from the draft before the game exists.
  it("shows a guest the PAX badge carried by the lobby draft", () => {
    setup({ isGuest: true, mySlot: 1, links: [], pax: true, paxShardCopies: 2 });
    expect(screen.getByLabelText("PAX 1.0 game")).toBeVisible();
  });

  it("does not show the PAX badge in an official lobby", () => {
    setup({ isGuest: true, mySlot: 1, links: [], pax: false });
    expect(screen.queryByLabelText("PAX 1.0 game")).toBeNull();
  });
});
