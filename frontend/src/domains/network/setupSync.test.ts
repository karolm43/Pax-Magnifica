/*
 * Lobby na żywo (RULES.md 44.5a): kto może edytować który slot kreatora.
 */
import { describe, expect, it } from "vitest";
import {
  GUEST_FIELDS,
  canEditSlot,
  draftPax,
  lobbySettingsPatch,
  lobbySettingsWire,
  miltySettingsFromDraft,
  miltySettingsWire,
  settingsFromDraft,
  type LobbyDraft,
} from "./setupSync";
import { useSetupStore } from "@/domains/setup/useSetupStore";
import { MILTY_DEFAULTS } from "@/domains/setup/creator/miltySettings";
import {
  DEFAULT_LOBBY_SETTINGS,
  type LobbySettings,
} from "@/domains/setup/room/lobbySettings";

const base = {
  owners: [],
  ownerNames: [],
  links: [],
  lobbyName: "",
  hostName: "",
  listed: true,
  pax: false,
  paxShardCopies: 3,
};

const currentSettings: LobbySettings = {
  ...DEFAULT_LOBBY_SETTINGS,
  vpsToWin: 12,
  speakerIndex: 1,
  undoPolicy: "host",
  clock: { preset: "custom", customMinutes: 90, customIncrementSeconds: 45 },
  factionPool: ["sol"],
  drawTwo: true,
};

describe("lobbySettingsWire", () => {
  it("carries every host setting in wire shape (defaults)", () => {
    expect(lobbySettingsWire(DEFAULT_LOBBY_SETTINGS)).toEqual({
      vpsToWin: 10,
      speakerIndex: null,
      undoPolicy: "everyone",
      clockPreset: "off",
      chessClock: null,
      factionPool: null,
      drawTwo: false,
    });
  });

  it("resolves presets and custom clocks to chessClock values", () => {
    expect(
      lobbySettingsWire({ ...DEFAULT_LOBBY_SETTINGS, clock: { ...DEFAULT_LOBBY_SETTINGS.clock, preset: "blitz" } })
        .chessClock,
    ).toEqual({ total_minutes: 60, increment_seconds: 30 });
    expect(lobbySettingsWire(currentSettings).chessClock).toEqual({
      total_minutes: 90,
      increment_seconds: 45,
    });
    expect(lobbySettingsWire(undefined)).toEqual(lobbySettingsWire(DEFAULT_LOBBY_SETTINGS));
  });
});

describe("lobbySettingsPatch", () => {
  it("is empty when nothing changed (including undefined inputs)", () => {
    expect(lobbySettingsPatch(currentSettings, { ...currentSettings })).toEqual({});
    expect(lobbySettingsPatch(undefined, undefined)).toEqual({});
  });

  it("emits only the changed host fields, clock as preset + resolved values", () => {
    const changed: LobbySettings = {
      ...currentSettings,
      vpsToWin: 14,
      speakerIndex: null,
      undoPolicy: "off",
      clock: { preset: "relaxed", customMinutes: 90, customIncrementSeconds: 45 },
      factionPool: null,
      drawTwo: false,
    };
    expect(lobbySettingsPatch(currentSettings, changed)).toEqual({
      vpsToWin: 14,
      speakerIndex: null,
      undoPolicy: "off",
      clockPreset: "relaxed",
      chessClock: { total_minutes: 240, increment_seconds: 120 },
      factionPool: null,
      drawTwo: false,
    });
  });

  it("undo/VP-only changes do not touch the other fields", () => {
    expect(
      lobbySettingsPatch(currentSettings, { ...currentSettings, undoPolicy: "everyone" }),
    ).toEqual({ undoPolicy: "everyone" });
  });
});

