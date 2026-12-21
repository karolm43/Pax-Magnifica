/**
 * Interface sound recipes — every UI sound is synthesized in WebAudio from these numbers
 * (no sample files). Reference levels are relative to `click` (0 dB reference; its layers
 * combine to about 0.5 peak): hover about 7 dB under click, cancel/close about 1 dB over,
 * confirm about 3 dB over, events 3-8 dB over.
 * All sounds are short, soft-attack, sine/triangle bodies through a gentle low-pass.
 */
import type { UiSound } from "./uiSounds";

export type UiOscLayer = {
  wave: OscillatorType;
  /** Start frequency in Hz. */
  freq: number;
  /** Frequency reached at the end of the layer (pitch glide), Hz. */
  glideTo?: number;
  /** Soft ramp-in, seconds. */
  attack: number;
  /** Ramp-out to silence, seconds. */
  decay: number;
  /** Peak gain relative to the recipe master (click layers combine to about 0.5). */
  gain: number;
  /** Delay from recipe start, seconds. */
  delay?: number;
};

export type UiNoiseLayer = {
  attack: number;
  decay: number;
  gain: number;
  delay?: number;
  /** Low-pass applied to the noise layer, Hz. */
  lowpass?: number;
};

export type UiSynthRecipe = {
  /** Total length in seconds; sources are clamped to it. */
  duration: number;
  /** Low-pass applied to the whole recipe (brightness ceiling), Hz. */
  lowpass?: number;
  layers: UiOscLayer[];
  noise?: UiNoiseLayer;
};

export type UiSoundEntry = {
  name: UiSound;
  /** When this sound plays. */
  label: string;
  recipe: UiSynthRecipe;
};

type UiSoundDef = { label: string; recipe: UiSynthRecipe };

/**
 * Typed as `Record<UiSound, ...>`: the compiler fails if a sound is missing or an unknown
 * name is added, and an object key can hold exactly one entry per sound.
 */
