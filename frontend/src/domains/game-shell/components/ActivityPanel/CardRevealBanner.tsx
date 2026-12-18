import { useEffect, useRef, useState } from "react";
import { IconCards, IconMinus, IconX } from "@tabler/icons-react";
import { useOtherWindowOpen } from "@/domains/offers/DecisionColumn";
import { useActivityFeed, type ActivityEntry } from "@/api/useBoardEditor";
import { getExploration } from "@/entities/lookup/explorations";
import { getActionCard } from "@/entities/lookup/actionCards";
import { getLeaderById } from "@/entities/lookup/leaders";
import { prettifyId, resolvePlanetName } from "../GameEventPanel/eventFormatting";
import { CardFace } from "@/domains/exploration/ExplorationOverlay";
import { ActionCardDetailsCard } from "@/domains/cards/components/ActionCardDetailsCard";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { playerName, revealOutcomeText, type ActivityContext } from "./describeActivity";
import { useActivityContext } from "./useActivityContext";
import classes from "./CardRevealBanner.module.css";

export type RevealView = {
  seq: number;
  player: string | null;
  /** Full name of the component that revealed the cards (never a raw id). */
  source: string | null;
  cards: { card: string; outcome: string | null }[];
  /** Explored planet (exploration draws only); absent for engine reveals and frontier draws. */
  planet?: string | null;
  /** Explored system position, when the fact carries one (the frontier fallback). */
  position?: string | null;
};

/** Name of a ``<kind>:<id>`` reveal source from the catalog. */
function sourceName(value: string | null | undefined): string | null {
  if (!value) return null;
  const [kind, id = ""] = value.split(":");
  if (kind === "action_card") return getActionCard(id)?.name ?? prettifyId(id);
  if (kind === "leaders") return getLeaderById(id)?.name ?? prettifyId(id);
  return prettifyId(id || kind);
}

/** The reveal carried by an Activity entry (``card_revealed`` facts), or null. */
export function revealFrom(entry: ActivityEntry): RevealView | null {
  const facts = entry.activity.facts;
  const cards = facts
    .filter((f) => f.type === "card_revealed" && f.value)
    .map((f) => ({ card: f.value as string, outcome: f.detail ?? null }));
  if (cards.length === 0) return null;
  const first = facts.find((f) => f.type === "card_revealed");
  const placed =
    facts.find((f) => f.type === "card_revealed" && (f.planet || f.position)) ?? first;
  const source = facts.find((f) => f.type === "card_reveal_source");
  return {
    seq: entry.seq,
    player: first?.player_id ?? entry.activity.actor_id,
    source: sourceName(source?.value),
    cards,
    planet: placed?.planet ?? null,
    position: placed?.position ?? null,
  };
}