describe("settingsFromDraft", () => {
  it("maps a full draft onto the settings", () => {
    const draft: LobbyDraft = {
      slots: [],
      owners: [],
      ownerNames: [],
      mapString: "",
      step: 0,
      version: 1,
      vpsToWin: 14,
      speakerIndex: 0,
      undoPolicy: "off",
      clockPreset: "standard",
      chessClock: { total_minutes: 120, increment_seconds: 60 },
      factionPool: ["sol", "hacan"],
      drawTwo: false,
    };
    expect(settingsFromDraft(draft, currentSettings)).toEqual({
      vpsToWin: 14,
      speakerIndex: 0,
      undoPolicy: "off",
      clock: { preset: "standard", customMinutes: 120, customIncrementSeconds: 60 },
      factionPool: ["sol", "hacan"],
      drawTwo: false,
    });
  });

  it("explicit speakerIndex null (random) overrides a stale fixed speaker", () => {
    const draft = { speakerIndex: null } as unknown as LobbyDraft;
    expect(settingsFromDraft(draft, currentSettings).speakerIndex).toBeNull();
  });

  it("absent and invalid fields keep the current values", () => {
    const draft = {
      vpsToWin: 11,
      undoPolicy: "nobody",
      clockPreset: "turbo",
    } as unknown as LobbyDraft;
    expect(settingsFromDraft(draft, currentSettings)).toEqual(currentSettings);
  });

  it("factionPool present-null clears the pool; absent keeps it", () => {
    const cleared = { factionPool: null } as unknown as LobbyDraft;
    expect(settingsFromDraft(cleared, currentSettings).factionPool).toBeNull();
    const absent = {} as unknown as LobbyDraft;
    expect(settingsFromDraft(absent, currentSettings).factionPool).toEqual(["sol"]);
  });

  it("a chessClock without a preset key infers the preset (custom when unmatched)", () => {
    const blitz = {
      chessClock: { total_minutes: 60, increment_seconds: 30 },
    } as unknown as LobbyDraft;
    expect(settingsFromDraft(blitz, currentSettings).clock.preset).toBe("blitz");
    const custom = {
      chessClock: { total_minutes: 33, increment_seconds: 7 },
    } as unknown as LobbyDraft;
    expect(settingsFromDraft(custom, currentSettings).clock).toEqual({
      preset: "custom",
      customMinutes: 33,
      customIncrementSeconds: 7,
    });
  });

  it("log aliases (vps / speaker) are accepted too", () => {
    const draft = { vps: 14, speaker: 2 } as unknown as LobbyDraft;
    const next = settingsFromDraft(draft, currentSettings);
    expect(next.vpsToWin).toBe(14);
    expect(next.speakerIndex).toBe(2);
  });
});

describe("miltySettings (T-0535)", () => {
  const custom = {
    sliceCount: 8,
    factionCount: 10,
    bans: true,
    sliceSettings: { ...MILTY_DEFAULTS.sliceSettings, useTiers: false },
  };

  it("the wire carries the stored miltySettings shape for the first PUT", () => {
    expect(miltySettingsWire(custom)).toEqual({ miltySettings: custom });
    expect(miltySettingsWire(undefined)).toEqual({ miltySettings: MILTY_DEFAULTS });
  });

  it("a draft with miltySettings reads them back (normalised)", () => {
    const draft = { miltySettings: custom } as unknown as LobbyDraft;
    expect(miltySettingsFromDraft(draft, MILTY_DEFAULTS).miltySettings).toEqual(custom);
  });

  it("an old lobby without miltySettings keeps the current defaults", () => {
    const draft = {} as unknown as LobbyDraft;
    expect(miltySettingsFromDraft(draft, MILTY_DEFAULTS).miltySettings).toEqual(MILTY_DEFAULTS);
    const partial = { miltySettings: { sliceCount: 9 } } as unknown as LobbyDraft;
    expect(miltySettingsFromDraft(partial, MILTY_DEFAULTS).miltySettings).toEqual({
      ...MILTY_DEFAULTS,
      sliceCount: 9,
    });
  });
});

describe("GUEST_FIELDS (T-0595/T-0624)", () => {
  it("matches the backend guest fields and carries no legacy startingTech", () => {
    expect([...GUEST_FIELDS].sort()).toEqual(["color", "factionId", "name", "seat"]);
    expect(GUEST_FIELDS.has("startingTech")).toBe(false);
  });
});

describe("canEditSlot", () => {
  it("tryb lokalny i host: każdy slot", () => {
    expect(canEditSlot({ ...base, active: false, isGuest: false, mySlot: null }, 3)).toBe(true);
    expect(canEditSlot({ ...base, active: true, isGuest: false, mySlot: 0 }, 3)).toBe(true);
  });

  it("gość: tylko swój slot", () => {
    const guest = { ...base, active: true, isGuest: true, mySlot: 2 };
    expect(canEditSlot(guest, 2)).toBe(true);
    expect(canEditSlot(guest, 0)).toBe(false);
  });
});

describe("draftPax (T-0743)", () => {
  it("a draft without a pax field keeps the local choice instead of forcing off", () => {
    useSetupStore.setState({ pax: true, paxShardCopies: 2 });
    try {
      // Older drafts/servers have no `pax` key: the player's "on" stays on.
      expect(draftPax({} as unknown as LobbyDraft)).toEqual({ pax: true, paxShardCopies: 2 });
      expect(draftPax({ pax: true } as LobbyDraft).pax).toBe(true);
      // An explicit server value still wins (host authority reaches guests).
      expect(draftPax({ pax: false } as LobbyDraft).pax).toBe(false);
    } finally {
      useSetupStore.setState({ pax: false, paxShardCopies: 3 });
    }
  });
});
