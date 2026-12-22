/**
 * /dev/sounds (T-0846): every sound the game can make on one dev-only page.
 *
 * Sections: Candidates (CC0 interface files from the manifest, auditioned and assigned to
 * roles via the DEV audition store), Interface (synth recipes from `UI_SOUNDS` with live
 * sliders, Reset and a pasteable "Copy recipe" literal), Battle and map (`BATTLE_SOUNDS`),
 * Faction voices
 * (factions -> categories -> lines from the audio manifest) and Music (moods -> tracks
 * played on the "music" channel, stopped on leave). The shipped build has no /dev routes.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import cx from "clsx";
import { Button, Range, SegmentedControl, ToggleChip } from "@/ds";
import { usePageThemeClass } from "@/hooks/usePageThemeClass";
import {
  connectMediaElement,
  playFile,
  sharedAudioContext,
  unlockAudio,
} from "@/shared/audio/audioEngine";
import {
  audioManifest,
  refreshAudioManifest,
  uiCandidateUrl,
  uiUrl,
  type AudioManifest,
} from "@/shared/audio/audioManifest";
import {
  buildPlaylists,
  findMenuTheme,
  playMenuTheme,
  stopMenuTheme,
  tracksFor,
  type MusicMood,
} from "@/shared/audio/music";
import { playRecipe } from "@/shared/audio/uiSynth";
import {
  UI_SOUNDS,
  type UiNoiseLayer,
  type UiSynthRecipe,
  type UiSoundEntry,
} from "@/shared/audio/uiSynthRecipes";
import {
  UI_AUDITION_STORAGE_KEY,
  clearUiAudition,
  getUiAudition,
  groupUiFiles,
  levelGain,
  setUiAudition,
  type UiAudition,
} from "@/shared/audio/uiSoundFiles";
import {
  AUDITION_SETS,
  SET_PACKS,
  SOUND_SETS,
  SOUND_SET_KEEPS_STORAGE_KEY,
  SOUND_SET_STORAGE_KEY,
  getSoundSet,
  getSoundSetKeeps,
  setSoundSet,
  setSoundSetKeep,
  type AuditionSetId,
  type SoundRoleKind,
  type SoundSetId,
  type SoundSetKeeps,
} from "@/shared/audio/soundSets";
import { pickUiVariant, refreshUiSounds, type UiSound } from "@/shared/audio/uiSounds";
import { buildVoiceBank, loadVoices, sayTransmission, sayVoice } from "@/shared/audio/voices";
import {
  BATTLE_SOUNDS,
  groupCandidateFiles,
  groupSampleFiles,
  isBattleMuted,
  loadSampleIndex,
  playBattleSetSound,
  playBattleSound,
  preloadBattleSounds,
  refreshBattleSounds,
  setBattleMuted,
} from "@/domains/battle/battleSound";
import { DevBackLink } from "./DevBackLink";
import styles from "./DevSoundsPage.module.css";

const EMPTY_MANIFEST: AudioManifest = {
  voices: {},
  transmissions: [],
  music: {},
  ui: [],
  ui_candidates: {},
};
const MOODS: MusicMood[] = ["ambient", "battle", "agenda"];

/** Unlocks on the click and runs the action once the context runs (a first click races resume). */
function playWhenReady(action: () => void): void {
  unlockAudio();
  const ctx = sharedAudioContext();
  if (ctx && ctx.state === "suspended") {
    void ctx.resume().then(action, () => undefined);
  } else {
    action();
  }
}

function useAudioContextState(): AudioContextState | "unavailable" {
  const [state, setState] = useState<AudioContextState | "unavailable">("unavailable");
  useEffect(() => {
    const ctx = sharedAudioContext();
    if (!ctx) return;
    const sync = () => setState(ctx.state);
    sync();
    ctx.addEventListener("statechange", sync);
    return () => ctx.removeEventListener("statechange", sync);
  }, []);
  return state;
}

function formatNumber(value: number): string {
  return String(Number(value.toFixed(4)));
}

type OscNumericKey = "freq" | "glideTo" | "attack" | "decay" | "gain" | "delay";
type NoiseNumericKey = "attack" | "decay" | "gain" | "delay" | "lowpass";

type SliderSpec<K extends string> = {
  key: K;
  label: string;
  min: number;
  max: number;
  step: number;
};

const OSC_SLIDERS: SliderSpec<OscNumericKey>[] = [
  { key: "freq", label: "pitch (Hz)", min: 40, max: 4000, step: 5 },
  { key: "glideTo", label: "glide to (Hz)", min: 40, max: 4000, step: 5 },
  { key: "gain", label: "volume", min: 0, max: 1, step: 0.01 },
  { key: "attack", label: "attack (s)", min: 0.001, max: 0.3, step: 0.001 },
  { key: "decay", label: "decay (s)", min: 0.005, max: 1, step: 0.005 },
  { key: "delay", label: "delay (s)", min: 0, max: 1, step: 0.005 },
];