const SOUNDS: Record<UiSound, UiSoundDef> = {
  hover: {
    label: "Pointer enters a button, tab, chip or hand card",
    recipe: {
      duration: 0.06,
      lowpass: 1800,
      layers: [{ wave: "sine", freq: 900, glideTo: 760, attack: 0.004, decay: 0.05, gain: 0.22 }],
    },
  },
  click: {
    label: "Click on a button, link or menu item",
    recipe: {
      duration: 0.08,
      lowpass: 2200,
      layers: [
        { wave: "sine", freq: 620, glideTo: 500, attack: 0.004, decay: 0.06, gain: 0.42 },
        { wave: "triangle", freq: 310, attack: 0.004, decay: 0.055, gain: 0.12 },
      ],
    },
  },
  select: {
    label: "Pick a tab, option or dropdown value",
    recipe: {
      duration: 0.075,
      lowpass: 2000,
      layers: [{ wave: "triangle", freq: 480, glideTo: 440, attack: 0.004, decay: 0.06, gain: 0.48 }],
    },
  },
  tick: {
    label: "Toggle a switch, checkbox or radio",
    recipe: {
      duration: 0.05,
      lowpass: 2400,
      layers: [{ wave: "sine", freq: 840, glideTo: 800, attack: 0.003, decay: 0.04, gain: 0.32 }],
    },
  },
  open: {
    label: "A window or overlay opens",
    recipe: {
      duration: 0.16,
      lowpass: 2000,
      layers: [
        { wave: "sine", freq: 440, attack: 0.006, decay: 0.085, gain: 0.32 },
        { wave: "sine", freq: 660, attack: 0.006, decay: 0.085, gain: 0.32, delay: 0.05 },
      ],
    },
  },
  close: {
    label: "A window closes or Cancel / Close / Back is clicked",
    recipe: {
      duration: 0.2,
      lowpass: 1800,
      layers: [
        { wave: "sine", freq: 580, attack: 0.005, decay: 0.085, gain: 0.44 },
        { wave: "sine", freq: 390, attack: 0.005, decay: 0.12, gain: 0.4, delay: 0.055 },
      ],
    },
  },
  confirm: {
    label: "A decision is confirmed or a primary action succeeds",
    recipe: {
      duration: 0.2,
      lowpass: 2400,
      layers: [
        { wave: "sine", freq: 520, attack: 0.005, decay: 0.08, gain: 0.5 },
        { wave: "sine", freq: 780, attack: 0.005, decay: 0.11, gain: 0.5, delay: 0.06 },
      ],
    },
  },
  activate: {
    label: "A tactical action is activated",
    recipe: {
      duration: 0.3,
      lowpass: 2200,
      layers: [
        { wave: "triangle", freq: 392, attack: 0.008, decay: 0.16, gain: 0.5 },
        { wave: "sine", freq: 588, attack: 0.008, decay: 0.18, gain: 0.38, delay: 0.06 },
      ],
    },
  },
  draw: {
    label: "A card, objective or exploration tile is drawn",
    recipe: {
      duration: 0.16,
      lowpass: 2000,
      layers: [{ wave: "triangle", freq: 320, glideTo: 500, attack: 0.012, decay: 0.12, gain: 0.38 }],
      noise: { attack: 0.015, decay: 0.11, gain: 0.14, lowpass: 1400 },
    },
  },
  drop: {
    label: "A hand card is dropped on its target",
    recipe: {
      duration: 0.15,
      lowpass: 1200,
      layers: [{ wave: "sine", freq: 240, glideTo: 180, attack: 0.004, decay: 0.11, gain: 0.48 }],
      noise: { attack: 0.004, decay: 0.06, gain: 0.12, lowpass: 900 },
    },
  },
  tech: {
    label: "A technology is researched",
    recipe: {
      duration: 0.5,
      lowpass: 2600,
      layers: [
        { wave: "sine", freq: 523, attack: 0.008, decay: 0.16, gain: 0.4 },
        { wave: "sine", freq: 659, attack: 0.008, decay: 0.16, gain: 0.36, delay: 0.08 },
        { wave: "sine", freq: 784, attack: 0.01, decay: 0.28, gain: 0.34, delay: 0.16 },
      ],
    },
  },
  relic: {
    label: "A relic is revealed",
    recipe: {
      duration: 0.65,
      lowpass: 3000,
      layers: [
        { wave: "sine", freq: 587, attack: 0.01, decay: 0.28, gain: 0.4 },
        { wave: "triangle", freq: 880, attack: 0.01, decay: 0.32, gain: 0.3, delay: 0.07 },
        { wave: "sine", freq: 1175, attack: 0.01, decay: 0.4, gain: 0.24, delay: 0.14 },
      ],
    },
  },
  error: {
    label: "An action failed (server error)",
    recipe: {
      duration: 0.3,
      lowpass: 500,
      layers: [
        { wave: "triangle", freq: 150, attack: 0.006, decay: 0.1, gain: 0.5 },
        { wave: "triangle", freq: 140, attack: 0.006, decay: 0.13, gain: 0.46, delay: 0.13 },
      ],
    },
  },
  transition: {
    label: "A phase, agenda step or speaker changes",
    recipe: {
      duration: 0.45,
      lowpass: 1400,
      layers: [
        { wave: "triangle", freq: 196, attack: 0.03, decay: 0.28, gain: 0.42 },
        { wave: "sine", freq: 294, attack: 0.03, decay: 0.28, gain: 0.32, delay: 0.1 },
      ],
    },
  },
  turn: {
    label: "Your turn starts",
    recipe: {
      duration: 0.6,
      lowpass: 2400,
      layers: [
        { wave: "sine", freq: 523, attack: 0.01, decay: 0.36, gain: 0.48 },
        { wave: "sine", freq: 784, attack: 0.01, decay: 0.4, gain: 0.4, delay: 0.12 },
      ],
    },
  },
  notify: {
    label: "An offer or prompt needs your attention",
    recipe: {
      duration: 0.5,
      lowpass: 2600,
      layers: [
        { wave: "sine", freq: 659, attack: 0.008, decay: 0.2, gain: 0.48 },
        { wave: "sine", freq: 880, attack: 0.008, decay: 0.32, gain: 0.42, delay: 0.1 },
      ],
    },
  },
};

/** Runtime catalog: one entry per `UiSound`, with its label and recipe. */
export const UI_SOUNDS: readonly UiSoundEntry[] = (Object.keys(SOUNDS) as UiSound[]).map((name) => ({
  name,
  ...SOUNDS[name],
}));

export function uiRecipe(name: UiSound): UiSynthRecipe {
  return SOUNDS[name].recipe;
}
