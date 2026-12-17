// Opening game screen: shows after "Start game" (the game already exists) and
// before the first strategy-phase transition.
//
// Layout (top to bottom): "Twilight Imperium" title -> slowly scrolling chronicle
// crawl -> spotlight or faction roster -> "Begin". From ~3 s each seated faction
// takes the spotlight in turn (portrait, home planet globe(s), second quote, dossier,
// player and human/bot); once the schedule settles the cards fill the roster row.
//
// Controls: Skip / Esc / Enter / Space end the intro at any time. The intro never
// stops itself - after the text arrives it waits for Begin. Under
// `prefers-reduced-motion` the text stands still and everything is settled at once.

import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
} from "react";
import { createPortal } from "react-dom";
import { buttonClass } from "@/ds";
import { portraitCandidates, useFactionAccent } from "./FactionBackdrop";
import { attribution, quoted } from "@/entities/lore/typography";
import { artStyle, globeRadiusOf } from "@/entities/lookup/planetTileArt";
import type { IntroPlayer } from "./introPlayers";
import {
  homePlanetArt,
  loreQuote,
  parseDossier,
  secondQuote,
  spotlightSeconds,
  type IntroDossier,
  type IntroHomePlanet,
} from "./introDossier";
import { useIntroSpotlight } from "./useIntroSpotlight";
import { prefersReducedMotion } from "@/shared/motion/motionPolicy";
import styles from "./GameIntro.module.css";

/** Kolory graczy → CSS (tylko prezentacja; spójne z krokiem „Gracze"). */
const COLOR_SWATCH: Record<string, string> = {
  red: "#d94a4a",
  green: "#49a14a",
  white: "#e8e8e8",
  blue: "#4a7fd9",
  purple: "#9a4ad9",
  yellow: "#e0c23a",
};

/**
 * Muzyka tła (`/intro/background.mp3`, 1:50) gra od startu planszy. Crawl jest do niej
 * dopasowany: tekst dojeżdża na miejsce (hasło „Pax Magnifica") dokładnie w chwili końca
 * utworu, więc czas przewijania wynika z długości muzyki, a nie ze stałej prędkości.
 */
const MUSIC_SRC = "/intro/background.mp3";
const MUSIC_SECONDS = 110;
const MUSIC_VOLUME = 1;
/** Narrator (`/intro/final.mp3`, 1:35) czyta kronikę; wchodzi 5 s po starcie planszy. */
const NARRATOR_SRC = "/intro/final.mp3";
const NARRATOR_VOLUME = 1;
const NARRATOR_DELAY_S = 5;
/** Start przewijania (s) — MUSI być równy opóźnieniu `--t-crawl-delay` w CSS. */
const CRAWL_DELAY_S = 2.4;
/** Gdzie (ułamek wysokości okna) zatrzymuje się dolny brzeg tekstu po dojechaniu. */
const CRAWL_REST_FRACTION = 0.6;
/** Czas wygaszenia treści przed przejściem do gry (ms) — zgodny z CSS `.leaving`. */
const LEAVE_MS = 700;

/** Kronika, od której zaczyna się rozgrywka (cytat z gry — oryginał, bez tłumaczenia). */
const CHRONICLE: string[] = [
  "The Twilight Wars continued for centuries, but no race was powerful enough to seize the throne and risk suffering a similar fate as the Emperor. Slowly, the strength of great civilizations failed as their economies crumbled and as knowledge and technology was lost in the destruction and strain of long war.",
  "And so the Age of Twilight ended in a slow whisper. The time that followed, now known as the Dark Years, was a period of economic, cultural, and intellectual collapse. The Great Races retreated into their own small, safe areas of space, abandoning what they could no longer hold by force. After several millennia, the Dark Years came to an end, and a calm but uncertain period of rebuilding began.",
  "As I write this, the Great Races of the galaxy have regained elements of their former strength. Here on Mecatol Rex, the Galactic Council is growing in influence once more, while civilizations new and old, are re-colonizing the neighboring systems abandoned during the Dark Years.",
  "The day will soon come when a new Empire will rise. For the sake of all, may the new Emperor have not only the power to seize the throne, but the strength to conquer the peace. If not, I fear that a sea of desolation will drown us all.",
];

