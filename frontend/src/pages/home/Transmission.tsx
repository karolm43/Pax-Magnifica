/*
 * "Incoming transmission" hero broadcast (T-0472).
 *
 * A faction portrait anchored LEFT (the art is composed for the left side),
 * fading out to the right over the menu's own background art
 * (`/static/extra/main_menu.jpg` on StartScreen's `.root`, which this layer
 * never covers — the root here is transparent), a channel label,
 * the faction quote unveiling line by line (T-0601), an optional real voice clip
 * on click, with a static/scanline cut on every change. The channel advances
 * on its own every ~12 s, always (never on hover/focus, never paused by the
 * user; under reduced motion it still changes, just without the drift /
 * cross-fade animation). Auto-advance never plays sound.
 *
 * Reuses: `portraitCandidates` + `useFactionAccent` (FactionBackdrop),
 * `FACTION_LORE`/`getFactionLore` quotes, `CircularFactionIcon` fallback,
 * `hasVoice`/`sayVoice`/`loadVoices` (voices.ts).
 */
import { Fragment, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import type { CSSProperties } from "react";
import type { FactionInfo } from "@/api/useNewGame";
import { portraitCandidates, useFactionAccent } from "@/domains/setup/FactionBackdrop";
import { FACTION_LORE, getFactionLore } from "@/entities/lore/factionLore";
import { attribution, quoted } from "@/entities/lore/typography";
import { hasVoice, loadVoices, sayVoice } from "@/shared/audio/voices";
import { useReducedMotion } from "@/shared/motion/motionPolicy";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { framingFor } from "./portraitFraming";
import styles from "./Transmission.module.css";

/** Idle auto-advance interval (~12 s per the ticket). */
export const AUTO_ADVANCE_MS = 12_000;

/** Voice categories tried in order for the speaker button's clip. */
const VOICE_CATEGORIES = ["special", "battle", "joke"] as const;

export interface TransmissionProps {
  /** Playable factions (from `useFactions` in the menu). When empty or absent
   *  (and `ready`), channels are derived from `FACTION_LORE` entries that
   *  carry a quote. */
  factions?: FactionInfo[];
  /**
   * False while the factions query is still loading: renders a neutral
   * placeholder (channel label only, no portrait/quote) and seeds NOTHING, so
   * the order is seeded from the real faction list when it arrives and the
   * first faction shown is never replaced. Defaults to true.
   */
  ready?: boolean;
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

/** Fisher–Yates shuffle (copy), used exactly once to seed the channel order. */
function shuffled<T>(list: readonly T[]): T[] {
  const copy = [...list];
  for (let i = copy.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

/** The unshuffled channel list for the current props (factions, else lore). */
function baseChannels(factions?: FactionInfo[]): Channel[] {
  if (factions && factions.length > 0) {
    const withQuotes = factions.filter((f) => Boolean(getFactionLore(f.id)?.quote?.trim()));
    if (withQuotes.length > 0) {
      return withQuotes.map((f) => ({ id: f.id, name: f.name, leaders: f.leaders }));
    }
    // Backend factions without lore quotes: fall back to lore-only channels
    // for the ids we were given (degrades gracefully, never crashes).
    const loreChannels = channelsFromLore(factions.map((f) => f.id));
    if (loreChannels.length > 0) return loreChannels;
  }
  return channelsFromLore();
}

/**
 * Channels in a random order that is INVISIBLE: the order of ids is seeded
 * once — and only once `ready` (the real faction list has arrived; while
 * loading this returns an empty list and the component shows a neutral
 * placeholder, so no faction is ever shown-then-replaced) — and never
 * reshuffled. Later lists (a refetch, a new array identity) are merely
 * reordered by the stored ids, so the channel on screen — above all the
 * first one — cannot flicker or swap under the viewer. The auto-advance
 * walks the seeded order; ids not in the seed append in list order.
 */
function useChannels(factions: FactionInfo[] | undefined, ready: boolean): Channel[] {
  const base = useMemo(() => baseChannels(factions), [factions]);
  const seedRef = useRef<string[] | null>(null);
  if (seedRef.current === null && ready && base.length > 0) {
    seedRef.current = shuffled(base.map((c) => c.id));
  }
  if (!ready) return [];
  const seed = seedRef.current;
  if (!seed) return base;
  const byId = new Map(base.map((c) => [c.id, c]));
  const ordered = seed
    .filter((id) => byId.has(id))
    .map((id) => byId.get(id) as Channel);
  for (const channel of base) {
    if (!seed.includes(channel.id)) ordered.push(channel);
  }
  return ordered;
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
function BroadcastPortrait({ channel }: { channel: Channel }) {
  const candidates = useMemo(() => portraitCandidates(channel), [channel]);
  const framing = framingFor(channel.id);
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
    <div
      className={styles.portraitBox}
      style={
        {
          "--portrait-scale": String(framing.scale),
          "--portrait-x": `${framing.x}%`,
          "--portrait-y": `${framing.y}%`,
        } as CSSProperties
      }
    >
      <img
        src={candidates[index]}
        alt=""
        className={`${styles.portrait} ${isIconFallback ? styles.portraitIcon : ""}`}
        onError={() => setIndex((i) => i + 1)}
      />
    </div>
  );
}

/**
 * The unveil choreography (T-0601), in ms from the moment a channel's text
 * mounts. Title first (kicker tunes in, then the name), the divider draws
 * out from its centre, the quote unveils LINE BY LINE — each line swept
 * left to right, every word rising a little out of a soft warm glint — and
 * the author follows the last line, then the speaker. Pure CSS animations
 * driven by these delays: no timers, so StrictMode's double effects cannot
 * double anything. Reduced motion skips all of it (text shown at once).
 */
export const REVEAL = {
  kicker: 0,
  name: 260,
  divider: 620,
  quote: 980,
  /** Delay between the starts of two consecutive quote lines. */
  lineStep: 420,
  /** All line starts fit in this window, so a long quote stays calm too. */
  linesSpan: 2100,
  /** Time the light takes to cross one full line, left to right. */
  lineSweep: 520,
  /** Pause after the last line's sweep before the author fades in. */
  authorAfter: 320,
  /** Speaker button, after the author. */
  speakerAfter: 380,
} as const;

/** Start time of quote line `line` (0-based) out of `lines`. */
function lineStart(line: number, lines: number): number {
  const step = lines > 1 ? Math.min(REVEAL.lineStep, REVEAL.linesSpan / (lines - 1)) : 0;
  return REVEAL.quote + Math.round(line * step);
}

/** When the author starts, for a quote laid out on `lines` lines. */
function authorStart(lines: number): number {
  return lineStart(Math.max(lines - 1, 0), Math.max(lines, 1)) + REVEAL.lineSweep + REVEAL.authorAfter;
}

/**
 * The quote split into unbreakable pieces for the unveil: one per word, and a
 * `~`-joined token (Deepwrought) split after every `~` with a `<wbr/>`
 * there (T-0598 attempt 2), so it still wraps only at the tildes. Spaces
 * stay plain text between the pieces, so the browser wraps exactly as it
 * would the plain quote.
 */
function quotePieces(text: string): { piece: string; space: string; wbr: boolean }[] {
  const out: { piece: string; space: string; wbr: boolean }[] = [];
  for (const match of text.matchAll(/(\S+)(\s*)/g)) {
    const parts = match[1].split(/(?<=~)/);
    parts.forEach((piece, i) => {
      const last = i === parts.length - 1;
      out.push({ piece, space: last ? match[2] : "", wbr: !last });
    });
  }
  return out;
}

/**
 * Decorative unveil layer for the quote: one inline-block span per word.
 * After layout (before paint) the words are grouped into the lines the
 * browser actually wrapped them onto, and each word gets its delay from its
 * line and its horizontal position in that line — so every line is swept
 * left to right in turn, whatever the quote length or screen width. The
 * accessible quote is the visually-hidden full text next to it (present
 * from the start), so assistive tech reads it once, whole.
 *
 * Under reduced motion the component renders the plain quote instead (no
 * pieces, no animation): the text is there at once.
 */
function UnveilQuote({ quote }: { quote: string }) {
  const text = quoted(quote);
  const pieces = useMemo(() => quotePieces(text), [text]);
  const layerRef = useRef<HTMLSpanElement>(null);

  useLayoutEffect(() => {
    const layer = layerRef.current;
    if (!layer) return;
    // The author and speaker wait for the last line. Written straight onto
    // the overlay (`[data-reveal]`): this child effect runs before the
    // parent's own ref is attached, and a DOM write needs no re-render.
    // Removed again on unmount, so a channel change never inherits them.
    const host = layer.closest<HTMLElement>("[data-reveal]");
    // The reveal's clock: the words' animations start in this same commit.
    const mountedAt = performance.now();

    /**
     * (Re)time the reveal from the current layout. Re-run after a resize,
     * zoom, breakpoint crossing or late font load re-wraps the quote. A delay
     * that has already started (<= elapsed) is never moved — that would
     * snap a visible word back to its hidden first frame — and a pending one
     * never moves into the past (at worst it starts now): no flicker, and a
     * finished reveal is left exactly as it is.
     */
    const time = (first: boolean) => {
      const elapsed = first ? 0 : performance.now() - mountedAt;
      const settle = (prev: string, next: number): string => {
        const before = Number.parseInt(prev, 10);
        if (first || Number.isNaN(before)) return `${next}ms`;
        return before <= elapsed ? prev : `${Math.max(next, Math.ceil(elapsed))}ms`;
      };
      const words = [...layer.querySelectorAll<HTMLElement>("[data-word]")];
      if (words.length === 0) return;
      // Group by the line box each word sits on (offsetTop), in reading order.
      const lines: HTMLElement[][] = [];
      let lastTop = Number.NaN;
      for (const word of words) {
        if (lines.length === 0 || Math.abs(word.offsetTop - lastTop) > 2) {
          lines.push([]);
          lastTop = word.offsetTop;
        }
        lines[lines.length - 1].push(word);
      }
      lines.forEach((line, li) => {
        const left = Math.min(...line.map((w) => w.offsetLeft));
        const right = Math.max(...line.map((w) => w.offsetLeft + w.offsetWidth));
        const width = Math.max(right - left, 1);
        const start = lineStart(li, lines.length);
        for (const word of line) {
          const along = (word.offsetLeft - left) / width;
          const next = start + Math.round(along * REVEAL.lineSweep);
          word.style.setProperty("--d", settle(word.style.getPropertyValue("--d"), next));
        }
      });
      const author = authorStart(lines.length);
      host?.style.setProperty("--author-d", settle(host.style.getPropertyValue("--author-d"), author));
      host?.style.setProperty(
        "--speaker-d",
        settle(host.style.getPropertyValue("--speaker-d"), author + REVEAL.speakerAfter),
      );
    };

    time(true);
    // Re-wraps: the blockquote's box (an inline span reports no size to a
    // ResizeObserver) and the web fonts settling. One rAF per burst.
    let frame = 0;
    let alive = true;
    const schedule = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        if (alive) time(false);
      });
    };
    const box = layer.parentElement;
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(schedule);
    if (box) observer?.observe(box);
    void document.fonts?.ready.then(() => {
      if (alive) schedule();
    });
    return () => {
      alive = false;
      cancelAnimationFrame(frame);
      observer?.disconnect();
      host?.style.removeProperty("--author-d");
      host?.style.removeProperty("--speaker-d");
    };
  }, [pieces]);

  return (
    <>
      <span className={styles.srOnly}>{text}</span>
      <span aria-hidden ref={layerRef}>
        {pieces.map(({ piece, space, wbr }, i) => (
          <Fragment key={i}>
            <span data-word={i} className={styles.word} style={{ "--d": `${REVEAL.quote}ms` } as CSSProperties}>
              {piece}
            </span>
            {wbr && <wbr />}
            {space}
          </Fragment>
        ))}
      </span>
    </>
  );
}

export default function Transmission({ factions, ready = true }: TransmissionProps) {
  const channels = useChannels(factions, ready);
  const reduced = useReducedMotion();
  const [index, setIndex] = useState(0);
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

  // Auto-advance: every ~12 s, reset on every channel change. It always
  // runs — hover, focus and reduced motion no longer stop it (reduced
  // motion only drops the drift/cross-fade animation, via `.reduced`).
  // The effect cleanup clears the single pending timer, so a remount
  // (StrictMode) never leaves a duplicated interval behind.
  useEffect(() => {
    if (channels.length < 2) return;
    const timer = window.setTimeout(
      () => setIndex((i) => (i + 1) % channels.length),
      AUTO_ADVANCE_MS,
    );
    return () => window.clearTimeout(timer);
  }, [index, channels.length]);

  const { quote, author } = channel ? quoteParts(channel.id) : { quote: "" };

  const voiceCategory = useMemo(() => {
    if (!channel || !voicesReady) return undefined;
    return VOICE_CATEGORIES.find((category) => hasVoice(channel.id, category));
  }, [channel, voicesReady]);

  const playTransmission = () => {
    if (channel && voiceCategory) sayVoice(channel.id, voiceCategory);
  };

  // Stage delays. `--author-d` / `--speaker-d` are NOT React props: they
  // depend on the measured line count, so UnveilQuote writes them onto this
  // element and removes them when the quote unmounts (the CSS fallbacks
  // cover a three-line quote until then).
  const revealVars = {
    "--kicker-d": `${REVEAL.kicker}ms`,
    "--name-d": `${REVEAL.name}ms`,
    "--divider-d": `${REVEAL.divider}ms`,
  } as CSSProperties;
  // Remount every stage per channel — title, divider, quote AND the speaker
  // (or its reserved slot) — so the whole unveil replays on each change; a
  // finished CSS animation never restarts on its own.
  const textKey = channel?.id ?? "none";

  return (
    <section
      className={`${styles.root} ${reduced ? styles.reduced : ""}`}
      aria-label="Faction transmission"
      style={{ "--accent": accent } as CSSProperties}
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

      <div
        className={styles.overlay}
        data-reveal={reduced ? "static" : "unveil"}
        style={revealVars}
      >
        {/*
          Title alone in its block, so it stays truly centred (T-0598), on two
          deliberate lines (attempt 2): the small kicker, then the faction name
          slightly larger. The rendered name's hyphens become non-breaking
          hyphens so a wrap can never split inside a hyphenated name
          ("Gene-Sorcerers"); CSS keeps the name on one line with a wrap
          fallback for very long names / narrow strips.
        */}
        <p key={`label-${textKey}`} className={styles.channelLabel}>
          <span className={styles.channelKicker}>Incoming transmission</span>
          {channel && (
            <span className={styles.channelName}>
              {channel.name.replace(/-/g, "‑") /* U+2011 non-breaking hyphen */}
            </span>
          )}
        </p>

        {channel && quote && (
          <>
            <span key={`divider-${textKey}`} className={styles.divider} aria-hidden />
            <div key={`quote-${textKey}`} className={styles.quoteBox}>
              <blockquote className={styles.quote}>
                {reduced ? quoted(quote) : <UnveilQuote quote={quote} />}
              </blockquote>
              {author && <p className={styles.author}>{attribution(author)}</p>}
            </div>
          </>
        )}

        {/* Speaker centred under the quote/author, out of the title line.
            T-0601: without a voice clip (or before the voice bank loads) an
            empty slot of the same size holds its place, so the quote sits at
            the same height for every faction and never jumps up when the
            button arrives. Keyed per channel like the text, so its
            `speakerIn` replays after the new author on every rotation. */}
        {channel && !voiceCategory && (
          <span key={`slot-${textKey}`} className={styles.speakerSlot} aria-hidden />
        )}
        {channel && voiceCategory && (
          <button
            key={`speaker-${textKey}`}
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
    </section>
  );
}
