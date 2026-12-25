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
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PAX_VERSION_LABEL } from "@/entities/data/officialSources";
import { MemoryRouter } from "react-router-dom";
import { setCurrentTableId } from "@/api/actorIdentity";
import { useLobbyRole } from "@/domains/network/setupSync";
import { LOBBY_KEY } from "@/domains/network/useLobby";
import SetupWizard from "../SetupWizard";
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
    controlType: "HUMAN",
    difficulty: null,
    personality: null,
    ...patch,
  };
}

let lobbyOverrides: Record<string, unknown> = {};
let meOverrides: Record<string, unknown> = {};

function fetchPayload(url: string): unknown {
  if (url.includes("/engine/config")) {
    return {
      valid_difficulties: ["hard"],
      valid_personalities: ["warmonger"],
      default_map_string: "23 49",
      center_system_id: "112",
    };
  }
  if (url.includes("/network/me")) {
    return { network: true, authenticated: true, host: false, player_id: null, spectator: false, ...meOverrides };
  }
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
      ...lobbyOverrides,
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
  opts: {
    onStarted?: () => void | Promise<void>;
    factions?: readonly FactionInfo[];
    networkLobby?: boolean;
    /** Lobby answer remembered from before this mount. */
    cachedLobby?: Record<string, unknown>;
  } = {},
) {
  const factions = opts.factions ?? FACTIONS;
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  if (opts.cachedLobby) client.setQueryData(LOBBY_KEY, opts.cachedLobby);
  return render(
    <QueryClientProvider client={client}>
      <LobbyRoom
        factions={factions}
        factionById={new Map(factions.map((f) => [f.id, f]))}
        networkLobby={opts.networkLobby}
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
  lobbyOverrides = {};
  meOverrides = {};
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

  it("the host sees PAX locked in Game settings and the remembered value stays on (T-0743 attempt 2)", async () => {
    vi.stubGlobal("PointerEvent", MouseEvent);
    useSettingsStore.getState().updateSettings({ paxDefault: true });
    useSetupStore.getState().reset();
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2 });
    seedRole({ pax: true });
    renderRoom();
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "Game settings" }));
    const dialog = screen.getByRole("dialog", { name: "Game settings" });
    const pax = within(dialog).getByRole("switch", { name: "PAX" });
    expect(pax).toBeChecked();
    expect(pax).toHaveAttribute("data-disabled");
    expect(within(dialog).getByText("Fixed once the lobby is open.")).toBeTruthy();
    fireEvent.click(pax);
    expect(pax).toBeChecked();
    await user.click(within(dialog).getByRole("button", { name: "Save settings" }));
    expect(useSetupStore.getState().pax).toBe(true);
    expect(useSettingsStore.getState().settings.paxDefault).toBe(true);
  });

  it("a guest sees the host settings summary read-only, and only their own row editable", () => {
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2 });
    seedRole({ isGuest: true, mySlot: 1 });
    renderRoom();

    expect(screen.getByText("10 VP")).toBeTruthy();
    // Read-only host settings (T-0743): a guest has no editor and no PAX switch.
    expect(screen.queryByRole("button", { name: "Game settings" })).toBeNull();
    expect(screen.queryByRole("switch", { name: "PAX" })).toBeNull();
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

  it("a Winnu seat shows its options read-only, no chooser, and Start stays enabled (T-0595)", async () => {
    useSetupStore.setState({
      slots: [makeSlot(0), makeSlot(1, { factionId: "hacan" })],
      playerCount: 2,
    });
    seedRole();
    renderRoom({ factions: TECH_FACTIONS });
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "The House Winnu" }));
    const dialog = screen.getByRole("dialog", { name: /Faction for seat 1/ });
    expect(
      within(dialog).getByText(/chooses 1 of these technologies at the start of the game/i),
    ).toBeVisible();
    expect(within(dialog).getByText("Antimass Deflectors")).toBeVisible();
    expect(within(dialog).queryByRole("button", { name: /^Pick / })).toBeNull();

    await user.click(within(dialog).getByRole("button", { name: "Choose for seat 1" }));
    expect(useSetupStore.getState().slots[0].factionId).toBe("winnu");
    // The pick closes the preview like any other; no tech is chosen in the lobby.
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(useSetupStore.getState().slots[0]).not.toHaveProperty("startingTech");
    expect(screen.getByRole("status")).not.toHaveTextContent("starting technologies");
    expect(screen.getByRole("button", { name: /Start game/ })).not.toBeDisabled();
  });

  it("Argent needs 2 starting techs in-game: closing the preview never blocks Start (T-0595)", async () => {
    useSetupStore.setState({
      slots: [makeSlot(0), makeSlot(1, { factionId: "hacan" })],
      playerCount: 2,
    });
    seedRole();
    renderRoom({ factions: TECH_FACTIONS });
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "The Argent Flight" }));
    const dialog = screen.getByRole("dialog", { name: /Faction for seat 1/ });
    expect(
      within(dialog).getByText(/chooses 2 of these technologies at the start of the game/i),
    ).toBeVisible();
    await user.click(within(dialog).getByRole("button", { name: "Choose for seat 1" }));

    expect(useSetupStore.getState().slots[0].factionId).toBe("argent");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(useSetupStore.getState().slots[0]).not.toHaveProperty("startingTech");
    expect(screen.getByRole("status")).not.toHaveTextContent("starting technologies");
    expect(screen.getByRole("button", { name: /Start game/ })).not.toBeDisabled();
  });

  it("a deferred faction (Keleres) keeps its deferred notice and no chooser (T-0595)", async () => {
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
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(useSetupStore.getState().slots[0]).not.toHaveProperty("startingTech");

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

  it("an open colour popover closes when the seat changes hands (T-0924)", async () => {
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2 });
    seedRole();
    renderRoom();
    const user = userEvent.setup();

    const swatch = screen.getByRole("button", { name: /Colour for seat 1:/ });
    await user.click(swatch);
    expect(swatch).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByLabelText("Unit preview")).toBeTruthy();

    // Another client's answer: the seat now belongs to someone else.
    act(() => {
      useLobbyRole.setState({ owners: ["m9", "m1"], ownerNames: ["Nowa", "Anna"] });
    });
    const next = screen.getByRole("button", { name: /Colour for seat 1:/ });
    expect(next).not.toBe(swatch); // the row was remounted for the new owner
    expect(next).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByLabelText("Unit preview")).toBeNull();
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
    // T-0882: the seat's own controls stand in the editor of the selected seat.
    await user.click(seatRow(2).getByText("Ania"));
    const editor = within(screen.getByRole("region", { name: "Edit seat 2" }));
    await user.click(editor.getByRole("button", { name: "Remove Ania from the lobby" }));
    await waitFor(() => expect(calls).toContain("/bot/lobby/kick/m1"));
  });

  /** Seat 1 the host, seat 2 mine (a guest's), seat 3 another guest, seat 4 a bot, seat 5 open. */
  async function openAsGuest() {
    useSetupStore.setState({
      slots: [0, 1, 2, 3, 4].map((i) => makeSlot(i, i === 3 ? { controlType: "BOT" } : {})),
      playerCount: 5,
    });
    seedRole({
      isGuest: true,
      mySlot: 1,
      owners: ["host", "m1", "m2", null, null],
      ownerNames: ["Olek", "Root", "Ania", null, null],
      links: [],
    });
    renderRoom();
    const calls = () => vi.mocked(window.fetch).mock.calls.map(([url]) => url as string);
    // Both answers decide what an admin may do, so wait until they are on screen.
    await waitFor(() => expect(calls().some((url) => url.includes("/network/me"))).toBe(true));
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    return calls;
  }
  const removeButton = () => screen.queryByRole("button", { name: /^Remove/ });

  it("an admin guest opens another guest's seat and may only remove them (T-0921)", async () => {
    meOverrides = { admin: true };
    const calls = await openAsGuest();
    const user = userEvent.setup();
    expect(screen.getByRole("heading", { name: "Your seat" })).toBeTruthy();
    expect(removeButton()).toBeNull();

    await user.click(seatRow(3).getByText("Ania"));
    const editor = within(screen.getByRole("region", { name: "Edit seat 3" }));
    expect(editor.getByRole("heading", { name: "Edit seat 3" })).toBeTruthy();
    expect(editor.getAllByRole("button")).toEqual([removeButton()]);
    expect(editor.queryByRole("textbox")).toBeNull();
    expect(editor.queryByRole("combobox")).toBeNull();
    expect(seatRow(3).getByRole("button", { name: /^Colour for seat 3/ })).toBeDisabled();
    // The factions, the map and the start stay those of a guest.
    expect(screen.getByText("Choosing for: seat 2")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Start game" })).toBeDisabled();
    expect(screen.queryByRole("group", { name: "Quick setup" })).toBeNull();
    expect(screen.getByRole("radio", { name: "Listed" })).toBeDisabled();

    // The host, a bot, an open seat and the own seat lead back to the own editor.
    for (const n of [1, 4, 5, 2]) {
      await user.click(seatRow(3).getByText("Ania"));
      expect(removeButton()).toBeTruthy();
      await user.click(screen.getByRole("article", { name: `Seat ${n}` }));
      expect(screen.getByRole("textbox", { name: "Name for seat 2" })).toBeEnabled();
      expect(removeButton()).toBeNull();
    }

    // Keyboard: the name leads to the one button there.
    seatRow(3).getByRole("button", { name: "Edit seat 3: Ania" }).focus();
    await user.keyboard("{Enter}");
    expect(removeButton()).toHaveFocus();
    await user.keyboard("{Enter}");
    await waitFor(() => expect(calls()).toContain("/bot/lobby/kick/m2"));
  });

  it.each([
    ["an ordinary guest", {}, {}],
    ["an admin once the game started", { admin: true }, { game_started: true }],
  ])("%s cannot open another seat (T-0921)", async (_who, me, lobby) => {
    meOverrides = me;
    lobbyOverrides = lobby;
    await openAsGuest();
    const user = userEvent.setup();
    await user.click(seatRow(3).getByText("Ania"));
    expect(seatRow(3).queryByRole("button", { name: /^Edit seat/ })).toBeNull();
    expect(screen.getByRole("region", { name: "Edit seat 2" })).toBeTruthy();
    expect(removeButton()).toBeNull();
  });

  it("gives a guest no host tools", () => {
    seedThree();
    seedRole({ isGuest: true, mySlot: 1, owners: ["host", "m1", null], ownerNames: [null, "Ania", null], links: [] });
    renderRoom();
    expect(screen.queryByRole("button", { name: /Remove|Add a bot/ })).toBeNull();
    expect(screen.queryByRole("region", { name: "Invite friends" })).toBeNull();
    expect(screen.queryByRole("group", { name: "Quick setup" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Make seat/ })).toBeNull();
    expect(screen.getByRole("textbox", { name: "Name for seat 2" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "← Leave lobby" })).toBeTruthy();
  });

  it("edits a bot in the one seat editor and shows its style on the banner (T-0882)", async () => {
    seedThree();
    renderRoom();
    const user = userEvent.setup();
    await user.click(seatRow(3).getByRole("button", { name: "Add a bot as seat 3" }));
    // The click also selects the seat, so its editor is already open.
    const editor = within(screen.getByRole("region", { name: "Edit seat 3" }));
    expect(seatRow(3).getByText("Bot, random style")).toBeTruthy();
    const difficulty = editor.getByRole("combobox", { name: "Seat 3 bot difficulty level" });
    await editor.findByRole("option", { name: "hard" });
    await user.selectOptions(difficulty, "hard");
    expect(useSetupStore.getState().slots[2].difficulty).toBe("hard");
    expect(seatRow(3).getByText("Bot, hard")).toBeTruthy();
    await user.click(editor.getByRole("button", { name: "Make seat 3 human" }));
    expect(seatRow(3).getByText("Open seat")).toBeTruthy();
  });

  it("keyboard: Enter on a seat's name selects it and goes to its name field, Escape comes back", async () => {
    seedThree();
    renderRoom();
    const user = userEvent.setup();
    const ania = seatRow(2).getByRole("button", { name: "Edit seat 2: Ania" });
    ania.focus();
    await user.keyboard("{Enter}");
    const field = screen.getByRole("textbox", { name: "Name for seat 2" });
    expect(field).toHaveFocus();
    expect(screen.getByText("Choosing for: seat 2")).toBeTruthy();
    await user.keyboard("Ann{Escape}");
    expect(ania).toHaveFocus();
    expect(useSetupStore.getState().slots[1].name).toBe("Ann");
    // An open seat has no name field: its first control gets the focus.
    seatRow(3).getByRole("button", { name: "Edit seat 3: Open seat" }).focus();
    await user.keyboard("{Enter}");
    expect(screen.getByRole("region", { name: "Edit seat 3" })).toContainElement(
      document.activeElement as HTMLElement,
    );
  });

  it("keeps a seat's name on Enter or on leaving the field, not letter by letter", async () => {
    seedThree();
    renderRoom();
    const user = userEvent.setup();
    const field = screen.getByRole("textbox", { name: "Name for seat 1" });
    await user.type(field, "Olek");
    expect(useSetupStore.getState().slots[0].name).toBe("");
    await user.keyboard("{Enter}");
    expect(useSetupStore.getState().slots[0].name).toBe("Olek");
    await user.type(field, "sander");
    await user.click(seatRow(2).getByText("Ania"));
    expect(useSetupStore.getState().slots.map((s) => s.name)).toEqual(["Oleksander", "", ""]);
  });

  /** Another client's swap: slots and owners arrive with the seats turned. */
  const turnSeats = (order: number[]) =>
    act(() => {
      const { slots } = useSetupStore.getState();
      const { owners, ownerNames } = useLobbyRole.getState();
      useSetupStore.setState({ slots: order.map((i) => slots[i]), playerCount: order.length });
      useLobbyRole.setState({
        owners: order.map((i) => owners[i] ?? null),
        ownerNames: order.map((i) => ownerNames[i] ?? null),
      });
    });

  it("the editor follows the player through a swap: typing goes on for the same player", async () => {
    seedThree();
    renderRoom();
    const user = userEvent.setup();
    await user.click(seatRow(2).getByText("Ania"));
    await user.type(screen.getByRole("textbox", { name: "Name for seat 2" }), "An");
    turnSeats([0, 2, 1]);
    const field = screen.getByRole("textbox", { name: "Name for seat 3" });
    expect(field).toHaveFocus();
    await user.keyboard("na{Enter}");
    expect(useSetupStore.getState().slots.map((s) => s.name)).toEqual(["", "", "Anna"]);
  });

  it("nobody goes on typing into another player: a new owner and a missing seat empty the editor", async () => {
    seedThree();
    renderRoom();
    const user = userEvent.setup();
    await user.click(seatRow(2).getByText("Ania"));
    await user.type(screen.getByRole("textbox", { name: "Name for seat 2" }), "An");
    act(() =>
      useLobbyRole.setState({ owners: ["host", "m2", null], ownerNames: [null, "Bartek", null] }),
    );
    const field = screen.getByRole("textbox", { name: "Name for seat 2" });
    expect(field).toHaveValue("");
    expect(field).not.toHaveFocus();
    await user.type(field, "Ba");
    turnSeats([0]);
    expect(screen.getByRole("textbox", { name: "Name for seat 1" })).toHaveValue("");
    await user.keyboard("x{Enter}");
    expect(useSetupStore.getState().slots.map((s) => s.name)).toEqual([""]);
  });

  it("a pending Remove holds only the button of that player", async () => {
    seedThree();
    seedRole({ owners: ["host", "m1", "m2"], ownerNames: [null, "Ania", "Bartek"] });
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) =>
        url.includes("/lobby/kick")
          ? new Promise(() => undefined)
          : Promise.resolve(new Response(JSON.stringify(fetchPayload(url)))),
      ),
    );
    renderRoom();
    const user = userEvent.setup();
    await user.click(seatRow(2).getByText("Ania"));
    const remove = screen.getByRole("button", { name: "Remove Ania from the lobby" });
    await user.click(remove);
    expect(remove).toBeDisabled();
    turnSeats([0, 2, 1]);
    expect(screen.getByRole("button", { name: "Remove Ania from the lobby" })).toBeDisabled();
    await user.click(seatRow(2).getByText("Bartek"));
    expect(screen.getByRole("button", { name: "Remove Bartek from the lobby" })).toBeEnabled();
  });

  it("a name typed right before Move up moves with its player", async () => {
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2 });
    useLobbyRole.setState({ active: false, owners: [], ownerNames: [] });
    renderRoom();
    const user = userEvent.setup();
    await user.click(seatRow(2).getByText("Player 2"));
    await user.type(screen.getByRole("textbox", { name: "Name for seat 2" }), "Ola");
    await user.click(screen.getByRole("button", { name: "Make seat 2 seat 1" }));
    expect(useSetupStore.getState().slots.map((s) => s.name)).toEqual(["Ola", ""]);
    expect(screen.getByRole("region", { name: "Edit seat 1" })).toBeTruthy();
  });

  it("keeps settings, chat and Start on screen together and draws the default map (T-0882)", async () => {
    seedThree();
    renderRoom();
    expect(screen.getByRole("region", { name: "Game settings summary" })).toHaveTextContent("Default map");
    expect(screen.getByRole("region", { name: "Lobby chat" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Start game" })).toBeVisible();
    const map = within(screen.getByRole("group", { name: "Seats around the galaxy" }));
    expect(map.queryByRole("img")).toBeNull(); // not known before the server's answer
    expect(await map.findByRole("img", { name: "Mecatol Rex at 000" })).toHaveAttribute(
      "title",
      "Mecatol Rex (112)",
    );
    expect(map.getAllByRole("img")).toHaveLength(3);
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
    expect(screen.getByText(`${PAX_VERSION_LABEL} · Shard ×2`)).toBeTruthy();
  });

  it("shows a guest the PAX badge carried by the lobby draft, and none in an official lobby", () => {
    useSetupStore.setState({ slots: [makeSlot(0), makeSlot(1)], playerCount: 2 });
    seedRole({ isGuest: true, mySlot: 1, pax: true, paxShardCopies: 2 });
    const first = renderRoom();
    expect(screen.getByLabelText(`${PAX_VERSION_LABEL} game`)).toBeTruthy();
    first.unmount();

    seedRole({ isGuest: true, mySlot: 1, pax: false });
    renderRoom();
    expect(screen.queryByLabelText(`${PAX_VERSION_LABEL} game`)).toBeNull();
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

  // ── Network start gate (T-0837) ───────────────────────────────

  function readySlots() {
    useSetupStore.setState({
      slots: [makeSlot(0, { factionId: "sol" }), makeSlot(1, { factionId: "hacan" })],
      playerCount: 2,
    });
  }

  function gameNewPosts(): unknown[] {
    const fetchMock = vi.mocked(window.fetch);
    return fetchMock.mock.calls.filter(
      (c) => typeof c[0] === "string" && c[0].includes("/game/new"),
    );
  }

  it("network lobby already started: Start is disabled and start() refuses (no /game/new)", async () => {
    lobbyOverrides = { game_started: true };
    stubFetch();
    readySlots();
    seedRole();
    renderRoom({ networkLobby: true });
    const startButton = await screen.findByRole("button", { name: /Start game/ });
    await waitFor(() => expect(startButton).toBeDisabled());
    expect(screen.getByText("The game has already started.")).toBeVisible();
    fireEvent.click(startButton);
    expect(gameNewPosts()).toHaveLength(0);
  });

  /** `/lobby` never answers, or fails; everything else as usual. */
  function stubLobbyAnswer(answer: () => Promise<Response>) {
    const usual = window.fetch as unknown as (url: string) => Promise<Response>;
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => (url === "/bot/lobby" ? answer() : usual(url))),
    );
  }
  const waitingAnswer = { ...(fetchPayload("/bot/lobby") as object), open: true };

  it("cached waiting lobby: Start stays shut until this mount's own answer", async () => {
    let answer: (res: Response) => void = () => undefined;
    stubLobbyAnswer(() => new Promise<Response>((resolve) => (answer = resolve)));
    readySlots();
    seedRole();
    renderRoom({ networkLobby: true, cachedLobby: waitingAnswer });
    const startButton = await screen.findByRole("button", { name: "Start game" });
    expect(startButton).toBeDisabled();
    fireEvent.click(startButton);
    expect(gameNewPosts()).toHaveLength(0);
    answer(new Response(JSON.stringify(waitingAnswer), { status: 200 }));
    await waitFor(() => expect(startButton).toBeEnabled());
  });

  it("cached waiting lobby and a failing refetch: Start stays shut, Try again opens it", async () => {
    let failing = true;
    stubLobbyAnswer(() =>
      Promise.resolve(
        failing
          ? new Response("", { status: 503 })
          : new Response(JSON.stringify(waitingAnswer), { status: 200 }),
      ),
    );
    readySlots();
    seedRole();
    renderRoom({ networkLobby: true, cachedLobby: waitingAnswer });
    const retry = await screen.findByRole("button", { name: "Try again" });
    const startButton = screen.getByRole("button", { name: "Start game" });
    expect(startButton).toBeDisabled();
    fireEvent.click(startButton);
    expect(gameNewPosts()).toHaveLength(0);
    failing = false;
    fireEvent.click(retry);
    await waitFor(() => expect(startButton).toBeEnabled());
  });

  it("at a table with /network/me pending: the real wizard keeps Start shut", async () => {
    setCurrentTableId("t1");
    try {
      vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => undefined)));
      useLobbyRole.setState({ active: false, isGuest: false, mySlot: null, owners: [], links: [] });
      readySlots();
      const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
      client.setQueryData(["factions"], FACTIONS);
      render(
        <QueryClientProvider client={client}>
          <MemoryRouter>
            <SetupWizard live onExit={() => undefined} onSettings={() => undefined} />
          </MemoryRouter>
        </QueryClientProvider>,
      );
      readySlots(); // the wizard may reset the draft on mount
      const startButton = await screen.findByRole("button", { name: "Start game" });
      expect(startButton).toBeDisabled();
      expect(screen.getByText("Waiting for the lobby…")).toBeVisible();
      fireEvent.click(startButton);
      expect(gameNewPosts()).toHaveLength(0);
    } finally {
      setCurrentTableId(null);
    }
  });

  it("lobby opened while /network/me fails: the real wizard opens Start, and a failing lobby shuts it with Try again", async () => {
    let lobbyDown = false;
    let draft: Record<string, unknown> | null = null;
    const view = () => ({ ...waitingAnswer, you: "host", draft });
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, init?: RequestInit) => {
        const answer = (status: number, body: unknown) =>
          Promise.resolve(new Response(JSON.stringify(body), { status }));
        if (url === "/bot/network/me") return answer(500, { detail: "boom" });
        if (url === "/bot/lobby/draft") {
          const sent = JSON.parse(init!.body as string) as { draft?: Record<string, unknown> };
          if (sent.draft) draft = { ...sent.draft, version: 1 };
          return answer(200, view());
        }
        if (url === "/bot/lobby") return lobbyDown ? answer(503, {}) : answer(200, view());
        return answer(200, fetchPayload(url));
      }),
    );
    useSetupStore.setState({
      slots: [
        makeSlot(0, { factionId: "sol" }),
        makeSlot(1, { factionId: "hacan", controlType: "BOT" }),
      ],
      playerCount: 2,
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    client.setQueryData(["factions"], FACTIONS);
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <SetupWizard live onExit={() => undefined} onSettings={() => undefined} />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    const startButton = await screen.findByRole("button", { name: "Start game" });
    await waitFor(() => expect(startButton).toBeEnabled());
    lobbyDown = true;
    expect(
      await screen.findByRole("button", { name: "Try again" }, { timeout: 4000 }),
    ).toBeVisible();
    expect(startButton).toBeDisabled();
  });

  it("network lobby role not active yet: Start is disabled and start() refuses", async () => {
    useLobbyRole.setState({ active: false, isGuest: false, mySlot: null, owners: [], links: [] });
    readySlots();
    renderRoom({ networkLobby: true });
    const startButton = await screen.findByRole("button", { name: "Start game" });
    await waitFor(() => expect(startButton).toBeDisabled());
    fireEvent.click(startButton);
    expect(gameNewPosts()).toHaveLength(0);
  });

  it("local play without a network lobby: Start still works with no role and no lobby answer", async () => {
    useLobbyRole.setState({ active: false, isGuest: false, mySlot: null, owners: [], links: [] });
    readySlots();
    const onStarted = vi.fn(() => undefined);
    renderRoom({ onStarted });
    const startButton = await screen.findByRole("button", { name: "Start game" });
    expect(startButton).not.toBeDisabled();
    await userEvent.setup().click(startButton);
    await waitFor(() => expect(onStarted).toHaveBeenCalledTimes(1));
    expect(gameNewPosts()).toHaveLength(1);
  });

  // ── Milty draft (T-0536) ────────────────────────────────────────────────

  type MiltyPost = { url: string; body: unknown };

  function miltySliceView(n: number) {
    return {
      tiles: [`t${n}a`, `t${n}b`, `t${n}c`, `t${n}d`, `t${n}e`],
      value: 10,
      breakdown: [],
      optimal: { resources: 4, influence: 5, flex: 0 },
      features: {
        alpha: 0,
        beta: 0,
        otherWormholes: [],
        legendary: [],
        techSpecialties: [],
        anomalies: [],
      },
    };
  }

  function miltyPublic(patch: Record<string, unknown> = {}) {
    return {
      phase: "waiting",
      slices: Array.from({ length: 7 }, (_, i) => miltySliceView(i + 1)),
      factions: ["sol", "hacan", "winnu"],
      bansEnabled: false,
      banned: {} as Record<string, string>,
      remainingFactions: ["sol", "hacan", "winnu"],
      picks: Array.from({ length: 6 }, () => ({ slice: null, faction: null, position: null })),
      order: [] as number[],
      currentTurn: null as { seat: number; action: string } | null,
      legalActions: null,
      mapString: "",
      ...patch,
    };
  }

  function stubMiltyFetch(
    initialMilty: unknown,
    posts: MiltyPost[],
    draftExtra: Record<string, unknown> = {},
  ) {
    const lobbyPayload = (milty: unknown) => ({
      open: true,
      name: "Friday game",
      host_name: "Olek",
      listed: true,
      members: [],
      game_started: false,
      addresses: [],
      save_name: null,
      chat_seq: 0,
      draft: { lobbyType: "milty", ...draftExtra },
      milty,
      miltyMap: (milty as { mapString?: string } | null)?.mapString ?? null,
    });
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, init?: { body?: string }) => {
        let payload: unknown;
        if (url.includes("/network/me")) {
          payload = { network: true, authenticated: true, host: false, player_id: null, spectator: false };
        } else if (url.includes("/lobby/chat")) {
          payload = { messages: [] };
        } else if (url.includes("/lobby/milty/")) {
          posts.push({ url, body: init?.body ? (JSON.parse(init.body) as unknown) : null });
          payload = lobbyPayload(initialMilty);
        } else if (url.includes("/lobby")) {
          payload = lobbyPayload(initialMilty);
        } else {
          payload = {};
        }
        return Promise.resolve({
          ok: true,
          status: 200,
          json: () => Promise.resolve(payload),
          text: () => Promise.resolve(JSON.stringify(payload)),
        });
      }),
    );
  }

  function seedMiltyRoom(opts: {
    owners?: (string | null)[];
    ownerNames?: (string | null)[];
    botsFrom?: number;
  } = {}) {
    useSetupStore.setState({
      slots: Array.from({ length: 6 }, (_, i) =>
        makeSlot(i, opts.botsFrom !== undefined && i >= opts.botsFrom ? { controlType: "BOT" } : {}),
      ),
      playerCount: 6,
      lobbyType: "milty",
    });
    seedRole({
      owners: opts.owners ?? ["host", "m1", "m2", "m3", "m4", "m5"],
      ownerNames: opts.ownerNames ?? ["Olek", "Anna", "Cid", "Dora", "Ela", "Filip"],
    });
  }

  it("milty waiting: everyone sees slices and factions, Start draft is disabled with its reason", async () => {
    const posts: MiltyPost[] = [];
    stubMiltyFetch(miltyPublic(), posts);
    seedMiltyRoom({ owners: ["host", null, null, null, null, null] });
    renderRoom();
    const user = userEvent.setup();

    // The lobby poll delivers the accepted draft async; wait for the strip.
    expect(await screen.findByRole("button", { name: "Start draft" })).toBeTruthy();
    // Slices tab is the landing tab; picks are not open yet.
    expect(screen.getByRole("group", { name: "Slices" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Take slice A" })).toBeDisabled();
    await user.click(screen.getByRole("tab", { name: "Factions" }));
    expect(screen.getByRole("button", { name: "The Federation of Sol" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Random faction" })).toBeNull();

    // Start draft is host-only and names the empty seats; Start game is blocked.
    const startDraft = screen.getByRole("button", { name: "Start draft" });
    expect(startDraft).toBeDisabled();
    expect(screen.getByText(/Seats 2, 3, 4, 5, 6 need a player or a bot/)).toBeTruthy();
    expect(screen.getByRole("button", { name: /Start game/ })).toBeDisabled();
    expect(
      screen.getAllByRole("status").some((el) => el.textContent?.includes("Milty draft is not complete")),
    ).toBe(true);
    expect(posts).toEqual([]);
  });

  it("milty before acceptance: a guest sees no slices or factions yet", () => {
    stubMiltyFetch(null, []);
    seedMiltyRoom();
    seedRole({ isGuest: true, mySlot: 1 });
    renderRoom();

    expect(screen.getAllByText(/Waiting for the host to accept the Milty draft/).length).toBeGreaterThan(0);
    expect(screen.queryByRole("button", { name: "Take slice A" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Start draft" })).toBeNull();
  });

  it("milty: a guest on turn picks a slice once (double click fires one POST)", async () => {
    // (async lobby poll: assertions below await the delivered draft)
    const posts: MiltyPost[] = [];
    stubMiltyFetch(
      miltyPublic({
        phase: "picking",
        order: [1, 0, 2, 3, 4, 5],
        currentTurn: { seat: 1, action: "pick" },
      }),
      posts,
    );
    seedMiltyRoom();
    seedRole({ isGuest: true, mySlot: 1 });
    renderRoom();

    expect(await screen.findByText(/Your turn: pick a slice, a faction or a position/)).toBeTruthy();
    const take = await screen.findByRole("button", { name: "Take slice C" });
    expect(take).not.toBeDisabled();
    fireEvent.click(take);
    fireEvent.click(take);
    await waitFor(() => expect(posts).toHaveLength(1));
    expect(posts[0]).toEqual({
      url: "/bot/lobby/milty/pick",
      body: { kind: "slice", value: 2, seat: 1 },
    });
  });

  it("milty: not on turn, pick controls are disabled and the strip names whose turn it is", async () => {
    stubMiltyFetch(
      miltyPublic({
        phase: "picking",
        order: [0, 1, 2, 3, 4, 5],
        currentTurn: { seat: 0, action: "pick" },
      }),
      [],
    );
    seedMiltyRoom();
    seedRole({ isGuest: true, mySlot: 1 });
    renderRoom();

    expect(await screen.findByText(/Waiting for seat 1 \(Olek\) to pick/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Take slice A" })).toBeDisabled();
  });

  it("milty: the host may pick for any seat", async () => {
    const posts: MiltyPost[] = [];
    stubMiltyFetch(
      miltyPublic({
        phase: "picking",
        order: [2, 0, 1, 3, 4, 5],
        currentTurn: { seat: 2, action: "pick" },
      }),
      posts,
    );
    seedMiltyRoom();
    renderRoom();

    expect(
      await screen.findByText(/pick a slice, a faction or a position for seat 3/),
    ).toBeTruthy();
    fireEvent.click(await screen.findByRole("button", { name: "Take slice A" }));
    await waitFor(() => expect(posts).toHaveLength(1));
    expect(posts[0].body).toEqual({ kind: "slice", value: 0, seat: 2 });
  });

  it("milty ban round: banned factions are marked and the preview action is Ban", async () => {
    const posts: MiltyPost[] = [];
    stubMiltyFetch(
      miltyPublic({
        phase: "banning",
        bansEnabled: true,
        order: [0, 1, 2, 3, 4, 5],
        banned: { "1": "hacan" },
        currentTurn: { seat: 0, action: "ban" },
      }),
      posts,
    );
    seedMiltyRoom();
    renderRoom();
    const user = userEvent.setup();

    await user.click(screen.getByRole("tab", { name: "Factions" }));
    const bannedTile = await screen.findByRole("button", {
      name: /The Emirates of Hacan, banned by seat 2/,
    });
    expect(bannedTile.textContent).toContain("Banned by seat 2");

    await user.click(screen.getByRole("button", { name: "The Federation of Sol" }));
    const dialog = screen.getByRole("dialog", { name: /Faction for seat 1/ });
    await user.click(within(dialog).getByRole("button", { name: "Ban faction" }));
    await waitFor(() => expect(posts).toHaveLength(1));
    expect(posts[0]).toEqual({
      url: "/bot/lobby/milty/ban",
      body: { factionId: "sol", seat: 0 },
    });
  });

  it("milty positions tab: the Speaker holder is marked and taken positions are disabled", async () => {
    const picks: Array<{ slice: number | null; faction: string | null; position: number | null }> =
      Array.from({ length: 6 }, () => ({ slice: null, faction: null, position: null }));
    picks[2] = { slice: null, faction: null, position: 1 };
    stubMiltyFetch(
      miltyPublic({
        phase: "picking",
        order: [0, 1, 2, 3, 4, 5],
        picks,
        currentTurn: { seat: 0, action: "pick" },
      }),
      [],
    );
    seedMiltyRoom();
    renderRoom();
    const user = userEvent.setup();

    await user.click(screen.getByRole("tab", { name: "Positions" }));
    // Scoped to the tab's group: the map corner now carries the same label.
    const speaker = await within(await screen.findByRole("group", { name: "Positions" })).findByRole(
      "button",
      { name: /Position 1 \(Speaker\), taken by seat 3/ },
    );
    expect(speaker).toBeDisabled();
    expect(speaker.textContent).toContain("Taken by seat 3");
    expect(screen.getByRole("button", { name: /Position 2.*free/ })).not.toBeDisabled();
    // The seat row shows the same holder as Speaker.
    expect(seatRow(3).getByText("Speaker")).toBeTruthy();
  });

  it("milty draft done: Start game is enabled for the host", async () => {
    const pool = ["sol", "hacan", "winnu", "nekro", "xxcha", "yin"];
    const picks = pool.map((faction, i) => ({ slice: i, faction, position: i + 1 }));
    stubMiltyFetch(
      miltyPublic({
        phase: "done",
        order: [0, 1, 2, 3, 4, 5],
        factions: pool,
        picks,
        mapString: "0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0",
      }),
      [],
    );
    seedMiltyRoom({ botsFrom: 1 });
    renderRoom();

    expect(await screen.findByText(/Draft complete — the host can start the game/)).toBeTruthy();
    expect(screen.getByRole("button", { name: /Start game/ })).not.toBeDisabled();
    expect(
      screen.getAllByRole("status").some((el) => el.textContent?.includes("Milty draft is not complete")),
    ).toBe(false);
  });

  it("milty map: clicking a free home picks the position; taken/off-turn homes are disabled (attempt 2)", async () => {
    const posts: MiltyPost[] = [];
    const picks: Array<{ slice: number | null; faction: string | null; position: number | null }> =
      Array.from({ length: 6 }, () => ({ slice: null, faction: null, position: null }));
    // Out of order mid-draft: seat 3 holds position 1 (Speaker), seat 1 holds 3.
    picks[2].position = 1;
    picks[0].position = 3;
    stubMiltyFetch(
      miltyPublic({
        phase: "picking",
        order: [1, 0, 2, 3, 4, 5],
        picks,
        currentTurn: { seat: 1, action: "pick" },
      }),
      posts,
    );
    seedMiltyRoom();
    seedRole({ isGuest: true, mySlot: 1 });
    renderRoom();

    expect(await screen.findByText(/Your turn: pick a slice, a faction or a position/)).toBeTruthy();
    const boardEl = await screen.findByRole("group", { name: "Seats around the galaxy" });
    const board = within(boardEl);

    const speakerHome = board.getByRole("button", {
      name: /Position 1 \(Speaker\), taken by seat 3/,
    });
    expect(speakerHome).toBeDisabled();
    expect(speakerHome.textContent).not.toContain("♛"); // Speaker is a word in the name (T-0876)
    expect(board.getByRole("button", { name: /Position 3, taken by seat 1/ })).toBeDisabled();

    const freeHome = board.getByRole("button", { name: /Pick position 2/ });
    expect(freeHome).not.toBeDisabled();
    fireEvent.click(freeHome);
    await waitFor(() => expect(posts).toHaveLength(1));
    expect(posts[0]).toEqual({
      url: "/bot/lobby/milty/pick",
      body: { kind: "position", value: 2, seat: 1 },
    });
    // No Random titles on the Milty corners.
    expect(boardEl.textContent).not.toContain("click to swap");
  });

  it("milty: picking a tech-choosing faction closes the preview with NO starting-tech chooser (T-0595)", async () => {
    // Starting technology is chosen in-game, not in the lobby draft — a Milty
    // faction pick never opens a chooser and never holds the preview open.
    const posts: MiltyPost[] = [];
    stubMiltyFetch(
      miltyPublic({
        phase: "picking",
        order: [1, 0, 2, 3, 4, 5],
        currentTurn: { seat: 1, action: "pick" },
        factions: ["sol", "hacan", "winnu"],
        remainingFactions: ["sol", "hacan", "winnu"],
      }),
      posts,
    );
    seedMiltyRoom();
    seedRole({ isGuest: true, mySlot: 1 });
    renderRoom({ factions: TECH_FACTIONS });
    const user = userEvent.setup();

    expect(await screen.findByText(/Your turn: pick/)).toBeTruthy();
    await user.click(screen.getByRole("tab", { name: "Factions" }));
    await user.click(await screen.findByRole("button", { name: "The House Winnu" }));
    const dialog = await screen.findByRole("dialog", { name: /Faction for seat 2/ });
    expect(within(dialog).queryByRole("button", { name: "Pick Antimass Deflectors" })).toBeNull();
    await user.click(within(dialog).getByRole("button", { name: "Choose for seat 2" }));

    // The preview closes like any other Milty pick (does not stay open for
    // a tech choice), the pick POSTed once, and no tech was written.
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(posts).toEqual([
      { url: "/bot/lobby/milty/pick", body: { kind: "faction", value: "winnu", seat: 1 } },
    ]);
    expect(useSetupStore.getState().slots[1]).not.toHaveProperty("startingTech");
  });

  it("milty: a drafted tech-choosing faction's plate shows NO starting-tech chooser (attempt 3)", async () => {
    const picks: Array<{ slice: number | null; faction: string | null; position: number | null }> =
      Array.from({ length: 6 }, () => ({ slice: null, faction: null, position: null }));
    picks[1] = { slice: 0, faction: "winnu", position: null };
    stubMiltyFetch(
      miltyPublic({
        phase: "picking",
        order: [0, 1, 2, 3, 4, 5],
        picks,
        currentTurn: { seat: 0, action: "pick" },
        factions: ["sol", "hacan", "winnu"],
        remainingFactions: ["sol", "hacan"],
      }),
      [],
    );
    seedMiltyRoom();
    seedRole({ isGuest: true, mySlot: 1 });
    renderRoom({ factions: TECH_FACTIONS });
    const user = userEvent.setup();

    // The guest drafted Winnu earlier; reopening her plate is preview-only:
    // no chooser anywhere (tech is chosen in-game), no pick bar off-turn.
    expect(await screen.findByText(/Waiting for seat 1 \(Olek\) to pick/)).toBeTruthy();
    await user.click(
      screen.getByRole("button", { name: /Faction for seat 2: The House Winnu/ }),
    );
    const dialog = await screen.findByRole("dialog", { name: "The House Winnu" });
    expect(within(dialog).queryByRole("button", { name: /^Pick / })).toBeNull();
    expect(within(dialog).queryByRole("button", { name: /Choose/ })).toBeNull();
    expect(useSetupStore.getState().slots[1]).not.toHaveProperty("startingTech");
  });

  it("milty: Start draft enablement follows the SERVER draft, not the local store (attempt 2)", async () => {
    stubMiltyFetch(miltyPublic(), [], {
      slots: Array.from({ length: 6 }, () => ({ controlType: "HUMAN" })),
      owners: ["host", null, null, null, null, null],
    });
    // Locally every seat after the host is already a bot…
    seedMiltyRoom({ botsFrom: 1 });
    renderRoom();

    // …but the server draft has none of them yet, so Start stays disabled
    // with the seats named (no 422 race against the patch flush).
    expect(await screen.findByRole("button", { name: "Start draft" })).toBeDisabled();
    expect(screen.getByText(/Seats 2, 3, 4, 5, 6 need a player or a bot/)).toBeTruthy();
  });
});