const CHRONICLE_AUTHOR =
  "Mahthom Iq Seerva, Winnaran keeper of the Custodian Chronicle";

export interface GameIntroProps {
  players: IntroPlayer[];
  /** Wywoływane po zakończeniu (Begin / Skip) i wygaszeniu treści. */
  onFinish: () => void;
}

/**
 * Pełnoekranowa plansza otwierająca. Renderowana w portalu na `document.body`, bo
 * przodkowie kreatora mają `transform` (deck menu), który psuje `position: fixed`.
 */
export default function GameIntro({ players, onFinish }: GameIntroProps) {
  const reduced = useRef(prefersReducedMotion()).current;
  // Czy tekst dojechał na miejsce (pokazuje „Begin").
  const [arrived, setArrived] = useState(reduced);
  const [leaving, setLeaving] = useState(false);
  const finishedRef = useRef(false);
  const { active, settled } = useIntroSpotlight(
    players.length,
    reduced,
    leaving,
  );
  const spotlightPlayer =
    active >= 0 && active < players.length ? players[active] : null;
  // Roster card reopened by the player (index), shown as the band above the roster.
  const [shown, setShown] = useState<number | null>(null);
  const shownPlayer =
    settled && shown !== null && shown < players.length ? players[shown] : null;
  // Read by the window keydown handler (Esc closes the band first).
  const shownRef = useRef(false);
  useEffect(() => {
    shownRef.current = shownPlayer !== null;
  }, [shownPlayer]);

  // Dźwięk: muzyka od razu, narrator razem z początkiem crawl. Brak pliku albo
  // zablokowany autoplay = cisza (intro działa dalej). Cleanup zatrzymuje oba tory.
  //
  // WAŻNE (bug „muzyka czasem za cicho"): oba tory idą przez JEDEN graf Web Audio
  // (`AudioContext` + `GainNode` na każdy tor → wspólne wyjście). Dwa niezależne elementy
  // <audio> potrafiły być losowo ściszane przez automatyczne „duckowanie" przeglądarki/OS,
  // gdy ruszał drugi tor (narrator) — stąd wrażenie, że muzyka raz jest głośniej, raz
  // ciszej. W jednym grafie nie ma duckowania między torami, a głośność sterujemy sami
  // przez gain. Gdy Web Audio jest niedostępne, degradujemy do `element.volume`.
  const audioRef = useRef<HTMLAudioElement[]>([]);
  const gainRef = useRef<GainNode[]>([]);
  const ctxRef = useRef<AudioContext | null>(null);
  useEffect(() => {
    const music = new Audio(MUSIC_SRC);
    music.crossOrigin = "anonymous";
    const narrator = new Audio(NARRATOR_SRC);
    narrator.crossOrigin = "anonymous";
    audioRef.current = [music, narrator];

    // Graf Web Audio: element → gain → wyjście. Fallback: sam `element.volume`.
    type WindowWithWebkitAudio = Window &
      typeof globalThis & { webkitAudioContext?: typeof AudioContext };
    const Ctx =
      window.AudioContext ??
      (window as WindowWithWebkitAudio).webkitAudioContext;
    let musicGain: GainNode | null = null;
    if (Ctx) {
      try {
        const ctx = new Ctx();
        ctxRef.current = ctx;
        musicGain = ctx.createGain();
        musicGain.gain.value = MUSIC_VOLUME;
        const narratorGain = ctx.createGain();
        narratorGain.gain.value = NARRATOR_VOLUME;
        ctx.createMediaElementSource(music).connect(musicGain).connect(ctx.destination);
        ctx
          .createMediaElementSource(narrator)
          .connect(narratorGain)
          .connect(ctx.destination);
        gainRef.current = [musicGain, narratorGain];
        // Intro pojawia się PO kliknięciu „Start game", więc gest użytkownika już był —
        // `resume()` powinien przejść. Gdyby kontekst wstał zawieszony, i tak próbujemy.
        void ctx.resume().catch(() => undefined);
      } catch {
        ctxRef.current = null;
        gainRef.current = [];
      }
    }
    // Bez Web Audio (lub przy błędzie grafu) steruj głośnością na elementach.
    if (gainRef.current.length === 0) {
      music.volume = MUSIC_VOLUME;
      narrator.volume = NARRATOR_VOLUME;
    }

    const play = (a: HTMLAudioElement) => void a.play().catch(() => undefined);
    play(music);
    const timer = window.setTimeout(
      () => play(narrator),
      reduced ? 0 : NARRATOR_DELAY_S * 1000,
    );
    return () => {
      window.clearTimeout(timer);
      music.pause();
      narrator.pause();
      audioRef.current = [];
      gainRef.current = [];
      const ctx = ctxRef.current;
      ctxRef.current = null;
      if (ctx) void ctx.close().catch(() => undefined);
    };
  }, [reduced]);

  const finish = useCallback(() => {
    if (finishedRef.current) return;
    finishedRef.current = true;
    setLeaving(true);
    // Dźwięk cichnie razem z wygaszaniem treści. Gdy jest graf Web Audio, ściszamy przez
    // `gain` (jedno źródło prawdy o głośności); inaczej przez `element.volume`.
    const gains = gainRef.current;
    const tracks = audioRef.current;
    const useGain = gains.length > 0;
    const startValues = useGain
      ? gains.map((g) => g.gain.value)
      : tracks.map((a) => a.volume);
    const steps = 14;
    let step = 0;
    const fade = window.setInterval(() => {
      step += 1;
      const factor = Math.max(0, 1 - step / steps);
      if (useGain) {
        gains.forEach((g, i) => {
          g.gain.value = startValues[i] * factor;
        });
      } else {
        tracks.forEach((a, i) => {
          a.volume = Math.max(0, startValues[i] * factor);
        });
      }
      if (step >= steps) window.clearInterval(fade);
    }, LEAVE_MS / steps);
    window.setTimeout(onFinish, reduced ? 0 : LEAVE_MS);
  }, [onFinish, reduced]);

  // Skróty: Esc / Enter / Spacja kończą intro (też w trakcie crawl).
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      // A reopened band closes on Esc instead of ending the intro.
      if (e.key === "Escape" && shownRef.current) {
        e.preventDefault();
        setShown(null);
        return;
      }
      // Enter/Space on a roster card or the band's close button act on that
      // button (native click), not "end the intro".
      if (
        (e.key === "Enter" || e.key === " ") &&
        e.target instanceof Element &&
        e.target.closest("[data-intro-local]")
      ) {
        return;
      }
      if (e.key === "Escape" || e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        finish();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [finish]);

  return createPortal(
    <div
      className={`${styles.overlay} ${leaving ? styles.leaving : ""}`}
      role="dialog"
      aria-modal="true"
      aria-label="Game introduction"
    >
      <div className={styles.content}>
        <header className={styles.titleBlock}>
          <h1 className={styles.title}>Twilight Imperium</h1>
          <span className={styles.titleRule} aria-hidden />
          <p className={styles.edition}>Fourth Edition</p>
        </header>

        <Crawl
          reduced={reduced}
          onArrived={() => setArrived(true)}
        />

        {/* Reopened band: floats over the crawl zone (the crawl rests on its
            motto by then), so the roster below never moves (T-0614 #4/#5). */}
        {shownPlayer && (
          <div className={styles.reopenLayer}>
            <Spotlight
              key={shownPlayer.id}
              player={shownPlayer}
              index={shown ?? 0}
              total={players.length}
              reopened
            />
            {/* The whole layer closes the band: a real button over it (last
                child, paints on top), reachable by keyboard. */}
            <button
              type="button"
              className={styles.reopenClose}
              data-intro-local=""
              aria-label={`Close ${shownPlayer.faction.name}`}
              onClick={() => setShown(null)}
            />
          </div>
        )}

        <div className={styles.rosterSlot}>
          {spotlightPlayer ? (
            <Spotlight
              key={spotlightPlayer.id}
              player={spotlightPlayer}
              index={active}
              total={players.length}
              slotSeconds={spotlightSeconds(players.length)}
            />
          ) : settled ? (
            <ul className={styles.roster} aria-label="Factions in this game">
              {players.map((player, index) => (
                <RosterCard
                  key={player.id}
                  player={player}
                  index={index}
                  selected={shown === index}
                  onToggle={() =>
                    setShown((current) => (current === index ? null : index))
                  }
                />
              ))}
            </ul>
          ) : null}
        </div>

        <div className={styles.footer}>
          {arrived && (
            <button
              type="button"
              className={buttonClass("primary", "lg", styles.begin)}
              onClick={finish}
              autoFocus
            >
              Begin
            </button>
          )}
        </div>
      </div>

      <button type="button" className={buttonClass("default", "md", styles.skip)} onClick={finish}>
        Skip
      </button>
    </div>,
    document.body,
  );
}

