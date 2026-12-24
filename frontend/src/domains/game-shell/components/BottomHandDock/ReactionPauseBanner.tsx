import { useEffect } from "react";
import { useParams } from "react-router-dom";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useGameData } from "@/state/useGameContext";
import {
  useWindowCloseNotice,
  useWindowStoryResolvers,
  windowPassLine,
  windowStory,
} from "./windowStory";
import { postReactionPause } from "@/api/useActionCard";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import { Named } from "../ActivityPanel/Named";
import { RecentActivity } from "../ActivityPanel/RecentActivity";
import { getStrategyCardByInitiative } from "@/entities/lookup/strategyCards";
import { BannerMeta, MoreTimeButton, PlayableTexts, waitingText } from "./reactionWindowParts";
import { ReactionBannerShell, useBannerStacked } from "./ReactionBannerShell";
import { ReactionQuickPass } from "./ReactionQuickPass";
import { useAutoMoreTime, useWindowRelease } from "./useWindowRelease";
import { buttonClass } from "@/ds";
import type { ReactionPlayableRow } from "./reactionPlayables";
import type { PendingWindow, StrategyAbility } from "@/entities/data/types";
import styles from "./HeldPlayBanner.module.css";

/**
 * Whether the banner reads "<follower> follows <owner>'s <card>" (a secondary by
 * someone other than the card holder) instead of "<player> played <card>".
 * Exhaustive over the backend's `strategy_ability` values (`core/reaction_pause.py`):
 * a new value must be classified here, not silently read as a primary.
 */
function followsCardOwner(
  strategyAbility: StrategyAbility | null | undefined,
  cardOwnerId: string | null | undefined,
  playedBy: string | null | undefined,
): boolean {
  switch (strategyAbility) {
    case "secondary":
      return Boolean(cardOwnerId && playedBy && cardOwnerId !== playedBy);
    case "primary":
    case null:
    case undefined:
      return false;
    default: {
      const exhaustive: never = strategyAbility;
      void exhaustive;
      return false;
    }
  }
}

/**
 * Protective pause (RULES.md 54.10–54.11): in a key window (announced strategy action, revealed
 * agenda, won combat, Sustain Damage) the game waits so players can play a card from their hand
 * (Coup d'Etat, Veto, riders, Salvage, Direct Hit…): without a limit alone against bots, otherwise
 * until a moment only the server knows. Passes are private — the banner never shows how many players
 * passed or who is still to act; a waiting viewer only sees the window label and their own standing.
 */
