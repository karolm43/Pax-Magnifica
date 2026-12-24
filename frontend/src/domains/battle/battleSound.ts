/**
 * Dźwięki pola bitwy (czysta prezentacja).
 *
 * PRÓBKI: `assets/extra/sfx/battle/<zdarzenie>-<n>.ogg` (serwowane pod `/static/extra/sfx/…`;
 * spis z `GET /battle/sounds`). Kilka plików jednego zdarzenia to WARIANTY — każde odtworzenie
 * losuje inny niż poprzednio i lekko zmienia wysokość, żeby seria strzałów nie brzmiała jak
 * zacięta płyta. Pochodzenie i licencje (CC0): `assets/extra/sfx/battle/SOURCES.md`.
 * Zdarzenie bez próbki gra awaryjną syntezę WebAudio (`synth`). Wyciszenie w localStorage.
 */

import { sharedAudioContext } from "@/shared/audio/audioEngine";
import { channelVolume } from "@/shared/audio/audioSettings";

export type SoundName =
  | "fleetEnter" // flota wlatuje (narastający pomruk silników)
  | "warp" // skok / przelot floty na mapie
  | "arrive" // zatrzymanie szyku na pozycji (ciężki łoskot)
  | "arriveHeavy" // jw., gdy w szyku jest war sun / flagowiec / dreadnought
  | "dockForge" // produkcja w doku na mapie
  | "laser"
  | "plasma"
  | "flak" // Anti-Fighter Barrage
  | "impact"
  | "explosion"
  | "explosionHeavy"
  | "sustain"
  | "warSunEnter" // war sun wyłania się z wormhole
  | "warSunArrive" // the war sun arrives in the battle window: warning, swell, exit (28 s, own clock)
  | "sunfire" // strzał war suna
  | "missile" // odpalenie rakiety (syk silnika rakietowego)
  | "assaultCannon" // Assault Cannon: ładowanie działa i potężny strzał
  | "retreatHorn" // ogłoszenie odwrotu
  | "retreat" // flota odlatuje z pola bitwy
  | "diceThrow" // garść kości wpada na stół (grzechot)
  | "diceClack" // jedno stuknięcie kostki o stół
  // --- walka naziemna i inwazja ---
  | "rifle" // seria piechoty (karabin automatyczny)
  | "rifleShot" // pojedynczy strzał karabinu
  | "mechCannon" // działo mecha
  | "groundBlast" // wybuch pocisku na ziemi
  | "bulletHit" // kula trafia piechotę / ziemię
  | "armorHit" // pocisk trafia pancerz mecha (także Sustain Damage mecha)
  | "infantryDeath" // okrzyk ginącego żołnierza
  | "bodyFall" // ciało pada na ziemię
  | "mechPowerDown" // gasnące serwa i reaktor mecha
  | "mechCollapse" // kadłub mecha wali się na ziemię
  | "mechStep" // ciężki krok / przysiad mecha
  | "dropPod" // kapsuła desantowa spada z orbity
  | "podLand"; // kapsuła uderza w ziemię

/**
 * "When it plays" label per battle/map sound. Typed `Record<SoundName, string>` with
 * `satisfies`: `tsc` fails when a `SoundName` has no label or a label names an unknown sound.
 */
