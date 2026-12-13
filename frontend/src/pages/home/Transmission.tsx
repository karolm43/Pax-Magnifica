/*
 * "Incoming transmission" hero broadcast (T-0472).
 *
 * A faction portrait anchored LEFT (the art is composed for the left side),
 * fading out to the right over the menu's own background art
 * (`/static/extra/main_menu.jpg` on StartScreen's `.root`, which this layer
 * never covers — the root here is transparent), a channel label,
 * the faction quote decoding in letter by letter, an optional real voice clip
 * on click, and prev/next channel switching with a static/scanline cut. The
 * channel also advances on its own every ~12 s while idle (paused on
 * hover/focus and under reduced motion; auto-advance never plays sound).
 *
 * Reuses: `portraitCandidates` + `useFactionAccent` (FactionBackdrop),
 * `FACTION_LORE`/`getFactionLore` quotes, `CircularFactionIcon` fallback,
 * `hasVoice`/`sayVoice`/`sayTransmission`/`loadVoices` (voices.ts).
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import type { CSSProperties } from "react";
import type { FactionInfo } from "@/api/useNewGame";
import { portraitCandidates, useFactionAccent } from "@/domains/setup/FactionBackdrop";
import { FACTION_LORE, getFactionLore } from "@/entities/lore/factionLore";
import { attribution, quoted } from "@/entities/lore/typography";
import { hasVoice, loadVoices, sayTransmission, sayVoice } from "@/shared/audio/voices";
import { useReducedMotion } from "@/shared/motion/motionPolicy";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import styles from "./Transmission.module.css";

/** Idle auto-advance interval (~12 s per the ticket). */
export const AUTO_ADVANCE_MS = 12_000;

/** Voice categories tried in order for the speaker button's clip. */
const VOICE_CATEGORIES = ["special", "battle", "joke"] as const;

export interface TransmissionProps {
  /** Playable factions (from `useFactions` in the menu). When empty or absent,
   *  channels are derived from `FACTION_LORE` entries that carry a quote. */
  factions?: FactionInfo[];
}

/** Enough of a faction to broadcast: id, display name and leader ids. */
type Channel = Pick<FactionInfo, "id" | "name" | "leaders">;

function channelsFromLore(ids?: string[]): Channel[] {
  const source = ids && ids.length > 0 ? ids : Object.keys(FACTION_LORE);
  return source
    .filter((id) => Boolean(getFactionLore(id)?.quote?.trim()))
    .map((id) => ({
      id,
      name: id.charAt(0).toUpperCase() + id.slice(1),
      leaders: [],
    }));
}

/** Fisher–Yates shuffle (copy). Channels are shuffled once when the list is
 *  built — i.e. per mount in the menu, where the factions query is cached and
 *  stable — so the opening channel is random too; ◀ ▶ then walk this order. */
