import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createElement } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import type { Activity, ActivityAction, ActivityEntry } from "@/api/useBoardEditor";
import { buildPlaylists, findMenuTheme, musicMoodOf, tracksFor } from "./music";
import {
  installUiSounds,
  playUi,
  preloadUiSounds,
  soundForClick,
  soundForHover,
  UI_SOUND_ROLES,
  type UiSound,
} from "./uiSounds";
import { playFile } from "./audioEngine";
import { battleLines, cuesForEntry, pickUiCue, type CueContext } from "./voiceCues";
import { Modal } from "@/ds/overlays";
import { buildVoiceBank, voiceCategory } from "./voices";
import { Switch } from "@/ds/forms";

vi.mock("./audioEngine", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./audioEngine")>();
  return { ...actual, playFile: vi.fn(() => Promise.resolve(true)) };
});

vi.mock("./audioManifest", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./audioManifest")>();
  return {
    ...actual,
    audioManifest: vi.fn(() =>
      Promise.resolve({ voices: {}, transmissions: [], music: {} }),
    ),
  };
});

function entry(over: Partial<Activity>): ActivityEntry {
  return {
    seq: 1,
    is_current: true,
    created_at: null,
    activity: {
      kind: "tactical",
      action: "update",
      actor_id: null,
      target_id: null,
      subject: null,
      detail: null,
      round: 1,
      phase: "action",
      facts: [],
      ...over,
    },
  } as ActivityEntry;
}

const factions: Record<string, string> = { p1: "mentak", p2: "sol", p3: "winnu" };
const ctx = (over: Partial<CueContext> = {}): CueContext => ({
  me: "p2",
  network: true,
  isBot: () => false,
  factionOf: (pid) => factions[pid] ?? null,
  random: () => 0.99,
  ...over,
});

describe("voiceCategory", () => {
  it("normalizuje nazwy plików z assets/voices", () => {
    expect(voiceCategory("battle-3.mp3")).toBe("battle");
    expect(voiceCategory("home-defense-2.mp3")).toBe("homedefense");
    expect(voiceCategory("defenseoutnumbered.wav")).toBe("defenseoutnumbered");
    expect(voiceCategory("OrbitalDrop4.mp3")).toBe("orbitaldrop");
    expect(voiceCategory("special11.mp3")).toBe("special");
    expect(voiceCategory("specialb.mp3")).toBe("special");
    expect(voiceCategory("specialforgery2.mp3")).toBe("specialforgery");
  });

  it("grupuje pliki frakcji po kategorii", () => {
    const bank = buildVoiceBank({ hacan: ["battle-1.mp3", "battle-2.mp3", "joke1.mp3"] });
    expect(bank.hacan.battle).toEqual(["battle-1.mp3", "battle-2.mp3"]);
    expect(bank.hacan.joke).toEqual(["joke1.mp3"]);
  });
});

