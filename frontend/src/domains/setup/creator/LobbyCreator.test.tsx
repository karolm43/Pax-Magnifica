/*
 * The lobby creator (R44.5c, T-0533): lobby type switch (Milty fixes players at
 * six and shows only the placeholder), Random faction mode, map modes, and edit
 * mode disabling the fixed fields with the reason while points stay editable.
 * Pure model helpers (summary lines, speaker clamp) are covered here too.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useSettingsStore } from "@/state/appStore";
import { PAX_VERSION_LABEL } from "@/entities/data/officialSources";
import type { FactionInfo } from "@/api/useNewGame";
import { useSetupStore } from "../useSetupStore";
import { DEFAULT_LOBBY_SETTINGS } from "../room/lobbySettings";
import { LobbyCreator } from "./LobbyCreator";
import {
  MILTY_DEFAULTS,
  type MiltyGenerateRequest,
  type MiltyProposal,
} from "./miltySettings";
import {
  clampSpeakerIndex,
  mapModeOf,
  mapStringForMode,
  normalizeCreatorValue,
  playerCountForLobbyType,
  settingsSummaryLines,
  type CreatorValue,
} from "./creatorModel";

// Thirty entries (ids beyond the first two are filler): the Milty faction
// count defaults to 9 with a pool maximum of the available factions, so a
// two-faction fixture would fail native form validation on the default.
const FACTIONS = [
  { id: "sol", name: "The Federation of Sol" },
  { id: "hacan", name: "The Emirates of Hacan" },
  ...Array.from({ length: 28 }, (_, i) => ({
    id: `filler${i + 3}`,
    name: `Filler Faction ${i + 3}`,
  })),
] as unknown as readonly FactionInfo[];

function renderCreator(
  opts: {
    mode?: "create" | "edit";
    onSubmit?: (value: CreatorValue) => void;
    onGenerateMilty?: (request: MiltyGenerateRequest) => Promise<MiltyProposal>;
    onAcceptMilty?: (value: CreatorValue, proposal: MiltyProposal) => Promise<void>;
    onPrepareMilty?: (value: CreatorValue) => Promise<void>;
    onDiscardMiltyPreview?: () => Promise<void> | void;
  } = {},
) {
  const onSubmit = opts.onSubmit ?? vi.fn();
  render(
    <LobbyCreator
      mode={opts.mode ?? "create"}
      factions={FACTIONS}
      onSubmit={onSubmit}
      onCancel={() => undefined}
      onGenerateMilty={opts.onGenerateMilty}
      onAcceptMilty={opts.onAcceptMilty}
      onPrepareMilty={opts.onPrepareMilty}
      onDiscardMiltyPreview={opts.onDiscardMiltyPreview}
    />,
  );
  return onSubmit;
}

const PROPOSAL: MiltyProposal = {
  slices: [
    {
      tiles: ["101", "102", "103", "104", "105"],
      value: 11,
      breakdown: [{ label: "optimal", amount: 11 }],
      optimal: { resources: 5, influence: 4, flex: 2 },
      features: {
        alpha: 0,
        beta: 0,
        otherWormholes: [],
        legendary: [],
        techSpecialties: [],
        anomalies: [],
      },
    },
  ],
  factions: ["sol"],
  maxSliceCount: 11,
  seed: 1,
};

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
  it("switching to Milty fixes the players at six and shows the Milty block", async () => {
    renderCreator();
    const user = userEvent.setup();

    await user.click(screen.getByRole("radio", { name: "Milty" }));
    expect(screen.getByRole("radio", { name: "6" })).toBeChecked();
    expect(screen.getByRole("radio", { name: "4" })).toBeDisabled();
    expect(screen.getByText("Milty seats six players.")).toBeTruthy();
    // The hint is wired to its radiogroup (attempt 3).
    const playersGroup = screen.getByRole("radiogroup", { name: "Number of players" });
    const describedBy = playersGroup.getAttribute("aria-describedby");
    expect(describedBy).toBeTruthy();
    expect(document.getElementById(describedBy ?? "")?.textContent).toContain(
      "Milty seats six players.",
    );
    expect(screen.getByRole("region", { name: "Milty draft settings" })).toBeTruthy();
    expect(screen.queryByRole("radiogroup", { name: "Faction mode" })).toBeNull();
    expect(screen.queryByRole("radiogroup", { name: "Map source" })).toBeNull();
  });

  it("Milty defaults are 9 factions / 7 slices, bans off, and the submit reads Generate draft", async () => {
    const onGenerateMilty = vi.fn((_request: MiltyGenerateRequest) => Promise.resolve(PROPOSAL));
    const onAcceptMilty = vi.fn(
      (_value: CreatorValue, _proposal: MiltyProposal) => Promise.resolve(),
    );
    renderCreator({ onGenerateMilty, onAcceptMilty });
    const user = userEvent.setup();

    await user.click(screen.getByRole("radio", { name: "Milty" }));
    expect(screen.getByRole("spinbutton", { name: "Faction count" })).toHaveValue(9);
    expect(screen.getByRole("spinbutton", { name: "Slice count" })).toHaveValue(7);
    await user.click(screen.getByRole("button", { name: "Increase Slice count" }));
    expect(screen.getByRole("spinbutton", { name: "Slice count" })).toHaveValue(8);
    await user.click(screen.getByRole("button", { name: "Decrease Slice count" }));
    expect(screen.getByRole("spinbutton", { name: "Slice count" })).toHaveValue(7);
    expect(screen.getByRole("switch", { name: "Faction bans" })).not.toBeChecked();
    expect(screen.getByRole("button", { name: "Milty slice settings" })).toBeTruthy();
    expect(screen.getByRole("button", { name: /factions · Choose/ })).toBeTruthy();

    await user.click(screen.getByRole("button", { name: "Generate draft" }));
    expect(onGenerateMilty).toHaveBeenCalledTimes(1);
    expect(onGenerateMilty.mock.calls[0][0]).toMatchObject({
      sliceCount: 7,
      factionCount: 9,
      bans: false,
      reroll: "all",
      sliceSettings: { useTiers: true, valueMin: 9, valueMax: 13 },
    });
    // The host preview replaces the creator; accepting hands over the proposal.
    expect(await screen.findByRole("button", { name: "Accept and open lobby" })).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Accept and open lobby" }));
    expect(onAcceptMilty).toHaveBeenCalledTimes(1);
    expect(onAcceptMilty.mock.calls[0]?.[0].miltySettings).toMatchObject({
      sliceCount: 7,
      factionCount: 9,
      bans: false,
    });
    expect(onAcceptMilty.mock.calls[0][1]).toBe(PROPOSAL);
  });

  it("prepares the new Milty lobby (open + PUT) BEFORE the first generate (T-0599)", async () => {
    const order: string[] = [];
    const onPrepareMilty = vi.fn((_value: CreatorValue) => {
      order.push("prepare");
      return Promise.resolve();
    });
    const onGenerateMilty = vi.fn((_request: MiltyGenerateRequest) => {
      order.push("generate");
      return Promise.resolve(PROPOSAL);
    });
    renderCreator({ onPrepareMilty, onGenerateMilty, onAcceptMilty: () => Promise.resolve() });
    const user = userEvent.setup();

    await user.click(screen.getByRole("radio", { name: "Milty" }));
    await user.click(screen.getByRole("button", { name: "Generate draft" }));

    expect(order).toEqual(["prepare", "generate"]);
    expect(onPrepareMilty.mock.calls[0]?.[0]).toMatchObject({
      lobbyType: "milty",
      miltySettings: { sliceCount: 7, factionCount: 9 },
    });
    expect(await screen.findByRole("button", { name: "Accept and open lobby" })).toBeTruthy();
  });

  it("a failed prepare shows the error and never calls generate (T-0599)", async () => {
    const onPrepareMilty = vi.fn(() => Promise.reject(new Error("prepare refused")));
    const onGenerateMilty = vi.fn(() => Promise.resolve(PROPOSAL));
    renderCreator({ onPrepareMilty, onGenerateMilty, onAcceptMilty: () => Promise.resolve() });
    const user = userEvent.setup();

    await user.click(screen.getByRole("radio", { name: "Milty" }));
    await user.click(screen.getByRole("button", { name: "Generate draft" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/prepare refused/);
    expect(onGenerateMilty).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Generate draft" })).toBeTruthy();
  });

  it("Back is disabled while a generate is in flight (T-0599 attempt 2)", async () => {
    let resolveGenerate!: (proposal: MiltyProposal) => void;
    const onGenerateMilty = vi.fn(
      () => new Promise<MiltyProposal>((resolve) => { resolveGenerate = resolve; }),
    );
    const onDiscardMiltyPreview = vi.fn();
    renderCreator({
      onGenerateMilty,
      onDiscardMiltyPreview,
      onAcceptMilty: () => Promise.resolve(),
    });
    const user = userEvent.setup();

    await user.click(screen.getByRole("radio", { name: "Milty" }));
    await user.click(screen.getByRole("button", { name: "Generate draft" }));

    const back = screen.getByRole("button", { name: "Back" });
    expect(back).toBeDisabled();
    await user.click(back);
    expect(onDiscardMiltyPreview).not.toHaveBeenCalled();

    resolveGenerate(PROPOSAL);
    expect(await screen.findByRole("button", { name: "Accept and open lobby" })).toBeTruthy();
  });

  it("Back to the creator discards the prepared lobby; regenerating prepares again (T-0599)", async () => {
    const order: string[] = [];
    const onPrepareMilty = vi.fn((_value: CreatorValue) => {
      order.push("prepare");
      return Promise.resolve();
    });
    const onDiscardMiltyPreview = vi.fn(() => {
      order.push("discard");
    });
    const onGenerateMilty = vi.fn((_request: MiltyGenerateRequest) => {
      order.push("generate");
      return Promise.resolve(PROPOSAL);
    });
    renderCreator({
      onPrepareMilty,
      onDiscardMiltyPreview,
      onGenerateMilty,
      onAcceptMilty: () => Promise.resolve(),
    });
    const user = userEvent.setup();

    await user.click(screen.getByRole("radio", { name: "Milty" }));
    await user.click(screen.getByRole("button", { name: "Generate draft" }));
    await user.click(await screen.findByRole("button", { name: "Back to the creator" }));
    expect(order).toEqual(["prepare", "generate", "discard"]);
    expect(onDiscardMiltyPreview).toHaveBeenCalledTimes(1);

    // Change a setting after Back: the second prepare must carry the NEW
    // settings (its draft PUT is built from this value), not the first try's.
    const sliceCount = screen.getByRole("spinbutton", { name: "Slice count" });
    await user.click(sliceCount);
    await user.keyboard("{Control>}a{/Control}8");
    expect(sliceCount).toHaveValue(8);

    await user.click(screen.getByRole("button", { name: "Generate draft" }));
    expect(order).toEqual(["prepare", "generate", "discard", "prepare", "generate"]);
    expect(onPrepareMilty.mock.calls[1]?.[0]?.miltySettings.sliceCount).toBe(8);
    expect(onGenerateMilty.mock.calls[1]?.[0].sliceCount).toBe(8);
    expect(await screen.findByRole("button", { name: "Accept and open lobby" })).toBeTruthy();
  });

  it("a double Generate click fires the stateless generate exactly once", async () => {
    let resolveGenerate!: (proposal: MiltyProposal) => void;
    const onGenerateMilty = vi.fn(
      () => new Promise<MiltyProposal>((resolve) => { resolveGenerate = resolve; }),
    );
    renderCreator({ onGenerateMilty, onAcceptMilty: () => Promise.resolve() });
    const user = userEvent.setup();

    await user.click(screen.getByRole("radio", { name: "Milty" }));
    const generate = screen.getByRole("button", { name: "Generate draft" });
    await user.click(generate);
    await user.click(generate);
    expect(onGenerateMilty).toHaveBeenCalledTimes(1);
    resolveGenerate(PROPOSAL);
    expect(await screen.findByRole("button", { name: "Accept and open lobby" })).toBeTruthy();
  });

  it("a failed generate shows the loosen-the-limits message and changes nothing", async () => {
    const onGenerateMilty = vi.fn(() =>
      Promise.reject(new Error("No valid slices with these settings - loosen the limits.")),
    );
    const onAcceptMilty = vi.fn(() => Promise.resolve());
    const onSubmit = renderCreator({ onGenerateMilty, onAcceptMilty });
    const user = userEvent.setup();

    await user.click(screen.getByRole("radio", { name: "Milty" }));
    await user.click(screen.getByRole("button", { name: "Generate draft" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/No valid slices/);
    expect(onSubmit).not.toHaveBeenCalled();
    expect(onAcceptMilty).not.toHaveBeenCalled();
    // Still in the creator with the settings untouched.
    expect(screen.getByRole("spinbutton", { name: "Faction count" })).toHaveValue(9);
    expect(screen.getByRole("button", { name: "Generate draft" })).toBeTruthy();
  });

  it("switching PAX in the creator is remembered for the next lobby (T-0743)", async () => {
    renderCreator();
    const user = userEvent.setup();
    const pax = screen.getByRole("switch", { name: "PAX" });
    expect(pax).not.toBeChecked();
    await user.click(pax);
    expect(pax).toBeChecked();
    // One remembered choice: the menu tile and the creator share paxDefault.
    expect(useSettingsStore.getState().settings.paxDefault).toBe(true);
    useSetupStore.getState().reset();
    expect(useSetupStore.getState().pax).toBe(true);
  });

  it("toggling PAX forgets the reported slice maximum", async () => {
    const onGenerateMilty = vi.fn((_request: MiltyGenerateRequest) => Promise.resolve(PROPOSAL));
    renderCreator({ onGenerateMilty, onAcceptMilty: () => Promise.resolve() });
    const user = userEvent.setup();

    await user.click(screen.getByRole("radio", { name: "Milty" }));
    await user.click(screen.getByRole("button", { name: "Generate draft" }));
    await user.click(await screen.findByRole("button", { name: "Back to the creator" }));
    expect(screen.getByText(/Slices from 6 to 11/)).toBeTruthy();

    await user.click(screen.getByRole("switch", { name: "PAX" }));
    expect(screen.queryByText(/to 11/)).toBeNull();
    expect(screen.getByText(/up to what the tile pool allows/)).toBeTruthy();
  });

  it("toggling the tiers switch forgets the reported slice maximum", async () => {
    const onGenerateMilty = vi.fn((_request: MiltyGenerateRequest) => Promise.resolve(PROPOSAL));
    renderCreator({ onGenerateMilty, onAcceptMilty: () => Promise.resolve() });
    const user = userEvent.setup();

    await user.click(screen.getByRole("radio", { name: "Milty" }));
    await user.click(screen.getByRole("button", { name: "Generate draft" }));
    await user.click(await screen.findByRole("button", { name: "Back to the creator" }));
    expect(screen.getByText(/Slices from 6 to 11/)).toBeTruthy();

    await user.click(screen.getByRole("button", { name: "Milty slice settings" }));
    await user.click(screen.getByRole("switch", { name: "Use Milty tiers" }));
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(screen.queryByText(/to 11/)).toBeNull();
    expect(screen.getByText(/up to what the tile pool allows/)).toBeTruthy();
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

  it("after Milty and back the map plate says what the lobby gets", async () => {
    const onSubmit = renderCreator();
    const user = userEvent.setup();
    await user.click(screen.getByRole("radio", { name: "Random map" }));
    const types = within(screen.getByRole("radiogroup", { name: "Lobby type" }));
    await user.click(types.getByRole("radio", { name: "Milty" }));
    await user.click(types.getByRole("radio", { name: "Random" }));
    expect(screen.getByRole("radio", { name: "Default map" })).toBeChecked();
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

  it("custom clock: the field is empty while typing, commits on Enter or blur, and an empty field falls back (T-0924)", async () => {
    const onSubmit = renderCreator();
    const user = userEvent.setup();
    await user.click(screen.getByRole("radio", { name: "Custom" }));
    const minutes = screen.getByRole("spinbutton", {
      name: "Custom time in minutes",
    });
    expect(minutes).toHaveValue(120);

    // Emptied: stays empty while typing instead of jumping to 0.
    await user.clear(minutes);
    expect(minutes).toHaveValue(null);
    await user.type(minutes, "45");
    expect(minutes).toHaveValue(45);
    await user.keyboard("{Enter}");
    expect(minutes).toHaveValue(45);
    expect(onSubmit).not.toHaveBeenCalled(); // Enter commits the field, not the form

    // An emptied field falls back to the last committed value on blur.
    await user.clear(minutes);
    expect(minutes).toHaveValue(null);
    await user.click(screen.getByRole("heading", { name: "Time limit" }));
    expect(minutes).toHaveValue(45);

    // Out-of-range clamps to the backend range.
    await user.clear(minutes);
    await user.type(minutes, "9999");
    await user.click(screen.getByRole("heading", { name: "Time limit" }));
    expect(minutes).toHaveValue(1440);

    // The increment commits the same way.
    const increment = screen.getByRole("spinbutton", {
      name: "Custom increment in seconds",
    });
    await user.clear(increment);
    await user.type(increment, "15");
    await user.click(screen.getByRole("heading", { name: "Time limit" }));

    await user.click(screen.getByRole("button", { name: "Open lobby" }));
    expect(submitted(onSubmit).clock).toEqual({
      preset: "custom",
      customMinutes: 1440,
      customIncrementSeconds: 15,
    });
  });

  it("a custom clock value typed and then Open lobby clicked directly is submitted (T-0924)", async () => {
    const onSubmit = renderCreator();
    const user = userEvent.setup();
    await user.click(screen.getByRole("radio", { name: "Custom" }));
    const minutes = screen.getByRole("spinbutton", {
      name: "Custom time in minutes",
    });
    await user.clear(minutes);
    await user.type(minutes, "75");
    // No Enter, no other field: the click leaves the input, which commits it.
    await user.click(screen.getByRole("button", { name: "Open lobby" }));
    expect(submitted(onSubmit).clock).toEqual({
      preset: "custom",
      customMinutes: 75,
      customIncrementSeconds: 60,
    });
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
    expect(screen.getByText("Fixed once the lobby is open.")).toBeTruthy();
    expect(screen.getByRole("radio", { name: "Random factions" })).toBeDisabled();
    expect(screen.getAllByText("Fixed when the lobby opened.").length).toBeGreaterThanOrEqual(2);

    // Editable: points, undo, clock, map, speaker.
    await user.click(screen.getByRole("radio", { name: "12" }));
    expect(screen.getByRole("radio", { name: "12" })).toBeChecked();
    await user.click(screen.getByRole("button", { name: "Save settings" }));
    expect(submitted(onSubmit).vpsToWin).toBe(12);
  });

  it("the host sees PAX locked in edit mode and the remembered value stays shown (T-0743 attempt 2)", () => {
    useSettingsStore.getState().updateSettings({ paxDefault: true });
    useSetupStore.getState().reset();
    renderCreator({ mode: "edit" });
    const pax = screen.getByRole("switch", { name: "PAX" });
    // R44.5c: PAX and the Shard count are fixed once the lobby is open, host included.
    expect(pax).toBeChecked();
    expect(pax).toHaveAttribute("data-disabled");
    expect(screen.getByText("Fixed once the lobby is open.")).toBeTruthy();
    const shards = screen.getByRole("radiogroup", { name: "Shard of the Throne copies" });
    expect(within(shards).getByRole("radio", { name: "2" })).toBeDisabled();
    fireEvent.click(pax);
    expect(pax).toBeChecked();
    expect(useSettingsStore.getState().settings.paxDefault).toBe(true);
    expect(useSetupStore.getState().pax).toBe(true);
  });

  it("reopening a Milty lobby keeps every Milty setting disabled with the fixed reason", async () => {
    useSetupStore.getState().setLobbyType("milty");
    useSetupStore.getState().setMiltySettings({
      sliceCount: 8,
      factionCount: 10,
      bans: true,
      sliceSettings: { ...MILTY_DEFAULTS.sliceSettings },
    });
    renderCreator({ mode: "edit" });
    const user = userEvent.setup();

    expect(screen.getByRole("spinbutton", { name: "Faction count" })).toBeDisabled();
    expect(screen.getByRole("spinbutton", { name: "Faction count" })).toHaveValue(10);
    expect(screen.getByRole("spinbutton", { name: "Slice count" })).toBeDisabled();
    expect(screen.getByRole("spinbutton", { name: "Slice count" })).toHaveValue(8);
    expect(screen.getByRole("switch", { name: "Faction bans" })).toBeChecked();
    // The ds Switch renders a span: disabled shows as `data-disabled` (the PAX precedent).
    expect(screen.getByRole("switch", { name: "Faction bans" })).toHaveAttribute("data-disabled");
    expect(screen.getByRole("button", { name: "Milty slice settings" })).toBeDisabled();
    expect(screen.getAllByText("Fixed when the lobby opened.").length).toBeGreaterThanOrEqual(1);

    // The slice-settings window cannot be opened from the frozen block.
    await user.click(screen.getByRole("button", { name: "Save settings" }));
    expect(screen.queryByRole("dialog", { name: "Milty slice settings" })).toBeNull();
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
      miltySettings: { ...MILTY_DEFAULTS, sliceSettings: { ...MILTY_DEFAULTS.sliceSettings } },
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
    expect(lines).toContainEqual({ label: "Expansions", value: `${PAX_VERSION_LABEL} · Shard ×2` });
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
