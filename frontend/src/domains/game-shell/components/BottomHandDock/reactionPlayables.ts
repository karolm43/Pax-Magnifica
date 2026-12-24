import { useEffect, useSyncExternalStore } from "react";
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
  /** Full catalogue text of the card/note/component (T-0886: the banner shows it unread). */
  text?: string;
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
  /** Catalogue texts for `kind` "card"/"note" rows (T-0886); components carry their own. */
  textOfCard?: (cardId: string) => string | undefined;
  textOfNote?: (noteId: string) => string | undefined;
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
      text:
        (ready.tab === "notes" ? input.textOfNote?.(ready.id) : input.textOfCard?.(ready.id)) ??
        "",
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
      text: component.text ?? "",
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
 * A REACTION window without a pause whose answer is this player's own pending offer: the Decisions
 * column shows it with its text and buttons, so the banner does not ask a second time (T-0867).
 */
export function reactionAnsweredInColumn(
  state:
    | {
        reactionPause?: unknown;
        pendingWindow?: { currentResponderId?: string | null } | null;
        pendingOffers?: readonly { playerId: string }[] | null;
      }
    | null
    | undefined,
  playerId: string | null | undefined,
): boolean {
  if (!playerId || state?.reactionPause) return false;
  return (
    state?.pendingWindow?.currentResponderId === playerId &&
    (state.pendingOffers ?? []).some((offer) => offer.playerId === playerId)
  );
}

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
 * Shared "Not now" dismissals (T-0423 attempt 2, per game since T-0514). The hand
 * DecisionFrames and the banner buttons offer the same cards from two subtrees
 * (DecisionCenter vs the hand dock), so the dismissal set lives here, keyed per
 * player by the hand rows' key (`"${tab}:${name}"`) - and per GAME: a dismissal in
 * game A must not hide the same card in game B. Switching the active game clears
 * the other games' buckets. `HandReactionPrompts` writes/prunes it; the dock reads
 * it via `useDismissedReactionKeys` and passes it to `reactionPlayables`, so a
 * dismissed card stays hidden in both places for the rest of the window. Pruning
 * mirrors the frames: an entry lives only while its row is live (or recently
 * gone), so the next window prompts again. Component ("Available now") frames in
 * `AbilityPrompts` use the same store via the generic prompt-key functions below.
 *
 * Callers pass their game id; a caller that does not falls back to the most
 * recently activated game bucket, so both surfaces keep sharing one set. Pruning
 * is namespace-aware (attempt 2): each owner prunes only its own sub-bucket.
 */
const dismissedByBucket = new Map<string, Set<string>>();
const dismissalSnapshots = new Map<string, readonly string[]>();
const dismissalListeners = new Set<() => void>();
const EMPTY_DISMISSED: readonly string[] = [];
let activeDismissalGameId = "";
let dismissalVersion = 0;

/**
 * Which prompt surface a dismissal key belongs to (T-0514 attempt 2). Two owners prune
 * the same per-player bucket with disjoint live-key sets - `HandReactionPrompts` to
 * hand-card keys (`"actions:<name>"` / `"notes:<name>"`), `AbilityPrompts` to
 * available-now component keys (`"<player>:<kind>:<component>"`) - so each namespace
 * gets its own sub-bucket and a prune only ever drops keys of its own namespace.
 */
export type DismissalNamespace = "hand" | "component" | "other";

const COMPONENT_KINDS: ReadonlySet<string> = new Set([
  "leader",
  "ability",
  "breakthrough",
  "technology",
]);

export function dismissalNamespaceOf(key: string): DismissalNamespace {
  if (key.startsWith("actions:") || key.startsWith("notes:")) return "hand";
  if (COMPONENT_KINDS.has(key.split(":")[1] ?? "")) return "component";
  return "other";
}

function resolveGameId(gameId: string | null | undefined): string {
  return gameId ?? activeDismissalGameId;
}

function bucketKey(
  playerId: string,
  gameId: string | null | undefined,
  namespace: DismissalNamespace,
): string {
  return `${resolveGameId(gameId)}\u0000${playerId}\u0000${namespace}`;
}

/** Every sub-bucket of one player in one game (or only `namespace`'s, when given). */
function subBucketKeys(
  playerId: string,
  gameId: string | null | undefined,
  namespace?: DismissalNamespace,
): string[] {
  if (namespace) return [bucketKey(playerId, gameId, namespace)];
  const prefix = `${resolveGameId(gameId)}\u0000${playerId}\u0000`;
  return [...dismissedByBucket.keys()].filter((bucket) => bucket.startsWith(prefix));
}

function notifyDismissal(): void {
  dismissalSnapshots.clear();
  dismissalVersion += 1;
  dismissalListeners.forEach((listener) => listener());
}

/**
 * Make `gameId` the active dismissal game, clearing every other game's bucket (a
 * dismissal belongs to one game, T-0514). Returns whether the game changed.
 */
export function activateDismissalGame(gameId: string | null | undefined): boolean {
  if (!gameId || gameId === activeDismissalGameId) return false;
  activeDismissalGameId = gameId;
  for (const bucket of [...dismissedByBucket.keys()]) {
    if (!bucket.startsWith(`${gameId}\u0000`)) dismissedByBucket.delete(bucket);
  }
  dismissalSnapshots.clear();
  notifyDismissal();
  return true;
}

