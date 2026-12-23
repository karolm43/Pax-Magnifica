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

function makeFetch(): (url: string) => Promise<{ ok: boolean; json: () => Promise<unknown>; arrayBuffer: () => Promise<ArrayBuffer> }> {
  return (url: string) => {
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
    const tag = url.includes("battle/laser") ? "shipped-1" : "other";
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