export function ReactionPauseBanner({
  viewerId,
  onNeedHand,
  playing = false,
  playables = [],
}: {
  /** Gracz, którego rękę widzi ten pulpit (może zagrać kartę albo spasować). */
  viewerId: string | null;
  /** Prośba o rozwinięcie ręki, gdy pauza czeka na decyzję tego gracza. */
  onNeedHand: () => void;
  /** The viewer is dragging a card or filling in its form: asks for more time by itself. */
  playing?: boolean;
  /**
   * The viewer's own playable cards/notes/components right now (T-0423). Named buttons next
   * to Pass; clicking one opens the same play form as dragging the card from the hand.
   */
  playables?: ReactionPlayableRow[];
}) {
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  const pause = gameState?.reactionPause ?? null;
  const key = pause?.key ?? null;
  const asker = viewerId ?? pause?.eligible[0] ?? "";
  const eligible = Boolean(pause && viewerId && pause.eligible.includes(viewerId));
  const passed = Boolean(pause && viewerId && pause.passed.includes(viewerId));
  const deciding = eligible && !passed;
  const longest = pause?.pauseSeconds ?? null;
  // Also for a player the engine has passed for: only clicks may close a timed window early.
  const canPass =
    deciding || (eligible && longest !== null && !(pause?.answered ?? []).includes(viewerId ?? ""));
  const asked = (pause?.askedForTime ?? []).includes(viewerId ?? "");
  // While a Sabotage hold is open the pause release route is gated (422): do not probe it;
  // probing resumes when the hold is over (the key is unchanged, timer restarts then).
  useWindowRelease(
    gameState?.heldPlay ? null : longest !== null || !deciding ? key : null,
    () => {
      if (asker) void postReactionPause("release", asker, key);
    },
  );
  // While a Sabotage hold is open the pause's "wait" route is gated (422) and the request would
  // be lost; ask after the hold, when the player is still playing a card or picks one up again.
  useAutoMoreTime(
    pause &&
    !gameState?.heldPlay &&
    playing &&
    eligible &&
    longest !== null &&
    !asked
      ? `${key}:${pause.openedAt}`
      : null,
    () => void postReactionPause("wait", asker),
  );
  // The viewer's own queued play (RULES.md 54.17): web-data carries only the viewer's entries,
  // so a non-empty list means THIS viewer queued a card/note/component in this pause.
  const hasQueued = (gameState?.queuedPlays?.length ?? 0) > 0;
  const gameData = useGameData();
  const me = gameData?.playerData?.find((p) => p.discordId === viewerId);
  const strategy =
    pause && pause.strategyCard != null && pause.playedBy
      ? getStrategyCardByInitiative(pause.strategyCard, gameData?.strategyCardIdMap)
      : undefined;
  const secondaryLabel =
    viewerId && pause?.playedBy && viewerId !== pause.playedBy
      ? "Secondary — you may follow"
      : "Secondary";

  // Public-fact names and the "how it ended" notice: shared with HeldPlayBanner.
  const storyResolvers = useWindowStoryResolvers();
  useWindowCloseNotice(gameState?.lastWindowResult ?? null, "pause", storyResolvers);

  useEffect(() => {
    if (key && deciding) onNeedHand();
  }, [key, deciding]);

  // Named play buttons (T-0423): only while this viewer may still act, and gone once a play
  // is queued (max one pending play per player in a pause, RULES.md 54.17).
  const showPlays = deciding && !hasQueued && playables.length > 0;
  const playableNames = playables.map((row) => row.name).join(", ");
  useBannerStacked(1, Boolean(pause));

  // A REACTION timing window without a protective pause (T-0707) still shows whom the table waits for, in the
  // same banner. There is no Pass here: the seat that answers does it on the offer in the Decisions column.
  const timingWindow = gameState?.pendingWindow ?? null;
  const reactionWindow =
    timingWindow?.windowType === "REACTION" && !timingWindow.isComplete ? timingWindow : null;
  if (!pause && reactionWindow) {
    return (
      <ReactionWindowSurface
        viewerId={viewerId}
        window={reactionWindow}
        offers={gameState?.pendingOffers ?? []}
      />
    );
  }
  if (!pause) return null;

  const playedBy = pause.playedBy;
  const cardOwnerId = pause.cardOwnerId;
  const following = followsCardOwner(pause.strategyAbility, cardOwnerId, playedBy);

  return (
    <ReactionBannerShell label="Reaction window" order={1}>
      <div className={styles.text}>
        {strategy && playedBy ? (
          <>
            <h2 className={styles.heading}>
              <span className={styles.kicker}>Reaction window</span>{" "}
              {following && cardOwnerId ? (
                <>
                  <PlayerTag playerId={playedBy} size={14} /> follows{" "}
                  <PlayerTag playerId={cardOwnerId} size={14} />
                  {"'s "}
                  <Named
                    kind="strategy"
                    id={String(strategy.initiative)}
                    idMap={gameData?.strategyCardIdMap}
                  />
                </>
              ) : (
                <>
                  <PlayerTag playerId={playedBy} size={14} /> played{" "}
                  <Named
                    kind="strategy"
                    id={String(strategy.initiative)}
                    idMap={gameData?.strategyCardIdMap}
                  />
                </>
              )}
            </h2>
            <small className={styles.strategyAbilities}>
              <span>
                <b>Primary:</b>{" "}
                {strategy.primaryTexts.join(" ") || "No primary ability"}
              </span>
              <span>
                <b>{secondaryLabel}:</b>{" "}
                {strategy.secondaryTexts.join(" ") || "No secondary ability"}
              </span>
            </small>
          </>
        ) : (
          <h2 className={styles.heading}>
            <span className={styles.kicker}>Reaction window</span> {pause.label}
            {pause.subject && (
              <>
                {" · "}
                <PlayerTag playerId={pause.subject} size={14} />
              </>
            )}
          </h2>
        )}
        {!strategy && pause.facts && (
          <span>{windowStory(`${pause.event}/${pause.moment ?? ""}`, pause.facts, pause.label, storyResolvers)}</span>
        )}
        <small>
          {hasQueued
            ? "Your card is queued - cards resolve in turn order after this pause."
            : deciding
              ? showPlays
                ? `You can play: ${playableNames} - or pass.`
                : "You can react: play a card from your hand now, or pass."
              : waitingText(eligible, pause.extensions ?? 0, canPass)}
        </small>
        <small>{windowPassLine(`${pause.event}/${pause.moment ?? ""}`, false, pause.facts)}</small>
        {showPlays && <PlayableTexts rows={playables} />}
        <RecentActivity variant="important" limit={3} />
      </div>
      <BannerMeta deciding={deciding} longest={longest} />
      {/* The order of every decision window: quiet choices, then the way out, then the plays. */}
      <div className={styles.side}>
        {deciding && viewerId && me && (
          <ReactionQuickPass
            me={me}
            category={pause.category}
            inCombat={Boolean(gameState?.activeCombat)}
            onPassed={() => void postReactionPause("pass", viewerId)}
          />
        )}
        {eligible && viewerId && longest !== null && (
          <MoreTimeButton
            asked={asked}
            onAsk={() => void postReactionPause("wait", viewerId)}
          />
        )}
        {canPass && viewerId && (
          <button
            type="button"
            className={buttonClass(showPlays || !deciding ? "default" : "primary", "sm")}
            onClick={() => void postReactionPause("pass", viewerId)}
          >
            Pass
          </button>
        )}
        {showPlays &&
          playables.map((row) => (
            <button
              key={row.key}
              type="button"
              className={buttonClass("primary", "sm")}
              onClick={row.onPlay}
            >
              {row.label}
            </button>
          ))}
      </div>
    </ReactionBannerShell>
  );
}