/**
 * Przewijany tekst kroniki. Po zmierzeniu okna i treści wylicza trasę (od dołu okna do
 * pozycji spoczynku); czas = długość muzyki minus opóźnienie startu, więc koniec
 * przewijania pokrywa się z końcem utworu. Zmienne CSS `--from/--to/--dur` czyta animacja `crawl`.
 */
function Crawl({
  reduced,
  onArrived,
}: {
  reduced: boolean;
  onArrived: () => void;
}) {
  const boxRef = useRef<HTMLDivElement>(null);
  const textRef = useRef<HTMLDivElement>(null);
  const outroRef = useRef<HTMLDivElement>(null);
  const [route, setRoute] = useState<{
    from: number;
    to: number;
    dur: number;
  } | null>(null);

  useLayoutEffect(() => {
    if (reduced) return;
    const measure = () => {
      const box = boxRef.current;
      const text = textRef.current;
      if (!box || !text) return;
      const h = box.clientHeight;
      const from = h;
      // Rest: text bottom at CRAWL_REST_FRACTION of the box, but never so high
      // that the end card (mottos) starts above the box top - it would be cut
      // right under the title (T-0614 attempt 3). With a short box the end card
      // is centred in it instead (its size follows the box, see `.motto`).
      const outroH = outroRef.current?.offsetHeight ?? 0;
      const restBottom = Math.max(h * CRAWL_REST_FRACTION, (h + outroH) / 2);
      const to = restBottom - text.scrollHeight;
      setRoute((prev) => {
        // Pomiar po załadowaniu fontów bywa o piksele inny — nie restartuj animacji.
        if (prev && Math.abs(prev.to - to) < 24 && Math.abs(prev.from - from) < 24) {
          return prev;
        }
        return { from, to, dur: MUSIC_SECONDS - CRAWL_DELAY_S };
      });
    };
    measure();
    // Fonty (Ambroise/serif) zmieniają wysokość tekstu — zmierz ponownie po ich załadowaniu.
    void document.fonts?.ready.then(measure);
  }, [reduced]);

  const style = route
    ? ({
        "--from": `${route.from}px`,
        "--to": `${route.to}px`,
        "--dur": `${route.dur}s`,
        "--t-crawl-delay": `${CRAWL_DELAY_S}s`,
      } as CSSProperties)
    : undefined;

  return (
    <div
      ref={boxRef}
      className={`${styles.crawlBox} ${reduced ? styles.crawlStatic : ""}`}
    >
      <div
        ref={textRef}
        className={`${styles.crawlText} ${route ? styles.crawlRunning : ""}`}
        style={style}
        onAnimationEnd={(e) => {
          if (e.animationName.includes("crawl")) onArrived();
        }}
      >
        <p className={styles.chronicleLabel}>The Custodian Chronicle</p>
        {CHRONICLE.map((paragraph) => (
          <p key={paragraph.slice(0, 24)} className={styles.paragraph}>
            {paragraph}
          </p>
        ))}
        <p className={styles.author}>— {CHRONICLE_AUTHOR}</p>

        <div ref={outroRef} className={styles.outro}>
          <p className={styles.motto}>Pax Magnifica</p>
          <p className={styles.motto}>Bellum Gloriosum</p>
          <p className={styles.outroLine}>The Strategy Phase begins</p>
        </div>
      </div>
    </div>
  );
}