const BATTLE_SOUND_LABELS = {
  fleetEnter: "A fleet flies onto the map (swelling engine rumble)",
  warp: "A jump / fleet flight across the map",
  arrive: "A formation stops at its position (heavy thud)",
  arriveHeavy: "Same, when the formation has a war sun / flagship / dreadnought",
  dockForge: "Production in a dock on the map",
  laser: "Ship laser shot",
  plasma: "Plasma shot",
  flak: "Anti-Fighter Barrage",
  impact: "A hit lands",
  explosion: "A ship explodes",
  explosionHeavy: "A heavy ship explodes",
  sustain: "Sustain Damage",
  warSunEnter: "A war sun emerges from a wormhole",
  warSunArrive: "A war sun arrives in the battle window: a spoken warning, then the wormhole",
  sunfire: "A war sun fires",
  missile: "A missile launches (rocket engine hiss)",
  assaultCannon: "Assault Cannon: charging the gun, then the shot",
  retreatHorn: "Retreat is announced",
  retreat: "A fleet leaves the battle field",
  diceThrow: "A handful of dice lands on the table",
  diceClack: "One die knocks on the table",
  rifle: "Infantry automatic rifle burst",
  rifleShot: "Single rifle shot",
  mechCannon: "Mech cannon",
  groundBlast: "A shell explodes on the ground",
  bulletHit: "A bullet hits infantry / ground",
  armorHit: "A shell hits mech armor (also mech Sustain Damage)",
  infantryDeath: "A dying soldier's shout",
  bodyFall: "A body falls to the ground",
  mechPowerDown: "Mech servos and reactor fading out",
  mechCollapse: "A mech hull collapses to the ground",
  mechStep: "Heavy mech step / crouch",
  dropPod: "A drop pod falls from orbit",
  podLand: "A drop pod hits the ground",
} satisfies Record<SoundName, string>;

/** Runtime catalog: one entry per `SoundName` with its "when it plays" label (for /dev/sounds). */
export const BATTLE_SOUNDS: readonly { name: SoundName; label: string }[] = (
  Object.keys(BATTLE_SOUND_LABELS) as SoundName[]
).map((name) => ({ name, label: BATTLE_SOUND_LABELS[name] }));

export type SoundOpts = {
  /** Panorama stereo −1 (lewo) … 1 (prawo). */
  pan?: number;
  /** Cięższa wersja (niższy ton, dłuższy wybrzmiew) — duże okręty. */
  heavy?: boolean;
  /** Głośność względna 0..1. */
  gain?: number;
  /** Mnożnik szybkości odtwarzania próbki (< 1 = niżej i dłużej — głębszy dźwięk). */
  rate?: number;
  /** Próbka od tyłu (np. wybuch wsysany w zapadającą się gwiazdę). */
  reverse?: boolean;
  /** Z ``reverse``: próbka KOŃCZY się po tylu ms (szczyt zgrany z chwilą efektu). */
  endIn?: number;
};

/** Odwrócone kopie próbek (``reverse``) — liczone raz na bufor. */
const reversed = new WeakMap<AudioBuffer, AudioBuffer>();

function reversedBuffer(c: AudioContext, buffer: AudioBuffer): AudioBuffer {
  const cached = reversed.get(buffer);
  if (cached) return cached;
  const copy = c.createBuffer(buffer.numberOfChannels, buffer.length, buffer.sampleRate);
  for (let ch = 0; ch < buffer.numberOfChannels; ch += 1) {
    copy.getChannelData(ch).set(Array.from(buffer.getChannelData(ch)).reverse());
  }
  reversed.set(buffer, copy);
  return copy;
}

const SFX_BASE = "/static/extra/sfx";
const STORAGE_KEY = "battle.sound.muted";
const MASTER = 0.5;
/**
 * Próbki są znormalizowane do szczytu −1 dB — dużo ciszej niż synteza, żeby walka nie
 * zagłuszała muzyki i interfejsu (zgłoszenie: „za głośne”).
 */
const SAMPLE_GAIN = 0.42;

let muted =
  typeof localStorage !== "undefined" &&
  localStorage.getItem(STORAGE_KEY) === "1";
/** Zdarzenie -> zdekodowane warianty (pusta lista = brak próbek, gra synteza). */
const samples = new Map<string, AudioBuffer[]>();
const lastVariant = new Map<string, number>();
let loadStarted = false;
let noiseBuffer: AudioBuffer | null = null;

/**
 * Zdarzenia bez własnej syntezy: przy braku próbki grają najbliższy dźwięk syntezowany
 * (`null` = cisza — syntetyczny okrzyk czy szum serw brzmiałyby gorzej niż nic).
 */
const SYNTH_FALLBACK: Partial<Record<SoundName, SoundName | null>> = {
  warp: "fleetEnter",
  warSunArrive: "warSunEnter",
  dockForge: "arrive",
  rifle: "flak",
  rifleShot: "flak",
  mechCannon: "plasma",
  groundBlast: "explosion",
  bulletHit: "impact",
  armorHit: "impact",
  infantryDeath: null,
  bodyFall: "arrive",
  mechPowerDown: null,
  mechCollapse: "arriveHeavy",
  mechStep: "arrive",
  dropPod: "retreat",
  podLand: "arrive",
};