function dismissedSnapshot(
  playerId: string | null | undefined,
  gameId?: string | null,
): readonly string[] {
  if (!playerId) return EMPTY_DISMISSED;
  // One merged snapshot per player+game across all namespaces (readers filter by key).
  const snapshotId = `${resolveGameId(gameId)}\u0000${playerId}`;
  const cached = dismissalSnapshots.get(snapshotId);
  if (cached) return cached;
  const fresh: string[] = [];
  for (const bucket of subBucketKeys(playerId, gameId)) {
    fresh.push(...(dismissedByBucket.get(bucket) ?? []));
  }
  dismissalSnapshots.set(snapshotId, fresh);
  return fresh;
}

/** Dismiss one prompt key ("Not now") for the rest of its window in this game, in both surfaces. */
export function dismissPromptKey(
  playerId: string,
  key: string,
  gameId?: string | null,
): void {
  activateDismissalGame(gameId);
  const bucket = bucketKey(playerId, gameId, dismissalNamespaceOf(key));
  let owned = dismissedByBucket.get(bucket);
  if (!owned) {
    owned = new Set();
    dismissedByBucket.set(bucket, owned);
  }
  if (owned.has(key)) return;
  owned.add(key);
  notifyDismissal();
}

/**
 * Drop dismissals whose row is no longer live (window closed) - next window re-prompts.
 * With `namespace`, only that namespace's sub-bucket is pruned (T-0514 attempt 2): the
 * hand owner's prune can never delete a component dismissal and vice versa. Without
 * one, every namespace of this player+game is pruned (legacy single-owner callers).
 */
export function pruneDismissedPromptKeys(
  playerId: string,
  liveKeys: Iterable<string>,
  gameId?: string | null,
  namespace?: DismissalNamespace,
): void {
  activateDismissalGame(gameId);
  const live = new Set(liveKeys);
  let changed = false;
  for (const bucket of subBucketKeys(playerId, gameId, namespace)) {
    const owned = dismissedByBucket.get(bucket);
    if (!owned || owned.size === 0) continue;
    const kept = [...owned].filter((key) => live.has(key));
    if (kept.length === owned.size) continue;
    changed = true;
    if (kept.length === 0) dismissedByBucket.delete(bucket);
    else dismissedByBucket.set(bucket, new Set(kept));
  }
  if (changed) notifyDismissal();
}

/** Test/isolation helper: forget every dismissal (or one player's, across games). */
export function clearDismissedReactionKeys(playerId?: string): void {
  if (playerId) {
    for (const bucket of [...dismissedByBucket.keys()]) {
      if (bucket.includes(`\u0000${playerId}\u0000`)) dismissedByBucket.delete(bucket);
    }
    dismissalSnapshots.clear();
    notifyDismissal();
    return;
  }
  dismissedByBucket.clear();
  dismissalSnapshots.clear();
  notifyDismissal();
}

/** Current dismissed prompt keys for a player in a game (non-reactive read of the shared store). */
export function dismissedPromptKeysFor(
  playerId: string | null | undefined,
  gameId?: string | null,
): readonly string[] {
  return dismissedSnapshot(playerId, gameId);
}

function subscribeDismissals(listener: () => void): () => void {
  dismissalListeners.add(listener);
  return () => {
    dismissalListeners.delete(listener);
  };
}

/** The viewer's dismissed prompt keys, reactive across both prompt surfaces. */
export function useDismissedPromptKeys(
  playerId: string | null | undefined,
  gameId?: string | null,
): readonly string[] {
  useEffect(() => {
    activateDismissalGame(gameId);
  }, [gameId]);
  return useSyncExternalStore(
    subscribeDismissals,
    () => dismissedSnapshot(playerId, gameId),
    () => EMPTY_DISMISSED,
  );
}

/**
 * A counter that bumps on every dismissal change - for surfaces that read several
 * players' buckets at once (the DecisionCenter's component frames), where a
 * per-player hook cannot be called in a loop.
 */
export function useDismissalStoreVersion(): number {
  return useSyncExternalStore(
    subscribeDismissals,
    () => dismissalVersion,
    () => 0,
  );
}

/** Dismiss one hand prompt ("Not now") for the rest of its window, in both prompt surfaces. */
export function dismissReactionKey(
  playerId: string,
  tab: "actions" | "notes",
  name: string,
  gameId?: string | null,
): void {
  dismissPromptKey(playerId, `${tab}:${name}`, gameId);
}

/** Drop hand dismissals whose row is no longer live (window closed) - next window re-prompts. */
export function pruneDismissedReactionKeys(
  playerId: string,
  liveKeys: Iterable<string>,
  gameId?: string | null,
): void {
  // The hand owner only ever prunes the hand namespace (T-0514 attempt 2).
  pruneDismissedPromptKeys(playerId, liveKeys, gameId, "hand");
}

/** Current dismissed hand-prompt keys for a player (non-reactive read of the shared store). */
export function dismissedReactionKeysFor(
  playerId: string | null | undefined,
  gameId?: string | null,
): readonly string[] {
  return dismissedPromptKeysFor(playerId, gameId);
}

/** The viewer's dismissed hand-prompt keys, reactive across both prompt surfaces. */
export function useDismissedReactionKeys(
  playerId: string | null | undefined,
  gameId?: string | null,
): readonly string[] {
  return useDismissedPromptKeys(playerId, gameId);
}