function shuffled<T>(list: readonly T[]): T[] {
  const copy = [...list];
  for (let i = copy.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

function useChannels(factions?: FactionInfo[]): Channel[] {
  return useMemo(() => {
    if (factions && factions.length > 0) {
      const withQuotes = factions.filter((f) => Boolean(getFactionLore(f.id)?.quote?.trim()));
      if (withQuotes.length > 0) {
        return shuffled(withQuotes.map((f) => ({ id: f.id, name: f.name, leaders: f.leaders })));
      }
      // Backend factions without lore quotes: fall back to lore-only channels
      // for the ids we were given (degrades gracefully, never crashes).
      const loreChannels = channelsFromLore(factions.map((f) => f.id));
      if (loreChannels.length > 0) return shuffled(loreChannels);
    }
    return shuffled(channelsFromLore());
  }, [factions]);
}

/** Quote/author with the same trimming `FactionHeader` applies. */
function quoteParts(factionId: string): { quote: string; author?: string } {
  const data = getFactionLore(factionId);
  const quote = data?.quote?.trim().replace(/^["“”„«»]+|["“”„«»]+$/g, "").trim() ?? "";
  const author = data?.quoteAuthor?.trim().replace(/^[—–-]\s*/, "");
  return { quote, author: author || undefined };
}

/**
 * Portrait with the shared fallback chain (`portraitCandidates`): own file →
 * hero leader → faction icon. Exhausted chains degrade to the circular
 * faction icon over the menu art. Remounted per channel (key) so the source
 * index resets on every channel change.
 *
 * Why not `FactionPortraitLayer` (the other consumer of the chain)? It needs a
 * full `FactionInfo` (lore-fallback channels have only id/name/leaders),
 * returns `null` when the chain is exhausted (we must degrade to
 * `CircularFactionIcon`), and its setup-stage entrance/float animations plus
 * `--portrait-w` sizing fight this hero's Ken Burns wrapper. The candidate
 * chain itself is still the shared one.
 */
/**
 * Per-faction focal points for the standardised portrait frame (1792×2400,
 * `object-fit: cover`). Measured from the files in `faction_portraits/`: 27 of
 * 31 canvases are exactly 1792×2400, so the default `center top` needs no
 * adjustment. Only muaat's canvas is narrower (1708×2400): cover would crop
 * its feet, so it anchors bottom instead (cropping transparent headroom).
 */
const FOCAL_POSITION: Record<string, string> = {
  muaat: "center bottom",
};

function BroadcastPortrait({ channel }: { channel: Channel }) {
  const candidates = useMemo(() => portraitCandidates(channel), [channel]);
  const [index, setIndex] = useState(0);
  const exhausted = index >= candidates.length;
  const isIconFallback = !exhausted && index === candidates.length - 1;

  if (exhausted) {
    return (
      <div className={styles.portraitFallback} aria-hidden>
        <CircularFactionIcon faction={channel.id} size={176} />
      </div>
    );
  }
  return (
    <div className={styles.portraitBox}>
      <img
        src={candidates[index]}
        alt=""
        className={`${styles.portrait} ${isIconFallback ? styles.portraitIcon : ""}`}
        style={
          isIconFallback
            ? undefined
            : { objectPosition: FOCAL_POSITION[channel.id] ?? "center top" }
        }
        onError={() => setIndex((i) => i + 1)}
      />
    </div>
  );
}

/**
 * Decorative decode-in layer for the quote: one span per letter, revealed in
 * sequence by CSS. The accessible quote is the visually-hidden full text next
 * to it (present from the start), so assistive tech never hears letter soup.
 */
function DecodeQuote({ quote }: { quote: string }) {
  const letters = useMemo(() => [...quoted(quote)], [quote]);
  return (
    <>
      <span className={styles.srOnly}>{quoted(quote)}</span>
      <span aria-hidden className={styles.decode}>
        {letters.map((ch, i) => (
          <span
            key={i}
            className={styles.decodeLetter}
            style={{ "--d": `${Math.min(i * 24, 1100)}ms` } as CSSProperties}
          >
            {ch}
          </span>
        ))}
      </span>
    </>
  );
}

export default function Transmission({ factions }: TransmissionProps) {
  const channels = useChannels(factions);
  const reduced = useReducedMotion();
  const [index, setIndex] = useState(0);
  // Hover and focus pause the auto-advance independently (separate flags, so
  // leaving with the pointer while keyboard focus is still inside stays
  // paused); `userPaused` is the persistent toggle below (WCAG 2.2.2).
  const [hoverPaused, setHoverPaused] = useState(false);
  const [focusPaused, setFocusPaused] = useState(false);
  const [userPaused, setUserPaused] = useState(false);
  const [voicesReady, setVoicesReady] = useState(false);

  // The voice bank loads on demand on the menu (AudioDirector mounts only in
  // game); nothing plays until the user clicks.
  useEffect(() => {
    let alive = true;
    try {
      void Promise.resolve(loadVoices())
        .then(() => {
          if (alive) setVoicesReady(true);
        })
        .catch(() => undefined);
    } catch {
      // No voice bank (e.g. manifest failed): the play button simply hides.
    }
    return () => {
      alive = false;
    };
  }, []);

  const channel = channels.length > 0 ? channels[index % channels.length] : undefined;
  const accent = useFactionAccent(channel?.id ?? "");

  const go = useCallback(
    (direction: 1 | -1, manual: boolean) => {
      if (channels.length < 2) return;
      setIndex((i) => (i + direction + channels.length) % channels.length);
      // The transmission sting is a user-gesture sound only: manual channel
      // changes get it, the idle auto-advance stays silent (never autoplay).
      if (manual) sayTransmission();
    },
    [channels.length],
  );

  // Idle auto-advance: every ~12 s, reset on every channel change, paused on
  // hover/focus or by the user's toggle, and off entirely under reduced motion.
  useEffect(() => {
    if (reduced || hoverPaused || focusPaused || userPaused || channels.length < 2) return;
    const timer = window.setTimeout(() => go(1, false), AUTO_ADVANCE_MS);
    return () => window.clearTimeout(timer);
  }, [index, hoverPaused, focusPaused, userPaused, reduced, channels.length, go]);

  const { quote, author } = channel ? quoteParts(channel.id) : { quote: "" };

  const voiceCategory = useMemo(() => {
    if (!channel || !voicesReady) return undefined;
    return VOICE_CATEGORIES.find((category) => hasVoice(channel.id, category));
  }, [channel, voicesReady]);

  const playTransmission = () => {
    if (channel && voiceCategory) sayVoice(channel.id, voiceCategory);
  };

  return (
    <section
      className={`${styles.root} ${reduced ? styles.reduced : ""}`}
      aria-label="Faction transmission"
      style={{ "--accent": accent } as CSSProperties}
      onMouseEnter={() => setHoverPaused(true)}
      onMouseLeave={() => setHoverPaused(false)}
      onFocus={() => setFocusPaused(true)}
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setFocusPaused(false);
      }}
    >
      {/* Glow + left-anchored drifting portrait over the menu background (decorative). */}
      <div className={styles.stage} aria-hidden>
        {channel && (
          <div key={channel.id} className={styles.drift}>
            <BroadcastPortrait channel={channel} />
          </div>
        )}
      </div>

      {/* Static/scanline cut, retriggered on every channel change. */}
      {channel && <div key={`cut-${channel.id}`} className={styles.staticCut} aria-hidden />}

      <div className={styles.overlay}>
        <div className={styles.channelRow}>
          <p className={styles.channelLabel}>
            Incoming transmission
            {channel && (
              <>
                <span aria-hidden> · </span>
                {channel.name}
              </>
            )}
          </p>
          {channel && voiceCategory && (
            <button
              type="button"
              className={styles.speakerButton}
              aria-label={`Play ${channel.name} voice line`}
              onClick={playTransmission}
            >
              <svg
                width="18"
                height="18"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
                focusable="false"
              >
                <path d="M11 5 6 9H2v6h4l5 4V5Z" fill="currentColor" stroke="none" />
                <path d="M15.5 8.5a5 5 0 0 1 0 7" />
                <path d="M18.5 5.5a9 9 0 0 1 0 13" />
              </svg>
            </button>
          )}
        </div>

        {channel && quote && (
          <div className={styles.quoteBox}>
            <blockquote className={styles.quote}>
              <DecodeQuote quote={quote} />
            </blockquote>
            {author && <p className={styles.author}>{attribution(author)}</p>}
          </div>
        )}

        <div className={styles.controls}>
          <button
            type="button"
            className={styles.channelButton}
            aria-label="Previous channel"
            disabled={channels.length < 2}
            onClick={() => go(-1, true)}
          >
            <span aria-hidden>◀</span>
          </button>
          {!reduced && channels.length >= 2 && (
            <button
              type="button"
              className={styles.pauseButton}
              aria-pressed={userPaused}
              onClick={() => setUserPaused((p) => !p)}
            >
              Pause auto-advance
            </button>
          )}
          <button
            type="button"
            className={styles.channelButton}
            aria-label="Next channel"
            disabled={channels.length < 2}
            onClick={() => go(1, true)}
          >
            <span aria-hidden>▶</span>
          </button>
        </div>
      </div>
    </section>
  );
}
