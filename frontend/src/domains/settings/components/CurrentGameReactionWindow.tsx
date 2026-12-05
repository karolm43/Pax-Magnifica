import { useEffect, useState } from "react";
import { Button, NumberInput, Switch } from "@/ds";
import { useGameState } from "@/api/useGameState";
import {
  postQuickReactionWindows,
  postReactionJitter,
  postReactionWindowSeconds,
  postStrategyReactionWindowSeconds,
} from "@/api/useActionCard";

const STRATEGY_MIN = 2;
const STRATEGY_MAX = 60;
const STRATEGY_DEFAULT = 8;

/**
 * Długość okien reakcji W TRWAJĄCEJ grze (Ustawienia → Reaction windows, RULES.md 54.11): pokazuje
 * bieżącą wartość gry i ustawia nową (tylko host; inny gracz dostaje błąd z serwera).
 */
export function CurrentGameReactionWindow({
  gameId,
  seconds,
}: {
  gameId: string;
  seconds: number;
}) {
  const { data: gameState } = useGameState(gameId);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const current = gameState?.reactionWindowSeconds;

  const apply = () => {
    setBusy(true);
    setError(null);
    postReactionWindowSeconds(seconds)
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)))
      .finally(() => setBusy(false));
  };

  return (
    <span style={{ display: "inline-flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
      <span style={{ fontSize: "var(--text-meta)", color: "var(--ds-ink-lo)" }}>
        {current !== undefined ? `This game: ${current} s` : "No game loaded"}
      </span>
      <Button
        size="xs"
        loading={busy}
        disabled={current === undefined || current === seconds}
        onClick={apply}
      >
        Apply {seconds} s
      </Button>
      {error && (
        <span role="alert" style={{ fontSize: "var(--text-meta)", color: "rgb(var(--gd-red))" }}>
          {error}
        </span>
      )}
    </span>
  );
}

/**
 * Length of the pause after a strategy card is announced IN THE RUNNING GAME (user decision
 * 2026-12-05): its own, shorter setting than the general reaction window. Host only; other players
 * get an error from the server.
 */
export function CurrentGameStrategyReactionWindow({ gameId }: { gameId: string }) {
  const { data: gameState } = useGameState(gameId);
  const current = gameState?.strategyReactionSeconds;
  const [seconds, setSeconds] = useState<number | "">(current ?? STRATEGY_DEFAULT);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (current !== undefined) setSeconds(current);
  }, [current]);

  const valid =
    typeof seconds === "number" && seconds >= STRATEGY_MIN && seconds <= STRATEGY_MAX;

  const apply = () => {
    if (!valid) return;
    setBusy(true);
    setError(null);
    postStrategyReactionWindowSeconds(seconds)
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)))
      .finally(() => setBusy(false));
  };

  return (
    <span style={{ display: "inline-flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
      <NumberInput
        aria-label="Strategy-card pause in seconds"
        w={120}
        min={STRATEGY_MIN}
        max={STRATEGY_MAX}
        value={seconds}
        onChange={(value) => setSeconds(typeof value === "number" ? value : Number(value) || "")}
        disabled={current === undefined}
      />
      <span style={{ fontSize: "var(--text-meta)", color: "var(--ds-ink-lo)" }}>
        {current !== undefined ? `This game: ${current} s` : "No game loaded"}
      </span>
      <Button
        size="xs"
        loading={busy}
        disabled={current === undefined || !valid || current === seconds}
        onClick={apply}
      >
        Apply {valid ? seconds : "…"} s
      </Button>
      {error && (
        <span role="alert" style={{ fontSize: "var(--text-meta)", color: "rgb(var(--gd-red))" }}>
          {error}
        </span>
      )}
    </span>
  );
}

/** „Quick windows” W TRWAJĄCEJ grze (RULES.md 54.12): tylko host; inny gracz dostaje błąd. */
export function CurrentGameQuickWindows({ gameId }: { gameId: string }) {
  const { data: gameState } = useGameState(gameId);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const current = gameState?.quickReactionWindows;

  const change = (enabled: boolean) => {
    setBusy(true);
    setError(null);
    postQuickReactionWindows(enabled)
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)))
      .finally(() => setBusy(false));
  };

  return (
    <span style={{ display: "inline-flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
      <Switch
        checked={current === true}
        disabled={busy || current === undefined}
        onChange={(event) => change(event.currentTarget.checked)}
        aria-label="Quick windows"
        size="sm"
      />
      {error && (
        <span role="alert" style={{ fontSize: "var(--text-meta)", color: "rgb(var(--gd-red))" }}>
          {error}
        </span>
      )}
    </span>
  );
}

/** Bluff range of the CURRENT game (RULES.md 54.13): host only; works with Quick windows. */
export function CurrentGameQuickJitter({ gameId }: { gameId: string }) {
  const { data: gameState } = useGameState(gameId);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const current = gameState?.reactionJitterSeconds;

  const change = (seconds: number) => {
    setBusy(true);
    setError(null);
    postReactionJitter(seconds)
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)))
      .finally(() => setBusy(false));
  };

  return (
    <span style={{ display: "inline-flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
      {[0, 4, 8, 12].map((seconds) => (
        <Button
          key={seconds}
          variant="default"
          size="xs"
          loading={busy && current !== seconds}
          disabled={current === undefined || current === seconds}
          onClick={() => change(seconds)}
        >
          {seconds === 0 ? "Off" : `${seconds} s`}
        </Button>
      ))}
      {error && (
        <span role="alert" style={{ fontSize: "var(--text-meta)", color: "rgb(var(--gd-red))" }}>
          {error}
        </span>
      )}
    </span>
  );
}
