import { afterEach, describe, expect, it, vi } from "vitest";

const ctxHolder = vi.hoisted(() => ({ ctx: null as unknown }));

vi.mock("@/shared/audio/audioEngine", () => ({
  sharedAudioContext: () => ctxHolder.ctx,
}));

class FakeParam {
  value = 0;
}

class FakeNode {
  connect = vi.fn((dest: unknown) => dest);
}

class FakeSource extends FakeNode {
  buffer: { tag?: string; duration: number } | null = null;
  playbackRate = new FakeParam();
  start = vi.fn();
}

class FakeGain extends FakeNode {
  gain = new FakeParam();
}

function bytes(text: string): ArrayBuffer {
  const encoded = new TextEncoder().encode(text);
  return encoded.buffer.slice(encoded.byteOffset, encoded.byteOffset + encoded.byteLength);
}

function makeFakeContext() {
  const sources: FakeSource[] = [];
  const gains: FakeGain[] = [];
  const ctx = {
    currentTime: 0,
    sampleRate: 48000,
    destination: new FakeNode(),
    createBufferSource: () => {
      const source = new FakeSource();
      sources.push(source);
      return source;
    },
    createGain: () => {
      const gain = new FakeGain();
      gains.push(gain);
      return gain;
    },
    decodeAudioData: vi.fn((buf: ArrayBuffer) =>
      Promise.resolve({
        tag: new TextDecoder().decode(buf),
        duration: 1,
        numberOfChannels: 1,
        getChannelData: () => new Float32Array(4),
      }),
    ),
    createBuffer: (_channels: number, length: number, sampleRate: number) => ({
      duration: length / sampleRate,
      numberOfChannels: 1,
      sampleRate,
      getChannelData: () => new Float32Array(length),
    }),
  };
  return { ctx, sources, gains };
}

type FakeFetch = (url: string) => Promise<{ ok: boolean; json: () => Promise<unknown>; arrayBuffer: () => Promise<ArrayBuffer> }>;

const okResponse = (text: string) => ({
  ok: true,
  json: () => Promise.resolve({}),
  arrayBuffer: () => Promise.resolve(bytes(text)),
});

const STANDARD_CANDIDATES: Record<string, string[]> = {
  "set-c1": ["laser-1.ogg", "laser-2.ogg"],
  "set-c2": ["laser-1.ogg"],
  "set-c3": ["laser-1.ogg"],
  "kenney-ui-audio": ["laser-9.ogg"],
};

function makeFetch(opts: { candidates?: Record<string, string[]>; manifestDelayMs?: number; manifestOk?: boolean } = {}): FakeFetch {
  const candidates = opts.candidates ?? STANDARD_CANDIDATES;
  return (url: string) => {
    if (url.includes("/bot/audio/manifest")) {
      const response = {
        ok: opts.manifestOk ?? true,
        json: () =>
          Promise.resolve({
            voices: {},
            transmissions: [],
            music: {},
            ui: [],
            ui_candidates: candidates,
          }),
        arrayBuffer: () => Promise.resolve(bytes("manifest")),
      };
      const delay = opts.manifestDelayMs ?? 0;
      return delay > 0
        ? new Promise((resolve) => setTimeout(() => resolve(response), delay))
        : Promise.resolve(response);
    }
    if (url.includes("/bot/battle/sounds")) {
      return Promise.resolve({
        ok: true,
        json: () =>
          Promise.resolve({
            sounds: ["laser"],
            files: ["battle/laser-1.ogg"],
          }),
        arrayBuffer: () => Promise.resolve(bytes("index")),
      });
    }
    if (url.includes("ui_candidates/set-c3/")) {
      return Promise.resolve({
        ok: false,
        json: () => Promise.resolve({}),
        arrayBuffer: () => Promise.resolve(bytes("missing")),
      });
    }
    const tag = url.includes("ui_candidates/set-c1/laser-1")
      ? "cand-c1-1"
      : url.includes("ui_candidates/set-c1/laser-2")
        ? "cand-c1-2"
        : url.includes("ui_candidates/set-c2/")
          ? "cand-c2-1"
          : url.includes("battle/laser")
            ? "shipped-1"
            : "other";
    return Promise.resolve(okResponse(tag));
  };
}