describe("cuesForEntry", () => {
  it("start walki daje sygnał bitwy z atakującym, obrońcą i systemem", () => {
    const cues = cuesForEntry(
      entry({ kind: "combat", action: "combat.start", actor_id: "p1", target_id: "p2", subject: "space", detail: "203" }),
      ctx(),
    );
    expect(cues).toContainEqual({ kind: "battle", attacker: "p1", defender: "p2", position: "203" });
  });

  it("zdolność frakcji z własnym nagraniem (Pillage) daje jej kwestię", () => {
    const cues = cuesForEntry(
      entry({
        facts: [{ type: "ability_used", player_id: "p1", value: "abilities:pillage", detail: null, delta: null }],
      }),
      ctx(),
    );
    expect(cues).toContainEqual({ kind: "voice", player: "p1", category: "pillage", fallback: ["special", "battle"] });
  });

  it("Reclamation Winnu i Orbital Drop Sol rozpoznane po id komponentu", () => {
    const winnu = cuesForEntry(
      entry({ action: "component.use", actor_id: "p3", subject: "reclamation", detail: "ability" }),
      ctx(),
    );
    expect(winnu.some((c) => c.kind === "voice" && c.category === "reclamation")).toBe(true);
    const sol = cuesForEntry(
      entry({ action: "component.use", actor_id: "p2", subject: "orbital_drop", detail: "ability" }),
      ctx(),
    );
    expect(sol.some((c) => c.kind === "voice" && c.category === "orbitaldrop")).toBe(true);
  });

  it("Yin: utrata flagowca (Van Hauge) daje kwestię bomb, Devotion już nie", () => {
    const yin = ctx({ factionOf: (pid) => (pid === "p4" ? "yin" : (factions[pid] ?? null)) });
    const loss = (action: ActivityAction) =>
      entry({
        kind: "combat",
        action,
        facts: [{ type: "units", player_id: "p4", value: "flagship", detail: null, delta: -1 }],
      });
    expect(cuesForEntry(loss("combat.losses"), yin)).toContainEqual({ kind: "voice", player: "p4", category: "bomb" });
    // Podsumowanie bitwy powtarza straty — bez drugiej kwestii.
    expect(cuesForEntry(loss("combat.end"), yin).some((c) => c.kind === "voice")).toBe(false);
    const devotion = entry({
      facts: [{ type: "ability_used", player_id: "p4", value: "abilities:devotion", detail: null, delta: null }],
    });
    expect(cuesForEntry(devotion, yin).some((c) => c.kind === "voice" && c.category === "bomb")).toBe(false);
    // Flagowiec innej frakcji — cisza.
    const mentak = entry({ facts: [{ type: "units", player_id: "p1", value: "flagship", detail: null, delta: -1 }] });
    expect(cuesForEntry(mentak, ctx()).some((c) => c.kind === "voice")).toBe(false);
  });

  it("bohater frakcji daje kwestię special", () => {
    const cues = cuesForEntry(
      entry({ action: "leader.state", actor_id: "p1", subject: "mentakhero", detail: "purged" }),
      ctx(),
    );
    expect(cues).toContainEqual({ kind: "voice", player: "p1", category: "special", fallback: ["battle"] });
  });

  it("bohater Yin gra konkretne nagranie battle1", () => {
    const yin = ctx({ factionOf: (pid) => (pid === "p4" ? "yin" : (factions[pid] ?? null)) });
    const cues = cuesForEntry(
      entry({ action: "leader.state", actor_id: "p4", subject: "yinhero", detail: "unlocked" }),
      yin,
    );
    expect(cues).toContainEqual({ kind: "voice", player: "p4", category: "battle", file: "battle1", fallback: ["battle"] });
  });

  it("żart przy pasie tylko czasem", () => {
    const pass = entry({ kind: "turn", action: "turn.pass", actor_id: "p1", target_id: "p3" });
    expect(cuesForEntry(pass, ctx({ random: () => 0.1 }))).toContainEqual({ kind: "voice", player: "p1", category: "joke" });
    expect(cuesForEntry(pass, ctx({ random: () => 0.9 })).some((c) => c.kind === "voice")).toBe(false);
  });

  it("moja tura -> dźwięk tury; cudza -> nic", () => {
    const mine = entry({ kind: "turn", action: "turn.next", actor_id: "p1", target_id: "p2" });
    expect(cuesForEntry(mine, ctx())).toContainEqual({ kind: "ui", name: "turn" });
    const other = entry({ kind: "turn", action: "turn.next", actor_id: "p2", target_id: "p1" });
    expect(cuesForEntry(other, ctx()).some((c) => c.kind === "ui")).toBe(false);
  });

  it("propozycja transakcji do mnie -> transmisja; faza agendy -> przejście + transmisja", () => {
    const offer = entry({ kind: "economy", action: "transaction.opened", actor_id: "p1", target_id: "p2" });
    expect(cuesForEntry(offer, ctx())).toContainEqual({ kind: "transmission" });
    const openerIsMe = entry({ kind: "economy", action: "transaction.opened", actor_id: "p2", target_id: "p1" });
    expect(cuesForEntry(openerIsMe, ctx()).some((c) => c.kind === "transmission")).toBe(false);
    const thirdParty = entry({ kind: "economy", action: "transaction.opened", actor_id: "p1", target_id: "p3" });
    expect(cuesForEntry(thirdParty, ctx()).some((c) => c.kind === "transmission")).toBe(false);
    const agenda = entry({ kind: "turn", action: "phase.start", subject: "agenda.readyToFlip" });
    expect(cuesForEntry(agenda, ctx())).toEqual([{ kind: "ui", name: "activate" }, { kind: "transmission" }]);
  });

  it("God-Mode milczy", () => {
    expect(cuesForEntry(entry({ kind: "godmode", action: "combat.start", actor_id: "p1" }), ctx())).toEqual([]);
  });

  it("akcje taktyczne, strategia, technologia i eksploracja dają dedykowane dźwięki UI", () => {
    expect(cuesForEntry(entry({ action: "tactical.activate", actor_id: "p1", subject: "203" }), ctx())).toContainEqual({
      kind: "ui",
      name: "activate",
    });
    expect(cuesForEntry(entry({ action: "strategy.pick", actor_id: "p1", subject: "7" }), ctx())).toContainEqual({
      kind: "ui",
      name: "confirm",
    });
    expect(cuesForEntry(entry({ action: "tech.research", actor_id: "p1", subject: "gravity_drive" }), ctx())).toContainEqual({
      kind: "ui",
      name: "tech",
    });
    expect(cuesForEntry(entry({ action: "explore.draw", actor_id: "p1", subject: "mirage" }), ctx())).toContainEqual({
      kind: "ui",
      name: "draw",
    });
  });
});