export function isBattleMuted(): boolean {
  return muted;
}

export function setBattleMuted(value: boolean): void {
  muted = value;
  if (voice?.out) voice.out.gain.value = voiceGain();
  try {
    localStorage.setItem(STORAGE_KEY, value ? "1" : "0");
  } catch {
    // brak localStorage — trudno, zostaje w pamięci
  }
}

function audio(): AudioContext | null {
  return sharedAudioContext();
}

function noise(c: AudioContext): AudioBuffer {
  if (!noiseBuffer) {
    noiseBuffer = c.createBuffer(1, c.sampleRate * 2, c.sampleRate);
    const data = noiseBuffer.getChannelData(0);
    for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
  }
  return noiseBuffer;
}

/** Nazwa zdarzenia z nazwy pliku: `battle/rifle-2.ogg` -> `rifle`. Eksport dla testów. */
export function soundOfFile(file: string): string {
  const base = file.split("/").pop() ?? file;
  return base.replace(/\.[^.]+$/, "").replace(/-\d+$/, "");
}

/** Grupuje pliki z `GET /battle/sounds` po zdarzeniu (stary format: same nazwy `.mp3`). */
export function groupSampleFiles(data: {
  sounds?: string[];
  files?: string[];
}): Map<string, string[]> {
  const files = data.files ?? (data.sounds ?? []).map((n) => `${n}.mp3`);
  const out = new Map<string, string[]>();
  for (const file of files) {
    const name = soundOfFile(file);
    out.set(name, [...(out.get(name) ?? []), file]);
  }
  return out;
}

export type BattleSoundIndex = {
  sounds?: string[];
  files?: string[];
};

let sampleIndex: Promise<BattleSoundIndex> | null = null;

/**
 * The `GET /bot/battle/sounds` manifest, fetched once and shared by `preloadBattleSounds`
 * and the `/dev/sounds` page (no second request or parse). Never rejects.
 */
export function loadSampleIndex(): Promise<BattleSoundIndex> {
  sampleIndex ??= fetch("/bot/battle/sounds")
    .then((res) => (res.ok ? (res.json() as Promise<BattleSoundIndex>) : {}))
    .catch(() => ({}));
  return sampleIndex;
}

/**
 * Wczytuje próbki leżące NAPRAWDĘ w `assets/extra/sfx/` (`GET /battle/sounds`, pytane raz) —
 * bez tej listy każdy brak byłby czerwonym 404 w konsoli przeglądarki.
 */
export function preloadBattleSounds(): void {
  const c = audio();
  if (!c || loadStarted) return;
  loadStarted = true;
  void loadSampleIndex().then((data) => {
    for (const [name, files] of groupSampleFiles(data)) {
      const list: AudioBuffer[] = [];
      samples.set(name, list);
      for (const file of files) {
        void fetch(`${SFX_BASE}/${file}`)
          .then((res) => {
            if (!res.ok) throw new Error("no sample");
            return res.arrayBuffer();
          })
          .then((buf) => c.decodeAudioData(buf))
          .then((decoded) => list.push(decoded))
          .catch(() => undefined);
      }
    }
  });
}

/** Losuje wariant inny niż ostatnio zagrany (przy jednym wariancie — zawsze ten). Eksport dla testów. */
export function pickVariant(
  name: string,
  count: number,
  random: () => number = Math.random,
): number {
  if (count <= 1) return 0;
  const last = lastVariant.get(name) ?? -1;
  let n = Math.floor(random() * (last >= 0 ? count - 1 : count));
  if (last >= 0 && n >= last) n += 1;
  lastVariant.set(name, n);
  return n;
}

type Out = { c: AudioContext; out: AudioNode; t: number };

const busNodes = new WeakMap<AudioContext, AudioNode>();