type PendingOfferSummary = {
  id: string;
  playerId: string;
  mandatory: boolean;
  label: string;
};

function eventLabel(window: PendingWindow): string {
  const raw = String(window.context?.event ?? "").replace(/[._]+/g, " ").trim();
  return raw ? raw.charAt(0).toUpperCase() + raw.slice(1) : "";
}

/**
 * The reaction window surface when `pendingWindow` is REACTION but no `reactionPause` exists
 * (T-0707): same `ReactionBannerShell` look as the paused banner. A viewer with an offer of their own
 * answers it in the Decisions column and sees no second window here; everyone else sees the neutral wait.
 */
function ReactionWindowSurface({
  viewerId,
  window: pending,
  offers,
}: {
  viewerId: string | null;
  window: PendingWindow;
  offers: readonly PendingOfferSummary[];
}) {
  const responderId = pending.currentResponderId;
  const controlling = Boolean(viewerId && responderId && viewerId === responderId);
  const responderOffers = offers.filter((offer) => offer.playerId === responderId);
  const label = eventLabel(pending);
  // The offer itself stands in the Decisions column with its own text and buttons: one moment, one window.
  if (controlling && responderOffers.length > 0) return null;
  return (
    <ReactionBannerShell label="Reaction window" order={1}>
      <div className={styles.text}>
        <h2 className={styles.heading}>
          <span className={styles.kicker}>Reaction window</span> {label}
          {responderId && (
            <>
              {" · "}
              <PlayerTag playerId={responderId} size={14} />
            </>
          )}
        </h2>
        <small>
          {controlling
            ? "Decide on your pending reaction in the Decisions panel."
            : "Waiting for reactions..."}
        </small>
        <RecentActivity variant="important" limit={3} />
      </div>
    </ReactionBannerShell>
  );
}
