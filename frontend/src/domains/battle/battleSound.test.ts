import { afterEach, describe, expect, it, vi } from "vitest";

const ctxHolder = vi.hoisted(() => ({ ctx: null as unknown }));

vi.mock("@/shared/audio/audioEngine", () => ({
  sharedAudioContext: () => ctxHolder.ctx,
}));

class FakeParam {
  value = 0;
  setValueAtTime = vi.fn();
  linearRampToValueAtTime = vi.fn();
  setTargetAtTime = vi.fn();
  cancelScheduledValues = vi.fn();
}

class FakeNode {
  connect = vi.fn((dest: unknown) => dest);
  disconnect = vi.fn();
}

class FakeSource extends FakeNode {
  buffer: { tag?: string; duration: number } | null = null;
  playbackRate = new FakeParam();
  start = vi.fn();
  stop = vi.fn();
  onended: (() => void) | null = null;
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
    state: "running",
    addEventListener: vi.fn<(name: string, call: () => void) => void>(),
    removeEventListener: vi.fn<(name: string, call: () => void) => void>(),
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
        duration: new TextDecoder().decode(buf) === "sun" ? 28.6 : 1,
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

function makeFetch(): (url: string) => Promise<{ ok: boolean; json: () => Promise<unknown>; arrayBuffer: () => Promise<ArrayBuffer> }> {
  return (url: string) => {
    if (url.includes("/bot/battle/sounds")) {
      return Promise.resolve({
        ok: true,
        json: () =>
          Promise.resolve({
            sounds: ["laser"],
            files: ["battle/laser-1.ogg", "battle/warSunArrive-1.ogg"],
          }),
        arrayBuffer: () => Promise.resolve(bytes("index")),
      });
    }
    const tag = url.includes("battle/laser") ? "shipped-1" : url.includes("warSunArrive") ? "sun" : "other";
    return Promise.resolve({
      ok: true,
      json: () => Promise.resolve({}),
      arrayBuffer: () => Promise.resolve(bytes(tag)),
    });
  };
}

const flush = async () => {
  for (let i = 0; i < 5; i++) await new Promise((resolve) => setTimeout(resolve, 0));
};

async function loadBattle() {
  vi.resetModules();
  localStorage.clear();
  const fake = makeFakeContext();
  ctxHolder.ctx = fake.ctx;
  vi.stubGlobal("fetch", vi.fn(makeFetch()));
  const bs = await import("./battleSound");
  const settings = await import("@/shared/audio/audioSettings");
  bs.preloadBattleSounds();
  await flush();
  return { bs, settings, fake };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("groupSampleFiles", () => {
  it("groups sample files by battle sound name", async () => {
    const { bs } = await loadBattle();
    const grouped = bs.groupSampleFiles({ files: ["battle/laser-1.ogg", "battle/laser-2.ogg", "battle/mechStep-1.ogg"] });
    expect(grouped.get("laser")).toEqual(["battle/laser-1.ogg", "battle/laser-2.ogg"]);
    expect(grouped.get("mechStep")).toEqual(["battle/mechStep-1.ogg"]);
    // Old `sounds` format (bare names) still maps to `<name>.mp3`.
    expect(bs.groupSampleFiles({ sounds: ["laser"] }).get("laser")).toEqual(["laser.mp3"]);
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

describe("playBattleSound", () => {
  it("plays the shipped sample for a known sound", async () => {
    const { bs, fake } = await loadBattle();
    bs.playBattleSound("laser");
    await flush();
    expect(fake.sources.at(-1)?.buffer?.tag).toBe("shipped-1");
  });

  it("a sound with no sample and no synth fallback is silent, not a crash", async () => {
    const { bs, fake } = await loadBattle();
    bs.playBattleSound("infantryDeath");
    await flush();
    expect(fake.sources).toHaveLength(0);
  });

  it("battle mute silences playback, and the muted master setting zeroes the gain", async () => {
    const { bs, settings, fake } = await loadBattle();
    bs.setBattleMuted(true);
    bs.playBattleSound("laser");
    await flush();
    expect(fake.sources).toHaveLength(0);

    bs.setBattleMuted(false);
    settings.useAudioSettings.getState().set({ muted: true });
    bs.playBattleSound("laser");
    await flush();
    expect(fake.sources).toHaveLength(1);
    expect(fake.gains.at(-1)?.gain.value).toBe(0);
    settings.useAudioSettings.getState().set({ muted: false });
  });
});

/** The user's sound: a warning up to 3.45 s, ten quiet seconds left out, the second part blended in (`SKIP`). */
describe("the arrival of a war sun", () => {
  const load = async () => {
    const loaded = await loadBattle();
    const { sources } = loaded.fake;
    /** What was started: [time, place in the file]. */
    const parts = () => sources.map((s) => (s.start.mock.calls[0] as [number, number]).map((v) => Math.round(v * 100) / 100));
    return { ...loaded, sources, parts };
  };
  const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

  it("leaves out the quiet middle: the first part fades while the second swells up", async () => {
    const { bs, fake, sources, parts } = await load();
    bs.playWarSunArrival(performance.now());
    expect(parts()).toEqual([[0, 0], [3.45, 13.45]]);
    expect(sources[0].stop.mock.calls[0][0]).toBeCloseTo(4.25, 1);
    const levels = sources.map((s) => (s.connect.mock.calls[0][0] as FakeGain).gain);
    const ramps = levels.map((g) => [g.setValueAtTime.mock.calls[0], g.linearRampToValueAtTime.mock.calls[0]].map((c) => (c as number[]).map((v) => Math.round(v * 10) / 10)));
    expect(ramps).toEqual([[[1, 3.5], [0, 4.3]], [[0, 3.5], [1, 4.3]]].map((r) => r.map(([v, t]) => [v, expect.closeTo(t, 0) as number])));
    expect(fake.gains.length).toBeGreaterThan(2);
  });

  it("joined after the warning it goes on where it stands; when it is over nothing is played", async () => {
    const { bs, parts, sources } = await load();
    bs.playWarSunArrival(performance.now() - 6000);
    expect(parts()).toEqual([[0, 16]]);
    bs.playWarSunArrival(performance.now() - 19_000);
    expect(sources).toHaveLength(1);
  });

  it("two suns of one battle are one voice; an early roll replaces it", async () => {
    const { bs, sources, parts } = await load();
    const zero = performance.now();
    bs.playWarSunArrival(zero);
    bs.playWarSunArrival(zero + 30);
    expect(sources).toHaveLength(2);
    bs.playWarSunArrival(zero - 4200);
    expect(sources).toHaveLength(3);
    expect(parts()[2][1]).toBeCloseTo(14.2, 1);
    // The first voice fades out and stops.
    for (const s of sources.slice(0, 2)) expect(s.stop.mock.lastCall![0]).toBeCloseTo(0.6, 1);
  });

  it("a closed window silences it; a mount right after that goes on with the same voice", async () => {
    const { bs, sources } = await load();
    const zero = performance.now();
    bs.playWarSunArrival(zero);
    const stops = () => sources[1].stop.mock.calls.length;
    bs.stopWarSunArrival();
    bs.playWarSunArrival(zero);
    await wait(70);
    expect(stops()).toBe(0);
    bs.stopWarSunArrival();
    await wait(70);
    expect(stops()).toBe(1);
    expect(sources).toHaveLength(2);
    // Opened again: one new voice, and it goes on where the scene stands.
    const at = (performance.now() - zero) / 1000;
    bs.playWarSunArrival(zero);
    expect(sources).toHaveLength(4);
    expect(at).toBeGreaterThan(0.1);
    expect(sources[2].start.mock.calls[0][1]).toBeCloseTo(at, 1);
  });

  it("leaves nothing behind: the nodes go when it is over, the listener when it never began", async () => {
    const { bs, fake, sources } = await load();
    bs.playWarSunArrival(performance.now());
    const level = sources[1].connect.mock.calls[0][0] as FakeGain;
    const out = level.connect.mock.calls[0][0] as FakeGain;
    sources[1].onended!();
    expect(out.disconnect).toHaveBeenCalledTimes(1);

    // The browser blocks the sound until the first click; the window is closed before that.
    fake.ctx.state = "suspended";
    bs.playWarSunArrival(performance.now() - 5000);
    const [, begin] = fake.ctx.addEventListener.mock.lastCall!;
    bs.stopWarSunArrival();
    await wait(70);
    expect(fake.ctx.removeEventListener).toHaveBeenCalledWith("statechange", begin);
    expect(sources).toHaveLength(2);
  });
});
