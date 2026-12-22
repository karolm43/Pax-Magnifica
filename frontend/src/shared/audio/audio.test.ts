import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Activity, ActivityAction, ActivityEntry } from "@/api/useBoardEditor";
import { buildPlaylists, findMenuTheme, musicMoodOf, tracksFor } from "./music";
import {
  installUiSounds,
  playUi,
  preloadUiSounds,
  soundForClick,
  soundForHover,
  type UiSound,
} from "./uiSounds";
import { playFile } from "./audioEngine";
import { uiCandidateUrl } from "./audioManifest";
import { clearUiAudition, setUiAudition } from "./uiSoundFiles";
import { setSoundSet, setSoundSetKeep } from "./soundSets";
import { renderRecipe, playRecipe } from "./uiSynth";
import { UI_SOUNDS, uiRecipe, type UiSynthRecipe } from "./uiSynthRecipes";
import { battleLines, cuesForEntry, type CueContext } from "./voiceCues";
import { buildVoiceBank, voiceCategory } from "./voices";

vi.mock("./uiSynth", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./uiSynth")>();
  return { ...actual, playRecipe: vi.fn(actual.playRecipe) };
});

vi.mock("./audioEngine", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./audioEngine")>();
  return { ...actual, playFile: vi.fn(() => Promise.resolve(true)) };
});