describe("battleLines", () => {
  const side = (hp: number, expectedHits: number) => ({ hp, expectedHits, unitCount: hp });
  const never = () => 0.99;

  it("walka w domu obrońcy: inwazja i obrona domu", () => {
    expect(battleLines("a", "d", { defenderHome: true, random: never })).toEqual([
      { player: "a", category: "homeinvasion" },
      { player: "d", category: "homedefense" },
    ]);
  });

  it("przewaga atakującego: offense superior; miażdżąca: także outnumbered obrońcy", () => {
    expect(
      battleLines("a", "d", { defenderHome: false, attackerSide: side(8, 4), defenderSide: side(5, 2), random: never }),
    ).toEqual([{ player: "a", category: "offensesuperior" }]);
    expect(
      battleLines("a", "d", { defenderHome: false, attackerSide: side(12, 6), defenderSide: side(2, 1), random: never }),
    ).toEqual([
      { player: "a", category: "offensesuperior" },
      { player: "d", category: "defenseoutnumbered" },
    ]);
  });

  it("wyrównana walka: okrzyk atakującego", () => {
    expect(
      battleLines("a", "d", { defenderHome: false, attackerSide: side(5, 2), defenderSide: side(5, 2), random: never }),
    ).toEqual([{ player: "a", category: "battle" }]);
  });
});