const flush = async () => {
  for (let i = 0; i < 5; i++) await new Promise((resolve) => setTimeout(resolve, 0));
};

async function loadBattle(
  opts: { preload?: boolean; candidates?: Record<string, string[]>; manifestDelayMs?: number; manifestOk?: boolean } = {},
) {
  vi.resetModules();
  localStorage.clear();
  const fake = makeFakeContext();
  ctxHolder.ctx = fake.ctx;
  vi.stubGlobal("fetch", vi.fn(makeFetch(opts)));
  const bs = await import("./battleSound");
  const sets = await import("@/shared/audio/soundSets");
  const settings = await import("@/shared/audio/audioSettings");
  if (opts.preload ?? true) bs.preloadBattleSounds();
  await flush();
  return { bs, sets, settings, fake };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("groupCandidateFiles", () => {
  it("keeps only set packs, grouped by battle sound name", async () => {
    const { bs } = await loadBattle();
    const grouped = bs.groupCandidateFiles({
      "set-c1": ["laser-1.ogg", "laser-2.ogg", "mechStep-1.ogg"],
      "kenney-ui-audio": ["laser-9.ogg"],
      "set-c2": [],
    });
    expect(grouped.get("set-c1")?.get("laser")).toEqual(["laser-1.ogg", "laser-2.ogg"]);
    expect(grouped.get("set-c1")?.get("mechStep")).toEqual(["mechStep-1.ogg"]);
    expect(grouped.has("kenney-ui-audio")).toBe(false);
    expect(grouped.has("set-c2")).toBe(false);
    expect(bs.groupCandidateFiles(undefined).size).toBe(0);
  });

  it("pickVariant never returns the same variant twice in a row", async () => {
    const { bs } = await loadBattle();
    let previous = -1;
    for (let i = 0; i < 12; i++) {
      const next = bs.pickVariant("laser-repeat-check", 3, () => 0.99);
      expect(next).not.toBe(previous);
      previous = next;
    }
  });
});

describe("playBattleSound with a DEV sound set", () => {
  it("plays set candidates live, without repeating a variant, and honours keeps", async () => {
    const { bs, sets, fake } = await loadBattle();
    sets.setSoundSet("c1");
    bs.playBattleSound("laser");
    await flush();
    expect(fake.sources.at(-1)?.buffer?.tag).toMatch(/^cand-c1-\d$/);

    const firstTag = fake.sources.at(-1)?.buffer?.tag;
    bs.playBattleSound("laser");
    await flush();
    expect(fake.sources.at(-1)?.buffer?.tag).toMatch(/^cand-c1-\d$/);
    expect(fake.sources.at(-1)?.buffer?.tag).not.toBe(firstTag);

    // Live switch: no reload needed.
    sets.setSoundSet("c2");
    bs.playBattleSound("laser");
    await flush();
    expect(fake.sources.at(-1)?.buffer?.tag).toBe("cand-c2-1");

    // Per-role keep wins over the active set.
    sets.setSoundSetKeep("battle", "laser", "c1");
    bs.playBattleSound("laser");
    await flush();
    expect(fake.sources.at(-1)?.buffer?.tag).toMatch(/^cand-c1-\d$/);

    // Back to current: the shipped sample plays.
    sets.setSoundSetKeep("battle", "laser", "current");
    sets.setSoundSet("current");
    bs.playBattleSound("laser");
    await flush();
    expect(fake.sources.at(-1)?.buffer?.tag).toBe("shipped-1");
  });

  it("a set file that fails to load falls back to the shipped sample", async () => {
    const { bs, sets, fake } = await loadBattle();
    sets.setSoundSet("c3"); // its laser fetch answers not-ok
    bs.playBattleSound("laser");
    await flush();
    expect(fake.sources.at(-1)?.buffer?.tag).toBe("shipped-1");
  });

  it("a role missing from the set falls back to the current sound", async () => {
    const { bs, sets, fake } = await loadBattle();
    sets.setSoundSet("c1");
    // No shipped sample and no synth for infantryDeath: silence, no crash,
    // and crucially no candidate source is started.
    bs.playBattleSound("infantryDeath");
    await flush();
    expect(fake.sources).toHaveLength(0);
    void sets;
  });

  it("battle mute and the effects volume still apply to set sounds", async () => {
    const { bs, sets, settings, fake } = await loadBattle();
    sets.setSoundSet("c1");
    bs.setBattleMuted(true);
    bs.playBattleSound("laser");
    await flush();
    expect(fake.sources).toHaveLength(0);

    bs.setBattleMuted(false);
    settings.useAudioSettings.getState().set({ muted: true });
    bs.playBattleSound("laser");
    await flush();
    expect(fake.sources.at(-1)?.buffer?.tag).toMatch(/^cand-c1-\d$/);
    // The output gain node for that play is silenced by the muted setting.
    expect(fake.gains.at(-1)?.gain.value).toBe(0);
    settings.useAudioSettings.getState().set({ muted: false });
  });

  it("in the game, a click before the candidate list loads falls back to the current sound at once", async () => {
    // Samples preload fast; the candidate manifest is still in flight (250 ms,
    // comfortably longer than the module imports in loadBattle).
    const { bs, sets, fake } = await loadBattle({ manifestDelayMs: 250 });
    sets.setSoundSet("c1");
    bs.playBattleSound("laser");
    await flush();
    expect(fake.sources).toHaveLength(1);
    expect(fake.sources[0]?.buffer?.tag).toBe("shipped-1"); // current sound, immediately
    await new Promise((resolve) => setTimeout(resolve, 320));
    expect(fake.sources).toHaveLength(1); // no late candidate playback either
  });

  it("preview (playBattleSetSound) without preload waits for the list and plays once", async () => {
    const { bs, fake } = await loadBattle({ preload: false, manifestDelayMs: 20 });
    expect(bs.playBattleSetSound("laser", "c1")).toBe(true);
    await vi.waitFor(() => expect(fake.sources).toHaveLength(1));
    expect(fake.sources[0]?.buffer?.tag).toMatch(/^cand-c1-\d$/);
    await flush();
    expect(fake.sources).toHaveLength(1);
  });

  it("two quick previews while waiting give one playback, of the latest choice", async () => {
    const { bs, fake } = await loadBattle({ preload: false, manifestDelayMs: 25 });
    bs.playBattleSetSound("laser", "c1");
    bs.playBattleSetSound("laser", "c2");
    await vi.waitFor(() => expect(fake.sources).toHaveLength(1));
    expect(fake.sources[0]?.buffer?.tag).toBe("cand-c2-1");
    await flush();
    expect(fake.sources).toHaveLength(1);
  });

  it("preview re-checks mute after the wait", async () => {
    const { bs, fake } = await loadBattle({ preload: false, manifestDelayMs: 25 });
    bs.playBattleSetSound("laser", "c1");
    bs.setBattleMuted(true);
    await new Promise((resolve) => setTimeout(resolve, 45));
    expect(fake.sources).toHaveLength(0);
  });

  it("preview with a failed manifest falls back to the current sound once", async () => {
    const { bs, fake } = await loadBattle({
      preload: false,
      manifestDelayMs: 20,
      manifestOk: false,
    });
    expect(bs.playBattleSetSound("laser", "c1")).toBe(true);
    await vi.waitFor(() => expect(fake.sources).toHaveLength(1));
    expect(fake.sources[0]?.buffer?.tag).toBe("shipped-1");
    await flush();
    expect(fake.sources).toHaveLength(1);
  });

  it("forceCurrent bypasses the active set (dev page Current button)", async () => {
    const { bs, sets, fake } = await loadBattle();
    sets.setSoundSet("c1");
    bs.playBattleSound("laser", { forceCurrent: true });
    await flush();
    expect(fake.sources.at(-1)?.buffer?.tag).toBe("shipped-1");
    expect(bs.playBattleSetSound("laser", "c2")).toBe(true);
    await flush();
    expect(fake.sources.at(-1)?.buffer?.tag).toBe("cand-c2-1");
  });
});
