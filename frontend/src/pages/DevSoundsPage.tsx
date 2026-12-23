/**
 * /dev/sounds (T-0846): every sound the game can make on one dev-only page.
 *
 * Sections: Interface (the 14 shipped role files, one Play button each), Battle and map
 * (`BATTLE_SOUNDS`), Faction voices (factions -> categories -> lines from the audio
 * manifest) and Music (moods -> tracks played on the "music" channel, stopped on leave).
 * The shipped build has no /dev routes.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import cx from "clsx";
import { Button, SegmentedControl, ToggleChip } from "@/ds";
import { usePageThemeClass } from "@/hooks/usePageThemeClass";
import {
  connectMediaElement,
  sharedAudioContext,
  unlockAudio,
} from "@/shared/audio/audioEngine";
import { audioManifest, type AudioManifest } from "@/shared/audio/audioManifest";
import {
  buildPlaylists,
  findMenuTheme,
  playMenuTheme,
  stopMenuTheme,
  tracksFor,
  type MusicMood,
} from "@/shared/audio/music";
import { UI_SOUND_ROLES, playUi, type UiSound } from "@/shared/audio/uiSounds";
import { buildVoiceBank, loadVoices, sayTransmission, sayVoice } from "@/shared/audio/voices";
import {
  BATTLE_SOUNDS,
  groupSampleFiles,
  isBattleMuted,
  loadSampleIndex,
  playBattleSound,
  preloadBattleSounds,
  setBattleMuted,
} from "@/domains/battle/battleSound";
import { DevBackLink } from "./DevBackLink";
import styles from "./DevSoundsPage.module.css";

const EMPTY_MANIFEST: AudioManifest = { voices: {}, transmissions: [], music: {} };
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

/** When each interface sound plays (one sound per action; see `uiSounds.ts`). */
const UI_WHEN: Record<UiSound, string> = {
  hover: "Mouse over a gold (main) button",
  click: "Click a button, link or control",
  select: "A tab, radio, option or dropdown",
  toggleOn: "A switch or checkbox turned on",
  toggleOff: "A switch or checkbox turned off",
  confirm: "A main (gold) button",
  close: "Cancel, close, back, dismiss",
  error: "An action was refused",
  draw: "A card is drawn",
  drop: "A card is dropped to play",
  activate: "A system is activated; a phase changes",
  notify: "A prompt needs your attention",
  turn: "It becomes your turn",
  tech: "A technology is researched; a relic is revealed",
};

function InterfaceSection() {
  return (
    <section className={styles.section} aria-label="Interface">
      <h2 className={styles.sectionTitle}>Interface</h2>
      <p className={styles.note}>
        The game's own quiet sounds: one file per role in assets/extra/sfx/ui/, rendered by
        scripts/render_ui_sounds.py.
      </p>
      <div className={styles.cards}>
        {UI_SOUND_ROLES.map((role) => (
          <article key={role} className={styles.row} aria-label={role}>
            <Button
              size="compact-sm"
              aria-label={`Play ${role}`}
              onClick={() => playWhenReady(() => playUi(role))}
            >
              ▶ Play
            </Button>
            <div className={styles.rowBody}>
              <code className={styles.soundName}>{role}</code>
              <span className={styles.when}>{UI_WHEN[role]}</span>
            </div>
          </article>
        ))}
      </div>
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

  return (
    <div className={cx(styles.root, themeClass)}>
      <DevBackLink />
      <header className={styles.header}>
        <h1 className={styles.title}>Sounds</h1>
        <p className={styles.lead}>
          Every sound the game can make: the 14 interface sounds, battle and map SFX, faction
          voices and music. Dev-only: the shipped build has no /dev routes.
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
        <InterfaceSection />
        <BattleSection />
        <VoicesSection manifest={manifest} />
        <MusicSection manifest={manifest} />
      </main>
    </div>
  );
}
