import { useEffect, useId } from "react";
import { useParams } from "react-router-dom";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { postHeld } from "@/api/useActionCard";
import { useGameData } from "@/state/useGameContext";
import {
  useWindowCloseNotice,
  useWindowStoryResolvers,
  windowPassLine,
  windowStory,
} from "./windowStory";
import { RecentActivity } from "../ActivityPanel/RecentActivity";
import { ReactionBannerShell, useBannerStacked } from "./ReactionBannerShell";
import { ReactionQuickPass } from "./ReactionQuickPass";
import { BannerMeta, MoreTimeButton, PlayableTexts, waitingText } from "./reactionWindowParts";
import { useAutoMoreTime, useWindowRelease } from "./useWindowRelease";
import { buttonClass } from "@/ds";
import type { ReactionPlayableRow } from "./reactionPlayables";
import styles from "./HeldPlayBanner.module.css";

/**
 * Sabotage window (RULES.md 53.6, 54.11): a played action card waits, without a limit alone against
 * bots, otherwise until a moment only the server knows. The engine passes for players without
 * Sabotage, so "Drag Sabotage… or pass" is seen only by someone who can cancel the card. Passes are
 * private; the client keeps asking the server whether the window is over.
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
  /** The viewer is dragging a card or filling in its form: asks for more time by itself. */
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
  // Client-side window identity: a restored window (Sabotage cancelled, fresh time) is a new
  // window for automatic "More time", though card and opening time - and the server release
  // key - stay the same.
  const key = held ? `${held.cardId}:${held.openedAt}:${held.restores ?? 0}` : null;
  // Server window key (``card_hold.hold_key`` from the payload) - sent verbatim: a
  // client-rebuilt key would not match for integral timestamps (Python ``100.0`` vs
  // JS ``100``). Without a payload key the release sends none (older fixtures only).
  const releaseKey = held?.key ?? null;
  const owner = held?.playerId ?? "";
  const eligible = Boolean(held && viewerId && held.eligible.includes(viewerId));
  const passed = Boolean(held && viewerId && held.passed.includes(viewerId));
  const deciding = eligible && !passed;
  const longest = held?.holdSeconds ?? null;
  // Also for a player the engine has passed for: only clicks may close a timed window early.
  const canPass =
    deciding || (eligible && longest !== null && !(held?.answered ?? []).includes(viewerId ?? ""));
  const asked = (held?.askedForTime ?? []).includes(viewerId ?? "");
  // The release is claimed by the VIEWER: the server answers 403 when the seat claiming it is
  // not the request's actor, so the card owner's id would stall the window for everyone else.
  const releaser = viewerId ?? owner;
  useWindowRelease(longest !== null || !deciding ? key : null, () => {
    if (releaser) void postHeld("release", releaser, releaseKey);
  });
  useAutoMoreTime(playing && eligible && longest !== null && !asked ? key : null, () => {
    if (viewerId) void postHeld("wait", viewerId);
  });
  const gameData = useGameData();
  const me = gameData?.playerData?.find((p) => p.discordId === viewerId);
  // Public-fact names and the "how it ended" notice: shared with ReactionPauseBanner.
  const storyResolvers = useWindowStoryResolvers();
  useWindowCloseNotice(gameState?.lastWindowResult ?? null, "sabotage", storyResolvers);
  const stacked = useBannerStacked(0, Boolean(held));
  const rulesId = useId();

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
        {held.facts && (
          <span>
            {windowStory("sabotage", held.facts, "Sabotage window", storyResolvers)}
          </span>
        )}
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
            : waitingText(eligible, held.extensions ?? 0, canPass)}
        </small>
        <small>{windowPassLine("sabotage", Boolean(counter))}</small>
        {showPlays && <PlayableTexts rows={playables} />}
        {/* Both windows live: the reaction row below carries the one "What just happened". */}
        {!stacked && <RecentActivity variant="important" limit={3} />}
      </div>
      <BannerMeta deciding={deciding} longest={longest} />
      <div className={styles.side}>
        {deciding && viewerId && me && (
          <ReactionQuickPass
            me={me}
            category="sabotage"
            inCombat={Boolean(gameState?.activeCombat)}
            onPassed={() => void postHeld("pass", viewerId)}
          />
        )}
        {eligible && viewerId && longest !== null && (
          <MoreTimeButton
            asked={asked}
            onAsk={() => void postHeld("wait", viewerId)}
          />
        )}
        {canPass && viewerId && (
          <button
            type="button"
            className={buttonClass(showPlays || !deciding ? "default" : "primary", "sm")}
            onClick={() => void postHeld("pass", viewerId)}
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
