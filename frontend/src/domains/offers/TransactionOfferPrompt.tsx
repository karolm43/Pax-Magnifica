import { useState } from "react";
import { useParams } from "react-router-dom";
import { IconArrowsExchange } from "@tabler/icons-react";
import { DEFAULT_GAME_ID } from "@/config";
import { useBoardEditor, useTransactionState } from "@/api/useBoardEditor";
import { usePlayerData } from "@/api/usePlayerData";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import {
  TradeSummary,
  isEmptySide,
} from "@/domains/game-shell/components/TurnControls/transactionItems";
import { TransactionModal } from "@/domains/game-shell/components/TurnControls/TransactionModal";
import type { GameState } from "@/entities/data/types";
import styles from "./AbilityPrompts.module.css";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import { DecisionFrame } from "@/shared/ui/DecisionFrame";
import { controlsAllSeats, type SeatControl } from "./OffersModal";

/*
 * Trading-table prompt (RULES.md 47.1b): pops up on its own for every party of an open table.
 * The partner sees an invite ("X sat down to trade with you"), the opener sees their own table
 * waiting for the partner; when the engine opened a table from a Trade deal after replenishing
 * (47.4, prefilled), both sides are asked to confirm. The row opens the same table window as
 * the Transaction button.
 */

/** One open table as read from a hand owner's perspective at this screen. */
export type SeatRow = {
  /** Hand owner at this screen whose view the table is fetched through. */
  owner: string;
  /** The other party at the table. */
  partner: string;
  /** `invite` = I was invited (I am the partner); `own` = I opened the table. */
  role: "invite" | "own";
};

/**
 * The trading-table rows a viewer should see (shared by the prompt and the Decisions-pill
 * count in `AbilityPrompts.tsx` so the two can never diverge):
 * - conservative while `/network/me` loads (`me` undefined) and for a spectator;
 * - host test mode (a seatless network host, `handOwners` empty) shows each table once, from
 *   the opener's side - the decision-window sweep opens saves like this (T-0707);
 * - otherwise one row per hand owner at this screen: the partner's invite, and the opener's own
 *   waiting table (local play with both human seats yields two rows for one table).
 */
export function tradingTableRows(
  tables: readonly { opener: string; partner: string }[] | undefined,
  handOwners: readonly string[],
  me: SeatControl | null | undefined,
): SeatRow[] {
  if (!me || me.spectator === true) return [];
  const everySeat = controlsAllSeats(me) && handOwners.length === 0;
  return (tables ?? []).flatMap((t) => {
    if (everySeat) return [{ owner: t.opener, partner: t.partner, role: "own" as const }];
    const rows: SeatRow[] = [];
    if (handOwners.includes(t.partner)) {
      rows.push({ owner: t.partner, partner: t.opener, role: "invite" });
    }
    if (handOwners.includes(t.opener)) {
      rows.push({ owner: t.opener, partner: t.partner, role: "own" });
    }
    return rows;
  });
}

export function TransactionOfferPrompt({
  gameState,
  handOwners,
  nameOf,
}: {
  gameState: GameState | undefined;
  /** Ludzie przy tym ekranie (sieć: tylko ja; lokalnie: wszyscy ludzie). */
  handOwners: string[];
  nameOf: (playerId: string) => string;
}) {
  const { data: netMe } = useNetworkMe();
  const rows = tradingTableRows(gameState?.transactionTables, handOwners, netMe);
  // One group per owner at this screen, so every row is read through that owner's view.
  const byOwner = new Map<string, SeatRow[]>();
  for (const row of rows) {
    byOwner.set(row.owner, [...(byOwner.get(row.owner) ?? []), row]);
  }
  return (
    <>
      {[...byOwner].map(([owner, mine]) => (
        <OwnerTables
          key={owner}
          owner={owner}
          rows={mine}
          stamp={JSON.stringify(gameState?.transactionTables ?? [])}
          nameOf={nameOf}
          several={byOwner.size > 1}
        />
      ))}
    </>
  );
}

function OwnerTables({
  owner,
  rows,
  stamp,
  nameOf,
  several,
}: {
  owner: string;
  /** Open tables for this owner: the other party and whether this owner opened the table. */
  rows: SeatRow[];
  stamp: string;
  nameOf: (playerId: string) => string;
  several: boolean;
}) {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: tradeState } = useTransactionState(stamp, owner);
  const { data: webData } = usePlayerData(gameId);
  const { closeTable } = useBoardEditor();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const players = (webData?.playerData ?? []).filter((p) => p.faction && p.faction !== "neutral");
  const me = players.find((p) => p.discordId === owner);
  const roleOf = new Map(rows.map((r) => [r.partner, r.role]));
  const tables = (tradeState?.tables ?? []).filter((t) => roleOf.has(t.partner));
  if (!me || tables.length === 0) return null;
  const leave = (partner: string) => {
    if (busy) return;
    setBusy(true);
    void closeTable(owner, partner)
      .catch(() => undefined) // 422 message shown by the messages panel
      .finally(() => setBusy(false));
  };
  return (
    <>
      {tables.map((t) => {
        const from = nameOf(t.partner);
        const own = roleOf.get(t.partner) === "own";
        return (
          <DecisionFrame
            key={t.partner}
            ariaLabel={`Trading table with ${from}`}
            icon={<IconArrowsExchange size={16} aria-hidden="true" />}
            kind={
              <>
                {t.prefilled ? "Trade deal · wash" : own ? "Trading table · waiting" : "Trading table"}
                {several && (
                  <>
                    {" · for "}
                    <PlayerTag playerId={owner} size={13} fallback={nameOf(owner)} />
                  </>
                )}
              </>
            }
            title={
              <b className={styles.title} data-transaction-title>
                {t.prefilled ? "Confirm your Trade deal with " : own ? "Waiting for " : null}
                <PlayerTag playerId={t.partner} size={18} fallback={from} />
                {t.prefilled
                  ? null
                  : own
                    ? " to join your trading table"
                    : " sat down to trade with you"}
              </b>
            }
            onSkip={() => leave(t.partner)}
            skipLabel="Leave"
            onUse={() => setOpen(true)}
            useLabel="Open the table"
            busy={busy}
            // Enter/Esc belong to the current offer (one decision at a time in the column).
            shortcuts={false}
          >
            {own
              ? !isEmptySide(t.mine) && (
                  <TradeSummary
                    title={`You put down${t.myReady ? " · Ready" : ""}`}
                    side={t.mine}
                  />
                )
              : !isEmptySide(t.theirs) && (
                  <TradeSummary
                    title={`${from} puts down${t.theirReady ? " · Ready" : ""}`}
                    side={t.theirs}
                    issuerColor={t.partnerColor ?? undefined}
                  />
                )}
          </DecisionFrame>
        );
      })}
      {open && (
        <TransactionModal
          opened
          onClose={() => setOpen(false)}
          gameId={gameId}
          me={me}
          players={players}
        />
      )}
    </>
  );
}