vi.mock("./audioManifest", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./audioManifest")>();
  return {
    ...actual,
    audioManifest: vi.fn(() =>
      Promise.resolve({
        voices: {},
        transmissions: [],
        music: {},
        ui: ["click.ogg", "click-1.ogg"],
        ui_candidates: {
          "set-c1": ["click-1.ogg", "click-2.ogg"],
          "set-c2": ["click-1.ogg"],
        },
      }),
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
    expect(cuesForEntry(agenda, ctx())).toEqual([{ kind: "ui", name: "transition" }, { kind: "transmission" }]);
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
  it("przycisk = click, zakładka = select, przełącznik = tick, data-sound nadpisuje", () => {
    document.body.innerHTML = `
      <button id="b"><span id="inner">x</span></button>
      <div role="tab" id="t">tab</div>
      <div role="switch" id="s"></div>
      <button id="dis" disabled>x</button>
      <div data-sound="none"><button id="quiet">x</button></div>
      <button id="drop" data-sound="drop">x</button>
      <p id="plain">text</p>`;
    const el = (id: string) => document.getElementById(id);
    expect(soundForClick(el("inner"))).toBe("click");
    expect(soundForClick(el("t"))).toBe("select");
    expect(soundForClick(el("s"))).toBe("tick");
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
    expect(soundForClick(el("confirm"))).toBe("click");
    // A plain letter "x" is not an x-mark glyph.
    expect(soundForClick(el("letter"))).toBe("click");
    // "no" needs a word boundary; a "×3" unit badge is not a close glyph label.
    expect(soundForClick(el("notes"))).toBe("click");
    expect(soundForClick(el("north"))).toBe("click");
    expect(soundForClick(el("units"))).toBe("click");
  });
});

describe("UI synth recipes", () => {
  it("has exactly one labelled recipe for every UiSound", () => {
    const expected: UiSound[] = [
      "hover",
      "click",
      "select",
      "open",
      "close",
      "confirm",
      "activate",
      "draw",
      "tech",
      "relic",
      "error",
      "drop",
      "transition",
      "turn",
      "notify",
      "tick",
    ];
    const names = UI_SOUNDS.map((s) => s.name);
    expect([...names].sort()).toEqual([...expected].sort());
    expect(new Set(names).size).toBe(names.length);
    for (const entry of UI_SOUNDS) {
      expect(entry.label.trim().length).toBeGreaterThan(0);
      expect(entry.recipe.layers.length).toBeGreaterThan(0);
      expect(entry.recipe.duration).toBeGreaterThan(0);
      for (const layer of entry.recipe.layers) {
        expect((layer.delay ?? 0) + layer.attack + layer.decay).toBeLessThanOrEqual(
          entry.recipe.duration + 1e-9,
        );
      }
      expect(uiRecipe(entry.name)).toBe(entry.recipe);
    }
  });

  it("hover sits below click in level; close/confirm rise above it", () => {
    const peak = (r: UiSynthRecipe) => Math.max(...r.layers.map((l) => l.gain));
    expect(peak(uiRecipe("hover"))).toBeLessThan(peak(uiRecipe("click")));
    expect(peak(uiRecipe("close"))).toBeGreaterThanOrEqual(peak(uiRecipe("confirm")) * 0.8);
    expect(peak(uiRecipe("confirm"))).toBeGreaterThan(peak(uiRecipe("click")));
  });
});

describe("playUi", () => {
  const playFileMock = vi.mocked(playFile);
  const play = vi.mocked(playRecipe);
  const flush = async () => {
    for (let i = 0; i < 3; i++) await Promise.resolve();
  };

  beforeEach(async () => {
    localStorage.clear();
    playFileMock.mockClear();
    playFileMock.mockResolvedValue(true);
    play.mockClear();
    await preloadUiSounds();
  });

  let restoreStubs: (() => void) | null = null;

  afterEach(() => {
    clearUiAudition();
    restoreStubs?.();
    restoreStubs = null;
  });

  // Monotonic across this describe (lastPlayed persists in the module) and
  // kept well below 1000 so the hover-install tests' own small clocks still pass the gap.
  // +70 per call clears the 60 ms click gap; hover calls are minutes apart in call count.
  let clock = 100;
  function stubClock(random: number) {
    const now = vi.spyOn(performance, "now").mockImplementation(() => (clock += 70));
    const rand = vi.spyOn(Math, "random").mockReturnValue(random);
    restoreStubs = () => {
      now.mockRestore();
      rand.mockRestore();
    };
  }

  it("real uiCandidateUrl encodes each path segment", () => {
    expect(uiCandidateUrl("a b/c#1.ogg")).toBe("/static/extra/sfx/ui_candidates/a%20b/c%231.ogg");
  });

  it("plays the shipped click.ogg file (no synth) when the manifest has it", async () => {
    stubClock(0);
    playUi("click");
    expect(playFileMock).toHaveBeenCalledWith("/static/extra/sfx/ui/click.ogg", "ui", {
      gain: 1,
      rate: 0.97,
    });
    await flush();
    expect(play).not.toHaveBeenCalled();
  });

  it("picks between variants at random (both URLs reachable)", async () => {
    stubClock(0.99);
    playUi("click");
    expect(playFileMock).toHaveBeenCalledWith(
      "/static/extra/sfx/ui/click-1.ogg",
      "ui",
      expect.objectContaining({ gain: 1 }),
    );
    await flush();
    expect(play).not.toHaveBeenCalled();
  });

  it("falls back to the synth recipe when no file ships for the role", () => {
    stubClock(0.5);
    playUi("turn");
    expect(playFileMock).not.toHaveBeenCalled();
    expect(play).toHaveBeenCalledWith(uiRecipe("turn"), 1, 1);
  });

  it("DEV audition for hover plays the candidate at the role's levelled gain", async () => {
    stubClock(0.5);
    setUiAudition("hover", ["kenney-ui-audio/hover1.ogg"]);
    playUi("hover");
    expect(playFileMock).toHaveBeenCalledTimes(1);
    const [url, channel, opts] = playFileMock.mock.calls[0];
    expect(url).toBe("/static/extra/sfx/ui_candidates/kenney-ui-audio/hover1.ogg");
    expect(channel).toBe("ui");
    expect(opts?.gain).toBeCloseTo(10 ** (-7 / 20), 12);
    expect(opts?.rate).toBeCloseTo(1, 12);
    await flush();
    expect(play).not.toHaveBeenCalled();
  });

  it("audition cleared -> the shipped file plays again", async () => {
    stubClock(0);
    setUiAudition("click", ["kenney-ui-audio/click1.ogg"]);
    playUi("click");
    expect(playFileMock).toHaveBeenLastCalledWith(
      "/static/extra/sfx/ui_candidates/kenney-ui-audio/click1.ogg",
      "ui",
      expect.objectContaining({ gain: 1 }),
    );
    clearUiAudition();
    playUi("click");
    expect(playFileMock).toHaveBeenLastCalledWith(
      "/static/extra/sfx/ui/click.ogg",
      "ui",
      expect.objectContaining({ gain: 1 }),
    );
    await flush();
    expect(play).not.toHaveBeenCalled();
  });

  it("shipped file fails to play (playFile -> false) -> synth recipe", async () => {
    stubClock(0);
    playFileMock.mockResolvedValueOnce(false);
    playUi("click");
    // Any shipped variant may be picked (no identical variant twice in a row).
    expect(playFileMock.mock.calls[0]?.[1]).toBe("ui");
    expect(playFileMock.mock.calls[0]?.[0]).toMatch(/\/static\/extra\/sfx\/ui\/click(-\d+)?\.ogg$/);
    await flush();
    expect(play).toHaveBeenCalledWith(uiRecipe("click"), 1, 0.97);
  });

  it("audition file fails to play (playFile -> false) -> next stage (synth for hover)", async () => {
    stubClock(0.5);
    playFileMock.mockResolvedValueOnce(false);
    setUiAudition("hover", ["kenney-ui-audio/hover1.ogg"]);
    playUi("hover");
    expect(playFileMock).toHaveBeenCalledTimes(1);
    expect(playFileMock.mock.calls[0][0]).toBe(
      "/static/extra/sfx/ui_candidates/kenney-ui-audio/hover1.ogg",
    );
    await flush();
    expect(play).toHaveBeenCalledWith(uiRecipe("hover"), 1, expect.any(Number));
  });

  it("active sound set plays its file live, with no reload on switch", async () => {
    stubClock(0);
    setSoundSet("c1");
    playUi("click");
    expect(playFileMock.mock.calls.at(-1)?.[0]).toMatch(/ui_candidates\/set-c1\/click-\d\.ogg$/);
    expect(playFileMock.mock.calls.at(-1)?.[1]).toBe("ui");
    playUi("click");
    const second = playFileMock.mock.calls.at(-1)?.[0];
    expect(second).toMatch(/ui_candidates\/set-c1\/click-\d\.ogg$/);

    // Switching sets takes effect on the very next play.
    setSoundSet("c2");
    playUi("click");
    expect(playFileMock.mock.calls.at(-1)?.[0]).toBe(
      "/static/extra/sfx/ui_candidates/set-c2/click-1.ogg",
    );
    await flush();
    expect(play).not.toHaveBeenCalled();
  });

  it("sound set never repeats the identical variant twice in a row", async () => {
    stubClock(0.99);
    setSoundSet("c1");
    playUi("click");
    const first = playFileMock.mock.calls.at(-1)?.[0];
    playUi("click");
    const second = playFileMock.mock.calls.at(-1)?.[0];
    expect(first).toMatch(/set-c1\/click-\d\.ogg$/);
    expect(second).toMatch(/set-c1\/click-\d\.ogg$/);
    expect(second).not.toBe(first);
    await flush();
  });

  it("a role missing from the set falls back to the current sound", async () => {
    stubClock(0.5);
    setSoundSet("c1");
    playUi("turn");
    expect(playFileMock).not.toHaveBeenCalled();
    expect(play).toHaveBeenCalledWith(uiRecipe("turn"), 1, 1);
    await flush();
  });

  it("per-role keep wins over the active set", async () => {
    stubClock(0);
    setSoundSet("c1");
    setSoundSetKeep("ui", "click", "c2");
    playUi("click");
    expect(playFileMock.mock.calls.at(-1)?.[0]).toBe(
      "/static/extra/sfx/ui_candidates/set-c2/click-1.ogg",
    );
    await flush();
  });

  it("a set file that fails to play falls back to the shipped sound", async () => {
    stubClock(0.5);
    setSoundSet("c2");
    playFileMock.mockResolvedValueOnce(false);
    playUi("click");
    await flush();
    const urls = playFileMock.mock.calls.map((call) => call[0]);
    expect(urls[0]).toBe("/static/extra/sfx/ui_candidates/set-c2/click-1.ogg");
    expect(urls.at(-1)).toMatch(/\/static\/extra\/sfx\/ui\/click(-\d+)?\.ogg$/);
    expect(play).not.toHaveBeenCalled();
  });
});

describe("hover sounds", () => {
  function pointerOver(el: Element, pointerType = "mouse") {
    const event = new Event("pointerover", { bubbles: true });
    Object.defineProperty(event, "pointerType", { value: pointerType });
    el.dispatchEvent(event);
  }

  it("soundForHover picks clickables, skips disabled and data-sound=none", () => {
    document.body.innerHTML = `
      <button id="b"><span id="inner">x</span></button>
      <div role="tab" id="t">tab</div>
      <button id="dis" disabled>x</button>
      <button id="ariaDis" aria-disabled="true">x</button>
      <div data-sound="none"><button id="quiet">x</button></div>
      <p id="plain">text</p>`;
    const el = (id: string) => document.getElementById(id);
    expect(soundForHover(el("inner"))).toBe(el("b"));
    expect(soundForHover(el("t"))).toBe(el("t"));
    expect(soundForHover(el("dis"))).toBeNull();
    expect(soundForHover(el("ariaDis"))).toBeNull();
    expect(soundForHover(el("quiet"))).toBeNull();
    expect(soundForHover(el("plain"))).toBeNull();
  });

  it("installUiSounds plays hover once per clickable entry, not again while moving inside", () => {
    document.body.innerHTML = `
      <button id="a"><span id="inner">A</span></button>
      <button id="b">B</button>`;
    let clock = 1000;
    const now = vi.spyOn(performance, "now").mockImplementation(() => clock);
    const play = vi.mocked(playRecipe);
    play.mockClear();
    const off = installUiSounds();
    try {
      const a = document.getElementById("a")!;
      const inner = document.getElementById("inner")!;
      const b = document.getElementById("b")!;

      pointerOver(a);
      expect(play).toHaveBeenCalledTimes(1);
      expect(play).toHaveBeenLastCalledWith(uiRecipe("hover"), 1, expect.any(Number));

      // Moving inside the same clickable (and past the hover min-gap) must not re-fire.
      clock += 500;
      pointerOver(inner);
      expect(play).toHaveBeenCalledTimes(1);

      // Entering a different clickable fires again.
      clock += 500;
      pointerOver(b);
      expect(play).toHaveBeenCalledTimes(2);

      // Re-entering the first clickable fires again.
      clock += 500;
      pointerOver(a);
      expect(play).toHaveBeenCalledTimes(3);
    } finally {
      off();
      now.mockRestore();
    }
  });

  it("ignores touch and pen pointers, disabled elements, data-sound=none and plain elements", () => {
    document.body.innerHTML = `
      <button id="b">B</button>
      <button id="dis" disabled>D</button>
      <div data-sound="none"><button id="quiet">Q</button></div>
      <p id="plain">text</p>`;
    const play = vi.mocked(playRecipe);
    play.mockClear();
    const clock = vi.spyOn(performance, "now").mockReturnValue(5000);
    const off = installUiSounds();
    try {
      pointerOver(document.getElementById("b")!, "touch");
      pointerOver(document.getElementById("b")!, "pen");
      pointerOver(document.getElementById("dis")!, "mouse");
      pointerOver(document.getElementById("quiet")!, "mouse");
      pointerOver(document.getElementById("plain")!, "mouse");
      expect(play).not.toHaveBeenCalled();
    } finally {
      off();
      clock.mockRestore();
    }
  });

  it("StrictMode remount (install, cleanup, install) still plays exactly once", () => {
    document.body.innerHTML = `<button id="b">B</button>`;
    const play = vi.mocked(playRecipe);
    play.mockClear();
    const clock = vi.spyOn(performance, "now").mockReturnValue(7000);
    const first = installUiSounds();
    first();
    const second = installUiSounds();
    try {
      pointerOver(document.getElementById("b")!, "mouse");
      expect(play).toHaveBeenCalledTimes(1);
    } finally {
      second();
      clock.mockRestore();
    }
  });

  it("cleanup removes the pointerover listener", () => {
    document.body.innerHTML = `<button id="b">B</button>`;
    const play = vi.mocked(playRecipe);
    play.mockClear();
    const clock = vi.spyOn(performance, "now").mockReturnValue(6000);
    const off = installUiSounds();
    try {
      off();
      pointerOver(document.getElementById("b")!, "mouse");
      expect(play).not.toHaveBeenCalled();
    } finally {
      clock.mockRestore();
    }
  });
});

describe("renderRecipe", () => {
  class FakeParam {
    value = 0;
    setValueAtTime = vi.fn();
    linearRampToValueAtTime = vi.fn();
    exponentialRampToValueAtTime = vi.fn();
  }
  class FakeNode {
    connect = vi.fn((dest: unknown) => dest);
    disconnect = vi.fn();
    onended: (() => void) | null = null;
  }
  class FakeOsc extends FakeNode {
    type = "sine";
    frequency = new FakeParam();
    start = vi.fn();
    stop = vi.fn();
  }
  class FakeFilter extends FakeNode {
    type = "lowpass";
    frequency = new FakeParam();
    Q = new FakeParam();
  }
  class FakeGain extends FakeNode {
    gain = new FakeParam();
  }
  class FakeSource extends FakeNode {
    buffer: unknown = null;
    start = vi.fn();
    stop = vi.fn();
  }

  function fakeContext(currentTime = 0) {
    const oscillators: FakeOsc[] = [];
    const sources: FakeSource[] = [];
    const gains: FakeGain[] = [];
    const ctx = {
      currentTime,
      sampleRate: 48000,
      destination: new FakeNode(),
      createGain: () => {
        const gain = new FakeGain();
        gains.push(gain);
        return gain;
      },
      createOscillator: () => {
        const osc = new FakeOsc();
        oscillators.push(osc);
        return osc;
      },
      createBiquadFilter: () => new FakeFilter(),
      createBufferSource: () => {
        const src = new FakeSource();
        sources.push(src);
        return src;
      },
      createBuffer: (_channels: number, length: number, sampleRate: number) => ({
        length,
        sampleRate,
        getChannelData: () => new Float32Array(length),
      }),
    };
    return { ctx: ctx as unknown as BaseAudioContext, oscillators, sources, gains };
  }

  it("builds the expected oscillator count and ends within each recipe length", () => {
    const startAt = 1;
    for (const entry of UI_SOUNDS) {
      const { ctx, oscillators, sources } = fakeContext(startAt);
      const handle = renderRecipe(ctx, entry.recipe);
      expect(oscillators.length).toBe(entry.recipe.layers.length);
      expect(handle.endTime).toBeCloseTo(startAt + entry.recipe.duration, 5);
      for (const osc of oscillators) {
        expect(osc.start).toHaveBeenCalledTimes(1);
        expect(osc.stop).toHaveBeenCalledTimes(1);
        const stopAt = osc.stop.mock.calls[0]?.[0] as number;
        expect(stopAt).toBeLessThanOrEqual(startAt + entry.recipe.duration + 1e-9);
      }
      for (const src of sources) {
        const stopAt = src.stop.mock.calls[0]?.[0] as number;
        expect(stopAt).toBeLessThanOrEqual(startAt + entry.recipe.duration + 1e-9);
      }
    }
  });

  it("confirm has two rising notes; a recipe with noise adds one buffer source", () => {
    const confirm = fakeContext();
    renderRecipe(confirm.ctx, uiRecipe("confirm"));
    expect(confirm.oscillators.length).toBe(2);
    expect(confirm.sources.length).toBe(0);

    const drop = fakeContext();
    renderRecipe(drop.ctx, uiRecipe("drop"));
    expect(drop.sources.length).toBe(1);
  });

  it("disconnects the master gain when the last source ends, including empty recipes", () => {
    const confirm = fakeContext();
    renderRecipe(confirm.ctx, uiRecipe("confirm"));
    const master = confirm.gains[0];
    expect(master.disconnect).not.toHaveBeenCalled();
    const last = confirm.oscillators.at(-1)!;
    expect(last.onended).toBeTypeOf("function");
    last.onended?.();
    expect(master.disconnect).toHaveBeenCalledTimes(1);

    const empty = fakeContext();
    const emptyHandle = renderRecipe(empty.ctx, { duration: 0.05, layers: [] });
    expect(emptyHandle.sources).toHaveLength(0);
    expect(empty.gains[0].disconnect).toHaveBeenCalledTimes(1);
  });
});