/**
 * Wspólna szyna wszystkich dźwięków walki: kompresor spłaszcza szczyty, gdy wiele strzałów
 * i wybuchów nakłada się naraz (salwa 20 kości nie staje się ścianą hałasu), a pojedyncze
 * dźwięki zostają czytelne.
 */
function bus(c: AudioContext): AudioNode {
  const existing = busNodes.get(c);
  if (existing) return existing;
  if (typeof c.createDynamicsCompressor !== "function") return c.destination;
  const comp = c.createDynamicsCompressor();
  comp.threshold.value = -20;
  comp.knee.value = 14;
  comp.ratio.value = 5;
  comp.attack.value = 0.004;
  comp.release.value = 0.25;
  comp.connect(c.destination);
  busNodes.set(c, comp);
  return comp;
}

const duckNodes = new WeakMap<AudioContext, GainNode>();

/** Everything but the war sun's arrival goes through here: the battle steps back for it. */
function duckOf(c: AudioContext): GainNode {
  let duck = duckNodes.get(c);
  if (!duck) {
    duck = c.createGain();
    duck.connect(bus(c));
    duckNodes.set(c, duck);
  }
  return duck;
}

/** Węzeł wyjściowy z panoramą i głośnością głównego regulatora. */
function output(c: AudioContext, opts: SoundOpts): AudioNode {
  const master = c.createGain();
  // Suwak „Battle effects” i głośność ogólna z ustawień dźwięku (`shared/audio`).
  master.gain.value = MASTER * channelVolume("effects") * (opts.gain ?? 1);
  let tail: AudioNode = master;
  if (opts.pan !== undefined && typeof c.createStereoPanner === "function") {
    const pan = c.createStereoPanner();
    pan.pan.value = Math.max(-1, Math.min(1, opts.pan));
    pan.connect(master);
    tail = pan;
  }
  master.connect(duckOf(c));
  return tail;
}

function env(
  g: GainNode,
  t: number,
  peak: number,
  attack: number,
  decay: number,
): void {
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(peak, t + attack);
  g.gain.exponentialRampToValueAtTime(0.0001, t + attack + decay);
}

function tone(
  { c, out, t }: Out,
  type: OscillatorType,
  f0: number,
  f1: number,
  peak: number,
  attack: number,
  decay: number,
): void {
  const osc = c.createOscillator();
  const g = c.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(f0, t);
  osc.frequency.exponentialRampToValueAtTime(
    Math.max(20, f1),
    t + attack + decay,
  );
  env(g, t, peak, attack, decay);
  osc.connect(g).connect(out);
  osc.start(t);
  osc.stop(t + attack + decay + 0.05);
}

function burst(
  { c, out, t }: Out,
  filter: BiquadFilterType,
  f0: number,
  f1: number,
  peak: number,
  attack: number,
  decay: number,
): void {
  const src = c.createBufferSource();
  src.buffer = noise(c);
  const flt = c.createBiquadFilter();
  flt.type = filter;
  flt.frequency.setValueAtTime(f0, t);
  flt.frequency.exponentialRampToValueAtTime(
    Math.max(20, f1),
    t + attack + decay,
  );
  const g = c.createGain();
  env(g, t, peak, attack, decay);
  src.connect(flt).connect(g).connect(out);
  src.start(t);
  src.stop(t + attack + decay + 0.05);
}

