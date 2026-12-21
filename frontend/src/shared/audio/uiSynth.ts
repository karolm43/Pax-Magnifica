/**
 * Plays a `UiSynthRecipe` as a short WebAudio node graph into the `"ui"` channel.
 * `renderRecipe` builds and schedules the graph against a given context (testable with a fake);
 * `playRecipe` is the public entry used by `playUi` and the `/dev/sounds` page.
 */
import { channelInput, sharedAudioContext } from "./audioEngine";
import type { UiSynthRecipe } from "./uiSynthRecipes";

export type RenderOptions = {
  gain?: number;
  /** Pitch multiplier (micro variation); frequencies scale, duration does not. */
  rate?: number;
};

export type RecipeHandle = {
  /** Context time at which the recipe ends (start + recipe duration). */
  endTime: number;
  sources: AudioScheduledSourceNode[];
};

function envelope(
  ctx: BaseAudioContext,
  start: number,
  attack: number,
  decay: number,
  peak: number,
): GainNode {
  const gain = ctx.createGain();
  const a = Math.max(attack, 0.001);
  const d = Math.max(decay, 0.001);
  gain.gain.setValueAtTime(0, start);
  gain.gain.linearRampToValueAtTime(peak, start + a);
  gain.gain.linearRampToValueAtTime(0, start + a + d);
  return gain;
}

/** 1 s is longer than any noise layer in the recipes; one buffer is shared per context. */
const noiseBuffers = new WeakMap<BaseAudioContext, AudioBuffer>();

function noiseBuffer(ctx: BaseAudioContext): AudioBuffer {
  let buffer = noiseBuffers.get(ctx);
  if (!buffer) {
    const sampleRate = ctx.sampleRate || 44100;
    const length = Math.max(1, Math.ceil(sampleRate));
    buffer = ctx.createBuffer(1, length, sampleRate);
    const data = buffer.getChannelData(0);
    // Deterministic LCG so tests and repeated playback are identical.
    let seed = 0x9e3779b9;
    for (let i = 0; i < length; i++) {
      seed = (seed * 1664525 + 1013904223) >>> 0;
      data[i] = (seed / 0xffffffff) * 2 - 1;
    }
    noiseBuffers.set(ctx, buffer);
  }
  return buffer;
}

/** Build, schedule and start the recipe graph. Connects to `destination` (default: context output). */
export function renderRecipe(
  ctx: BaseAudioContext,
  recipe: UiSynthRecipe,
  destination: AudioNode = ctx.destination,
  opts: RenderOptions = {},
): RecipeHandle {
  const start = ctx.currentTime;
  const rate = opts.rate ?? 1;
  const end = start + recipe.duration;

  const master = ctx.createGain();
  master.gain.value = opts.gain ?? 1;
  master.connect(destination);

  let bus: AudioNode = master;
  if (recipe.lowpass) {
    const filter = ctx.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.value = recipe.lowpass;
    filter.Q.value = 0.7;
    filter.connect(master);
    bus = filter;
  }

  const sources: AudioScheduledSourceNode[] = [];
  let lastSource: AudioScheduledSourceNode | null = null;
  let lastStop = -Infinity;

  for (const layer of recipe.layers) {
    const t = start + (layer.delay ?? 0);
    const stop = Math.min(end, t + layer.attack + layer.decay);
    if (stop <= t) continue;
    const osc = ctx.createOscillator();
    osc.type = layer.wave;
    osc.frequency.setValueAtTime(Math.max(1, layer.freq * rate), t);
    if (layer.glideTo) {
      osc.frequency.exponentialRampToValueAtTime(Math.max(1, layer.glideTo * rate), stop);
    }
    const env = envelope(ctx, t, layer.attack, layer.decay, layer.gain);
    osc.connect(env).connect(bus);
    osc.start(t);
    osc.stop(stop);
    sources.push(osc);
    if (stop >= lastStop) {
      lastStop = stop;
      lastSource = osc;
    }
  }

  const n = recipe.noise;
  if (n) {
    const t = start + (n.delay ?? 0);
    const stop = Math.min(end, t + n.attack + n.decay);
    if (stop > t) {
      const src = ctx.createBufferSource();
      src.buffer = noiseBuffer(ctx);
      let node: AudioNode = src;
      if (n.lowpass) {
        const filter = ctx.createBiquadFilter();
        filter.type = "lowpass";
        filter.frequency.value = n.lowpass * rate;
        filter.Q.value = 0.7;
        src.connect(filter);
        node = filter;
      }
      const env = envelope(ctx, t, n.attack, n.decay, n.gain);
      node.connect(env).connect(bus);
      src.start(t);
      src.stop(stop);
      sources.push(src);
      if (stop >= lastStop) {
        lastStop = stop;
        lastSource = src;
      }
    }
  }

  if (lastSource) {
    // Disconnect the graph once the last source finishes so played recipes do not leak nodes.
    lastSource.onended = () => master.disconnect();
  } else {
    master.disconnect();
  }

  return { endTime: end, sources };
}

/**
 * Play a recipe into the `"ui"` channel. Respects volume, mute and the browser unlock like
 * `playFile`; returns false when audio is locked, muted or WebAudio is unavailable.
 */
export function playRecipe(recipe: UiSynthRecipe, gain = 1, rate = 1): boolean {
  const ctx = sharedAudioContext();
  if (!ctx) return false;
  const input = channelInput("ui");
  if (!input) return false;
  renderRecipe(ctx, recipe, input, { gain, rate });
  return true;
}
