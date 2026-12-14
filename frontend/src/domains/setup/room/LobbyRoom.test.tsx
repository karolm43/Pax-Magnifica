/*
 * The lobby draft table (T-0474, reshaped T-0527): host settings editable,
 * guest settings read-only (shown), the factions board with tile → preview
 * → pick (own seat for a guest, the selected seat for the host), taken
 * tiles, draw-two offers, the Random button, colour/seat popovers, the map
 * preview moving home positions, start blockers in a status region, the
 * speaker clamp on shrink, and spectators kept out of the room.
 * Stores are seeded directly and fetch is stubbed — no server needed.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useLobbyRole } from "@/domains/network/setupSync";
import { useSettingsStore } from "@/state/appStore";
import type { FactionInfo } from "@/api/useNewGame";
import {
  AVAILABLE_COLORS,
  RANDOM_FACTION,
  useSetupStore,
  type SetupSlot,
} from "../useSetupStore";
import { colorAccent } from "../playerColors";
import { LobbyRoom } from "./LobbyRoom";

function makeFaction(id: string, name: string, patch: Partial<FactionInfo> = {}): FactionInfo {
  return {
    id,
    name,
    source: "base",
    home_system: null,
    home_planets: [],
    starting_fleet: null,
    preferred_colours: [],
    starting_tech_options: [],
    starting_tech_amount: 0,
    starting_tech: [],
    abilities: [],
    faction_tech: [],
    leaders: [],
    units: [],
    promissory_notes: [],
    commodities: 4,
    complexity: "Low",
    breakthrough: null,
    starting_units: [],
    implemented: true,
    ...patch,
  } as FactionInfo;
}

const FACTIONS: FactionInfo[] = [
  makeFaction("sol", "The Federation of Sol"),
  makeFaction("hacan", "The Emirates of Hacan"),
  makeFaction("winnu", "The House Winnu"),
];

// Starting-tech choosers (attempt 2): real tech aliases from the tech data
// (`amd` Antimass Deflectors, `gd` Gravity Drive, `det` Dark Energy Tap).
const WINNU_TECH = makeFaction("winnu", "The House Winnu", {
  starting_tech_amount: 1,
  starting_tech_options: ["amd", "gd"],
});
const ARGENT_TECH = makeFaction("argent", "The Argent Flight", {
  starting_tech_amount: 2,
  starting_tech_options: ["amd", "gd", "det"],
});
const KELERES_TECH = makeFaction("keleresm", "The Council Keleres - Mentak", {
  starting_tech_amount: 2,
  starting_tech_options: ["amd", "gd"],
});
const TECH_FACTIONS: FactionInfo[] = [
  makeFaction("sol", "The Federation of Sol"),
  makeFaction("hacan", "The Emirates of Hacan"),
  WINNU_TECH,
  ARGENT_TECH,
  KELERES_TECH,
];
function makeSlot(index: number, patch: Partial<SetupSlot> = {}): SetupSlot {
  return {
    name: "",
    color: AVAILABLE_COLORS[index % AVAILABLE_COLORS.length],
    seat: index,
    factionId: RANDOM_FACTION,
    startingTech: [],
    controlType: "HUMAN",
    difficulty: null,
    personality: null,
    ...patch,
  };
}

function fetchPayload(url: string): unknown {
  if (url.includes("/network/me")) return { network: true, authenticated: true, host: false, player_id: null, spectator: false };
  if (url.includes("/lobby/chat")) return { messages: [] };
  if (url.includes("/lobby")) {
    return {
      open: false,
      name: "Friday game",
      host_name: "Olek",
      listed: true,
      members: [],
      game_started: false,
      addresses: [],
      save_name: null,
      chat_seq: 0,
    };
  }
  return {};
}

function stubFetch() {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) =>
      Promise.resolve({
        ok: true,
        status: 200,
        json: () => Promise.resolve(fetchPayload(url)),
        text: () => Promise.resolve(JSON.stringify(fetchPayload(url))),
      }),
    ),
  );
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
}

function renderRoom(
  opts: { onStarted?: () => void | Promise<void>; factions?: readonly FactionInfo[] } = {},
) {
  const factions = opts.factions ?? FACTIONS;
  return render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <LobbyRoom
        factions={factions}
        factionById={new Map(factions.map((f) => [f.id, f]))}
        onStarted={opts.onStarted}
      />
    </QueryClientProvider>,
  );
}

function seedRole(patch: Partial<ReturnType<typeof useLobbyRole.getState>> = {}) {
  useLobbyRole.setState({
    active: true,
    isGuest: false,
    mySlot: 0,
    owners: ["host", "m1"],
    ownerNames: ["Olek", "Anna"],
    links: ["http://10.147.17.5:8000"],
    lobbyName: "Friday game",
    hostName: "Olek",
    listed: true,
    pax: false,
    paxShardCopies: 3,
    factionOffers: {},
    ...patch,
  });
}

beforeEach(() => {
  stubFetch();
  // jsdom has no PointerEvent, which the PAX switch dispatches.
  vi.stubGlobal("PointerEvent", MouseEvent);
  useSettingsStore.getState().updateSettings({ paxDefault: false, paxShardCopies: 3 });
  useSetupStore.getState().reset();
});

afterEach(() => {
  vi.unstubAllGlobals();
  useLobbyRole.setState({ active: false, isGuest: false, mySlot: null, owners: [], links: [] });
});

describe("LobbyRoom", () => {
  it("host sees the settings summary and changes the points via Game settings (T-0533)", async () => {
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2 });
    seedRole();
    renderRoom();
    const user = userEvent.setup();

    // The lobby itself holds no editable game settings any more — only the
    // read-only summary; the creator in edit mode owns the controls.
    expect(screen.queryByRole("radiogroup", { name: "Victory points" })).toBeNull();
    expect(screen.getByText("10 VP")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Game settings" }));
    const dialog = screen.getByRole("dialog", { name: "Game settings" });
    // Fixed fields are disabled with the reason inside the editor.
    expect(within(dialog).getByRole("radio", { name: "Milty" })).toBeDisabled();
    expect(within(dialog).getAllByText("Fixed when the lobby opened.").length).toBeGreaterThan(0);
    await user.click(within(dialog).getByRole("radio", { name: "12" }));
    await user.click(within(dialog).getByRole("button", { name: "Save settings" }));
    expect(useSetupStore.getState().vpsToWin).toBe(12);
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Game settings" })).toBeNull());
    expect(screen.getByText("12 VP")).toBeTruthy();
  });

  it("a guest sees the host settings summary read-only, and only their own row editable", () => {
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2 });
    seedRole({ isGuest: true, mySlot: 1 });
    renderRoom();

    expect(screen.getByText("10 VP")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Game settings" })).toBeNull();
    expect(screen.queryByRole("radiogroup", { name: "Victory points" })).toBeNull();
    expect(screen.getByRole("button", { name: /Faction for seat 1/ })).toBeDisabled();
    expect(screen.getByRole("button", { name: /Faction for seat 2/ })).not.toBeDisabled();
    expect(screen.getByRole("button", { name: /Colour for seat 1/ })).toBeDisabled();
    expect(screen.getByRole("button", { name: /Colour for seat 2/ })).not.toBeDisabled();
    // Start is host-gated for the guest.
    expect(screen.getByRole("button", { name: /Start game/ })).toBeDisabled();
    expect(screen.getByRole("status")).toHaveTextContent("Waiting for the host");
  });

  it("a faction tile opens the preview and chooses the faction for the active seat", async () => {
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2 });
    seedRole();
    renderRoom();
    const user = userEvent.setup();

    expect(screen.getByText("Choosing for: seat 1")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "The Federation of Sol" }));
    const dialog = screen.getByRole("dialog", { name: /Faction for seat 1/ });
    expect(within(dialog).getByText("Commodities")).toBeTruthy();

    await user.click(within(dialog).getByRole("button", { name: "Choose for seat 1" }));
    expect(useSetupStore.getState().slots[0].factionId).toBe("sol");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("a seat plate with a faction set opens that faction's preview", async () => {
    useSetupStore.setState({
      slots: [makeSlot(0, { factionId: "sol" }), makeSlot(1)],
      playerCount: 2,
    });
    seedRole();
    renderRoom();
    const user = userEvent.setup();

    await user.click(
      screen.getByRole("button", { name: /Faction for seat 1: The Federation of Sol/ }),
    );
    const dialog = screen.getByRole("dialog", { name: /Faction for seat 1/ });
    expect(within(dialog).getByText("Commodities")).toBeTruthy();
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("a guest picks for their own seat via tile → preview → Choose for seat 2", async () => {
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2 });
    seedRole({ isGuest: true, mySlot: 1 });
    renderRoom();
    const user = userEvent.setup();

    expect(screen.getByText("Choosing for: seat 2")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "The Federation of Sol" }));
    const dialog = screen.getByRole("dialog", { name: /Faction for seat 2/ });
    await user.click(within(dialog).getByRole("button", { name: "Choose for seat 2" }));

    expect(useSetupStore.getState().slots[1].factionId).toBe("sol");
    expect(useSetupStore.getState().slots[0].factionId).toBe(RANDOM_FACTION);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("a guest cannot pick for another seat: the board stays on their own and a taken tile is blocked", async () => {
    useSetupStore.setState({
      slots: [makeSlot(0, { factionId: "sol" }), makeSlot(1)],
      playerCount: 2,
    });
    seedRole({ isGuest: true, mySlot: 1 });
    renderRoom();
    const user = userEvent.setup();

    // Clicking the other seat's row does not move the active seat.
    await user.click(seatRow(1).getByText("Olek"));
    expect(screen.getByText("Choosing for: seat 2")).toBeTruthy();

    // The other seat's plate opens a preview-only dialog (no pick bar).
    await user.click(
      screen.getByRole("button", { name: /Faction for seat 1: The Federation of Sol/ }),
    );
    const plateDialog = screen.getByRole("dialog", { name: "The Federation of Sol" });
    expect(within(plateDialog).queryByRole("button", { name: /Choose/ })).toBeNull();
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());

    // Its tile is marked taken and the preview's pick is disabled.
    await user.click(
      screen.getByRole("button", { name: /The Federation of Sol, taken by seat 1/ }),
    );
    const dialog = screen.getByRole("dialog", { name: /Faction for seat 2/ });
    expect(within(dialog).getByRole("button", { name: "Taken by seat 1" })).toBeDisabled();
    expect(within(dialog).queryByRole("button", { name: "Choose for seat 2" })).toBeNull();
    expect(useSetupStore.getState().slots[0].factionId).toBe("sol");
  });

  it("the host selects a bot seat and picks for it", async () => {
    useSetupStore.setState({
      slots: [makeSlot(0), makeSlot(1, { controlType: "BOT" })],
      playerCount: 2,
    });
    seedRole();
    renderRoom();
    const user = userEvent.setup();

    await user.click(seatRow(2).getByText("Anna"));
    expect(screen.getByText("Choosing for: seat 2")).toBeTruthy();

    await user.click(screen.getByRole("button", { name: "The Emirates of Hacan" }));
    const dialog = screen.getByRole("dialog", { name: /Faction for seat 2/ });
    await user.click(within(dialog).getByRole("button", { name: "Choose for seat 2" }));

    expect(useSetupStore.getState().slots[1].factionId).toBe("hacan");
    expect(useSetupStore.getState().slots[0].factionId).toBe(RANDOM_FACTION);
  });

  it("a taken tile shows who took it and cannot be chosen again", async () => {
    useSetupStore.setState({
      slots: [makeSlot(0), makeSlot(1, { factionId: "hacan" })],
      playerCount: 2,
    });
    seedRole();
    renderRoom();
    const user = userEvent.setup();

    const tile = screen.getByRole("button", { name: /The Emirates of Hacan, taken by seat 2/ });
    expect(tile.textContent).toContain("Taken by seat 2");
    // The taken overlay is tinted with the holding seat's colour (T-0528):
    // seat 2's slot colour is AVAILABLE_COLORS[1] (see makeSlot).
    expect(tile.style.getPropertyValue("--taken-colour")).toBe(
      colorAccent(AVAILABLE_COLORS[1]),
    );

    await user.click(tile);
    const dialog = screen.getByRole("dialog", { name: /Faction for seat 1/ });
    expect(within(dialog).getByRole("button", { name: "Taken by seat 2" })).toBeDisabled();
    expect(within(dialog).queryByRole("button", { name: "Choose for seat 1" })).toBeNull();
    expect(useSetupStore.getState().slots[0].factionId).toBe(RANDOM_FACTION);
  });

  it("draw two shows only the active seat's two dealt offers as tiles", async () => {
    useSetupStore.setState({
      slots: [makeSlot(0), makeSlot(1)],
      playerCount: 2,
      drawTwo: true,
    });
    seedRole({ factionOffers: { "0": ["sol", "hacan"] } });
    renderRoom();
    const user = userEvent.setup();

    expect(screen.getByRole("button", { name: "The Federation of Sol" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "The Emirates of Hacan" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "The House Winnu" })).toBeNull();
    // No search/filter/Random while a deal is live for the active seat.
    expect(screen.queryByRole("textbox", { name: "Search factions" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Random faction" })).toBeNull();
    // The tiles container flags the live deal so the pair renders large (T-0528).
    expect(screen.getByRole("group", { name: "Factions" })).toHaveAttribute(
      "data-draw-two",
      "true",
    );

    await user.click(screen.getByRole("button", { name: "The Emirates of Hacan" }));
    const dialog = screen.getByRole("dialog", { name: /Faction for seat 1/ });
    await user.click(within(dialog).getByRole("button", { name: "Choose for seat 1" }));
    expect(useSetupStore.getState().slots[0].factionId).toBe("hacan");
  });

  it("picking Winnu keeps the preview open for its starting tech, and choosing 1 clears the blocker", async () => {
    useSetupStore.setState({
      slots: [makeSlot(0), makeSlot(1, { factionId: "hacan" })],
      playerCount: 2,
    });
    seedRole();
    renderRoom({ factions: TECH_FACTIONS });
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "The House Winnu" }));
    const dialog = screen.getByRole("dialog", { name: /Faction for seat 1/ });
    await user.click(within(dialog).getByRole("button", { name: "Choose for seat 1" }));

    // The preview stays open with the starting-tech chooser (old picker parity).
    expect(useSetupStore.getState().slots[0].factionId).toBe("winnu");
    expect(useSetupStore.getState().slots[0].startingTech).toEqual([]);
    const pick = within(dialog).getByRole("button", { name: "Pick Antimass Deflectors" });
    await user.click(pick);
    expect(useSetupStore.getState().slots[0].startingTech).toEqual(["amd"]);
    expect(pick).toHaveAttribute("aria-pressed", "true");

    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.getByRole("status")).not.toHaveTextContent("starting technologies");
    expect(screen.getByRole("button", { name: /Start game/ })).not.toBeDisabled();
  });

  it("Argent needs 2 starting techs: one still blocks, the second clears it", async () => {
    useSetupStore.setState({
      slots: [makeSlot(0), makeSlot(1, { factionId: "hacan" })],
      playerCount: 2,
    });
    seedRole();
    renderRoom({ factions: TECH_FACTIONS });
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "The Argent Flight" }));
    const dialog = screen.getByRole("dialog", { name: /Faction for seat 1/ });
    await user.click(within(dialog).getByRole("button", { name: "Choose for seat 1" }));
    await user.click(within(dialog).getByRole("button", { name: "Pick Antimass Deflectors" }));
    expect(useSetupStore.getState().slots[0].startingTech).toEqual(["amd"]);

    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.getByRole("status")).toHaveTextContent(
      "choose exactly 2 starting technologies",
    );
    expect(screen.getByRole("button", { name: /Start game/ })).toBeDisabled();

    // Reopening the seat's plate brings the chooser back for the second pick.
    await user.click(
      screen.getByRole("button", { name: /Faction for seat 1: The Argent Flight/ }),
    );
    const reopened = screen.getByRole("dialog", { name: /Faction for seat 1/ });
    await user.click(within(reopened).getByRole("button", { name: "Pick Gravity Drive" }));
    expect(useSetupStore.getState().slots[0].startingTech).toEqual(["amd", "gd"]);

    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.getByRole("status")).not.toHaveTextContent("starting technologies");
    expect(screen.getByRole("button", { name: /Start game/ })).not.toBeDisabled();
  });

  it("a deferred faction (Keleres) shows no starting-tech chooser and no blocker", async () => {
    useSetupStore.setState({
      slots: [makeSlot(0), makeSlot(1, { factionId: "hacan" })],
      playerCount: 2,
    });
    seedRole();
    renderRoom({ factions: TECH_FACTIONS });
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "The Council Keleres" }));
    const dialog = screen.getByRole("dialog", { name: /Faction for seat 1/ });
    await user.click(within(dialog).getByRole("button", { name: "Choose for seat 1" }));
    // Deferred: the preview closes on pick (no stay-open chooser).
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(useSetupStore.getState().slots[0].startingTech).toEqual([]);

    await user.click(
      screen.getByRole("button", { name: /Faction for seat 1: The Council Keleres/ }),
    );
    const reopened = screen.getByRole("dialog", { name: /Faction for seat 1/ });
    expect(within(reopened).queryByRole("button", { name: /^Pick / })).toBeNull();
    expect(within(reopened).getByText(/resolved in play/)).toBeTruthy();

    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.getByRole("status")).not.toHaveTextContent("starting technologies");
  });

  it("with a live draw-two deal, another seat's board is preview-only for the host", async () => {
    useSetupStore.setState({
      slots: [makeSlot(0), makeSlot(1)],
      playerCount: 2,
      drawTwo: true,
    });
    // Only seat 1's offers are projected to the host (T-0511).
    seedRole({ factionOffers: { "0": ["sol", "hacan"] } });
    renderRoom();
    const user = userEvent.setup();

    await user.click(seatRow(2).getByText("Anna"));
    expect(
      screen.getByText("Draw-two offers for this seat are hidden — preview only."),
    ).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Random faction" })).toBeNull();

    await user.click(screen.getByRole("button", { name: "The Federation of Sol" }));
    const dialog = screen.getByRole("dialog", { name: "The Federation of Sol" });
    expect(within(dialog).queryByRole("button", { name: /Choose/ })).toBeNull();
    expect(useSetupStore.getState().slots[1].factionId).toBe(RANDOM_FACTION);
  });

  it("Random faction on the board sets the sentinel for the active seat", async () => {
    useSetupStore.setState({
      slots: [makeSlot(0, { factionId: "sol" }), makeSlot(1)],
      playerCount: 2,
    });
    seedRole();
    renderRoom();
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "Random faction" }));
    expect(useSetupStore.getState().slots[0].factionId).toBe(RANDOM_FACTION);
    expect(useSetupStore.getState().slots[1].factionId).toBe(RANDOM_FACTION);
  });

  it("the map preview still moves the active seat's home position", async () => {
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2 });
    seedRole();
    renderRoom();
    const user = userEvent.setup();

    const map = screen.getByRole("group", { name: "Seats around the galaxy" });
    await user.click(
      within(map).getByRole("button", { name: /Seat 2.*click to swap/ }),
    );
    expect(useSetupStore.getState().slots[0].seat).toBe(1);
  });

  it("a seat row shows its faction, map position and speaker mark", () => {
    useSetupStore.setState({
      slots: [makeSlot(0, { factionId: "sol" }), makeSlot(1)],
      playerCount: 2,
    });
    seedRole();
    useSetupStore.getState().setSpeakerIndex(0);
    renderRoom();

    const row = seatRow(1);
    expect(
      row.getByRole("button", { name: /Faction for seat 1: The Federation of Sol/ }),
    ).toBeTruthy();
    expect(
      row.getByRole("button", { name: /Seat position for seat 1, position 1/ }),
    ).toHaveTextContent("Seat 1");
    expect(row.getByText("Speaker")).toBeTruthy();
    expect(seatRow(2).queryByText("Speaker")).toBeNull();
  });

  it("Start is disabled with the blocker text in the status region", () => {
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2 });
    seedRole({ owners: ["host", null], ownerNames: ["Olek", null] });
    renderRoom();

    expect(screen.getByRole("button", { name: /Start game/ })).toBeDisabled();
    expect(screen.getByRole("status")).toHaveTextContent(
      "Seats 2 need a player or a bot",
    );
  });

  it("the player count is not changeable in the lobby any more (T-0533)", () => {
    useSetupStore.setState({
      slots: [makeSlot(0), makeSlot(1), makeSlot(2), makeSlot(3)],
      playerCount: 4,
    });
    seedRole({ owners: ["host", "m1", "m2", "m3"], ownerNames: ["Olek", "A", "B", "C"] });
    useSetupStore.getState().setSpeakerIndex(3);
    renderRoom();

    // The count was fixed in the creator; the speaker clamp on shrink now
    // lives there (covered in LobbyCreator.test.tsx).
    expect(screen.queryByRole("radiogroup", { name: "Number of players" })).toBeNull();
    expect(useSetupStore.getState().playerCount).toBe(4);
  });

  it("the colour popover picks a colour with the unit preview", async () => {
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2 });
    seedRole();
    renderRoom();
    const user = userEvent.setup();

    const swatch = screen.getByRole("button", { name: /Colour for seat 1:/ });
    await user.click(swatch);
    expect(swatch).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByLabelText("Unit preview")).toBeTruthy();
    await user.click(screen.getByRole("radio", { name: /^Blue($| ·)/ }));
    expect(useSetupStore.getState().slots[0].color).toBe("blu");
  });

  it("the seat popover moves the seat on the board", async () => {
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2 });
    seedRole();
    renderRoom();
    const user = userEvent.setup();

    const chip = screen.getByRole("button", { name: /Seat position for seat 1/ });
    await user.click(chip);
    expect(chip).toHaveAttribute("aria-expanded", "true");
    // The fixed map on the right shows the same board; the popover's
    // board is the later one in the document.
    const boards = screen.getAllByRole("group", { name: "Seats around the galaxy" });
    const popoverBoard = boards[boards.length - 1];
    await user.click(
      within(popoverBoard).getByRole("button", {
        name: /Seat 2.*click to swap|Seat 2.*click to sit/,
      }),
    );
    expect(useSetupStore.getState().slots[0].seat).toBe(1);
  });

  it("a spectator is not in the room", async () => {
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2 });
    seedRole({ isGuest: true, mySlot: null });
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) =>
        Promise.resolve({
          ok: true,
          status: 200,
          json: () =>
            Promise.resolve(
              url.includes("/network/me")
                ? { network: true, authenticated: true, host: false, player_id: null, spectator: true }
                : fetchPayload(url),
            ),
          text: () => Promise.resolve("{}"),
        }),
      ),
    );
    renderRoom();
    expect(await screen.findByText(/You are watching this game/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Start game/ })).toBeNull();
  });

  // ── Re-covered Step_Players cases (deleted with the old step scenes) ──

  const seatRow = (n: number) => within(screen.getByRole("article", { name: `Seat ${n}` }));

  function seedThree() {
    useSetupStore.setState({
      slots: [makeSlot(0), makeSlot(1), makeSlot(2)],
      playerCount: 3,
    });
    seedRole({ owners: ["host", "m1", null], ownerNames: [null, "Ania", null] });
  }

  it("shows the lobby name, the host and the taken seats", () => {
    seedThree();
    renderRoom();
    expect(screen.getByLabelText("Lobby name")).toHaveValue("Friday game");
    expect(screen.getByText(/Hosted by Olek/)).toBeTruthy();
    expect(screen.getByText(/2\/3 seated/)).toBeTruthy();
    expect(seatRow(2).getByText("Ania")).toBeTruthy();
  });

  it("lets the host fill an open seat with a bot", async () => {
    seedThree();
    renderRoom();
    const user = userEvent.setup();
    expect(seatRow(3).getByText("Open seat")).toBeTruthy();
    await user.click(seatRow(3).getByRole("button", { name: "Add a bot as seat 3" }));
    expect(useSetupStore.getState().slots[2].controlType).toBe("BOT");
    expect(screen.queryByText("Open seat")).toBeNull();
  });

  it("lets the host remove a guest", async () => {
    seedThree();
    const calls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => {
        calls.push(url);
        return Promise.resolve({
          ok: true,
          status: 200,
          json: () => Promise.resolve(fetchPayload(url)),
          text: () => Promise.resolve(JSON.stringify(fetchPayload(url))),
        });
      }),
    );
    renderRoom();
    const user = userEvent.setup();
    await user.click(seatRow(2).getByRole("button", { name: "Remove Ania from the lobby" }));
    await waitFor(() => expect(calls).toContain("/bot/lobby/kick/m1"));
  });

  it("gives a guest no host tools", () => {
    seedThree();
    seedRole({ isGuest: true, mySlot: 1, owners: ["host", "m1", null], ownerNames: [null, "Ania", null], links: [] });
    renderRoom();
    expect(screen.queryByRole("button", { name: /Remove|Add a bot/ })).toBeNull();
    expect(screen.queryByRole("region", { name: "Invite friends" })).toBeNull();
    expect(screen.getByRole("button", { name: "← Leave lobby" })).toBeTruthy();
  });

  it("offers invites only while a seat is open", async () => {
    seedThree();
    renderRoom();
    const user = userEvent.setup();
    const invites = screen.getByRole("region", { name: "Invite friends" });
    expect(within(invites).getByRole("button", { name: "Copy http://10.147.17.5:8000" })).toBeTruthy();
    await user.click(seatRow(3).getByRole("button", { name: "Add a bot as seat 3" }));
    expect(screen.queryByRole("region", { name: "Invite friends" })).toBeNull();
  });

  it("summarises the expansions (PAX + shard copies) read-only for a guest (T-0533)", () => {
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2, paxShardCopies: 2 });
    seedRole({ isGuest: true, mySlot: 1, pax: true, paxShardCopies: 2 });
    renderRoom();
    // The PAX switch itself lives in the creator now; the guest reads the
    // host's choice from the summary (the badge above stays as before).
    expect(screen.queryByRole("switch", { name: "PAX" })).toBeNull();
    expect(screen.getByText("PAX 1.0 · Shard ×2")).toBeTruthy();
  });

  it("shows a guest the PAX badge carried by the lobby draft, and none in an official lobby", () => {
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2 });
    seedRole({ isGuest: true, mySlot: 1, pax: true, paxShardCopies: 2 });
    const first = renderRoom();
    expect(screen.getByLabelText("PAX 1.0 game")).toBeTruthy();
    first.unmount();

    seedRole({ isGuest: true, mySlot: 1, pax: false });
    renderRoom();
    expect(screen.queryByLabelText("PAX 1.0 game")).toBeNull();
  });

  it("local mode: an ownerless human seat is not an open seat", () => {
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2 });
    useLobbyRole.setState({ active: false, isGuest: false, mySlot: null, owners: [], ownerNames: [] });
    renderRoom();
    expect(screen.queryByText("Open seat")).toBeNull();
    expect(screen.getByText(/2 players · local game/)).toBeTruthy();
    expect(screen.queryByText(/0\/2 seated/)).toBeNull();
    expect(screen.getByRole("heading", { name: "New game" })).toBeTruthy();
    expect(seatRow(1).getByText("Player 1")).toBeTruthy();
  });

  it("quick setup: Preferred colours assigns the faction preference", async () => {
    const factions = [
      makeFaction("sol", "The Federation of Sol", { preferred_colours: ["blu"] }),
      makeFaction("hacan", "The Emirates of Hacan"),
    ];
    useSetupStore.setState({
      slots: [
        makeSlot(0, { factionId: "sol", color: AVAILABLE_COLORS[1] }),
        makeSlot(1, { color: "blu" }),
      ],
      playerCount: 2,
    });
    seedRole();
    renderRoom({ factions });
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Preferred colours" }));
    // Seat 1 takes its (free) preference; seat 2 keeps a free colour, no dup.
    const colors = useSetupStore.getState().slots.map((s) => s.color);
    expect(colors[0]).toBe("blu");
    expect(new Set(colors).size).toBe(2);
  });

  it("quick setup: Shuffle colours really swaps (deterministic RNG)", async () => {
    const spy = vi.spyOn(Math, "random").mockReturnValue(0);
    try {
      useSetupStore.setState({
        slots: [makeSlot(0, { color: "red" }), makeSlot(1, { color: "grn" })],
        playerCount: 2,
      });
      seedRole();
      renderRoom();
      const user = userEvent.setup();
      const before = useSetupStore.getState().slots.map((s) => s.color);
      await user.click(screen.getByRole("button", { name: "Shuffle colours" }));
      const after = useSetupStore.getState().slots.map((s) => s.color);
      expect(after).toEqual([before[1], before[0]]);
    } finally {
      spy.mockRestore();
    }
  });

  it("quick setup: Random factions rolls distinct factions on explicit click only", async () => {
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2 });
    seedRole();
    renderRoom();
    // Nothing rolled automatically on open.
    expect(useSetupStore.getState().slots.every((s) => s.factionId === RANDOM_FACTION)).toBe(true);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Random factions" }));
    const ids = useSetupStore.getState().slots.map((s) => s.factionId);
    expect(ids.every((id) => id !== RANDOM_FACTION)).toBe(true);
    expect(new Set(ids).size).toBe(2);
  });

  it("double-clicking Start posts once and stays locked while the intro takes over", async () => {
    useSetupStore.setState({
      slots: [makeSlot(0, { factionId: "sol" }), makeSlot(1, { factionId: "hacan" })],
      playerCount: 2,
    });
    seedRole();
    const posts: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => {
        if (url.includes("/game/new")) posts.push(url);
        return Promise.resolve({
          ok: true,
          status: 200,
          json: () => Promise.resolve(fetchPayload(url)),
          text: () => Promise.resolve(JSON.stringify(fetchPayload(url))),
        });
      }),
    );
    let releaseStarted: () => void = () => undefined;
    const started = new Promise<void>((resolve) => {
      releaseStarted = resolve;
    });
    const onStarted = vi.fn(() => started);
    renderRoom({ onStarted });

    const startButton = screen.getByRole("button", { name: /Start game/ });
    fireEvent.click(startButton);
    fireEvent.click(startButton);
    await waitFor(() => expect(onStarted).toHaveBeenCalledTimes(1));
    expect(posts).toHaveLength(1);
    // Still locked: the intro (onStarted) has not resolved yet.
    expect(startButton).toBeDisabled();
    fireEvent.click(startButton);
    expect(posts).toHaveLength(1);
    releaseStarted();
  });
});