function synth(name: SoundName, o: Out, heavy: boolean): void {
  const k = heavy ? 0.6 : 1; // mnożnik wysokości dźwięku
  const len = heavy ? 1.5 : 1; // mnożnik długości
  switch (name) {
    case "fleetEnter":
      burst(o, "lowpass", 90, 260, 0.5, 1.8, 2.6);
      tone(o, "sawtooth", 46, 70, 0.14, 2.0, 2.4);
      tone(o, "triangle", 92, 120, 0.08, 2.2, 2.2);
      break;
    case "arrive":
      tone(o, "sine", 90, 38, 0.8, 0.01, 0.7);
      burst(o, "lowpass", 400, 60, 0.35, 0.01, 0.5);
      break;
    case "arriveHeavy":
      tone(o, "sine", 62, 26, 1, 0.01, 1.4);
      burst(o, "lowpass", 300, 40, 0.5, 0.01, 1.1);
      tone(o, "sawtooth", 55, 34, 0.18, 0.02, 1.3);
      break;
    case "laser":
      tone(o, "sawtooth", 2200 * k, 320 * k, 0.16, 0.005, 0.28 * len);
      tone(o, "square", 1100 * k, 160 * k, 0.05, 0.005, 0.22 * len);
      break;
    case "plasma":
      tone(o, "sine", 340 * k, 90 * k, 0.4, 0.01, 0.42 * len);
      burst(o, "bandpass", 1400 * k, 300 * k, 0.1, 0.01, 0.3 * len);
      break;
    case "flak":
      for (let i = 0; i < 3; i++) {
        burst(
          { ...o, t: o.t + i * 0.055 },
          "highpass",
          3200,
          2200,
          0.12,
          0.002,
          0.04,
        );
      }
      break;
    case "impact":
      burst(o, "lowpass", 2400, 140, 0.5, 0.004, 0.32 * len);
      tone(o, "sine", 130 * k, 44, 0.55, 0.004, 0.3 * len);
      break;
    case "explosion":
      burst(o, "lowpass", 3200, 70, 0.8, 0.01, 1.2);
      tone(o, "sine", 100, 34, 0.7, 0.01, 1.0);
      break;
    case "explosionHeavy":
      burst(o, "lowpass", 2600, 45, 1, 0.01, 2.4);
      tone(o, "sine", 70, 22, 1, 0.01, 2.0);
      tone(o, "sawtooth", 60, 28, 0.2, 0.02, 1.8);
      break;
    case "retreatHorn":
      // dwa opadające sygnały — „wycofać się"
      tone(o, "triangle", 520, 500, 0.22, 0.02, 0.32);
      tone({ ...o, t: o.t + 0.38 }, "triangle", 390, 360, 0.22, 0.02, 0.5);
      break;
    case "retreat":
      // narastający świst silników na pełnej mocy, który oddala się i cichnie
      burst(o, "bandpass", 260, 2600, 0.45, 1.1, 1.4);
      tone(o, "sawtooth", 70, 240, 0.12, 1.2, 1.2);
      tone(o, "sine", 140, 420, 0.18, 1.0, 1.3);
      break;
    case "sunfire":
      tone(o, "sine", 220, 50, 0.6, 0.02, 0.9);
      burst(o, "lowpass", 1600, 90, 0.45, 0.02, 0.9);
      tone(o, "sawtooth", 110, 40, 0.12, 0.05, 0.8);
      break;
    case "missile":
      // syk startu: szum pasmowy, który rośnie i ucieka w górę, plus niski „pchnięcie"
      burst(o, "bandpass", 700 * k, 2600 * k, 0.22, 0.03, 0.55 * len);
      tone(o, "sawtooth", 160 * k, 90 * k, 0.06, 0.01, 0.35 * len);
      break;
    case "assaultCannon":
      // ładowanie (narastający ton) → huk wystrzału z długim pogłosem
      tone(o, "sine", 120, 900, 0.18, 0.75, 0.05);
      burst(o, "bandpass", 300, 2400, 0.16, 0.75, 0.05);
      tone({ ...o, t: o.t + 0.8 }, "sine", 90, 26, 1, 0.005, 1.6);
      burst({ ...o, t: o.t + 0.8 }, "lowpass", 4200, 60, 0.9, 0.005, 1.5);
      tone({ ...o, t: o.t + 0.8 }, "sawtooth", 70, 30, 0.22, 0.01, 1.2);
      break;
    case "warSunEnter":
      // zasysający wir, potem głęboki „wydech" przejścia
      burst(o, "bandpass", 200, 1800, 0.35, 1.4, 0.6);
      tone(o, "sine", 60, 420, 0.25, 1.5, 0.5);
      tone({ ...o, t: o.t + 1.7 }, "sine", 80, 24, 1, 0.01, 1.8);
      burst({ ...o, t: o.t + 1.7 }, "lowpass", 1800, 40, 0.6, 0.01, 1.6);
      break;
    case "diceThrow":
      // grzechot kilku kostek w garści i wpadnięcie na stół
      for (let i = 0; i < 5; i++) {
        burst(
          { ...o, t: o.t + i * 0.06 },
          "bandpass",
          2200 - i * 150,
          1400,
          0.1,
          0.003,
          0.05,
        );
      }
      break;
    case "diceClack":
      // krótkie, twarde stuknięcie plastiku o drewno
      burst(o, "highpass", 3000, 1800, 0.34, 0.001, 0.03);
      tone(o, "triangle", 950, 430, 0.14, 0.001, 0.045);
      break;
    case "sustain":
      tone(o, "sine", 620, 1500, 0.22, 0.02, 0.5);
      tone(o, "triangle", 930, 2200, 0.1, 0.02, 0.45);
      burst(o, "highpass", 5000, 8000, 0.05, 0.02, 0.35);
      break;
  }
}

