/*
 * Status tury gry sieciowej (RULES.md 44.5): układa listę `waitReasons` z web-data (backend:
 * `core/actor.describe_wait_reasons`) w to, co pokazuje `TurnStatusChip`. Teksty powodów daje
 * silnik - tu tylko wybór „mój ruch / czekamy" i grupowanie graczy o tym samym powodzie.
 */
import type { WaitReason } from "@/entities/data/types";

export type WaitGroup = { summary: string; playerIds: string[] };

export type WaitStatus = { mine: boolean; groups: WaitGroup[] };

/**
 * Tylko powody blokujące (gracze „w kolejce” nie są jeszcze oczekiwani).
 *
 * `controlAll` = host w trybie testowym steruje każdym graczem - każda decyzja jest „moja".
 * `passed` = czy patrzący już spasował w oknie reakcji (wtedy „may react" to nie jego ruch).
 *
 * Neutral reaction waits (T-0334): while a reaction window is the wait reason and the viewer is
 * only waiting (not deciding, not host test mode), the group carries no player ids and the
 * neutral pause label instead of "may react: …" — the eligible list is not a still-to-act list,
 * and nobody's pass state is shown. The deciding viewer's own group keeps its wording, and
 * ordinary turn/offer waits keep naming the decider. Consumers (TurnStatusChip, battle status)
 * render an empty player list as the label alone.
 */
export function waitStatus(
  reasons: WaitReason[],
  me: string | null,
  { controlAll = false, passed = false }: { controlAll?: boolean; passed?: boolean } = {},
): WaitStatus {
  const blocking = reasons.filter((r) => r.blocking);
  const own = blocking.filter((r) => r.playerId === me && !(passed && r.reasonCode === "react"));
  const mine = controlAll ? blocking.length > 0 : own.length > 0;
  const shown = controlAll || !mine ? blocking : own;
  const grouped: { summary: string; playerIds: string[]; codes: string[] }[] = [];
  for (const { playerId, summary, reasonCode } of shown) {
    const group = grouped.find((g) => g.summary === summary);
    if (group) {
      group.playerIds.push(playerId);
      group.codes.push(reasonCode);
    } else {
      grouped.push({ summary, playerIds: [playerId], codes: [reasonCode] });
    }
  }
  const groups: WaitGroup[] = grouped.map((group) => {
    const neutralReaction =
      !mine && group.codes.length > 0 && group.codes.every((code) => code === "react");
    return neutralReaction
      ? { summary: group.summary.replace(/^may react:\s*/, "Reaction window: "), playerIds: [] }
      : { summary: group.summary, playerIds: group.playerIds };
  });
  return { mine, groups };
}

/** Pełny tekst do podpowiedzi (chip przycina się wielokropkiem). */
export function waitText(
  { mine, groups }: WaitStatus,
  nameOf: (playerId: string) => string,
  controlAll = false,
): string {
  if (groups.length === 0) return "";
  if (mine && !controlAll) return `Your move - ${groups.map((g) => g.summary).join(", ")}`;
  const who = groups
    .map((g) =>
      g.playerIds.length > 0 ? `${g.playerIds.map(nameOf).join(", ")}: ${g.summary}` : g.summary,
    )
    .join("; ");
  return `${mine ? "Your move" : "Waiting for"} - ${who}`;
}