describe("music", () => {
  it("groups tracks by mood folder and falls back to ambient or any track", () => {
    expect(musicMoodOf("bitwa")).toBe("battle");
    expect(musicMoodOf("Battle")).toBe("battle");
    expect(musicMoodOf("agenda")).toBe("agenda");
    expect(musicMoodOf("council")).toBe("agenda");
    expect(musicMoodOf("ambient")).toBe("ambient");

    const lists = buildPlaylists({
      "": ["a.mp3"],
      ambient: ["calm.mp3"],
      battle: ["b.mp3"],
    });
    expect(lists).toEqual({
      ambient: ["/static/music/a.mp3", "/static/music/ambient/calm.mp3"],
      battle: ["/static/music/battle/b.mp3"],
      agenda: [],
    });
    expect(tracksFor(lists, "battle")).toEqual(["/static/music/battle/b.mp3"]);
    expect(tracksFor(lists, "agenda")).toEqual([
      "/static/music/a.mp3",
      "/static/music/ambient/calm.mp3",
    ]);

    const battleOnly = buildPlaylists({ battle: ["b.mp3"] });
    expect(tracksFor(battleOnly, "ambient")).toEqual(["/static/music/battle/b.mp3"]);
  });

  it("excludes menu theme (main theme) from mood playlists", () => {
    const music = { "": ["main theme.mp3", "a.mp3"], x: ["Main_Theme.ogg"] };
    expect(buildPlaylists(music)).toEqual({
      ambient: ["/static/music/a.mp3"],
      battle: [],
      agenda: [],
    });
    expect(findMenuTheme(music)).toBe("/static/music/main%20theme.mp3");
    expect(findMenuTheme({ "": ["a.mp3"] })).toBeNull();
  });
});

describe("soundForClick", () => {
  it("first match wins: data-sound, cancel label, toggle state, tab/radio/select, main button, click", () => {
    document.body.innerHTML = `
      <button id="b"><span id="inner">x</span></button>
      <button id="main" class="button_primary">Go</button>
      <button id="gold" data-sound="confirm">Go</button>
      <div role="tab" id="t">tab</div>
      <div role="option" id="opt">opt</div>
      <div role="radio" id="rad" aria-checked="true">r</div>
      <select id="sel"><option>a</option></select>
      <div role="switch" id="swOn" aria-checked="true"></div>
      <div role="switch" id="swOff" aria-checked="false"></div>
      <input type="checkbox" id="cbOn" checked />
      <input type="checkbox" id="cbOff" />
      <input type="radio" id="rin" checked />
      <button id="dis" class="button_primary" disabled>x</button>
      <div data-sound="none"><button id="quiet">x</button></div>
      <button id="drop" data-sound="drop">x</button>
      <p id="plain">text</p>`;
    const el = (id: string) => document.getElementById(id);
    expect(soundForClick(el("inner"))).toBe("click");
    expect(soundForClick(el("main"))).toBe("confirm");
    expect(soundForClick(el("gold"))).toBe("confirm");
    expect(soundForClick(el("t"))).toBe("select");
    expect(soundForClick(el("opt"))).toBe("select");
    expect(soundForClick(el("rad"))).toBe("select");
    expect(soundForClick(el("sel"))).toBe("select");
    expect(soundForClick(el("rin"))).toBe("select");
    // A switch still carries its pre-click aria-checked in the capture phase:
    // checked -> this click turns it off; unchecked -> on.
    expect(soundForClick(el("swOn"))).toBe("toggleOff");
    expect(soundForClick(el("swOff"))).toBe("toggleOn");
    expect(soundForClick(el("cbOn"))).toBe("toggleOn");
    expect(soundForClick(el("cbOff"))).toBe("toggleOff");
    expect(soundForClick(el("dis"))).toBeNull();
    expect(soundForClick(el("quiet"))).toBeNull();
    expect(soundForClick(el("drop"))).toBe("drop");
    expect(soundForClick(el("plain"))).toBeNull();
  });

  it("Cancel / Close / Back / No / Dismiss / Not now / x-glyph labels give close", () => {
    document.body.innerHTML = `
      <button id="cancel">Cancel</button>
      <button id="close" aria-label="Close window"><span>x</span></button>
      <a id="back" href="#">Back to game</a>
      <button id="no">No</button>
      <button id="dismiss">Dismiss</button>
      <button id="notnow"><span>Not now</span></button>
      <button id="x">×</button>
      <button id="glyph" aria-label="✕"></button>
      <button id="forced" data-sound="drop">Cancel</button>
      <button id="backup">Backup</button>
      <button id="confirm">Confirm</button>
      <button id="letter">x</button>
      <button id="notes">Notes</button>
      <button id="north">North</button>
      <button id="units"><span aria-hidden="true">×3</span>Destroyer</button>`;
    const el = (id: string) => document.getElementById(id);
    expect(soundForClick(el("cancel"))).toBe("close");
    expect(soundForClick(el("close"))).toBe("close");
    expect(soundForClick(el("back"))).toBe("close");
    expect(soundForClick(el("no"))).toBe("close");
    expect(soundForClick(el("dismiss"))).toBe("close");
    expect(soundForClick(el("notnow"))).toBe("close");
    expect(soundForClick(el("x"))).toBe("close");
    expect(soundForClick(el("glyph"))).toBe("close");
    // data-sound override wins over the label rule; non-word-prefix labels stay click.
    expect(soundForClick(el("forced"))).toBe("drop");
    expect(soundForClick(el("backup"))).toBe("click");
    // A plain "Confirm" button without the primary plate is an ordinary click.
    expect(soundForClick(el("confirm"))).toBe("click");
    // A plain letter "x" is not an x-mark glyph.
    expect(soundForClick(el("letter"))).toBe("click");
    // "no" needs a word boundary; a "×3" unit badge is not a close glyph label.
    expect(soundForClick(el("notes"))).toBe("click");
    expect(soundForClick(el("north"))).toBe("click");
    expect(soundForClick(el("units"))).toBe("click");
  });
});

