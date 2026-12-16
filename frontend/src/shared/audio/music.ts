/**
 * Background music: mood-based playlists from `assets/music/` (outside the repo),
 * shuffled without repeats per cycle and crossfaded across two `<audio>` decks.
 *
 * Moods (`setMusicMood`): `battle` during active combat/invasion, `agenda` during the
 * agenda phase, and `ambient` otherwise. Subfolders `assets/music/<name>/` map by
 * folder name (`musicMoodOf`); root files and unrecognized folders map to `ambient`.
 * When a mood folder has no tracks, playback falls back to `ambient`, then any track.
 */
import { audioTime, connectMediaElement, unlockAudio } from "./audioEngine";
import { audioManifest, musicUrl } from "./audioManifest";
import { channelVolume } from "./audioSettings";

/**
 * Menu theme: `main theme.*` (also `main_theme`, `maintheme`) — loops in menu and
 * setup screens (`MenuMusic`), excluded from in-game mood playlists.
 */
export const MENU_THEME = /^main[\s_-]?theme\.[a-z0-9]+$/i;

export type MusicMood = "ambient" | "battle" | "agenda";

/** Maps an `assets/music/<folder>/` name to a music mood. */
export function musicMoodOf(folder: string): MusicMood {
  const name = folder.toLowerCase();
  if (/^(bitw|battle|combat|walk|war|fight)/.test(name)) return "battle";
  if (/^(agend|rada|council|napi|tension|polit)/.test(name)) return "agenda";
  return "ambient";
}

export type Playlists = Record<MusicMood, string[]>;

/** Groups manifest tracks into mood playlists, excluding the menu theme. */
export function buildPlaylists(music: Record<string, string[]>): Playlists {
  const lists: Playlists = { ambient: [], battle: [], agenda: [] };
  for (const [folder, files] of Object.entries(music)) {
    const mood = folder ? musicMoodOf(folder) : "ambient";
    lists[mood].push(
      ...files.filter((f) => !MENU_THEME.test(f)).map((f) => musicUrl(folder, f)),
    );
  }
  return lists;
}

/** Resolves the active track pool for a mood with fallback to ambient or any track. */
export function tracksFor(lists: Playlists, mood: MusicMood): string[] {
  if (lists[mood].length) return lists[mood];
  if (lists.ambient.length) return lists.ambient;
  return [...lists.battle, ...lists.agenda];
}

/** Adres motywu menu (pierwszy pasujący plik) albo null (eksport dla testów). */
export function findMenuTheme(music: Record<string, string[]>): string | null {
  for (const [folder, files] of Object.entries(music)) {
    const file = files.find((f) => MENU_THEME.test(f));
    if (file) return musicUrl(folder, file);
  }
  return null;
}

const FADE_S = 2.5;
/** Motyw menu ciszej niż muzyka w grze (decyzja użytkownika) — mnożnik poziomu kanału „music”. */
const MENU_GAIN = 0.25;

type Deck = { el: HTMLAudioElement; gain: GainNode | null; fadeTimer?: number };

let lists: Playlists | null = null;
let decks: Deck[] = [];
let active = -1;
let mood: MusicMood = "ambient";
let playingMood: MusicMood | null = null;
let started = false;
/** Per-mood shuffle bag so every track plays once before reshuffling. */
const bags = new Map<MusicMood, string[]>();