/** Portrait image with fallback chain (own file -> hero -> faction icon). */
function PortraitImage({
  faction,
  portraitClass,
  iconClass,
}: {
  faction: IntroPlayer["faction"];
  portraitClass: string;
  iconClass: string;
}) {
  const sources = useMemo(() => portraitCandidates(faction), [faction]);
  const [sourceIndex, setSourceIndex] = useState(0);
  if (sourceIndex >= sources.length) return null;
  const isIcon = sourceIndex === sources.length - 1;
  return (
    <img
      key={sources[sourceIndex]}
      src={sources[sourceIndex]}
      alt=""
      className={isIcon ? iconClass : portraitClass}
      onError={() => setSourceIndex((i) => i + 1)}
    />
  );
}

/**
 * Scale of the smaller globes beside the first one (multi-planet homes such as
 * Hacan or Jol-Nar): clearly secondary, still large enough to read as planets.
 */
const MOON_SCALE = 0.55;

/**
 * Largest upscale of the tile art inside a globe. Tile art is small (a planet
 * is ~110 source px across) and visibly soft past this, so a globe whose
 * planet is small on its tile is capped instead of blown up (T-0614 shots).
 */
const MAX_ART_UPSCALE = 1.25;

/**
 * Home planet cropped from its tile as a round globe with its name below. The
 * whole figure disappears when the image fails (no empty frame). `secondary`
 * renders the smaller size used beside the first planet. Once the image has
 * loaded, the globe is capped so the art is never upscaled past
 * `MAX_ART_UPSCALE` of its real pixels (tile files differ in size).
 */
