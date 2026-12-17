/*
 * "Incoming transmission" hero broadcast (T-0472).
 *
 * A faction portrait anchored LEFT (the art is composed for the left side),
 * fading out to the right over the menu's own background art
 * (`/static/extra/main_menu.jpg` on StartScreen's `.root`, which this layer
 * never covers — the root here is transparent), a channel label,
 * the faction quote flowing in left to right at a steady pace, an optional real voice clip
 * on click, with a static/scanline cut on every change. Prev/next arrows by
 * the quote switch channels manually and pause auto-advance for ~30 s; the
 * channel otherwise advances on its own every ~12 s (never paused by hover /
 * focus; under reduced motion the channel still changes, without animation).
 * Auto-advance and the arrows never play sound.
 *
 * Reuses: `portraitCandidates` + `useFactionAccent` (FactionBackdrop),
 * `FACTION_LORE`/`getFactionLore` quotes, `CircularFactionIcon` fallback,
 * `hasVoice`/`sayVoice`/`loadVoices` (voices.ts).
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { CSSProperties, ReactNode } from "react";
import type { FactionInfo } from "@/api/useNewGame";
import { buttonClass, PaxIcon } from "@/ds";
import { portraitCandidates, useFactionAccent } from "@/domains/setup/FactionBackdrop";
import { DS_FACTION_LORE } from "@/entities/lore/dsFactionLore";
import {
  defaultPortraitCandidates,
  FACTION_LORE,
  getFactionLore,
} from "@/entities/lore/factionLore";
import { attribution, quoted } from "@/entities/lore/typography";
import { hasVoice, loadVoices, sayVoice } from "@/shared/audio/voices";
import { useReducedMotion } from "@/shared/motion/motionPolicy";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { framingFor } from "./portraitFraming";
import styles from "./Transmission.module.css";

/** Idle auto-advance interval (~12 s per the ticket). */
export const AUTO_ADVANCE_MS = 12_000;

/** Longer idle after a manual prev/next click before auto-advance resumes. */
export const MANUAL_PAUSE_MS = 30_000;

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
  /**
   * PAX (DLC) switch from the menu: when on, Discordant Stars factions with a
   * quote are added to the rotation (name from the static `ds.json`). They are
   * never playable factions and never fall back to the small faction icon.
   */
  pax?: boolean;
}

/** Enough of a faction to broadcast: id, display name and leader ids. */
type Channel = Pick<FactionInfo, "id" | "name" | "leaders"> & {
  /** Discordant Stars lore-only channel (portrait-only candidate chain, dropped if missing). */
  ds?: boolean;
  /** The preloaded DS portrait URL (the first candidate that actually loaded). */
  dsPortrait?: string;
};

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

const DS_FACTIONS_URL = "/static/data/factions/ds.json";

let dsFactionNamesPromise: Promise<Record<string, string>> | null = null;
let dsFactionNamesCache: Record<string, string> | null = null;
const dsPortraitPromises = new Map<string, Promise<string | null>>();

/**
 * Discordant Stars names from the static assets (`factionName`, keyed by
 * `alias`). Fetched at most once and cached at module level, so StrictMode's
 * double effect and later mounts share one request. A failure resolves to an
 * empty map without caching the failure, so a later PAX off/on retries it.
 */
function loadDsFactionNames(): Promise<Record<string, string>> {
  if (!dsFactionNamesPromise) {
    dsFactionNamesPromise = fetch(DS_FACTIONS_URL)
      .then((response) => {
        if (!response.ok) throw new Error(`ds.json: ${response.status}`);
        return response.json() as Promise<Array<{ alias?: string; factionName?: string }>>;
      })
      .then((entries) => {
        const names: Record<string, string> = {};
        for (const entry of entries) {
          if (entry.alias && entry.factionName) names[entry.alias] = entry.factionName;
        }
        dsFactionNamesCache = names;
        return names;
      })
      .catch(() => {
        // Do not cache a failure forever: the next PAX off/on tries again.
        dsFactionNamesPromise = null;
        return {};
      });
  }
  return dsFactionNamesPromise;
}

