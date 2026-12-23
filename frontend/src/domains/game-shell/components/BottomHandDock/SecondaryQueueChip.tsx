import { useState } from "react";
import { useParams } from "react-router-dom";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { IconCheck, IconClockPlay, IconX } from "@tabler/icons-react";
import { Button, Tooltip, buttonClass } from "@/ds";
import { DEFAULT_GAME_ID } from "@/config";
import { fetchJson } from "@/api/fetchJson";
import { useGameState } from "@/api/useGameState";
import { getStrategyCardByInitiative } from "@/entities/lookup/strategyCards";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import hud from "@/shared/ui/hudChrome.module.css";
import holdStyles from "./HoldControls.module.css";
import styles from "./BoostsButton.module.css";
import { ToolHint } from "./ToolHint";

/*
 * Queue a strategy card secondary decision ahead of your turn (RULES.md 30.13): while the primary
 * resolves or players before you answer, decide now. "Don't follow" passes when your turn in the
 * window comes; "Follow" only shows you are ready - the window opens normally on your turn. Only
 * decisions without extra choices are queued here.
 */

type QueueOptions = {
  initiative: number;
  options: Record<string, unknown>;
  queued: { execute: boolean } | null;
  ahead: string[];
  cost: number;
} | null;

async function post(path: string, playerId: string, execute: boolean): Promise<void> {
  const response = await fetch(`/bot/strategy/secondary/${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Actor-Id": playerId },
    body: JSON.stringify({ player_id: playerId, execute, payload: {} }),
  });
  if (!response.ok) throw new Error(`Error ${response.status}`);
}

export function SecondaryQueueChip({ playerId }: { playerId: string }) {
  const params = useParams<{ mapid: string }>();
  const { data: gameState, dataUpdatedAt } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  const relevant =
    gameState?.pendingStrategy != null ||
    gameState?.pendingWindow?.windowType === "STRATEGY_SECONDARY";
  const queryClient = useQueryClient();
  const { data } = useQuery<QueueOptions>({
    queryKey: ["strategy", "queue", playerId, dataUpdatedAt],
    enabled: relevant,
    staleTime: 0,
    // The key follows every game-state poll: keep the last answer while the next one loads, or
    // the chip unmounts and remounts on each poll (flashing, impossible to click).
    placeholderData: keepPreviousData,
    queryFn: async () =>
      fetchJson<QueueOptions>(
        `/bot/strategy/queue-options?player_id=${encodeURIComponent(playerId)}`,
        "strategy queue options",
      ),
  });
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  if (!relevant || !data) return null;

  const card = getStrategyCardByInitiative(data.initiative)?.name ?? `Strategy Card ${data.initiative}`;
  const needsInput = data.options?.needs_input === true;
  const run = (path: string, execute: boolean) => {
    setBusy(true);
    post(path, playerId, execute)
      .catch(() => undefined)
      .finally(() => {
        setBusy(false);
        void queryClient.invalidateQueries({ queryKey: ["strategy", "queue"] });
      });
  };
  const queued = data.queued;
  const Glyph = queued ? IconCheck : IconClockPlay;

  return (
    <>
      <Tooltip
        position="top"
        multiline
        maw={300}
        disabled={open}
        label={
          <ToolHint title="Queue secondary" status={queued ? (queued.execute ? "Queued: you follow." : "Queued: you don't follow.") : "Not queued yet."}>
            Decide on the {card} secondary now: a pass is applied on your turn; if you follow,
            the window still opens for you then.
          </ToolHint>
        }
      >
        <button
          type="button"
          className={buttonClass("default", "sm", holdStyles.toolBtn)}
          // One of the tools (Undo, Hold, Boosts): a word for the state, the card and its meaning in the name and the hint.
          data-tone="queue"
          data-queued={queued ? "" : undefined}
          data-open={open || undefined}
          aria-expanded={open}
          aria-label={`Queue ${card} secondary${queued ? (queued.execute ? ": follow queued" : ": pass queued") : ""}`}
          onClick={() => setOpen((v) => !v)}
        >
          <Glyph size={15} aria-hidden="true" />
          <span className={holdStyles.toolLabel}>
            {queued ? (queued.execute ? "Follow" : "Pass") : "Queue"}
          </span>
        </button>
      </Tooltip>
      {open && (
        <aside className={`${hud.plate} ${holdStyles.panel}`} aria-label={`Queue the ${card} secondary`}>
          <header className={holdStyles.head}>
            <b>{card} - secondary</b>
            <button type="button" className={holdStyles.close} aria-label="Close" onClick={() => setOpen(false)}>
              <IconX size={14} aria-hidden="true" />
            </button>
          </header>
          {data.ahead.length > 0 && (
            <p className={holdStyles.note}>
              Answering before you:{" "}
              {data.ahead.map((pid) => (
                <PlayerTag key={pid} playerId={pid} size={14} />
              ))}
            </p>
          )}
          <p className={holdStyles.note}>
            {data.cost > 0 ? "Following costs 1 command token from your strategy pool. " : ""}
            Others see only that you are ready, not what you chose.
          </p>
          <div className={styles.pay}>
            <Button size="xs" variant={queued && !queued.execute ? "filled" : "default"} disabled={busy} onClick={() => run("queue", false)}>
              Don&apos;t follow
            </Button>
            {!needsInput && (
              <Button size="xs" variant={queued?.execute ? "filled" : "default"} disabled={busy} onClick={() => run("queue", true)}>
                Follow
              </Button>
            )}
            {queued && (
              <Button size="xs" variant="subtle" disabled={busy} onClick={() => run("unqueue", false)}>
                Withdraw
              </Button>
            )}
          </div>
          {needsInput && (
            <p className={styles.note}>Following needs choices - you make them when your turn comes.</p>
          )}
        </aside>
      )}
    </>
  );
}