/** Plays one decoded sample through the battle bus (same gain/rate rules for every source). */
function playSampleBuffer(
  c: AudioContext,
  sample: AudioBuffer,
  opts: SoundOpts,
): void {
  const out = output(c, { ...opts, gain: (opts.gain ?? 1) * SAMPLE_GAIN });
  const src = c.createBufferSource();
  src.buffer = opts.reverse ? reversedBuffer(c, sample) : sample;
  // ±5% wysokości — kolejne strzały serii nie są identyczne; ciężkie jednostki niżej.
  const rate = (opts.heavy ? 0.88 : 1) * (opts.rate ?? 1) * (0.95 + Math.random() * 0.1);
  src.playbackRate.value = rate;
  src.connect(out);
  if (opts.reverse && opts.endIn !== undefined) {
    // Koniec próbki w chwili ``endIn``: start później albo od środka (krótszy czas).
    const length = sample.duration / rate;
    const lead = opts.endIn / 1000 - length;
    if (lead >= 0) src.start(c.currentTime + lead);
    else src.start(c.currentTime, Math.min(sample.duration, -lead * rate));
  } else {
    src.start();
  }
}

/** Odtwarza dźwięk (próbka z pliku, jeśli jest; inaczej synteza). Cicho ignoruje błędy. */
export function playBattleSound(name: SoundName, opts: SoundOpts = {}): void {
  if (muted) return;
  const c = audio();
  if (!c) return;
  if (!loadStarted) preloadBattleSounds();
  try {
    const variants = samples.get(name) ?? [];
    if (variants.length > 0) {
      const sample = variants[pickVariant(name, variants.length)];
      playSampleBuffer(c, sample, opts);
      return;
    }
    const synthName = name in SYNTH_FALLBACK ? SYNTH_FALLBACK[name] : name;
    if (!synthName) return;
    synth(synthName, { c, out: output(c, opts), t: c.currentTime }, opts.heavy ?? false);
  } catch {
    // dźwięk to dodatek — nigdy nie psuje walki
  }
}

// --- The arrival of a war sun ---------------------------------------------------------------------

/** The other sounds of the battle step back for the warning and for the exit of the sun (s, level). */
const DUCKS = [
  { from: 0, to: 3.4, level: 0.4 },
  { from: 5.4, to: 8.6, level: 0.3 },
] as const;
/** The quiet middle of the file is left out: from `at` on (s) the arrival is `by` seconds further on in the
 *  file. The second part swells up under the end of the first one for `blend` seconds. */
const SKIP = { at: 3.45, by: 10, blend: 0.8 } as const;
const VOICE_GAIN = 1.25;
/** An early roll moves the sound on: short enough to be one sound, long enough not to click (s). */
const CROSS_FADE = 0.3;
/** Two war suns of one battle, or React's double mount: the same arrival, heard once (ms). */
const SAME_ARRIVAL_MS = 400;

/** The one arrival that is heard: `zero` = the time (`performance.now()`) of the first word. */
type Voice = { zero: number; src: AudioBufferSourceNode[]; out: GainNode | null; stop: number; begin: () => void };
let voice: Voice | null = null;
const voiceGain = () => (muted ? 0 : MASTER * channelVolume("effects") * SAMPLE_GAIN * VOICE_GAIN);

