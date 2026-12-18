import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useGameData } from "@/state/useGameContext";
import { postReactionPause } from "@/api/useActionCard";
import { useOfferActions } from "@/api/useOffers";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import { Named } from "../ActivityPanel/Named";
import { RecentActivity } from "../ActivityPanel/RecentActivity";
import { getStrategyCardByInitiative } from "@/entities/lookup/strategyCards";
import { MoreTimeButton, bluffProbe, waitingText } from "./reactionWindowParts";
import { ReactionBannerShell, useBannerClock } from "./ReactionBannerShell";
import { ReactionQuickPass } from "./ReactionQuickPass";
import { useWindowCountdown } from "./useWindowCountdown";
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
 * agenda, won combat, Sustain Damage) the game waits a fixed host-set time so players can play a
 * card from their hand (Coup d'Etat, Veto, riders, Salvage, Direct Hit…). Passes are private —
 * the banner never shows how many players passed or who is still to act; a waiting viewer only
 * sees the window label, the countdown, and their own standing.
 */
export function ReactionPauseBanner({
  viewerId,
  onNeedHand,
  playables = [],
}: {
  /** Gracz, którego rękę widzi ten pulpit (może zagrać kartę albo spasować). */
  viewerId: string | null;
  /** Prośba o rozwinięcie ręki, gdy pauza czeka na decyzję tego gracza. */
  onNeedHand: () => void;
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
  const left = useWindowCountdown(
    key,
    pause?.pauseSeconds ?? 0,
    () => {
      if (asker) void postReactionPause("release", asker, key);
    },
    false,
    bluffProbe(gameState),
  );

  const eligible = Boolean(pause && viewerId && pause.eligible.includes(viewerId));
  const passed = Boolean(pause && viewerId && pause.passed.includes(viewerId));
  const deciding = eligible && !passed;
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

  useEffect(() => {
    if (key && deciding) onNeedHand();
  }, [key, deciding]);

  // Named play buttons (T-0423): only while this viewer may still act, and gone once a play
  // is queued (max one pending play per player in a pause, RULES.md 54.17).
  const showPlays = deciding && !hasQueued && playables.length > 0;
  const playableNames = playables.map((row) => row.name).join(", ");
  const shown = pause ? (left ?? pause.pauseSeconds) : null;
  const { showClock } = useBannerClock(1, shown);

  // A REACTION timing window without a protective pause (T-0707) still gets a surface:
  // reuse the reaction banner shell so the controlled seat sees the window and can pass
  // (an optional pending offer) or answer in the Decisions column.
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
            Reaction window: {pause.label}
            {pause.subject && (
              <>
                {" · "}
                <PlayerTag playerId={pause.subject} size={14} />
              </>
            )}
          </h2>
        )}
        <small>
          {hasQueued
            ? "Your card is queued - cards resolve in turn order after this pause."
            : deciding
              ? showPlays
                ? `You can play: ${playableNames} - or pass.`
                : "You can react: play a card from your hand now, or pass."
              : waitingText(eligible, pause.extensions ?? 0)}
        </small>
        <RecentActivity />
      </div>
      <div className={styles.side}>
        {/* Held play live too: one clock for both rows, the window ending first (T-0563). */}
        {showClock && (
          <span className={styles.count} aria-label="Seconds left">
            {shown}s
          </span>
        )}
        {showPlays &&
          playables.map((row) => (
            <button
              key={row.key}
              type="button"
              className={buttonClass("default", "sm")}
              onClick={row.onPlay}
            >
              {row.label}
            </button>
          ))}
        {deciding && viewerId && (
          <button
            type="button"
            className={buttonClass("primary", "sm")}
            onClick={() => void postReactionPause("pass", viewerId)}
          >
            Pass
          </button>
        )}
        {eligible && viewerId && (
          <MoreTimeButton
            asked={(pause.askedForTime ?? []).includes(viewerId)}
            onAsk={() => void postReactionPause("wait", viewerId)}
          />
        )}
        {deciding && viewerId && me && (
          <ReactionQuickPass
            me={me}
            category={pause.category}
            inCombat={Boolean(gameState?.activeCombat)}
            onPassed={() => void postReactionPause("pass", viewerId)}
          />
        )}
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
 * (T-0707): same `ReactionBannerShell` look as the paused banner. A controlling viewer gets a
 * Pass for an optional pending offer (declining it advances the REACTION queue) and the line
 * points to the Decisions column for the full answer; everyone else sees the neutral wait.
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
  const passable = controlling ? responderOffers.find((offer) => !offer.mandatory) : undefined;
  const label = eventLabel(pending);
  return (
    <ReactionBannerShell label="Reaction window" order={1}>
      <div className={styles.text}>
        <h2 className={styles.heading}>
          Reaction window{label ? `: ${label}` : ""}
          {responderId && (
            <>
              {" · "}
              <PlayerTag playerId={responderId} size={14} />
            </>
          )}
        </h2>
        <small>
          {controlling
            ? passable
              ? "Answer your pending reaction in the Decisions panel, or pass."
              : "Decide on your pending reaction in the Decisions panel."
            : "Waiting for reactions..."}
        </small>
        <RecentActivity />
      </div>
      {passable && responderId && (
        <div className={styles.side}>
          <ReactionWindowPassButton playerId={responderId} offerId={passable.id} />
        </div>
      )}
    </ReactionBannerShell>
  );
}

/** Declines one optional pending offer (the Pass of a REACTION window without a pause). */
function ReactionWindowPassButton({ playerId, offerId }: { playerId: string; offerId: string }) {
  const actions = useOfferActions();
  const [busy, setBusy] = useState(false);
  return (
    <button
      type="button"
      className={buttonClass("primary", "sm")}
      disabled={busy}
      onClick={() => {
        setBusy(true);
        void actions
          .decline(playerId, offerId)
          .catch(() => undefined)
          .finally(() => setBusy(false));
      }}
    >
      Pass
    </button>
  );
}
