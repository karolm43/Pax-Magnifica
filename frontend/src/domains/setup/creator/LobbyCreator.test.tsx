/*
 * The lobby creator (R44.5c, T-0533): lobby type switch (Milty fixes players at
 * six and shows only the placeholder), Random faction mode, map modes, and edit
 * mode disabling the fixed fields with the reason while points stay editable.
 * Pure model helpers (summary lines, speaker clamp) are covered here too.
 */
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useSettingsStore } from "@/state/appStore";
import type { FactionInfo } from "@/api/useNewGame";
import { useSetupStore } from "../useSetupStore";
import { DEFAULT_LOBBY_SETTINGS } from "../room/lobbySettings";
import { LobbyCreator } from "./LobbyCreator";
import {
  clampSpeakerIndex,
  mapModeOf,
  mapStringForMode,
  normalizeCreatorValue,
  playerCountForLobbyType,
  settingsSummaryLines,
  type CreatorValue,
} from "./creatorModel";

const FACTIONS = [
  { id: "sol", name: "The Federation of Sol" },
  { id: "hacan", name: "The Emirates of Hacan" },
] as unknown as readonly FactionInfo[];

function renderCreator(
  opts: { mode?: "create" | "edit"; onSubmit?: (value: CreatorValue) => void } = {},
) {
  const onSubmit = opts.onSubmit ?? vi.fn();
  render(
    <LobbyCreator
      mode={opts.mode ?? "create"}
      factions={FACTIONS}
      onSubmit={onSubmit}
      onCancel={() => undefined}
    />,
  );
  return onSubmit;
}

const submitted = (onSubmit: unknown): CreatorValue =>
  (onSubmit as { mock: { calls: [CreatorValue][] } }).mock.calls.at(-1)?.[0] as CreatorValue;