const NOISE_SLIDERS: SliderSpec<NoiseNumericKey>[] = [
  { key: "gain", label: "noise volume", min: 0, max: 1, step: 0.01 },
  { key: "attack", label: "noise attack (s)", min: 0.001, max: 0.3, step: 0.001 },
  { key: "decay", label: "noise decay (s)", min: 0.005, max: 1, step: 0.005 },
  { key: "delay", label: "noise delay (s)", min: 0, max: 1, step: 0.005 },
  { key: "lowpass", label: "noise brightness (Hz)", min: 100, max: 8000, step: 50 },
];

type NumericField = {
  id: string;
  label: string;
  min: number;
  max: number;
  step: number;
  value: number;
  apply: (recipe: UiSynthRecipe, value: number) => UiSynthRecipe;
};

const titleCase = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

/** Every numeric number of a recipe as a slider bound to a fresh recipe copy. */
function recipeFields(recipe: UiSynthRecipe): NumericField[] {
  const fields: NumericField[] = [
    {
      id: "duration",
      label: "Length (s)",
      min: 0.02,
      max: 2,
      step: 0.005,
      value: recipe.duration,
      apply: (r, v) => ({ ...r, duration: v }),
    },
  ];
  if (recipe.lowpass !== undefined) {
    fields.push({
      id: "lowpass",
      label: "Brightness (Hz)",
      min: 100,
      max: 8000,
      step: 50,
      value: recipe.lowpass,
      apply: (r, v) => ({ ...r, lowpass: v }),
    });
  }
  recipe.layers.forEach((layer, index) => {
    const prefix = recipe.layers.length > 1 ? `Layer ${index + 1}` : "Tone";
    for (const spec of OSC_SLIDERS) {
      const value = layer[spec.key];
      if (value === undefined) continue;
      fields.push({
        id: `layer${index}-${spec.key}`,
        label: `${prefix} ${spec.label}`,
        min: spec.min,
        max: spec.max,
        step: spec.step,
        value,
        apply: (r, v) => ({
          ...r,
          layers: r.layers.map((l, i) => (i === index ? { ...l, [spec.key]: v } : l)),
        }),
      });
    }
  });
  if (recipe.noise) {
    for (const spec of NOISE_SLIDERS) {
      const value: UiNoiseLayer[NoiseNumericKey] = recipe.noise[spec.key];
      if (value === undefined) continue;
      fields.push({
        id: `noise-${spec.key}`,
        label: titleCase(spec.label),
        min: spec.min,
        max: spec.max,
        step: spec.step,
        value,
        apply: (r, v) => (r.noise ? { ...r, noise: { ...r.noise, [spec.key]: v } } : r),
      });
    }
  }
  return fields;
}

/** The `SOUNDS` entry as a TypeScript literal to paste into `uiSynthRecipes.ts`. */
function recipeLiteral(entry: UiSoundEntry, recipe: UiSynthRecipe): string {
  const lines = [
    `${entry.name}: {`,
    `  label: ${JSON.stringify(entry.label)},`,
    "  recipe: {",
    `    duration: ${formatNumber(recipe.duration)},`,
  ];
  if (recipe.lowpass !== undefined) lines.push(`    lowpass: ${formatNumber(recipe.lowpass)},`);
  lines.push("    layers: [");
  for (const layer of recipe.layers) {
    const parts = [
      `wave: ${JSON.stringify(layer.wave)}`,
      `freq: ${formatNumber(layer.freq)}`,
      ...(layer.glideTo !== undefined ? [`glideTo: ${formatNumber(layer.glideTo)}`] : []),
      `attack: ${formatNumber(layer.attack)}`,
      `decay: ${formatNumber(layer.decay)}`,
      `gain: ${formatNumber(layer.gain)}`,
      ...(layer.delay !== undefined ? [`delay: ${formatNumber(layer.delay)}`] : []),
    ];
    lines.push(`      { ${parts.join(", ")} },`);
  }
  lines.push("    ],");
  if (recipe.noise) {
    const noise = recipe.noise;
    const parts = [
      `attack: ${formatNumber(noise.attack)}`,
      `decay: ${formatNumber(noise.decay)}`,
      `gain: ${formatNumber(noise.gain)}`,
      ...(noise.delay !== undefined ? [`delay: ${formatNumber(noise.delay)}`] : []),
      ...(noise.lowpass !== undefined ? [`lowpass: ${formatNumber(noise.lowpass)}`] : []),
    ];
    lines.push(`    noise: { ${parts.join(", ")} },`);
  }
  lines.push("  },", "},");
  return lines.join("\n");
}

type CopyState = "idle" | "copied" | "failed";

/** Clipboard copy with a selection fallback textarea (LAN HTTP has no clipboard API). */
function useCopyText(fallbackLabel: string) {
  const [copyState, setCopyState] = useState<CopyState>("idle");
  const areaRef = useRef<HTMLTextAreaElement | null>(null);

  const removeFallback = () => {
    areaRef.current?.remove();
    areaRef.current = null;
  };

  useEffect(
    () => () => {
      areaRef.current?.remove();
      areaRef.current = null;
    },
    [],
  );

  const resetCopyState = () => {
    removeFallback();
    setCopyState("idle");
  };

  const copyText = async (text: string) => {
    removeFallback();
    if (navigator.clipboard?.writeText) {
      try {
        await navigator.clipboard.writeText(text);
        setCopyState("copied");
        return;
      } catch {
        // clipboard unavailable (LAN HTTP) - fall through to a selection copy
      }
    }
    // Selection copy: on failure the textarea stays visible and selected for Ctrl+C.
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.setAttribute("aria-label", fallbackLabel);
    area.className = styles.copyFallback;
    document.body.appendChild(area);
    area.focus();
    area.select();
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch {
      ok = false;
    }
    if (ok) {
      area.remove();
      setCopyState("copied");
    } else {
      areaRef.current = area;
      area.setSelectionRange(0, area.value.length);
      setCopyState("failed");
    }
  };

  return { copyState, resetCopyState, copyText };
}