describe("UI sound roles", () => {
  it("exactly the 14 shipped role names", () => {
    const expected: UiSound[] = [
      "hover",
      "click",
      "select",
      "toggleOn",
      "toggleOff",
      "confirm",
      "close",
      "error",
      "draw",
      "drop",
      "activate",
      "notify",
      "turn",
      "tech",
    ];
    expect([...UI_SOUND_ROLES].sort()).toEqual([...expected].sort());
    expect(new Set(UI_SOUND_ROLES).size).toBe(UI_SOUND_ROLES.length);
  });

  it("pickUiCue: at most one interface sound per batch, the most important one", () => {
    expect(pickUiCue(["draw", "confirm"])).toBe("confirm");
    expect(pickUiCue(["draw", "activate", "tech", "turn"])).toBe("turn");
    expect(pickUiCue(["draw", "tech"])).toBe("tech");
    expect(pickUiCue(["activate", "confirm"])).toBe("activate");
    expect(pickUiCue([])).toBeNull();
    expect(pickUiCue(["hover", "notify"])).toBeNull();
  });
});

describe("playUi", () => {
  const playFileMock = vi.mocked(playFile);

  beforeEach(async () => {
    playFileMock.mockClear();
    playFileMock.mockResolvedValue(true);
    await preloadUiSounds();
  });

  // Monotonic across this describe (lastPlayed persists in the module);
  // +70 per call clears the 60 ms gap between plays.
  let clock = 100;
  let restoreStubs: (() => void) | null = null;

  afterEach(() => {
    restoreStubs?.();
    restoreStubs = null;
  });

  function stubClock(random: number) {
    const now = vi.spyOn(performance, "now").mockImplementation(() => (clock += 70));
    const rand = vi.spyOn(Math, "random").mockReturnValue(random);
    restoreStubs = () => {
      now.mockRestore();
      rand.mockRestore();
    };
  }

  it("plays the role's WAV file, rate varied by at most 2%", () => {
    stubClock(0);
    playUi("click");
    expect(playFileMock).toHaveBeenCalledWith("/static/extra/sfx/ui/click.wav", "ui", {
      rate: 0.98,
    });
    stubClock(0.5);
    playUi("select");
    const rate = playFileMock.mock.calls.at(-1)?.[2]?.rate ?? -1;
    expect(rate).toBeGreaterThanOrEqual(0.98);
    expect(rate).toBeLessThanOrEqual(1.02);
  });

  it("every role plays its own file", () => {
    stubClock(0.5);
    for (const role of UI_SOUND_ROLES) {
      playUi(role);
      expect(playFileMock.mock.calls.at(-1)?.[0]).toBe(`/static/extra/sfx/ui/${role}.wav`);
      expect(playFileMock.mock.calls.at(-1)?.[1]).toBe("ui");
    }
    expect(playFileMock).toHaveBeenCalledTimes(UI_SOUND_ROLES.length);
  });

  it("a missing/unplayable file is silent (no fallback sound, no throw)", async () => {
    stubClock(0.5);
    playFileMock.mockResolvedValue(false);
    expect(() => playUi("click")).not.toThrow();
    await Promise.resolve();
    expect(playFileMock).toHaveBeenCalledTimes(1);
  });

  it("the same sound inside the min gap is not repeated", () => {
    const now = vi.spyOn(performance, "now").mockReturnValue(5000);
    restoreStubs = () => now.mockRestore();
    playUi("turn");
    playUi("turn");
    expect(playFileMock).toHaveBeenCalledTimes(1);
  });
});

