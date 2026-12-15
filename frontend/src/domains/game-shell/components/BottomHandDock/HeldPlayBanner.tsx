import { useEffect, useId } from "react";
import { useParams } from "react-router-dom";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { postHeld } from "@/api/useActionCard";
import { useGameData } from "@/state/useGameContext";
import { RecentActivity } from "../ActivityPanel/RecentActivity";
import { ReactionBannerShell, useBannerClock } from "./ReactionBannerShell";
import { ReactionQuickPass } from "./ReactionQuickPass";
import { MoreTimeButton, bluffProbe, waitingText } from "./reactionWindowParts";
import { useWindowCountdown } from "./useWindowCountdown";
import { buttonClass } from "@/ds";
import type { ReactionPlayableRow } from "./reactionPlayables";
import styles from "./HeldPlayBanner.module.css";

/**
 * Okno Sabotage (RULES.md 53.6, 54.11): zagrana karta akcji czeka STAŁY czas ustawiony przez
 * hosta. Silnik sam pasuje za graczy bez Sabotage, więc „Drag Sabotage… or pass” widzi tylko ten,
 * kto może kartę anulować. Pasy są prywatne; po czasie klient prosi serwer o zwolnienie (serwer i
 * tak sprawdza własny zegar, a dowolny kolejny POST też zwalnia okno).
 */
export function HeldPlayBanner({
  viewerId,
  onNeedHand,
  playing = false,
  playables = [],
}: {
  /** Gracz, którego rękę widzi ten pulpit (może spasować / zagrać Sabotage). */
  viewerId: string | null;
  /** Prośba o rozwinięcie ręki, gdy okno czeka na decyzję tego gracza. */
  onNeedHand: () => void;
  /** Gracz właśnie przeciąga kartę albo wypełnia formularz zagrania - zegar okna stoi. */
  playing?: boolean;
  /**
   * The viewer's own playable cards right now (T-0423, e.g. Sabotage). Named buttons next to
   * Pass; clicking one opens the same play form as dragging the card from the hand.
   */
  playables?: ReactionPlayableRow[];
}) {
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  const held = gameState?.heldPlay ?? null;
  const key = held ? `${held.cardId}:${held.openedAt}` : null;
  // Server window key (``card_hold.hold_key`` from the payload) - sent verbatim: a
  // client-rebuilt key would not match for integral timestamps (Python ``100.0`` vs
  // JS ``100``). Without a payload key the release sends none (older fixtures only).
  const releaseKey = held?.key ?? null;
  const owner = held?.playerId ?? "";
  const frozen = Boolean(held?.frozen);
  const left = useWindowCountdown(
    key,
    held?.holdSeconds ?? 0,
    () => {
      if (owner) void postHeld("release", owner, releaseKey);
    },
    frozen || playing,
    bluffProbe(gameState),
  );

  const eligible = Boolean(held && viewerId && held.eligible.includes(viewerId));
  const passed = Boolean(held && viewerId && held.passed.includes(viewerId));
  const deciding = eligible && !passed;
  const me = useGameData()?.playerData?.find((p) => p.discordId === viewerId);
  const shown = held ? (left ?? held.holdSeconds) : null;
  const { stacked, showClock } = useBannerClock(0, shown);
  const rulesId = useId();

  // Przeciąganie / formularz Sabotage zatrzymuje zegar także na serwerze (i u pozostałych).
  // A player who passed may still play Sabotage while the window is open.
  const freezing = Boolean(key && eligible && playing && viewerId);
  useEffect(() => {
    if (!freezing || !viewerId) return;
    void postHeld("freeze", viewerId);
    return () => void postHeld("unfreeze", viewerId);
  }, [freezing, key, viewerId]);

  useEffect(() => {
    if (key && deciding) onNeedHand();
  }, [key, deciding]);

  if (!held) return null;
  // Named play buttons (T-0423): only while this viewer may still act in the window.
  const showPlays = deciding && playables.length > 0;
  const playableNames = playables.map((row) => row.name).join(", ");
  const mine = viewerId === held.playerId;
  // Sabotage na tę kartę czeka na Instinct Training (RULES.md 62.9): teraz anuluje się Sabotage.
  const counter = held.counter ?? null;

  return (
    <ReactionBannerShell label="Sabotage window" order={0}>
      <div className={styles.text}>
        {/* The window's visible title (T-0563, AG-20): what it is and which card waits. */}
        <h2
          className={styles.heading}
          title={stacked ? held.text : undefined}
          aria-describedby={stacked ? rulesId : undefined}
        >
          <span className={styles.kicker}>Sabotage window</span>{" "}
          {mine ? "You play" : "Played"}: {held.cardName}
        </h2>
        {/* Both windows live: the card's rules text gives way on screen (the stack reached 258 px
            at 1366 on strategy-card keys). The name stays; the text stays in the a11y tree as the
            heading's description (a `hidden` node referenced by aria-describedby takes no room). */}
        {stacked ? (
          <span id={rulesId} hidden>
            {held.text}
          </span>
        ) : (
          <span>{held.text}</span>
        )}
        {counter && (
          <span>
            {viewerId === counter.playerId ? "You play" : "Played"}: {counter.cardName}. This
            cancels the card above unless it is cancelled first.
          </span>
        )}
        <small>
          {deciding
            ? counter
              ? `Use Instinct Training to cancel the Sabotage, or pass.${
                  showPlays ? ` You can play: ${playableNames}.` : ""
                }`
              : showPlays
                ? `You can play: ${playableNames} - or pass.`
                : "Drag Sabotage from your hand to cancel it, or pass."
            : waitingText(eligible, held.extensions ?? 0)}
        </small>
        {/* Both windows live: the reaction row below carries the one "What just happened". */}
        {!stacked && <RecentActivity />}
      </div>
      <div className={styles.side}>
        {showClock && (
          <span className={styles.count} aria-label="Seconds left">
            {shown}s{frozen || playing ? " ⏸" : ""}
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
            onClick={() => void postHeld("pass", viewerId)}
          >
            Pass
          </button>
        )}
        {eligible && viewerId && (
          <MoreTimeButton
            asked={(held.askedForTime ?? []).includes(viewerId)}
            onAsk={() => void postHeld("wait", viewerId)}
          />
        )}
        {deciding && viewerId && me && (
          <ReactionQuickPass
            me={me}
            category="sabotage"
            inCombat={Boolean(gameState?.activeCombat)}
            onPassed={() => void postHeld("pass", viewerId)}
          />
        )}
      </div>
    </ReactionBannerShell>
  );
}