function InterfaceSoundCard({ entry }: { entry: UiSoundEntry }) {
  const [recipe, setRecipe] = useState<UiSynthRecipe>(() => structuredClone(entry.recipe));
  const { copyState, resetCopyState, copyText } = useCopyText("Recipe to copy (press Ctrl+C)");
  const fields = useMemo(() => recipeFields(recipe), [recipe]);

  const reset = () => {
    resetCopyState();
    setRecipe(structuredClone(entry.recipe));
  };

  const copy = () => copyText(recipeLiteral(entry, recipe));

  const label =
    copyState === "copied" ? "Copied" : copyState === "failed" ? "Press Ctrl+C" : "Copy recipe";

  return (
    <article className={styles.card} aria-label={entry.name}>
      <header className={styles.cardHead}>
        <code className={styles.soundName}>{entry.name}</code>
        <span className={styles.when}>{entry.label}</span>
      </header>
      <div className={styles.actions}>
        <Button
          size="compact-sm"
          aria-label={`Play ${entry.name}`}
          onClick={() => playWhenReady(() => playRecipe(recipe))}
        >
          ▶ Play
        </Button>
        <Button size="compact-sm" variant="default" onClick={reset}>
          Reset
        </Button>
        <Button size="compact-sm" variant="default" onClick={() => void copy()}>
          {label}
        </Button>
      </div>
      {copyState === "failed" && (
        <p className={styles.note} role="status">
          Clipboard is unavailable here. The recipe is selected in the textarea below - press Ctrl+C.
        </p>
      )}
      <div className={styles.fields}>
        {fields.map((field) => (
          <label key={field.id} className={styles.field}>
            <span className={styles.fieldLabel}>{field.label}</span>
            <Range
              min={field.min}
              max={field.max}
              step={field.step}
              value={field.value}
              aria-label={field.label}
              onChange={(event) => {
                const value = Number(event.currentTarget.value);
                resetCopyState();
                setRecipe((current) => field.apply(current, value));
              }}
            />
            <span className={styles.fieldValue}>{formatNumber(field.value)}</span>
          </label>
        ))}
      </div>
    </article>
  );
}

const SET_LABEL: Record<SoundSetId, string> = {
  current: "Current",
  c1: "C1",
  c2: "C2",
  c3: "C3",
};

/**
 * DEV sound sets (T-0870): pick Current/C1/C2/C3 once and hear it live in
 * the running game (UI + battle), play any single role in any set here, and
 * mark per-role keeps. Hidden entirely when no set pack is present (clean
 * checkout without the git-ignored candidates folder).
 */