function PlanetGlobe({
  planet,
  secondary = false,
}: {
  planet: IntroHomePlanet;
  secondary?: boolean;
}) {
  const [failed, setFailed] = useState(false);
  const [maxR, setMaxR] = useState<number | null>(null);
  if (failed) return null;
  const fullR = globeRadiusOf(planet.art);
  const baseR = secondary ? Math.round(fullR * MOON_SCALE) : fullR;
  const globeR = maxR === null ? baseR : Math.min(baseR, maxR);
  return (
    <figure
      className={`${styles.planet} ${secondary ? styles.planetSecondary : ""}`}
    >
      <div
        className={styles.globe}
        role="img"
        aria-label={planet.name}
        style={{ width: globeR * 2, height: globeR * 2 }}
      >
        <img
          src={planet.art.src}
          alt=""
          className={styles.globeImg}
          style={artStyle(planet.art, globeR)}
          onLoad={(e) => {
            const natural = e.currentTarget.naturalWidth;
            // Rendered image width per 1 px of globe radius.
            const perRadius = parseFloat(String(artStyle(planet.art, 1).width));
            if (natural > 0 && perRadius > 0) {
              setMaxR(Math.floor((MAX_ART_UPSCALE * natural) / perRadius));
            }
          }}
          onError={() => setFailed(true)}
        />
      </div>
      <figcaption className={styles.planetName} aria-hidden>
        {planet.name}
      </figcaption>
    </figure>
  );
}

