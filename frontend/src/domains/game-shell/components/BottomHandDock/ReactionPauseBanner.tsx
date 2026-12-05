import { useEffect } from "react";
import { useParams } from "react-router-dom";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useGameData } from "@/state/useGameContext";
import { postReactionPause } from "@/api/useActionCard";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import { Named } from "../ActivityPanel/Named";
import { getStrategyCardByInitiative } from "@/entities/lookup/strategyCards";
import { MoreTimeButton, bluffProbe, waitingText } from "./reactionWindowParts";
import { ReactionBannerShell } from "./ReactionBannerShell";
import { ReactionQuickPass } from "./ReactionQuickPass";
import { useWindowCountdown } from "./useWindowCountdown";
import { buttonClass } from "@/ds";
import styles from "./HeldPlayBanner.module.css";

/**
 * Pauza ochronna (RULES.md 54.10–54.11): w kluczowym oknie (ogłoszona akcja strategiczna,
 * ujawniona agenda, wygrana walka, Sustain Damage) gra czeka STAŁY czas ustawiony przez hosta, żeby
 * gracze zdążyli zagrać kartę z ręki (Coup d'Etat, Veto, ridery, Salvage, Direct Hit…). Silnik sam
 * pasuje za graczy bez pasującej karty, więc o decyzję jest proszony tylko ten, kto ma co zagrać.
 * Pasy są prywatne — baner nie pokazuje, ilu graczy spasowało (to zdradzałoby, kto ma kartę).
 */
export function ReactionPauseBanner({
  viewerId,
  onNeedHand,
}: {
  /** Gracz, którego rękę widzi ten pulpit (może zagrać kartę albo spasować). */
  viewerId: string | null;
  /** Prośba o rozwinięcie ręki, gdy pauza czeka na decyzję tego gracza. */
  onNeedHand: () => void;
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
      if (asker) void postReactionPause("release", asker);
    },
    false,
    bluffProbe(gameState),
  );

  const eligible = Boolean(pause && viewerId && pause.eligible.includes(viewerId));
  const passed = Boolean(pause && viewerId && pause.passed.includes(viewerId));
  const deciding = eligible && !passed;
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

  if (!pause) return null;

  return (
    <ReactionBannerShell label="Reaction window">
      <div className={styles.text}>
        {strategy && pause.playedBy ? (
          <>
            <b>
              <PlayerTag playerId={pause.playedBy} size={14} /> played{" "}
              <Named
                kind="strategy"
                id={String(strategy.initiative)}
                idMap={gameData?.strategyCardIdMap}
              />
            </b>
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
          <b>
            Reaction window: {pause.label}
            {pause.subject && (
              <>
                {" · "}
                <PlayerTag playerId={pause.subject} size={14} />
              </>
            )}
          </b>
        )}
        <small>
          {deciding
            ? "You can react: play a card from your hand now, or pass."
            : waitingText(eligible, pause.extensions ?? 0)}
        </small>
      </div>
      <div className={styles.side}>
        <span className={styles.count} aria-label="Seconds left">
          {left ?? pause.pauseSeconds}s
        </span>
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