describe("hover sounds", () => {
  const playFileMock = vi.mocked(playFile);
  const hoverCalls = () =>
    playFileMock.mock.calls.filter((c) => String(c[0]).endsWith("/hover.wav")).length;

  function pointerOver(el: Element, pointerType = "mouse") {
    const event = new Event("pointerover", { bubbles: true });
    Object.defineProperty(event, "pointerType", { value: pointerType });
    el.dispatchEvent(event);
  }

  beforeEach(() => {
    playFileMock.mockClear();
    playFileMock.mockResolvedValue(true);
  });

  it("soundForHover: enabled main buttons only (data-sound=none keeps the hover tick)", () => {
    document.body.innerHTML = `
      <button id="main" class="button_primary"><span id="inner">x</span></button>
      <button id="gold" data-sound="confirm">x</button>
      <button id="silentMain" class="button_primary" data-sound="none">x</button>
      <button id="markedMain" data-main data-sound="none">x</button>
      <button id="fakeGold" class="confirm">x</button>
      <button id="plain">x</button>
      <div role="tab" id="t">tab</div>
      <button id="dis" class="button_primary" disabled>x</button>
      <button id="ariaDis" class="button_primary" aria-disabled="true">x</button>
      <p id="plainText">text</p>`;
    const el = (id: string) => document.getElementById(id);
    expect(soundForHover(el("inner"))).toBe(el("main"));
    expect(soundForHover(el("gold"))).toBe(el("gold"));
    expect(soundForHover(el("silentMain"))).toBe(el("silentMain"));
    expect(soundForHover(el("markedMain"))).toBe(el("markedMain"));
    // The word "confirm" inside a class name is not a marker.
    expect(soundForHover(el("fakeGold"))).toBeNull();
    expect(soundForHover(el("plain"))).toBeNull();
    expect(soundForHover(el("t"))).toBeNull();
    expect(soundForHover(el("dis"))).toBeNull();
    expect(soundForHover(el("ariaDis"))).toBeNull();
    expect(soundForHover(el("plainText"))).toBeNull();
  });

  it("installUiSounds plays hover once per main-button entry, silent elsewhere", () => {
    document.body.innerHTML = `
      <button id="a" class="button_primary"><span id="inner">A</span></button>
      <button id="plain">P</button>
      <button id="b" class="button_primary">B</button>`;
    let clock = 10000;
    const now = vi.spyOn(performance, "now").mockImplementation(() => clock);
    const off = installUiSounds();
    try {
      const a = document.getElementById("a")!;
      const inner = document.getElementById("inner")!;
      const plain = document.getElementById("plain")!;
      const b = document.getElementById("b")!;

      pointerOver(a);
      expect(hoverCalls()).toBe(1);

      // Moving inside the same main button (past the hover min-gap) must not re-fire.
      clock += 500;
      pointerOver(inner);
      expect(hoverCalls()).toBe(1);

      // Quiet buttons and cards are silent; leaving resets the entry.
      pointerOver(plain);
      expect(hoverCalls()).toBe(1);

      clock += 500;
      pointerOver(b);
      expect(hoverCalls()).toBe(2);

      clock += 500;
      pointerOver(a);
      expect(hoverCalls()).toBe(3);
    } finally {
      off();
      now.mockRestore();
    }
  });

  it("ignores touch and pen pointers, disabled main buttons and plain elements", () => {
    document.body.innerHTML = `
      <button id="main" class="button_primary">M</button>
      <button id="dis" class="button_primary" disabled>D</button>
      <button id="plain">P</button>
      <p id="plainText">text</p>`;
    const clock = vi.spyOn(performance, "now").mockReturnValue(5000);
    const off = installUiSounds();
    try {
      pointerOver(document.getElementById("main")!, "touch");
      pointerOver(document.getElementById("main")!, "pen");
      pointerOver(document.getElementById("dis")!, "mouse");
      pointerOver(document.getElementById("plain")!, "mouse");
      pointerOver(document.getElementById("plainText")!, "mouse");
      expect(hoverCalls()).toBe(0);
    } finally {
      off();
      clock.mockRestore();
    }
  });

  it("StrictMode remount (install, cleanup, install) still plays exactly once", () => {
    document.body.innerHTML = `<button id="main" class="button_primary">M</button>`;
    // Clocks stay monotonic across these tests: playUi's hover min-gap is module state.
    const clock = vi.spyOn(performance, "now").mockReturnValue(20000);
    const first = installUiSounds();
    first();
    const second = installUiSounds();
    try {
      pointerOver(document.getElementById("main")!, "mouse");
      expect(hoverCalls()).toBe(1);
    } finally {
      second();
      clock.mockRestore();
    }
  });

  it("cleanup removes the pointerover listener", () => {
    document.body.innerHTML = `<button id="main" class="button_primary">M</button>`;
    const clock = vi.spyOn(performance, "now").mockReturnValue(30000);
    const off = installUiSounds();
    try {
      off();
      pointerOver(document.getElementById("main")!, "mouse");
      expect(hoverCalls()).toBe(0);
    } finally {
      clock.mockRestore();
    }
  });
});