function shuffle<T>(list: T[]): T[] {
  const out = [...list];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

function nextTrack(forMood: MusicMood): string | null {
  if (!lists) return null;
  const pool = tracksFor(lists, forMood);
  if (pool.length === 0) return null;
  let bag = bags.get(forMood);
  if (!bag || bag.length === 0) {
    bag = shuffle(pool);
    bags.set(forMood, bag);
  }
  return bag.shift() ?? null;
}

function makeDeck(): Deck {
  const el = new Audio();
  el.preload = "auto";
  el.crossOrigin = "anonymous";
  const gain = connectMediaElement(el, "music");
  if (gain) gain.gain.value = 0;
  el.addEventListener("ended", () => {
    if (decks[active]?.el === el) playNext(mood);
  });
  el.addEventListener("error", () => {
    if (decks[active]?.el === el) setTimeout(() => playNext(mood), 1000);
  });
  return { el, gain };
}

function fade(deck: Deck, to: number): void {
  if (deck.fadeTimer !== undefined) {
    clearTimeout(deck.fadeTimer);
    deck.fadeTimer = undefined;
  }
  if (deck.gain) {
    const t = audioTime();
    deck.gain.gain.cancelScheduledValues(t);
    deck.gain.gain.setValueAtTime(deck.gain.gain.value, t);
    deck.gain.gain.linearRampToValueAtTime(to, t + FADE_S);
  } else {
    deck.el.volume = to * channelVolume("music");
  }
  if (to === 0) {
    deck.fadeTimer = window.setTimeout(() => {
      deck.fadeTimer = undefined;
      deck.el.pause();
    }, FADE_S * 1000 + 100);
  }
}

function playNext(forMood: MusicMood): void {
  const url = nextTrack(forMood);
  if (!url) return;
  if (decks.length === 0) decks = [makeDeck(), makeDeck()];
  const previous = decks[active];
  active = (active + 1) % decks.length;
  const deck = decks[active];
  if (deck.fadeTimer !== undefined) {
    clearTimeout(deck.fadeTimer);
    deck.fadeTimer = undefined;
  }
  deck.el.src = url;
  playingMood = forMood;
  void deck.el.play().then(
    () => fade(deck, 1),
    () => {
      // Autoplay blocked (no user gesture yet) — retry on next `startMusic`.
      started = false;
      playingMood = null;
    },
  );
  if (previous && previous !== deck) fade(previous, 0);
}

/** Starts mood music (call on user gesture). No-op if `assets/music/` is empty. */
export function startMusic(): void {
  if (started) return;
  started = true;
  unlockAudio();
  stopMenuTheme();
  void audioManifest().then((m) => {
    if (!started) return;
    lists = buildPlaylists(m.music);
    playNext(mood);
  });
}

/** Switches mood, crossfading to a track from the new pool when it differs. */
export function setMusicMood(next: MusicMood): void {
  mood = next;
  if (!started || !lists || playingMood === null) return;
  const samePool = tracksFor(lists, next) === tracksFor(lists, playingMood);
  if (playingMood !== next && !samePool) playNext(next);
  else playingMood = next;
}

/** Pomija bieżący utwór. */
export function skipTrack(): void {
  if (started) playNext(mood);
}

export function stopMusic(): void {
  for (const deck of decks) {
    if (deck.fadeTimer !== undefined) {
      clearTimeout(deck.fadeTimer);
      deck.fadeTimer = undefined;
    }
    deck.el.pause();
  }
  started = false;
  playingMood = null;
}

// ── Motyw menu ──────────────────────────────────────────────────────────────

let menuDeck: Deck | null = null;
let menuWanted = false;

/**
 * Motyw menu w pętli (menu, lobby, kreator gry). Gdy przeglądarka blokuje autoodtwarzanie,
 * rusza przy pierwszym kliknięciu/klawiszu. Bez pliku `main theme.*` — nic się nie dzieje.
 */
export function playMenuTheme(): void {
  menuWanted = true;
  void audioManifest().then((m) => {
    const url = findMenuTheme(m.music);
    if (!url || !menuWanted) return;
    if (!menuDeck) {
      const el = new Audio();
      el.loop = true;
      el.preload = "auto";
      el.crossOrigin = "anonymous";
      const gain = connectMediaElement(el, "music");
      if (gain) gain.gain.value = 0;
      menuDeck = { el, gain };
    }
    const deck = menuDeck;
    if (!deck.el.src.endsWith(url)) deck.el.src = url;
    const tryPlay = () => {
      if (!menuWanted) return;
      // Kontekst WebAudio (przez który idzie <audio>) też musi być wznowiony — inaczej cisza.
      unlockAudio();
      void deck.el.play().then(
        () => fade(deck, MENU_GAIN),
        () => {
          const retry = () => {
            document.removeEventListener("pointerdown", retry, true);
            document.removeEventListener("keydown", retry, true);
            tryPlay();
          };
          document.addEventListener("pointerdown", retry, true);
          document.addEventListener("keydown", retry, true);
        },
      );
    };
    tryPlay();
  });
}

/** Wygasza motyw menu (wejście do gry). */
export function stopMenuTheme(): void {
  menuWanted = false;
  if (menuDeck && !menuDeck.el.paused) fade(menuDeck, 0);
}