function SoundSetsSection({
  manifest,
  onReloadSounds,
}: {
  manifest: AudioManifest | null;
  onReloadSounds: () => void;
}) {
  const [activeSet, setActiveSetState] = useState<SoundSetId>(() => getSoundSet());
  const [keeps, setKeeps] = useState<SoundSetKeeps>(() => getSoundSetKeeps());
  const { copyState, resetCopyState, copyText } = useCopyText("My sound choice to copy (press Ctrl+C)");

  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (
        event.key === null ||
        event.key === SOUND_SET_STORAGE_KEY ||
        event.key === SOUND_SET_KEEPS_STORAGE_KEY
      ) {
        setActiveSetState(getSoundSet());
        setKeeps(getSoundSetKeeps());
      }
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  const packsPresent = useMemo(
    () =>
      AUDITION_SETS.filter((id) => (manifest?.ui_candidates?.[SET_PACKS[id]] ?? []).length > 0),
    [manifest],
  );

  const uiFilesBySet = useMemo(() => {
    const out = new Map<AuditionSetId, Map<string, string[]>>();
    for (const id of AUDITION_SETS) {
      out.set(id, groupUiFiles(manifest?.ui_candidates?.[SET_PACKS[id]] ?? []));
    }
    return out;
  }, [manifest]);

  const battleFilesBySet = useMemo(() => {
    const grouped = groupCandidateFiles(manifest?.ui_candidates ?? {});
    const out = new Map<AuditionSetId, Map<string, string[]>>();
    for (const id of AUDITION_SETS) {
      out.set(id, grouped.get(SET_PACKS[id]) ?? new Map<string, string[]>());
    }
    return out;
  }, [manifest]);

  const shippedUiFiles = useMemo(() => groupUiFiles(manifest?.ui ?? []), [manifest]);

  // A set that is not built (no pack in the manifest) cannot be activated:
  // a stale stored choice displays (and plays) as Current.
  const displaySet: SoundSetId =
    activeSet !== "current" && !packsPresent.includes(activeSet) ? "current" : activeSet;

  if (!manifest || packsPresent.length === 0) return null;

  const playUiRole = (role: UiSound, setId: SoundSetId) => {
    if (setId === "current") {
      const shipped = shippedUiFiles.get(role) ?? [];
      const entry = UI_SOUNDS.find((candidate) => candidate.name === role);
      playWhenReady(() => {
        // Same no-repeat choice as the game (shared pickUiVariant sequence).
        if (shipped.length > 0) {
          void playFile(uiUrl(pickUiVariant(`shipped:${role}`, shipped)), "ui", { gain: 1 });
        } else if (entry) playRecipe(entry.recipe);
      });
      return;
    }
    const files = uiFilesBySet.get(setId)?.get(role) ?? [];
    if (files.length === 0) return;
    playWhenReady(() =>
      void playFile(uiCandidateUrl(`${SET_PACKS[setId]}/${pickUiVariant(`set:${SET_PACKS[setId]}:${role}`, files)}`), "ui", { gain: 1 }),
    );
  };

  const playBattleRole = (name: (typeof BATTLE_SOUNDS)[number]["name"], setId: SoundSetId) => {
    playWhenReady(() => {
      if (setId === "current") playBattleSound(name, { forceCurrent: true });
      else {
        preloadBattleSounds();
        playBattleSetSound(name, setId);
      }
    });
  };

  const toggleKeep = (kind: SoundRoleKind, role: string, setId: AuditionSetId) => {
    setSoundSetKeep(kind, role, keeps[kind][role] === setId ? "current" : setId);
    setKeeps(getSoundSetKeeps());
    resetCopyState();
  };

  const choiceJson = () => {
    // An explicit decision record for T-0854 (not an import mapping): per
    // role, which set was chosen, the exact files it resolves to, and the
    // packs they originate from.
    type ChoiceEntry = { set: SoundSetId; files: string[]; origins: string[] };
    const entryFor = (
      chosen: SoundSetId,
      setFiles: string[],
      shippedFiles: string[],
    ): ChoiceEntry => {
      if (chosen === "current") {
        return {
          set: "current",
          files: [...shippedFiles],
          origins: shippedFiles.length > 0 ? ["assets/extra/sfx/ui"] : [],
        };
      }
      const pack = SET_PACKS[chosen];
      return {
        set: chosen,
        files: setFiles.map((file) => `${pack}/${file}`),
        origins: setFiles.length > 0 ? [pack] : [],
      };
    };
    const ui: Record<string, ChoiceEntry> = {};
    for (const entry of UI_SOUNDS) {
      const chosen = keeps.ui[entry.name] ?? displaySet;
      ui[entry.name] = entryFor(
        chosen,
        chosen !== "current" ? (uiFilesBySet.get(chosen)?.get(entry.name) ?? []) : [],
        shippedUiFiles.get(entry.name) ?? [],
      );
    }
    const battle: Record<string, ChoiceEntry> = {};
    for (const sound of BATTLE_SOUNDS) {
      const chosen = keeps.battle[sound.name] ?? displaySet;
      battle[sound.name] = entryFor(
        chosen,
        chosen !== "current" ? (battleFilesBySet.get(chosen)?.get(sound.name) ?? []) : [],
        [],
      );
    }
    return JSON.stringify(
      {
        decision: "sound-choice",
        ticket: "T-0870",
        preparedFor: "T-0854",
        soundSet: displaySet,
        keeps,
        ui,
        battle,
      },
      null,
      2,
    );
  };

  const copyLabel =
    copyState === "copied" ? "Copied" : copyState === "failed" ? "Press Ctrl+C" : "Copy my choice";

  const setButtons = (
    kind: SoundRoleKind,
    role: string,
    hasFile: (setId: AuditionSetId) => boolean,
    play: (setId: SoundSetId) => void,
  ) => (
    <>
      {SOUND_SETS.map((setId) => (
        <span key={setId} className={styles.setChoice}>
          <Button
            size="compact-sm"
            disabled={setId !== "current" && !hasFile(setId)}
            aria-label={`Play ${role} with ${SET_LABEL[setId]} set`}
            onClick={() => play(setId)}
          >
            ▶ {SET_LABEL[setId]}
          </Button>
          {setId !== "current" && (
            <ToggleChip
              checked={keeps[kind][role] === setId}
              disabled={!hasFile(setId)}
              onChange={() => toggleKeep(kind, role, setId)}
              label={`Keep ${SET_LABEL[setId]}`}
              aria-label={`Keep ${role} sound from ${SET_LABEL[setId]} set`}
            />
          )}
        </span>
      ))}
    </>
  );

  return (
    <section className={styles.section} aria-label="Sound sets">
      <h2 className={styles.sectionTitle}>Sound sets</h2>
      <p className={styles.note}>
        Pick a whole set and hear it live in a running game (interface and battle, no reload).
        Play any role in any set, or mark “keep this one” per role. Roles without a file in a set
        fall back to the current sound. Dev-only: production builds ignore these sets.
      </p>
      <div className={styles.chips} role="group" aria-label="Active sound set">
        {SOUND_SETS.map((setId) => (
          <ToggleChip
            key={setId}
            checked={displaySet === setId}
            disabled={setId !== "current" && !packsPresent.includes(setId)}
            onChange={() => {
              // A set that is not built cannot be activated.
              if (setId !== "current" && !packsPresent.includes(setId)) return;
              setSoundSet(setId);
              setActiveSetState(getSoundSet());
              resetCopyState();
            }}
            label={SET_LABEL[setId]}
            aria-label={`Use ${SET_LABEL[setId]} set`}
          />
        ))}
      </div>
      <h3 className={styles.summaryTitle}>Interface sounds by set</h3>
      <div className={styles.cards}>
        {UI_SOUNDS.map((entry) => (
          <div key={entry.name} className={styles.row}>
            <Button
              size="compact-sm"
              aria-label={`Play ${entry.name}`}
              onClick={() => playWhenReady(() => playRecipe(entry.recipe))}
            >
              ▶ Play
            </Button>
            <div className={styles.rowBody}>
              <code className={styles.soundName}>{entry.name}</code>
              <span className={styles.when}>{entry.label}</span>
              <span className={styles.setButtons}>
                {setButtons(
                  "ui",
                  entry.name,
                  (setId) => (uiFilesBySet.get(setId)?.get(entry.name) ?? []).length > 0,
                  (setId) => playUiRole(entry.name, setId),
                )}
              </span>
            </div>
          </div>
        ))}
      </div>
      <h3 className={styles.summaryTitle}>Battle and map sounds by set</h3>
      <div className={styles.cards}>
        {BATTLE_SOUNDS.map((sound) => (
          <div key={sound.name} className={styles.row}>
            <div className={styles.rowBody}>
              <code className={styles.soundName}>{sound.name}</code>
              <span className={styles.when}>{sound.label}</span>
              {AUDITION_SETS.every(
                (setId) => (battleFilesBySet.get(setId)?.get(sound.name) ?? []).length === 0,
              ) && <span className={styles.variants}>plays current</span>}
              <span className={styles.setButtons}>
                {setButtons(
                  "battle",
                  sound.name,
                  (setId) => (battleFilesBySet.get(setId)?.get(sound.name) ?? []).length > 0,
                  (setId) => playBattleRole(sound.name, setId),
                )}
              </span>
            </div>
          </div>
        ))}
      </div>
      <div className={styles.actions}>
        <Button size="compact-sm" variant="default" onClick={onReloadSounds}>
          Reload sounds
        </Button>
        <Button size="compact-sm" variant="default" onClick={() => void copyText(choiceJson())}>
          {copyLabel}
        </Button>
      </div>
      <p className={styles.note}>
        After rebuilding the sets, Reload sounds refetches this list and drops cached set
        audio. For a running game tab, a page refresh is enough.
      </p>
      {copyState === "failed" && (
        <p className={styles.note} role="status">
          Clipboard is unavailable here. The choice is selected in the textarea below - press
          Ctrl+C.
        </p>
      )}
    </section>
  );
}