describe("toggle clicks (kit Switch and native checkbox)", () => {
  const playFileMock = vi.mocked(playFile);
  // The complete list of played files — a second sound of any kind fails here.
  const playedFiles = () => playFileMock.mock.calls.map((c) => String(c[0]));
  // A controlled clock, monotonically rebased per test (playUi's module-level
  // gaps survive between tests): no sleeps, no order dependence.
  let now = 1_000_000;
  let nowSpy: ReturnType<typeof vi.spyOn> | null = null;

  beforeEach(() => {
    playFileMock.mockClear();
    playFileMock.mockResolvedValue(true);
    now += 10_000;
    nowSpy = vi.spyOn(performance, "now").mockImplementation(() => now);
    // jsdom has no PointerEvent - the kit Switch dispatches one on click.
    window.PointerEvent ??= MouseEvent as unknown as typeof PointerEvent;
  });

  afterEach(() => {
    nowSpy?.mockRestore();
    nowSpy = null;
  });

  it("the kit Switch gives exactly one sound per click, and a fast second click plays again", () => {
    const off = installUiSounds();
    try {
      render(createElement(Switch, { label: "Effects", defaultChecked: false }));
      fireEvent.click(screen.getByRole("switch"));
      expect(playedFiles()).toEqual(["/static/extra/sfx/ui/toggleOn.wav"]);

      now += 100;
      fireEvent.click(screen.getByRole("switch"));
      expect(playedFiles()).toEqual([
        "/static/extra/sfx/ui/toggleOn.wav",
        "/static/extra/sfx/ui/toggleOff.wav",
      ]);
    } finally {
      off();
    }
  });

  it("pairing window: a second click at +39 ms is dropped as the forwarded duplicate", () => {
    const off = installUiSounds();
    try {
      render(createElement(Switch, { label: "Effects", defaultChecked: false }));
      fireEvent.click(screen.getByRole("switch"));
      now += 39;
      fireEvent.click(screen.getByRole("switch"));
      expect(playedFiles()).toEqual(["/static/extra/sfx/ui/toggleOn.wav"]);
    } finally {
      off();
    }
  });

  it("pairing window: a second click at +41 ms plays its own sound", () => {
    const off = installUiSounds();
    try {
      render(createElement(Switch, { label: "Effects", defaultChecked: false }));
      fireEvent.click(screen.getByRole("switch"));
      now += 41;
      fireEvent.click(screen.getByRole("switch"));
      expect(playedFiles()).toEqual([
        "/static/extra/sfx/ui/toggleOn.wav",
        "/static/extra/sfx/ui/toggleOff.wav",
      ]);
    } finally {
      off();
    }
  });

  it("the kit Switch's label gives exactly one sound", () => {
    const off = installUiSounds();
    try {
      render(createElement(Switch, { label: "Effects", defaultChecked: false }));
      fireEvent.click(screen.getByText("Effects"));
      expect(playedFiles()).toEqual(["/static/extra/sfx/ui/toggleOn.wav"]);
    } finally {
      off();
    }
  });

  it("a server-controlled switch (state returns later) still sounds by the pre-click state", () => {
    const off = installUiSounds();
    try {
      // Controlled and never updated by the click: a later DOM read would
      // still see "off" and misjudge the direction as toggleOff.
      render(createElement(Switch, { checked: false, onChange: () => {}, label: "Effects" }));
      fireEvent.click(screen.getByRole("switch"));
      expect(playedFiles()).toEqual(["/static/extra/sfx/ui/toggleOn.wav"]);

      now += 100;
      fireEvent.click(screen.getByRole("switch"));
      expect(playedFiles()).toEqual([
        "/static/extra/sfx/ui/toggleOn.wav",
        "/static/extra/sfx/ui/toggleOn.wav",
      ]);
    } finally {
      off();
    }
  });

  it("a native checkbox gives one sound per click (its checked is already new at capture)", () => {
    // (A click on its <label> forwards to exactly this input click in a browser;
    // that path is covered end-to-end by the kit Switch label test above.)
    document.body.innerHTML = `<label><span>On</span><input id="cb" type="checkbox" /></label>`;
    const off = installUiSounds();
    try {
      fireEvent.click(document.getElementById("cb")!);
      expect(playedFiles()).toEqual(["/static/extra/sfx/ui/toggleOn.wav"]);

      now += 100;
      fireEvent.click(document.getElementById("cb")!);
      expect(playedFiles()).toEqual([
        "/static/extra/sfx/ui/toggleOn.wav",
        "/static/extra/sfx/ui/toggleOff.wav",
      ]);
    } finally {
      off();
    }
  });
});

describe("overlays are silent", () => {
  const playFileMock = vi.mocked(playFile);

  it("opening and closing a Modal plays nothing", () => {
    playFileMock.mockClear();
    playFileMock.mockResolvedValue(true);
    const off = installUiSounds();
    try {
      const modal = (opened: boolean) =>
        createElement(Modal, { opened, onClose: () => {}, title: "T" }, createElement("span", null, "Body"));
      const view = render(modal(false));
      view.rerender(modal(true));
      view.rerender(modal(false));
      expect(playFileMock.mock.calls.map((c) => String(c[0]))).toEqual([]);
    } finally {
      off();
    }
  });
});