/** Test hook: forget the cached ds.json names and portrait probes. */
export function resetDsFactionNamesCache(): void {
  dsFactionNamesPromise = null;
  dsFactionNamesCache = null;
  dsPortraitPromises.clear();
}

/** Probes one image URL; resolves true on load, false on error. */
function probeImage(src: string): Promise<boolean> {
  return new Promise((resolve) => {
    const image = new Image();
    image.onload = () => resolve(true);
    image.onerror = () => resolve(false);
    image.src = src;
  });
}

/** Probes a DS faction's portrait candidates in order; resolves the first that
 *  loads (or null when every candidate fails). Cached per id. */
function findDsPortrait(id: string): Promise<string | null> {
  let pending = dsPortraitPromises.get(id);
  if (!pending) {
    pending = (async () => {
      for (const src of defaultPortraitCandidates(id)) {
        if (await probeImage(src)) return src;
      }
      return null;
    })();
    dsPortraitPromises.set(id, pending);
  }
  return pending;
}

/** DS faction names for the channel list (fetched once, cached; retry after a
 *  failure via a PAX off/on cycle). */
function useDsFactionNames(enabled: boolean): Record<string, string> {
  const [names, setNames] = useState<Record<string, string>>(() =>
    enabled && dsFactionNamesCache ? dsFactionNamesCache : {},
  );
  useEffect(() => {
    if (!enabled) return;
    if (dsFactionNamesCache) {
      setNames(dsFactionNamesCache);
      return;
    }
    let alive = true;
    void loadDsFactionNames().then((result) => {
      if (alive) setNames(result);
    });
    return () => {
      alive = false;
    };
  }, [enabled]);
  return names;
}

/** Quoted DS channels whose large portrait has actually loaded (probed with
 *  `Image`, so a missing/404 portrait never adds the channel — not even for a
 *  frame — and never falls back to the icon). */
function useDsChannels(pax: boolean, names: Record<string, string>): Channel[] {
  const candidates: Channel[] = [];
  if (pax) {
    for (const [id, lore] of Object.entries(DS_FACTION_LORE)) {
      const name = names[id];
      if (!name || !lore.quote?.trim()) continue;
      candidates.push({ id, name, leaders: [], ds: true });
    }
  }
  const key = candidates.map((channel) => `${channel.id}:${channel.name}`).join("|");
  const [ready, setReady] = useState<Channel[]>([]);

  useEffect(() => {
    if (!pax || key === "") return;
    let alive = true;
    void Promise.all(
      candidates.map(async (channel): Promise<Channel | null> => {
        const portrait = await findDsPortrait(channel.id);
        return portrait ? { ...channel, dsPortrait: portrait } : null;
      }),
    ).then((results) => {
      if (!alive) return;
      setReady(results.filter((channel): channel is Channel => channel !== null));
    });
    return () => {
      alive = false;
    };
    // `key` identifies the candidate set; `candidates` is the same list for it.
  }, [pax, key]);

  if (!pax) return [];
  const byId = new Map(ready.map((channel) => [channel.id, channel]));
  return candidates
    .map((channel) => byId.get(channel.id))
    .filter((channel): channel is Channel => Boolean(channel));
}

/** The unshuffled channel list for the current props (factions, else lore,
 *  plus DS lore channels when PAX is on). */