/** The user's own sound of the arrival is there; without it the battle plays `warSunEnter`. */
export async function hasWarSunArrival(): Promise<boolean> {
  return (groupSampleFiles(await loadSampleIndex()).get("warSunArrive") ?? []).length > 0;
}

function fadeOut(c: AudioContext, v: Voice, seconds: number) {
  c.removeEventListener("statechange", v.begin);
  if (!v.out) return;
  v.out.gain.setTargetAtTime(0, c.currentTime, seconds / 3);
  for (const src of v.src) src.stop(c.currentTime + seconds * 2);
}

/**
 * Plays the arrival from where it stands: `zero` lies in the past when the sound is joined late (it
 * was still loading, or the browser had blocked it) or moved on by an early roll.
 */
export function playWarSunArrival(zero: number): void {
  const c = audio();
  if (!c) return;
  if (!loadStarted) preloadBattleSounds();
  if (voice) {
    window.clearTimeout(voice.stop);
    if (Math.abs(voice.zero - zero) < SAME_ARRIVAL_MS) return;
    fadeOut(c, voice, CROSS_FADE);
  }
  const begin = () => {
    if (voice !== mine || mine.out) return;
    const sample = samples.get("warSunArrive")?.[0];
    const at = (performance.now() - zero) / 1000;
    if (sample && at >= sample.duration - SKIP.by) return;
    if (!sample) {
      if (at < 30) window.setTimeout(begin, 120); // still loading
      return;
    }
    if (c.state !== "running") {
      c.addEventListener("statechange", begin, { once: true });
      return;
    }
    const out = c.createGain();
    out.gain.setValueAtTime(0, c.currentTime);
    out.gain.linearRampToValueAtTime(voiceGain(), c.currentTime + (at < 0.1 ? 0.01 : CROSS_FADE));
    out.connect(bus(c));
    mine.out = out;
    const part = (offset: number, wait: number) => {
      const src = c.createBufferSource();
      const level = c.createGain();
      src.buffer = sample;
      src.connect(level).connect(out);
      src.start(c.currentTime + wait, offset);
      mine.src.push(src);
      return { src, gain: level.gain };
    };
    const lead = SKIP.at - at;
    if (lead <= 0) part(at + SKIP.by, 0);
    else {
      const from = c.currentTime + lead;
      const words = part(Math.max(0, at), 0);
      words.gain.setValueAtTime(1, from);
      words.gain.linearRampToValueAtTime(0, from + SKIP.blend);
      words.src.stop(from + SKIP.blend);
      const swell = part(SKIP.at + SKIP.by, lead);
      swell.gain.setValueAtTime(0, from);
      swell.gain.linearRampToValueAtTime(1, from + SKIP.blend);
    }
    const duck = duckOf(c).gain;
    duck.cancelScheduledValues(c.currentTime);
    duck.setTargetAtTime(1, c.currentTime, 0.1);
    for (const { from, to, level } of DUCKS) {
      if (to <= at) continue;
      duck.setTargetAtTime(level, c.currentTime + Math.max(0, from - at), 0.12);
      duck.setTargetAtTime(1, c.currentTime + to - at, 0.5);
    }
    // Over, or faded out: nothing of it stays in the audio graph.
    mine.src[mine.src.length - 1].onended = () => {
      out.disconnect();
      if (voice === mine) voice = null;
    };
  };
  const mine: Voice = { zero, src: [], out: null, stop: 0, begin };
  voice = mine;
  begin();
}

/** The window was closed or hidden: silence. A mount right after it (React's double one) goes on. */
export function stopWarSunArrival(): void {
  const mine = voice;
  if (!mine) return;
  window.clearTimeout(mine.stop);
  mine.stop = window.setTimeout(() => {
    if (voice !== mine) return;
    voice = null;
    const c = audio();
    if (!c) return;
    fadeOut(c, mine, 0.2);
    const duck = duckOf(c).gain;
    duck.cancelScheduledValues(c.currentTime);
    duck.setTargetAtTime(1, c.currentTime, 0.1);
  }, 40);
}
