import { useSyncExternalStore } from "react";
import type { ActionCardPlayability } from "@/api/useActionCard";
import type { FactionComponentKind, PromissoryPlayability } from "@/api/useFactionComponents";
import { readyReactions } from "./reactionReady";

/*
 * What the viewing player can play RIGHT NOW in an open reaction window (T-0423): ready
 * action cards and promissory notes from their own hand, plus their own faction components
 * reported usable now (`/bot/faction-component/available-now`). One row per playable thing,
 * labelled "Play <name>" for cards/notes and "Use <name>" for components - the banner turns
 * each row into a button next to Pass. Clicking a row runs the SAME opener as dragging the
 * card from the hand (`onPlayCard` -> `setPlayingCard`) or the faction-component modal
 * (`onUseComponent`); there is no second play path.
 *
 * Privacy: rows are built only from the viewer's own playability inputs, and components are
 * kept only when they belong to `viewerId`. Nothing here reads another seat's hand, so a
 * banner can never leak which cards somebody else holds (RULES.md 54.11).
 */

/**
 * A faction component usable now, as reported by `/bot/faction-component/available-now`.
 * This is the one shared shape: DecisionCenter's `AvailableNow` is this type (T-0423
 * attempt 2) — the banner rows and the "Available now" frames/chips describe the same rows.
 */
export type ReactionComponent = {
  player_id: string;
  kind: FactionComponentKind;
  component_id: string;
  name: string;
  text: string;
  /**
   * Okno trwa całą fazę (Carth of Golden Sands: „During the action phase”) - zamiast karty
   * DecisionCenter pokazuje mały znacznik „Ready”. Brak pola (stary backend) = karta.
   */
  standing?: boolean;
};

export type ReactionPlayableKind = "card" | "note" | "component";

/** One named button in a reaction banner: "Play Sabotage", "Use Berekar Berekon", … */
export type ReactionPlayableRow = {
  key: string;
  label: string;
  name: string;
  kind: ReactionPlayableKind;
  /** Card/note id for `kind` "card"/"note" (the hand tab it lives on is in `tab`). */
  id: string;
  tab?: "actions" | "notes";
  /** The available-now row for `kind` "component" (opens its use modal). */
  component?: ReactionComponent;
  onPlay: () => void;
};

export type ReactionPlayablesInput = {
  viewerId: string | null;
  actions?: Record<string, ActionCardPlayability>;
  notes?: Record<string, PromissoryPlayability>;
  components?: readonly ReactionComponent[];
  /** Card/note names the viewer muted in Reactions (RULES.md 54.12) - never offered. */
  mutedCards?: readonly string[] | null;
  /**
   * Hand-prompt keys (`"${tab}:${name}"`) the viewer dismissed with "Not now" in this
   * window (see the shared dismissal store below) - a dismissed card stays hidden here too.
   */
  dismissedKeys?: readonly string[] | null;
  nameOfCard?: (cardId: string) => string | undefined;
  nameOfNote?: (noteId: string) => string | undefined;
  /** Same opener as dropping the card on the play zone. */
  onPlayCard: (tab: "actions" | "notes", id: string) => void;
  /** Opens the faction-component use modal for the row. */
  onUseComponent: (component: ReactionComponent) => void;
};

/** Merges the viewer's ready reactions and available-now components into banner buttons. */
export function reactionPlayables(input: ReactionPlayablesInput): ReactionPlayableRow[] {
  const { viewerId, actions, notes, components, mutedCards, dismissedKeys, nameOfCard, nameOfNote } =
    input;
  if (!viewerId) return [];
  const muted = new Set(mutedCards ?? []);
  const dismissed = new Set(dismissedKeys ?? []);
  const rows: ReactionPlayableRow[] = [];
  const seen = new Set<string>();

  for (const ready of readyReactions(actions, notes)) {
    const key = `${ready.tab}:${ready.id}`;
    if (seen.has(key)) continue;
    seen.add(key);
    const name =
      (ready.tab === "notes" ? nameOfNote?.(ready.id) : nameOfCard?.(ready.id)) || ready.id;
    if (muted.has(name) || dismissed.has(`${ready.tab}:${name}`)) continue;
    const { onPlayCard } = input;
    rows.push({
      key,
      label: `Play ${name}`,
      name,
      kind: ready.tab === "notes" ? "note" : "card",
      id: ready.id,
      tab: ready.tab,
      onPlay: () => onPlayCard(ready.tab, ready.id),
    });
  }

  for (const component of components ?? []) {
    if (component.player_id !== viewerId) continue;
    const key = `component:${component.kind}:${component.component_id}`;
    if (seen.has(key)) continue;
    seen.add(key);
    const { onUseComponent } = input;
    rows.push({
      key,
      label: `Use ${component.name}`,
      name: component.name,
      kind: "component",
      id: component.component_id,
      component,
      onPlay: () => onUseComponent(component),
    });
  }

  return rows;
}

/** The slice of game state that tells whether a banner is deciding for a player. */
export type ReactionWindowState = {
  reactionPause?: { eligible: string[]; passed: string[] } | null;
  heldPlay?: { eligible: string[]; passed: string[] } | null;
  queuedPlays?: readonly unknown[] | null;
};