function baseChannels(
  factions: FactionInfo[] | undefined,
  pax: boolean,
  dsChannels: Channel[],
): Channel[] {
  let official: Channel[];
  if (factions && factions.length > 0) {
    const withQuotes = factions.filter((f) => Boolean(getFactionLore(f.id)?.quote?.trim()));
    if (withQuotes.length > 0) {
      official = withQuotes.map((f) => ({ id: f.id, name: f.name, leaders: f.leaders }));
    } else {
      // Backend factions without lore quotes: fall back to lore-only channels
      // for the ids we were given (degrades gracefully, never crashes).
      const loreChannels = channelsFromLore(factions.map((f) => f.id));
      official = loreChannels.length > 0 ? loreChannels : channelsFromLore();
    }
  } else {
    official = channelsFromLore();
  }
  if (!pax || dsChannels.length === 0) return official;
  return [...official, ...dsChannels];
}

/**
 * Channels in a random order that is INVISIBLE: the order of ids is seeded
 * once — and only once `ready` (the real faction list has arrived; while
 * loading this returns an empty list and the component shows a neutral
 * placeholder, so no faction is ever shown-then-replaced) — and never
 * reshuffled. Later lists (a refetch, a new array identity) are merely
 * reordered by the stored ids. New ids that appear later (DS names/portraits
 * arriving, PAX toggled on) are inserted at random positions — shuffled into
 * the rotation, never appended in list order; ids that disappear keep their
 * slot for a later return. The component tracks the visible channel id, so an
 * insertion before it never swaps the channel on screen.
 */
function useChannels(
  factions: FactionInfo[] | undefined,
  ready: boolean,
  pax: boolean,
  dsChannels: Channel[],
): Channel[] {
  const base = useMemo(
    () => baseChannels(factions, pax, dsChannels),
    [factions, pax, dsChannels],
  );
  const seedRef = useRef<string[] | null>(null);
  if (seedRef.current === null && ready && base.length > 0) {
    seedRef.current = shuffled(base.map((c) => c.id));
  } else if (seedRef.current !== null && ready) {
    const seed = seedRef.current;
    const fresh = base.map((c) => c.id).filter((id) => !seed.includes(id));
    if (fresh.length > 0) {
      const next = [...seed];
      for (const id of fresh) {
        const at = Math.floor(Math.random() * (next.length + 1));
        next.splice(at, 0, id);
      }
      seedRef.current = next;
    }
  }
  if (!ready) return [];
  const seed = seedRef.current;
  if (!seed) return base;
  const byId = new Map(base.map((c) => [c.id, c]));
  return seed
    .filter((id) => byId.has(id))
    .map((id) => byId.get(id) as Channel);
}