function CandidatesSection({ manifest }: { manifest: AudioManifest | null }) {
  const [activeRole, setActiveRole] = useState<UiSound>("click");
  const [audition, setAudition] = useState<UiAudition>(() => getUiAudition());
  const { copyState, resetCopyState, copyText } = useCopyText("Mapping to copy (press Ctrl+C)");

  // Another tab's assignments arrive as a storage event (same pattern as useUser).
  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key === null || event.key === UI_AUDITION_STORAGE_KEY) {
        setAudition(getUiAudition());
      }
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  const setPackNames = useMemo(
    () => new Set<string>(Object.values(SET_PACKS)),
    [],
  );
  const hasSetPacks = useMemo(
    () =>
      Object.keys(manifest?.ui_candidates ?? {}).some(
        (pack) => setPackNames.has(pack) && (manifest?.ui_candidates?.[pack] ?? []).length > 0,
      ),
    [manifest, setPackNames],
  );
  const packs = useMemo(
    () =>
      (manifest ? Object.entries(manifest.ui_candidates ?? {}) : [])
        // Built sound-set packs belong to the Sound sets section above.
        .filter(([pack]) => !setPackNames.has(pack))
        .map(
          ([pack, files]): [string, string[]] => [
            pack,
            files.filter((file) => file.toLowerCase().endsWith(".ogg")),
          ],
        )
        .filter(([, files]) => files.length > 0)
        .sort(([a], [b]) => a.localeCompare(b)),
    [manifest, setPackNames],
  );
  const total = packs.reduce((sum, [, files]) => sum + files.length, 0);

  const assignedRoleFor = (path: string): UiSound | undefined => {
    if (audition[activeRole]?.includes(path)) return activeRole;
    return UI_SOUNDS.find((entry) => audition[entry.name]?.includes(path))?.name;
  };

  const applyAudition = (role: UiSound, paths: string[]) => {
    setUiAudition(role, paths);
    // The store is the truth: a failed localStorage write must not show phantom assignments.
    setAudition(getUiAudition());
    resetCopyState();
  };

  const toggleAssign = (path: string) => {
    const current = audition[activeRole] ?? [];
    applyAudition(
      activeRole,
      current.includes(path) ? current.filter((p) => p !== path) : [...current, path],
    );
  };

  const mappingJson = useMemo(() => {
    const out: Record<string, string[]> = {};
    for (const role of Object.keys(audition).sort()) {
      const files = audition[role as UiSound];
      if (files && files.length > 0) out[role] = files;
    }
    return JSON.stringify(out, null, 2);
  }, [audition]);

  const hasAssignments = Object.values(audition).some((files) => (files?.length ?? 0) > 0);
  const copyLabel =
    copyState === "copied" ? "Copied" : copyState === "failed" ? "Press Ctrl+C" : "Copy mapping";

  return (
    <section className={styles.section} aria-label="Candidates">
      <h2 className={styles.sectionTitle}>Candidates</h2>
      {hasSetPacks && (
        <p className={styles.note}>
          Built sound-set packs are hidden here (see Sound sets above). Single-file overrides
          assigned below do not apply while a sound set is active - the active set (or a
          per-role keep) wins over single overrides.
        </p>
      )}
      {manifest === null ? (
        <p className={styles.note}>Loading the audio manifest…</p>
      ) : total === 0 && hasSetPacks ? (
        <p className={styles.note}>
          Only built sound sets are present - no single-file candidates prepared.
        </p>
      ) : total === 0 ? (
        <p className={styles.note}>
          No candidate interface sounds prepared. Run{" "}
          <code>uv run python -m scripts.ui_sounds fetch</code> and{" "}
          <code>uv run python -m scripts.ui_sounds prepare</code>.
        </p>
      ) : (
        <>
          <p className={styles.note}>
            Pick the active role, audition files with Play (at that role&apos;s level, or the level
            of the role the file is assigned to), and assign the ones you like. Several files per
            role become random variants, heard live in a running game in another tab.
          </p>
          <div className={styles.chips} role="group" aria-label="Active role">
            {UI_SOUNDS.map((entry) => (
              <ToggleChip
                key={entry.name}
                checked={entry.name === activeRole}
                onChange={() => setActiveRole(entry.name)}
                label={entry.name}
              />
            ))}
          </div>
          {packs.map(([pack, files]) => (
            <details key={pack} open className={styles.packGroup}>
              <summary className={styles.packHead}>
                {pack} ({files.length} {files.length === 1 ? "file" : "files"})
              </summary>
              <div className={styles.candidateGrid}>
                {files.map((file) => {
                  const path = `${pack}/${file}`;
                  const playRole = assignedRoleFor(path) ?? activeRole;
                  return (
                    <div key={path} className={styles.candidateRow}>
                      <Button
                        size="compact-sm"
                        aria-label={`Play ${path}`}
                        onClick={() =>
                          playWhenReady(() =>
                            void playFile(uiCandidateUrl(path), "ui", {
                              gain: levelGain(playRole),
                            }),
                          )
                        }
                      >
                        ▶ Play
                      </Button>
                      <span className={styles.candidateName}>{file}</span>
                      <ToggleChip
                        checked={audition[activeRole]?.includes(path) ?? false}
                        onChange={() => toggleAssign(path)}
                        label={`Assign to ${activeRole}`}
                        aria-label={`Assign ${path} to ${activeRole}`}
                      />
                    </div>
                  );
                })}
              </div>
            </details>
          ))}
          <div className={styles.summary}>
            <h3 className={styles.summaryTitle}>Assignment summary</h3>
            <ul className={styles.summaryList}>
              {UI_SOUNDS.map((entry) => {
                const files = audition[entry.name] ?? [];
                return (
                  <li key={entry.name} className={styles.summaryRow}>
                    <code className={styles.soundName}>{entry.name}</code>
                    {files.length === 0 ? (
                      <span className={styles.when}>no file - synth</span>
                    ) : (
                      files.map((path) => (
                        <span key={path} className={styles.summaryFile}>
                          <span>{path}</span>
                          <Button
                            size="compact-sm"
                            variant="default"
                            aria-label={`Remove ${path} from ${entry.name}`}
                            onClick={() =>
                              applyAudition(
                                entry.name,
                                files.filter((p) => p !== path),
                              )
                            }
                          >
                            × Remove
                          </Button>
                        </span>
                      ))
                    )}
                  </li>
                );
              })}
            </ul>
          </div>
          <div className={styles.actions}>
            <Button
              size="compact-sm"
              variant="default"
              disabled={!hasAssignments}
              onClick={() => void copyText(mappingJson)}
            >
              {copyLabel}
            </Button>
            <Button
              size="compact-sm"
              variant="default"
              onClick={() => {
                clearUiAudition();
                setAudition(getUiAudition());
                resetCopyState();
              }}
            >
              Clear all
            </Button>
          </div>
          {copyState === "failed" && (
            <p className={styles.note} role="status">
              Clipboard is unavailable here. The mapping is selected in the textarea below - press
              Ctrl+C.
            </p>
          )}
        </>
      )}
    </section>
  );
}