beforeEach(() => {
  vi.stubGlobal("PointerEvent", MouseEvent);
  useSettingsStore.getState().updateSettings({ paxDefault: false, paxShardCopies: 3 });
  useSetupStore.getState().reset();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("LobbyCreator (create)", () => {
  it("switching to Milty fixes the players at six and shows the placeholder only", async () => {
    renderCreator();
    const user = userEvent.setup();

    await user.click(screen.getByRole("radio", { name: "Milty" }));
    expect(screen.getByRole("radio", { name: "6" })).toBeChecked();
    expect(screen.getByRole("radio", { name: "4" })).toBeDisabled();
    expect(screen.getByText("Milty seats six players.")).toBeTruthy();
    expect(screen.getByRole("region", { name: "Milty draft settings" })).toBeTruthy();
    expect(screen.queryByRole("radiogroup", { name: "Faction mode" })).toBeNull();
    expect(screen.queryByRole("radiogroup", { name: "Map source" })).toBeNull();
  });

  it("Random map modes write the map string (random / custom / default)", async () => {
    const onSubmit = renderCreator();
    const user = userEvent.setup();

    await user.click(screen.getByRole("radio", { name: /^Random map/ }));
    await user.click(screen.getByRole("button", { name: "Open lobby" }));
    expect(submitted(onSubmit).mapString).toBe("random");

    await user.click(screen.getByRole("radio", { name: /^Custom map string/ }));
    await user.type(screen.getByRole("textbox", { name: "Map string" }), "23 49 77");
    await user.click(screen.getByRole("button", { name: "Open lobby" }));
    expect(submitted(onSubmit).mapString).toBe("23 49 77");

    await user.click(screen.getByRole("radio", { name: /^Default map/ }));
    await user.click(screen.getByRole("button", { name: "Open lobby" }));
    expect(submitted(onSubmit).mapString).toBe("");
  });

  it("faction mode Random hides the pool and draw-two; choose shows them", async () => {
    const onSubmit = renderCreator();
    const user = userEvent.setup();

    expect(
      screen.getByRole("button", { name: /factions · Choose/ }),
    ).toBeTruthy();
    expect(screen.getByRole("radiogroup", { name: "Draw two" })).toBeTruthy();

    await user.click(screen.getByRole("radio", { name: "Random factions" }));
    expect(screen.queryByRole("button", { name: /factions · Choose/ })).toBeNull();
    expect(screen.queryByRole("radiogroup", { name: "Draw two" })).toBeNull();

    await user.click(screen.getByRole("button", { name: "Open lobby" }));
    expect(submitted(onSubmit).factionMode).toBe("random");
  });

  it("shrinking the player count resets a fixed speaker outside the seats", async () => {
    useSetupStore.getState().setPlayerCount(4);
    useSetupStore.getState().setSpeakerIndex(3);
    const onSubmit = renderCreator();
    const user = userEvent.setup();

    await user.click(screen.getByRole("radio", { name: "2" }));
    await user.click(screen.getByRole("button", { name: "Open lobby" }));
    expect(submitted(onSubmit).playerCount).toBe(2);
    expect(submitted(onSubmit).speakerIndex).toBeNull();
  });

  it("prefills the PAX switch and shard copies from the menu default", async () => {
    useSettingsStore.getState().updateSettings({ paxDefault: true, paxShardCopies: 2 });
    useSetupStore.getState().reset();
    renderCreator();
    const user = userEvent.setup();

    expect(screen.getByRole("switch", { name: "PAX" })).toBeChecked();
    const shards = screen.getByRole("radiogroup", { name: "Shard of the Throne copies" });
    expect(within(shards).getByRole("radio", { name: "2" })).toBeChecked();
    await user.click(screen.getByRole("switch", { name: "PAX" }));
    expect(screen.queryByRole("radiogroup", { name: "Shard of the Throne copies" })).toBeNull();
  });

  it("switching Random -> Milty resets the faction mode (Milty has none)", async () => {
    const onSubmit = renderCreator();
    const user = userEvent.setup();

    await user.click(screen.getByRole("radio", { name: "Random factions" }));
    await user.click(screen.getByRole("radio", { name: "Milty" }));
    await user.click(screen.getByRole("button", { name: "Open lobby" }));
    const value = submitted(onSubmit);
    expect(value.lobbyType).toBe("milty");
    expect(value.factionMode).toBe("choose");
    expect(value.mapString).toBe("");
    expect(value.speakerIndex).toBeNull();
  });

  it("Random factions clears draw-two so the pair is never submitted together", async () => {
    const onSubmit = renderCreator();
    const user = userEvent.setup();

    await user.click(screen.getByRole("radio", { name: "On" }));
    await user.click(screen.getByRole("radio", { name: "Random factions" }));
    await user.click(screen.getByRole("button", { name: "Open lobby" }));
    const value = submitted(onSubmit);
    expect(value.factionMode).toBe("random");
    expect(value.drawTwo).toBe(false);
  });

  it("Back cancels without submitting", async () => {
    const onSubmit = renderCreator();
    const user = userEvent.setup();
    await user.click(screen.getByRole("radio", { name: "12" }));
    await user.click(screen.getByRole("button", { name: "Back" }));
    expect(onSubmit).not.toHaveBeenCalled();
  });
});

describe("LobbyCreator (edit)", () => {
  it("disables the fixed fields with the reason and keeps points editable", async () => {
    const onSubmit = renderCreator({ mode: "edit" });
    const user = userEvent.setup();

    // Fixed: lobby type, players, PAX, faction mode — each shows the reason.
    const types = screen.getByRole("radiogroup", { name: "Lobby type" });
    expect(within(types).getByRole("radio", { name: "Random" })).toBeDisabled();
    expect(within(types).getByRole("radio", { name: "Milty" })).toBeDisabled();
    const counts = screen.getByRole("radiogroup", { name: "Number of players" });
    expect(within(counts).getByRole("radio", { name: "4" })).toBeDisabled();
    expect(screen.getByRole("switch", { name: "PAX" })).toHaveAttribute("data-disabled");
    expect(screen.getByRole("radio", { name: "Random factions" })).toBeDisabled();
    expect(screen.getAllByText("Fixed when the lobby opened.").length).toBeGreaterThanOrEqual(3);

    // Editable: points, undo, clock, map, speaker.
    await user.click(screen.getByRole("radio", { name: "12" }));
    expect(screen.getByRole("radio", { name: "12" })).toBeChecked();
    await user.click(screen.getByRole("button", { name: "Save settings" }));
    expect(submitted(onSubmit).vpsToWin).toBe(12);
  });
});

describe("creatorModel", () => {
  it("normalizeCreatorValue clears the forbidden combinations", () => {
    const base: CreatorValue = {
      lobbyName: "",
      listed: true,
      lobbyType: "random",
      factionMode: "random",
      playerCount: 4,
      pax: false,
      paxShardCopies: 3,
      vpsToWin: 10,
      undoPolicy: "everyone",
      clock: { ...DEFAULT_LOBBY_SETTINGS.clock },
      factionPool: null,
      drawTwo: true,
      mapString: "random",
      speakerIndex: 1,
    };
    expect(normalizeCreatorValue(base).drawTwo).toBe(false);
    const milty = normalizeCreatorValue({
      ...base,
      lobbyType: "milty",
      factionMode: "random",
      drawTwo: true,
    });
    expect(milty.factionMode).toBe("choose");
    expect(milty.mapString).toBe("");
    expect(milty.speakerIndex).toBeNull();
    expect(milty.drawTwo).toBe(false);
  });

  it("clamps the speaker and derives map modes", () => {
    expect(clampSpeakerIndex(3, 2)).toBeNull();
    expect(clampSpeakerIndex(1, 4)).toBe(1);
    expect(mapModeOf("")).toBe("default");
    expect(mapModeOf("random")).toBe("random");
    expect(mapModeOf("23 49")).toBe("custom");
    expect(mapStringForMode("custom", "random")).toBe("");
    expect(mapStringForMode("custom", "23")).toBe("23");
    expect(playerCountForLobbyType("milty", 3)).toBe(6);
    expect(playerCountForLobbyType("random", 3)).toBe(3);
  });

  it("summarises the settings for the lobby (Random vs Milty lines)", () => {
    const base = {
      ...DEFAULT_LOBBY_SETTINGS,
      lobbyType: "random" as const,
      factionMode: "choose" as const,
      playerCount: 4,
      pax: true,
      paxShardCopies: 2,
      factionPoolCount: 9,
      mapString: "random",
      speakerIndex: 1,
    };
    const lines = settingsSummaryLines(base);
    expect(lines).toContainEqual({ label: "Points", value: "10 VP" });
    expect(lines).toContainEqual({ label: "Expansions", value: "PAX 1.0 · Shard ×2" });
    expect(lines).toContainEqual({ label: "Map", value: "Random map" });
    expect(lines).toContainEqual({ label: "First speaker", value: "Player 2" });

    const milty = settingsSummaryLines({
      ...base,
      lobbyType: "milty",
      factionMode: "random",
      playerCount: 6,
      mapString: "",
      speakerIndex: null,
    });
    expect(milty).toContainEqual({ label: "Lobby type", value: "Milty" });
    // Milty has no faction mode: even a stale "random" input must not be
    // labelled "Random factions" (T-0533 attempt 2).
    expect(milty).toContainEqual({ label: "Factions", value: "Milty draft" });
    expect(milty.map((l) => l.label)).not.toContain("Map");
    expect(milty.map((l) => l.label)).not.toContain("Faction pool");
  });
});