/** The revealed cards, face up, each with what happened to it. */
export function CardRevealPanel({
  reveal,
  ctx,
  onClose,
  onCollapse,
}: {
  reveal: RevealView;
  ctx: ActivityContext;
  onClose: () => void;
  /** Folds the panel into its chip (`CardRevealDock`); no button without it. */
  onCollapse?: () => void;
}) {
  const who = reveal.player ? ctx.players[reveal.player] : undefined;
  const whoName = playerName(ctx, reveal.player);
  const count = reveal.cards.length;
  return (
    <section className={classes.panel} data-card-reveal role="region" aria-label="Revealed cards">
      <header className={classes.head}>
        {who?.faction ? (
          <CircularFactionIcon faction={who.faction} size={28} />
        ) : (
          <IconCards size={22} aria-hidden="true" />
        )}
        <h4 className={classes.title}>
          {whoName} revealed {count} card{count === 1 ? "" : "s"}
          {reveal.source && <small> — {reveal.source}</small>}
          {reveal.planet && <small> — on {resolvePlanetName(reveal.planet)}</small>}
          {!reveal.planet && reveal.position && (
            <small> — in {ctx.systemName(reveal.position)}</small>
          )}
        </h4>
        {onCollapse && (
          <button
            type="button"
            className={classes.close}
            aria-label="Collapse revealed cards"
            onClick={onCollapse}
          >
            <IconMinus size={16} />
          </button>
        )}
        <button
          type="button"
          className={classes.close}
          aria-label="Close revealed cards"
          onClick={onClose}
        >
          <IconX size={16} />
        </button>
      </header>
      <ul className={classes.cards}>
        {reveal.cards.map(({ card, outcome }, i) => {
          const data = getExploration(card);
          return (
            <li key={`${card}-${i}`} className={classes.item} data-outcome={outcome ?? undefined}>
              {!data && getActionCard(card) ? (
                <ActionCardDetailsCard actionCardId={card} /> // Erwan's Covenant (62.25)
              ) : (
                <CardFace
                  card={{
                    cardId: card,
                    name: data?.name ?? prettifyId(card),
                    deck: data?.type ?? "",
                    resolution: data?.resolution ?? "",
                    text: data?.text ?? "",
                    flavorText: data?.flavorText ?? "",
                  }}
                />
              )}
              <span className={classes.outcome}>{revealOutcomeText(outcome)}</span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/** How long a fresh reveal stays expanded before it folds into its chip (user decision 2026-12-13). */
export const REVEAL_AUTO_COLLAPSE_MS = 6000;

/** Display name of a revealed card (exploration, else action card, else a prettified id). */
function cardName(card: string): string {
  return getExploration(card)?.name ?? getActionCard(card)?.name ?? prettifyId(card);
}

/** Chip text: "Revealed: Dyson Sphere", "Revealed: Dyson Sphere +1" for more cards. */
export function revealChipText(reveal: RevealView): string {
  const [first, ...rest] = reveal.cards;
  const more = rest.length > 0 ? ` +${rest.length}` : "";
  return `Revealed: ${first ? cardName(first.card) : ""}${more}`;
}

/**
 * One reveal, expanded or folded into a chip (T-0491, PT-01): a fresh reveal opens expanded and
 * folds after `REVEAL_AUTO_COLLAPSE_MS` or as soon as a decision window opens (the markers the
 * Decisions column yields to, `OTHER_WINDOW_SELECTOR`). A reveal that arrives while a window is
 * open starts as the chip. Clicking the chip expands it again (no timer then - the player asked to
 * read it); X dismisses it in either state; a newer reveal expands again.
 */
export function CardRevealDock({
  reveal,
  ctx,
  onDismiss,
}: {
  reveal: RevealView;
  ctx: ActivityContext;
  onDismiss: () => void;
}) {
  const windowOpen = useOtherWindowOpen(null, true);
  const [state, setState] = useState(() => ({
    seq: reveal.seq,
    expanded: !windowOpen,
    manual: false,
    windowOpen,
  }));
  // Adjust state during render (no effect round-trip): a newer reveal, or a window that just opened.
  if (state.seq !== reveal.seq) {
    setState({ seq: reveal.seq, expanded: !windowOpen, manual: false, windowOpen });
  } else if (state.windowOpen !== windowOpen) {
    setState((s) => ({ ...s, windowOpen, expanded: windowOpen ? false : s.expanded }));
  }

  const autoTimer = state.expanded && !state.manual;
  useEffect(() => {
    if (!autoTimer) return;
    const id = window.setTimeout(
      () => setState((s) => (s.seq === reveal.seq ? { ...s, expanded: false } : s)),
      REVEAL_AUTO_COLLAPSE_MS,
    );
    return () => window.clearTimeout(id);
  }, [autoTimer, reveal.seq]);

  if (state.expanded) {
    return (
      <CardRevealPanel
        reveal={reveal}
        ctx={ctx}
        onClose={onDismiss}
        onCollapse={() => setState((s) => ({ ...s, expanded: false, manual: false }))}
      />
    );
  }
  return (
    <div className={classes.chip} role="group" aria-label="Revealed cards (collapsed)">
      <button
        type="button"
        className={classes.chipExpand}
        aria-expanded={false}
        onClick={() => setState((s) => ({ ...s, expanded: true, manual: true }))}
      >
        <IconCards size={16} aria-hidden="true" />
        <span>{revealChipText(reveal)}</span>
      </button>
      <button
        type="button"
        className={classes.close}
        aria-label="Close revealed cards"
        onClick={onDismiss}
      >
        <IconX size={14} />
      </button>
    </div>
  );
}

/**
 * Reveal banner: whenever the engine reveals cards face up and resolves them itself
 * (``core.card_reveal`` - Archaeological Expedition), EVERY player - also the one who revealed
 * them - sees the cards and the fate of each until they close it, folded into a chip after a few
 * seconds or when a decision window opens (`CardRevealDock`). Entries present when the page
 * opens are not news.
 */
export function CardRevealBanner() {
  const { data } = useActivityFeed();
  const ctx = useActivityContext(data?.players);
  const seen = useRef<number | null>(null);
  const [reveal, setReveal] = useState<RevealView | null>(null);

  useEffect(() => {
    if (!data) return;
    const latest = data.entries.at(-1)?.seq ?? 0;
    if (seen.current === null || latest < seen.current) {
      seen.current = latest;
      return;
    }
    const since = seen.current;
    seen.current = Math.max(since, latest);
    const fresh = data.entries
      .filter((e) => e.seq > since && (data.current_seq === null || e.seq <= data.current_seq))
      .map(revealFrom)
      .filter((r): r is RevealView => r !== null);
    if (fresh.length > 0) setReveal(fresh[fresh.length - 1]);
  }, [data]);

  if (!reveal) return null;
  return <CardRevealDock reveal={reveal} ctx={ctx} onDismiss={() => setReveal(null)} />;
}