function BattleSection() {
  const [variants, setVariants] = useState<Record<string, number>>({});
  const [muted, setMuted] = useState(isBattleMuted);

  useEffect(() => {
    preloadBattleSounds();
    let alive = true;
    void loadSampleIndex().then((data) => {
      if (!alive) return;
      const counts: Record<string, number> = {};
      for (const [name, files] of groupSampleFiles(data)) counts[name] = files.length;
      setVariants(counts);
    });
    return () => {
      alive = false;
    };
  }, []);

  return (
    <section className={styles.section} aria-label="Battle and map">
      <h2 className={styles.sectionTitle}>Battle and map</h2>
      <p className={styles.note}>
        Sample files when present (several are random variants), otherwise a WebAudio synth fallback.
      </p>
      {muted && (
        <div className={styles.hint}>
          <p role="status">
            Battle sounds are muted (the in-game battle mute) - Play stays silent until you unmute.
          </p>
          <Button
            size="compact-sm"
            onClick={() => {
              setBattleMuted(false);
              setMuted(false);
            }}
          >
            Unmute battle sounds
          </Button>
        </div>
      )}
      <div className={styles.cards}>
        {BATTLE_SOUNDS.map((sound) => {
          const count = variants[sound.name] ?? 0;
          return (
            <article key={sound.name} className={styles.row} aria-label={sound.name}>
              <Button
                size="compact-sm"
                aria-label={`Play ${sound.name}`}
                onClick={() => playWhenReady(() => playBattleSound(sound.name))}
              >
                ▶ Play
              </Button>
              <div className={styles.rowBody}>
                <code className={styles.soundName}>{sound.name}</code>
                <span className={styles.when}>{sound.label}</span>
                {count > 0 && (
                  <span className={styles.variants}>
                    {count === 1 ? "1 sample" : `${count} sample variants`}
                  </span>
                )}
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}

function VoicesSection({ manifest }: { manifest: AudioManifest | null }) {
  const [factionChoice, setFactionChoice] = useState<string | null>(null);
  const bank = useMemo(() => (manifest ? buildVoiceBank(manifest.voices) : null), [manifest]);
  const factions = useMemo(() => Object.keys(bank ?? {}), [bank]);
  const faction =
    factionChoice && factions.includes(factionChoice) ? factionChoice : (factions[0] ?? null);
  const categories = useMemo(() => {
    const byCategory = faction && bank ? bank[faction] : undefined;
    return byCategory ? Object.keys(byCategory).sort() : [];
  }, [bank, faction]);

  return (
    <section className={styles.section} aria-label="Faction voices">
      <h2 className={styles.sectionTitle}>Faction voices</h2>
      {manifest === null ? (
        <p className={styles.note}>Loading the audio manifest…</p>
      ) : (
        <>
          {factions.length === 0 ? (
            <p className={styles.note}>No voice files found in the audio manifest.</p>
          ) : (
            <>
              <div className={styles.chips} role="group" aria-label="Faction">
                {factions.map((id) => (
                  <ToggleChip
                    key={id}
                    checked={id === faction}
                    onChange={() => setFactionChoice(id)}
                    label={id}
                  />
                ))}
              </div>
              {faction && (
                <div className={styles.cards}>
                  {categories.map((category) => {
                    const files = bank?.[faction]?.[category] ?? [];
                    return (
                      <article
                        key={category}
                        className={styles.card}
                        aria-label={`${faction} ${category}`}
                      >
                        <header className={styles.cardHead}>
                          <code className={styles.soundName}>{category}</code>
                          <span className={styles.when}>
                            {files.length} {files.length === 1 ? "line" : "lines"}
                          </span>
                        </header>
                        <div className={styles.actions}>
                          <Button
                            size="compact-sm"
                            aria-label={`Play random ${faction} ${category} line`}
                            onClick={() => {
                              unlockAudio();
                              sayVoice(faction, category);
                            }}
                          >
                            ▶ Play random line
                          </Button>
                        </div>
                        <div className={styles.chips}>
                          {files.map((file) => {
                            const stem = file.replace(/\.[^.]+$/, "").toLowerCase();
                            return (
                              <Button
                                key={file}
                                size="compact-sm"
                                variant="default"
                                aria-label={`Play ${file}`}
                                onClick={() => {
                                  unlockAudio();
                                  sayVoice(faction, category, Math.random, stem);
                                }}
                              >
                                {file}
                              </Button>
                            );
                          })}
                        </div>
                      </article>
                    );
                  })}
                </div>
              )}
            </>
          )}
          {manifest.transmissions.length > 0 && (
            <article className={styles.card} aria-label="Transmissions">
              <header className={styles.cardHead}>
                <code className={styles.soundName}>transmissions</code>
                <span className={styles.when}>
                  {manifest.transmissions.length}{" "}
                  {manifest.transmissions.length === 1 ? "line" : "lines"} - radio messages from
                  other players and the Galactic Council
                </span>
              </header>
              <div className={styles.actions}>
                <Button
                  size="compact-sm"
                  aria-label="Play random transmission"
                  onClick={() => {
                    unlockAudio();
                    sayTransmission();
                  }}
                >
                  ▶ Play random transmission
                </Button>
              </div>
            </article>
          )}
        </>
      )}
    </section>
  );
}

const trackName = (url: string) => decodeURIComponent(url.split("/").pop() ?? url);

function MusicSection({ manifest }: { manifest: AudioManifest | null }) {
  const [mood, setMood] = useState<MusicMood>("ambient");
  const [playing, setPlaying] = useState<string | null>(null);
  const deck = useRef<HTMLAudioElement | null>(null);
  const playlists = useMemo(
    () => (manifest ? buildPlaylists(manifest.music) : null),
    [manifest],
  );
  const tracks = playlists ? tracksFor(playlists, mood) : [];
  const menuTheme = manifest ? findMenuTheme(manifest.music) : null;

  const stop = () => {
    deck.current?.pause();
    deck.current = null;
    stopMenuTheme();
    setPlaying(null);
  };

  useEffect(
    () => () => {
      deck.current?.pause();
      deck.current = null;
      stopMenuTheme();
    },
    [],
  );

  const play = (url: string) => {
    stop();
    unlockAudio();
    const el = new Audio(url);
    el.preload = "auto";
    connectMediaElement(el, "music");
    el.addEventListener("ended", () =>
      setPlaying((current) => (current === url ? null : current)),
    );
    deck.current = el;
    setPlaying(url);
    void Promise.resolve(el.play()).catch(() =>
      setPlaying((current) => (current === url ? null : current)),
    );
  };

  const playMenu = (url: string) => {
    stop();
    unlockAudio();
    setPlaying(url);
    playMenuTheme();
  };

  return (
    <section className={styles.section} aria-label="Music">
      <h2 className={styles.sectionTitle}>Music</h2>
      {manifest === null ? (
        <p className={styles.note}>Loading the audio manifest…</p>
      ) : (
        <>
          <div className={styles.chips}>
            <SegmentedControl
              aria-label="Music mood"
              data={MOODS}
              value={mood}
              onChange={(value) => {
                stop();
                setMood(value as MusicMood);
              }}
            />
            <Button size="compact-sm" variant="default" aria-label="Stop music" onClick={stop}>
              ■ Stop
            </Button>
          </div>
          {tracks.length === 0 ? (
            <p className={styles.note}>No tracks for this mood.</p>
          ) : (
            <ul className={styles.trackList}>
              {tracks.map((url) => (
                <li key={url} className={styles.track}>
                  <Button
                    size="compact-sm"
                    aria-label={`Play track ${trackName(url)}`}
                    onClick={() => play(url)}
                  >
                    ▶ Play
                  </Button>
                  <span>{trackName(url)}</span>
                  {playing === url && <span className={styles.variants}>playing</span>}
                </li>
              ))}
            </ul>
          )}
          {menuTheme && (
            <div className={styles.track}>
              <Button
                size="compact-sm"
                aria-label="Play menu theme"
                onClick={() => playMenu(menuTheme)}
              >
                ▶ Play
              </Button>
              <span>{trackName(menuTheme)}</span>
              <span className={styles.variants}>menu theme (loops in menu and setup screens)</span>
              {playing === menuTheme && <span className={styles.variants}>playing</span>}
            </div>
          )}
        </>
      )}
    </section>
  );
}

export function DevSoundsPage() {
  const themeClass = usePageThemeClass();
  const [manifest, setManifest] = useState<AudioManifest | null>(null);
  const audioState = useAudioContextState();

  useEffect(() => {
    let alive = true;
    void loadVoices().catch(() => undefined);
    void audioManifest()
      .then((data) => {
        if (alive) setManifest(data);
      })
      .catch(() => {
        if (alive) setManifest(EMPTY_MANIFEST);
      });
    return () => {
      alive = false;
    };
  }, []);

  // After a rebuild: refetch the manifest, drop cached set audio everywhere.
  const reloadSounds = () => {
    const fresh = refreshAudioManifest();
    refreshUiSounds();
    refreshBattleSounds();
    void fresh.then((data) => setManifest(data));
  };

  return (
    <div className={cx(styles.root, themeClass)}>
      <DevBackLink />
      <header className={styles.header}>
        <h1 className={styles.title}>Sounds</h1>
        <p className={styles.lead}>
          Every sound the game can make: interface sound candidates to audition and assign,
          interface synth recipes, battle and map SFX, faction voices and music. Dev-only: the
          shipped build has no /dev routes.
        </p>
        {audioState === "suspended" && (
          <div className={styles.hint}>
            <p role="status">Audio is still locked by the browser.</p>
            <Button size="compact-sm" onClick={() => unlockAudio()}>
              Unlock audio
            </Button>
          </div>
        )}
      </header>

      <main className={styles.content}>
        <SoundSetsSection manifest={manifest} onReloadSounds={reloadSounds} />
        <CandidatesSection manifest={manifest} />
        <section className={styles.section} aria-label="Interface">
          <h2 className={styles.sectionTitle}>Interface</h2>
          <p className={styles.note}>
            Synthesized in WebAudio from code recipes. Move a slider, press Play, then Copy recipe to
            paste the literal into uiSynthRecipes.ts.
          </p>
          <div className={styles.cards}>
            {UI_SOUNDS.map((entry) => (
              <InterfaceSoundCard key={entry.name} entry={entry} />
            ))}
          </div>
        </section>
        <BattleSection />
        <VoicesSection manifest={manifest} />
        <MusicSection manifest={manifest} />
      </main>
    </div>
  );
}