/**
 * Is a reaction banner open and waiting on THIS player's decision right now? Mirrors the
 * banners' own gate: eligible and not yet passed in the pause/hold, and - for a pause -
 * no play queued yet (after one queued play the banner hides its play buttons, RULES.md
 * 54.17, so the DecisionFrame prompt must not be hidden either).
 */
export function reactionBannerDeciding(
  state: ReactionWindowState | null | undefined,
  playerId: string,
): boolean {
  const pause = state?.reactionPause ?? null;
  if (
    pause &&
    pause.eligible.includes(playerId) &&
    !pause.passed.includes(playerId) &&
    (state?.queuedPlays?.length ?? 0) === 0
  ) {
    return true;
  }
  const held = state?.heldPlay ?? null;
  return Boolean(
    held && held.eligible.includes(playerId) && !held.passed.includes(playerId),
  );
}

/**
 * Does an open banner actually cover THIS player at THIS screen? The banner lives in the
 * hand dock, which shows only the desk player's hand (`useDeskPlayer`), and `passed` in
 * web-data is redacted per viewer — so a banner deciding for some other hand owner is not
 * visible here, and that owner's DecisionFrame prompts must stay (T-0423 attempt 2). Only
 * the desk player hides their duplicate prompts elsewhere.
 */
export function bannerCoversPlayer(
  state: ReactionWindowState | null | undefined,
  deskPlayerId: string | null | undefined,
  playerId: string,
): boolean {
  return Boolean(deskPlayerId) && playerId === deskPlayerId && reactionBannerDeciding(state, playerId);
}

/*
 * Shared "Not now" dismissals (T-0423 attempt 2). The hand DecisionFrames and the banner
 * buttons offer the same cards from two subtrees (DecisionCenter vs the hand dock), so the
 * dismissal set lives here, keyed per player by the hand rows' key (`"${tab}:${name}"`).
 * `HandReactionPrompts` writes/prunes it; the dock reads it via `useDismissedReactionKeys`
 * and passes it to `reactionPlayables`, so a dismissed card stays hidden in both places for
 * the rest of the window. Pruning mirrors the frames: an entry lives only while its row is
 * live (or recently gone), so the next window prompts again.
 */
const dismissedByPlayer = new Map<string, Set<string>>();
const dismissalSnapshots = new Map<string, readonly string[]>();
const dismissalListeners = new Set<() => void>();
const EMPTY_DISMISSED: readonly string[] = [];

function notifyDismissal(playerId: string): void {
  dismissalSnapshots.delete(playerId);
  dismissalListeners.forEach((listener) => listener());
}

function dismissedSnapshot(playerId: string | null | undefined): readonly string[] {
  if (!playerId) return EMPTY_DISMISSED;
  const cached = dismissalSnapshots.get(playerId);
  if (cached) return cached;
  const fresh = [...(dismissedByPlayer.get(playerId) ?? [])];
  dismissalSnapshots.set(playerId, fresh);
  return fresh;
}

/** Dismiss one hand prompt ("Not now") for the rest of its window, in both prompt surfaces. */
export function dismissReactionKey(playerId: string, tab: "actions" | "notes", name: string): void {
  const key = `${tab}:${name}`;
  let owned = dismissedByPlayer.get(playerId);
  if (!owned) {
    owned = new Set();
    dismissedByPlayer.set(playerId, owned);
  }
  if (owned.has(key)) return;
  owned.add(key);
  notifyDismissal(playerId);
}

/** Drop dismissals whose hand row is no longer live (window closed) - next window re-prompts. */
export function pruneDismissedReactionKeys(playerId: string, liveKeys: Iterable<string>): void {
  const owned = dismissedByPlayer.get(playerId);
  if (!owned || owned.size === 0) return;
  const live = new Set(liveKeys);
  const kept = [...owned].filter((key) => live.has(key));
  if (kept.length === owned.size) return;
  if (kept.length === 0) dismissedByPlayer.delete(playerId);
  else dismissedByPlayer.set(playerId, new Set(kept));
  notifyDismissal(playerId);
}

/** Test/isolation helper: forget every dismissal (or one player's). */
export function clearDismissedReactionKeys(playerId?: string): void {
  if (playerId) {
    dismissedByPlayer.delete(playerId);
    notifyDismissal(playerId);
    return;
  }
  const players = [...dismissedByPlayer.keys()];
  dismissedByPlayer.clear();
  players.forEach(notifyDismissal);
}

/** Current dismissed hand-prompt keys for a player (non-reactive read of the shared store). */
export function dismissedReactionKeysFor(playerId: string | null | undefined): readonly string[] {
  return dismissedSnapshot(playerId);
}

/** The viewer's dismissed hand-prompt keys, reactive across both prompt surfaces. */
export function useDismissedReactionKeys(playerId: string | null | undefined): readonly string[] {
  return useSyncExternalStore(
    (listener) => {
      dismissalListeners.add(listener);
      return () => {
        dismissalListeners.delete(listener);
      };
    },
    () => dismissedSnapshot(playerId),
    () => EMPTY_DISMISSED,
  );
}