/** Quote/author with the same trimming `FactionHeader` applies. */
function quoteParts(channel: Channel): { quote: string; author?: string } {
  const data = channel.ds ? DS_FACTION_LORE[channel.id] : getFactionLore(channel.id);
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
function BroadcastPortrait({
  channel,
  onUnavailable,
}: {
  channel: Channel;
  /** A DS channel whose portrait candidates all failed: drop it from rotation. */
  onUnavailable?: (channelId: string) => void;
}) {
  const candidates = useMemo(
    () =>
      channel.ds
        ? channel.dsPortrait
          ? [channel.dsPortrait]
          : defaultPortraitCandidates(channel.id)
        : portraitCandidates(channel),
    [channel],
  );
  const framing = framingFor(channel.id);
  const [index, setIndex] = useState(0);
  const exhausted = index >= candidates.length;
  const isIconFallback = !channel.ds && !exhausted && index === candidates.length - 1;

  useEffect(() => {
    if (channel.ds && exhausted) onUnavailable?.(channel.id);
  }, [channel.ds, channel.id, exhausted, onUnavailable]);

  if (exhausted) {
    if (channel.ds) return null;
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
 * The entrance choreography (T-0601, T-0611), in ms from the moment a
 * channel's text mounts. Title first (kicker, then name), the divider draws
 * out from its centre, the quote flows in left to right at a steady
 * pace (overlapping per-character fades), then the author and speaker follow. Pure CSS animations
 * driven by these delays: no timers, so StrictMode's double effects cannot
 * double anything. Reduced motion skips all of it (text shown at once).
 */
const QUOTE_START = 980;
export const REVEAL = {
  kicker: 0,
  name: 260,
  divider: 620,
  quote: QUOTE_START,
  /** Gap between two characters starting their fade (reading pace). */
  quoteChar: 22,
  /** Fade length of one character: many steps long, so the fades overlap
   *  into a soft gradient that flows left to right through each word. */
  quoteCharFade: 650,
  /** Speaker button, after the author. */
  speakerAfter: 380,
} as const;

/** Duration of the quote reveal: last character's start + its fade. */
export function quoteRevealMs(chars: number): number {
  const n = Math.max(1, Math.floor(chars));
  return (n - 1) * REVEAL.quoteChar + REVEAL.quoteCharFade;
}

/**
 * The quote, one span per character (`--c` = its position, which the CSS
 * turns into a delay), so the text flows in smoothly left to right, inside
 * each word as well, line after line. Whitespace stays plain text (it still
 * advances the pace, a natural beat between words), so the block wraps
 * exactly like the plain sentence. Deepwrought's `~`-joined token gets a
 * `<wbr/>` after every `~`, so lines break only at the tildes, never inside a
 * word.
 */
function QuoteText({ quote }: { quote: string }) {
  const chars = Array.from(quoted(quote));
  const nodes: ReactNode[] = [];
  chars.forEach((ch, c) => {
    if (/\s/.test(ch)) {
      nodes.push(ch);
      return;
    }
    nodes.push(
      <span key={c} className={styles.char} style={{ "--c": c } as CSSProperties}>
        {ch}
      </span>,
    );
    if (ch === "~") nodes.push(<wbr key={`wbr-${c}`} />);
  });
  return <>{nodes}</>;
}

export default function Transmission({
  factions,
  ready = true,
  pax = false,
}: TransmissionProps) {
  const dsNames = useDsFactionNames(pax);
  const dsChannels = useDsChannels(pax, dsNames);
  const allChannels = useChannels(factions, ready, pax, dsChannels);
  const [dropped, setDropped] = useState<ReadonlySet<string>>(() => new Set());
  const dropChannel = useCallback((id: string) => {
    setDropped((prev) => {
      if (prev.has(id)) return prev;
      const next = new Set(prev);
      next.add(id);
      return next;
    });
  }, []);
  const channels = useMemo(
    () => allChannels.filter((c) => !dropped.has(c.id)),
    [allChannels, dropped],
  );
  const reduced = useReducedMotion();
  const [activeId, setActiveId] = useState<string | null>(null);
  const [autoDelay, setAutoDelay] = useState(AUTO_ADVANCE_MS);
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

  const activeIndex = activeId ? channels.findIndex((c) => c.id === activeId) : -1;
  const currentIndex = activeIndex >= 0 ? activeIndex : 0;
  const channel = channels.length > 0 ? channels[currentIndex] : undefined;
  const channelId = channel?.id;
  const accent = useFactionAccent(channel?.id ?? "");

  // Commit the channel on screen by id, so a later insertion before it (a DS
  // channel shuffled in) or removal of another channel never swaps it.
  useEffect(() => {
    if (channelId && activeId !== channelId) setActiveId(channelId);
  }, [channelId, activeId]);

  // Auto-advance: every ~12 s, reset on every channel change; after a manual
  // prev/next click the idle grows to MANUAL_PAUSE_MS (T-0611). Hover, focus
  // and reduced motion do not stop it (reduced motion only drops the
  // animation, via `.reduced`). The effect cleanup clears the single pending
  // timer, so a remount (StrictMode) never leaves a duplicated timer behind.
  const channelsRef = useRef(channels);
  channelsRef.current = channels;

  /** Manual prev/next (wrapping): same cut/remount path as auto-advance,
   *  plus a longer idle before auto-advance resumes. Silent. */
  const stepChannel = (delta: number) => {
    const list = channelsRef.current;
    if (list.length < 2) return;
    const at = channelId ? list.findIndex((c) => c.id === channelId) : 0;
    const from = at >= 0 ? at : 0;
    const next = list[(from + delta + list.length) % list.length];
    if (!next || next.id === channelId) return;
    setAutoDelay(MANUAL_PAUSE_MS);
    setActiveId(next.id);
  };

  useEffect(() => {
    if (channels.length < 2) return;
    const timer = window.setTimeout(() => {
      const list = channelsRef.current;
      if (list.length < 2) return;
      const at = channelId ? list.findIndex((c) => c.id === channelId) : 0;
      const from = at >= 0 ? at : 0;
      const next = list[(from + 1) % list.length];
      if (!next) return;
      setAutoDelay(AUTO_ADVANCE_MS);
      setActiveId(next.id);
    }, autoDelay);
    return () => window.clearTimeout(timer);
  }, [channelId, channels.length, autoDelay]);

  const { quote, author } = channel ? quoteParts(channel) : { quote: "" };

  const voiceCategory = useMemo(() => {
    if (!channel || !voicesReady) return undefined;
    return VOICE_CATEGORIES.find((category) => hasVoice(channel.id, category));
  }, [channel, voicesReady]);

  const playTransmission = () => {
    if (channel && voiceCategory) sayVoice(channel.id, voiceCategory);
  };

  // Remount every stage per channel — title, divider, quote AND the speaker
  // (or its reserved slot) — so the whole unveil replays on each change; a
  // finished CSS animation never restarts on its own.
  const textKey = channel?.id ?? "none";

  // Character by character at a fixed pace: the author waits for the end.
  const quoteMs = quoteRevealMs(Array.from(quoted(quote)).length);
  const authorDelay = REVEAL.quote + quoteMs;

  const revealVars = {
    "--kicker-d": `${REVEAL.kicker}ms`,
    "--name-d": `${REVEAL.name}ms`,
    "--divider-d": `${REVEAL.divider}ms`,
    "--quote-d": `${REVEAL.quote}ms`,
    "--char-step": `${REVEAL.quoteChar}ms`,
    "--char-fade": `${REVEAL.quoteCharFade}ms`,
    "--author-d": `${authorDelay}ms`,
    "--speaker-d": `${authorDelay + REVEAL.speakerAfter}ms`,
  } as CSSProperties;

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
            <BroadcastPortrait channel={channel} onUnavailable={dropChannel} />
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
            {/* T-0611 attempt 2: arrows live OUTSIDE the per-channel keyed
                subtree, so a channel change never remounts them and keyboard
                focus stays on the clicked arrow. Only the quote box remounts
                (replaying its fade per channel). */}
            <div className={styles.quoteRow}>
              <button
                key="prev"
                type="button"
                className={buttonClass("default", "sm", styles.arrowButton, styles.arrowPrev)}
                aria-label="Previous faction"
                title="Previous faction"
                onClick={() => stepChannel(-1)}
              >
                <span aria-hidden>‹</span>
              </button>
              <div key={`quote-${textKey}`} className={styles.quoteBox}>
                <blockquote className={styles.quote}>
                  <QuoteText quote={quote} />
                </blockquote>
                {author && <p className={styles.author}>{attribution(author)}</p>}
              </div>
              <button
                key="next"
                type="button"
                className={buttonClass("default", "sm", styles.arrowButton, styles.arrowNext)}
                aria-label="Next faction"
                title="Next faction"
                onClick={() => stepChannel(1)}
              >
                <span aria-hidden>›</span>
              </button>
            </div>
          </>
        )}

        {/* Small badge marking Discordant Stars factions as upcoming in PAX 2.0. */}
        {channel?.ds && (
          <span key={`ds-${textKey}`} className={styles.dsBadge}>
            <PaxIcon size={14} className={styles.dsBadgeIcon} />
            Coming in PAX 2.0
          </span>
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
              viewBox="-1.25 0 24 24" /* glyph spans x 2..19.5: centred in the disc */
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