/** Dossier: an intelligence file card - location title plus label/value rows. */
function DossierPanel({ dossier }: { dossier: IntroDossier }) {
  return (
    <div className={styles.spotlightDossier}>
      <p className={styles.dossierTab} aria-hidden>
        Intelligence file
      </p>
      <h3 className={styles.dossierTitle}>{dossier.title}</h3>
      <dl className={styles.dossierList}>
        {dossier.rows.map((row, index) => (
          <div
            key={`${row.label}-${index}`}
            className={styles.dossierRow}
            style={{ "--r": index } as CSSProperties}
          >
            <dt>{row.label}</dt>
            <dd>{row.value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

/**
 * One faction on the centre stage, laid out as one horizontal band under the
 * crawl: portrait | home planet globe(s) | name, player and the second quote |
 * dossier card. `slotSeconds` times the exit fade at the end of the slot.
 * `reopened`: the same band shown again from a roster card - no exit fade,
 * a short entrance, sized to the layer above the roster.
 */
function Spotlight({
  player,
  index,
  total,
  slotSeconds,
  reopened = false,
}: {
  player: IntroPlayer;
  index: number;
  total: number;
  slotSeconds?: number;
  reopened?: boolean;
}) {
  const faction = player.faction;
  const accent = useFactionAccent(faction.id);
  const planets = useMemo(() => homePlanetArt(faction), [faction]);
  const [mainPlanet, ...moons] = planets;
  // Only the second quote here: the lore quote is the roster card's (user 2026-12-16).
  const quote = secondQuote(loreQuote(faction.id)?.text, faction.quotes);
  const dossier = parseDossier(faction.information);
  const swatch = player.color ? COLOR_SWATCH[player.color] : undefined;
  // No quote and no dossier (e.g. a DS faction): a compact emblem band
  // centred on the name instead of a wide band with an empty right half.
  const compact = !quote && !dossier;

  return (
    <section
      className={[
        styles.spotlight,
        compact ? styles.spotlightCompact : "",
        reopened ? styles.spotlightReopen : "",
      ].join(" ")}
      role="region"
      aria-label={faction.name}
      style={
        {
          "--accent": accent,
          ...(slotSeconds ? { "--slot": `${slotSeconds}s` } : {}),
        } as CSSProperties
      }
    >
      <div className={styles.spotlightPortrait} aria-hidden>
        <PortraitImage
          faction={faction}
          portraitClass={styles.spotlightPortraitImg}
          iconClass={styles.spotlightPortraitIcon}
        />
      </div>
      {mainPlanet && (
        <div className={styles.spotlightPlanets}>
          <PlanetGlobe planet={mainPlanet} />
          {moons.length > 0 && (
            <div className={styles.planetMoons}>
              {moons.map((planet) => (
                <PlanetGlobe key={planet.id} planet={planet} secondary />
              ))}
            </div>
          )}
        </div>
      )}
      <div className={styles.spotlightBody}>
        <p className={styles.spotlightKicker}>
          Delegation {index + 1} of {total}
        </p>
        <h2 className={styles.spotlightName}>{faction.name}</h2>
        <p className={styles.spotlightPlayer}>
          <span
            className={styles.cardDot}
            aria-hidden
            style={
              swatch ? ({ "--player": swatch } as CSSProperties) : undefined
            }
          />
          <span className={styles.spotlightPlayerName}>{player.name}</span>
          <span className={styles.spotlightControl}>
            {player.isBot
              ? `Bot${player.difficulty ? ` · ${player.difficulty}` : ""}`
              : "Human"}
          </span>
        </p>
        <span className={styles.spotlightRule} aria-hidden />
        {quote && (
          <blockquote className={styles.spotlightQuote}>
            {quoted(quote.text)}
            {quote.author && (
              <footer className={styles.spotlightAuthor}>
                {attribution(quote.author)}
              </footer>
            )}
          </blockquote>
        )}
      </div>
      {dossier && <DossierPanel dossier={dossier} />}
    </section>
  );
}

/** Karta jednej frakcji: portret (z łańcuchem zapasowym), nazwa, gracz, człowiek/bot. */
function RosterCard({
  player,
  index,
  selected,
  onToggle,
}: {
  player: IntroPlayer;
  index: number;
  selected: boolean;
  onToggle: () => void;
}) {
  const accent = useFactionAccent(player.faction.id);
  const swatch = player.color ? COLOR_SWATCH[player.color] : undefined;
  const quote = loreQuote(player.faction.id);

  return (
    <li
      className={`${styles.card} ${selected ? styles.cardSelected : ""}`}
      style={
        {
          "--accent": accent,
          "--i": index,
          ...(swatch ? { "--player": swatch } : {}),
        } as CSSProperties
      }
    >
      <div className={styles.cardArt} aria-hidden>
        <PortraitImage
          faction={player.faction}
          portraitClass={styles.cardPortrait}
          iconClass={styles.cardIcon}
        />
        <img
          src={`/static/factions/${player.faction.id}.png`}
          alt=""
          className={styles.cardCrest}
          onError={(e) => {
            e.currentTarget.style.display = "none";
          }}
        />
      </div>
      <div className={styles.cardInfo}>
        <h2 className={styles.cardFaction}>{player.faction.name}</h2>
        {quote && (
          <blockquote className={styles.cardQuote}>
            {quoted(quote.text)}
            {quote.author && (
              <footer className={styles.cardAuthor}>
                {attribution(quote.author)}
              </footer>
            )}
          </blockquote>
        )}
        <p className={styles.cardPlayer}>
          <span className={styles.cardDot} aria-hidden />
          {player.name}
        </p>
        <p className={styles.cardControl}>
          {player.isBot
            ? `Bot${player.difficulty ? ` · ${player.difficulty}` : ""}`
            : "Human"}
        </p>
      </div>
      {/* Whole-card hit area (last child, so it paints above the content):
          a real button, toggles this faction's band above the roster. */}
      <button
        type="button"
        className={styles.cardHit}
        data-intro-local=""
        aria-label={`Show ${player.faction.name}`}
        aria-pressed={selected}
        onClick={onToggle}
      />
    </li>
  );
}
