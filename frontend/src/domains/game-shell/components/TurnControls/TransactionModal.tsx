import { useEffect, useState } from "react";
import { IconHandStop } from "@tabler/icons-react";
import { Button, Group, Stack, Text } from "@/ds";
import { AppModal } from "@/shared/ui/AppModal";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { getPlayerFactionDisplayName } from "@/entities/game/playerUtils";
import type { PlayerData } from "@/entities/data/types";
import { useBoardEditor, useTransactionState } from "@/api/useBoardEditor";
import { useGameState } from "@/api/useGameState";
import { useAppStore } from "@/state/appStore";
import { PromiseDots, isEmptySide } from "./transactionItems";
import { TradingFooter, TradingTable, useTableGuard } from "./TradingTable";
import styles from "./TransactionModal.module.css";

type Props = {
  opened: boolean;
  onClose: () => void;
  gameId: string;
  /** Ja — gracz przy tym ekranie (kładę własne rzeczy). */
  me: PlayerData;
  /** Wszyscy posadzeni gracze (partnerzy wybierani spośród nich). */
  players: PlayerData[];
};

/** Publiczny skrót stołów z web-data — odświeża widok, gdy ktoś coś położy. */
export function useTableStamp(gameId: string, extra: unknown[] = []): string {
  const { data: gameState } = useGameState(gameId);
  return JSON.stringify([gameState?.transactionTables ?? [], ...extra]);
}

function PlayerPick({
  player,
  selected,
  note,
  disabled,
  onPick,
}: {
  player: PlayerData;
  selected: boolean;
  note?: string;
  disabled: boolean;
  onPick: () => void;
}) {
  return (
    <button
      type="button"
      className={styles.pick}
      data-selected={selected || undefined}
      aria-pressed={selected}
      disabled={disabled}
      onClick={onPick}
    >
      {player.faction && <CircularFactionIcon faction={player.faction} size={22} />}
      <span>{getPlayerFactionDisplayName(player)}</span>
      {note && <small>{note}</small>}
    </button>
  );
}

/**
 * Transakcje między graczami (RULES.md 47.1b) — STÓŁ. Wybierasz gracza i siadasz z nim do
 * stołu; każdy kładzie wyłącznie swoje rzeczy (rękę partnera widać dopiero, gdy coś wyłoży),
 * wymiana następuje po Ready obu stron. Do stołu może usiąść każda strona; z nie-sąsiadem
 * (albo poza turą aktywnego) na stole lądują tylko żetony długu (47.3). Niżej rejestr długów.
 */
export function TransactionModal({ opened, onClose, gameId, me, players }: Props) {
  const { openTable, returnDebtTokens, closeTable, setTableReady } = useBoardEditor();
  const { busy, isBusy, run } = useTableGuard();
  const [partnerId, setPartnerId] = useState<string | null>(null);
  const stamp = useTableStamp(gameId, [me.neighbors, me.transactedWith ?? []]);
  const { data: tradeState, isPlaceholderData } = useTransactionState(stamp, me.discordId);
  // Placeholder data is the previous query key's table: lock every table control until the
  // fresh view arrives (T-0751).
  const stale = isPlaceholderData === true;
  const locked = busy || stale;
  // Faza agendy (RULES.md 47.5): każda para raz na agendę, bez sąsiedztwa.
  const { data: gameState } = useGameState(gameId);
  const inAgenda = gameState?.phase?.startsWith("agenda") === true;

  const others = players.filter((p) => p.discordId !== me.discordId);
  const tables = tradeState?.tables ?? [];
  const tableWith = (id: string) => tables.find((t) => t.partner === id) ?? null;
  const viewOf = (id: string) =>
    tradeState?.partners.find((v) => v.playerId === id) ?? null;
  // Domyślnie pierwszy stół, przy którym już siedzę (np. ktoś mnie zaprosił).
  const selectedId = partnerId ?? tables[0]?.partner ?? null;
  const partner = others.find((p) => p.discordId === selectedId) ?? null;
  const table = selectedId ? tableWith(selectedId) : null;

  const pick = (id: string) => {
    // Never drop a request silently: a chip click while busy (or on a stale view) is ignored
    // and the chips are disabled, so `partnerId` and the table request stay in sync.
    if (stale || isBusy()) return;
    setPartnerId(id);
    if (!tableWith(id)) run(() => openTable(me.discordId, id));
  };
  // Opened for one player (portrait menu, an agreed proposal): sit down with them once the tables are
  // known. No dependency list: it waits for a fresh, idle view.
  const talk = useAppStore((s) => s.playerTalk);
  const [asked, setAsked] = useState<typeof talk>(null);
  const countWindow = useAppStore((s) => s.countTransactionWindow);
  useEffect(() => {
    countWindow(1);
    return () => countWindow(-1);
  }, [countWindow]);
  useEffect(() => {
    if (talk?.topic !== "trade" || !tradeState || stale || isBusy()) return;
    // StrictMode runs this twice with the same `talk`; the store already knows that it is done.
    if (useAppStore.getState().playerTalk !== talk) return;
    useAppStore.getState().endTalk();
    setAsked(talk);
    if (others.some((p) => p.discordId === talk.partner)) pick(talk.partner);
  });
  const noteFor = (id: string): string | undefined => {
    const view = viewOf(id);
    if (tableWith(id)) return "at the table";
    if (view?.done) return inAgenda ? "traded this agenda" : "traded this turn";
    if (view && !view.components) return "debt only";
    return undefined;
  };

  const tableStamp =
    gameState?.transactionTables?.find(
      (t) =>
        (t.opener === me.discordId && t.partner === partner?.discordId) ||
        (t.partner === me.discordId && t.opener === partner?.discordId),
    )?.stamp ?? 0;

  // --- Rejestr długów (żetony 47.3) ---
  type Kind = "tg" | "commodities";
  const kindsOf = (kinds?: { tg?: number; commodities?: number }): [Kind, number][] =>
    ([
      ["tg", kinds?.tg ?? 0],
      ["commodities", kinds?.commodities ?? 0],
    ] as [Kind, number][]).filter(([, n]) => n > 0);
  const kindLabel = (kind: Kind) => (kind === "commodities" ? "commodities" : "trade goods");
  const heldByMe = Object.entries(me.debtTokens ?? {})
    .map(([color, kinds]) => ({ color, kinds: kindsOf(kinds) }))
    .filter((entry) => entry.kinds.length > 0);
  const myTokensElsewhere = others
    .map((o) => {
      const kinds = kindsOf(o.debtTokens?.[me.color]);
      return { holder: o, count: kinds.reduce((sum, [, n]) => sum + n, 0) };
    })
    .filter((e) => e.count > 0);
  const issuerOf = (color: string) => players.find((p) => p.color === color);

  return (
    <AppModal
      floating
      minimizable
      restore={asked}
      opened={opened}
      onClose={onClose}
      title="Transaction"
      size={1080}
      // The Ready row lives in the window's footer: the middle of the table scrolls under it.
      footer={
        partner && table ? (
          <TradingFooter
            ready={table.myReady}
            partnerName={getPlayerFactionDisplayName(partner)}
            busy={locked}
            empty={isEmptySide(table.mine) && isEmptySide(table.theirs)}
            onLeave={() => run(() => closeTable(me.discordId, partner.discordId))}
            onReady={(ready) =>
              run(() => setTableReady(me.discordId, partner.discordId, ready, tableStamp))
            }
          />
        ) : undefined
      }
    >
      <Stack gap="md">
        <Text size="sm" c="dimmed">
          Pick a player to open a trade table. Each side adds only their own items, and both sides
          see what is offered once it is on the table. The trade completes when both players click
          Ready; any change clears Ready.{" "}
          {inAgenda
            ? "During the agenda phase, you may make one transaction with each other player without needing to be neighbors. Between agendas, only debt tokens (promises) can be placed on the table."
            : "You may make one transaction per neighbor during each active player's turn. With anyone else, only debt tokens (promises) can be placed on the table."}
        </Text>

        <div className={styles.picks} role="group" aria-label="Players">
          {others.map((p) => (
            <PlayerPick
              key={p.discordId}
              player={p}
              selected={p.discordId === selectedId}
              note={noteFor(p.discordId)}
              disabled={locked}
              onPick={() => pick(p.discordId)}
            />
          ))}
        </div>

        {partner && table && (
          <TradingTable
            gameId={gameId}
            me={me}
            partner={partner}
            table={table}
            tableStamp={tableStamp}
            myPlanets={tradeState?.myPlanets ?? []}
            footer={false}
            guard={{ busy, isBusy, run }}
            stale={stale}
          />
        )}

        <div className={styles.ledger}>
          <h4 className={styles.sideTitle}>Debt tokens you hold</h4>
          {heldByMe.length === 0 ? (
            <span className={styles.none}>Nobody owes you anything on the table.</span>
          ) : (
            heldByMe.map(({ color, kinds }) => {
              const issuer = issuerOf(color);
              if (!issuer) return null;
              const name = getPlayerFactionDisplayName(issuer);
              return (
                <div key={color} className={styles.ledgerGroup}>
                  {kinds.map(([kind, count]) => (
                    <div key={kind} className={styles.ledgerRow}>
                      <PromiseDots color={color} count={count} />
                      <span className={styles.ledgerWho}>
                        {name} owes you {count} {kindLabel(kind)}
                      </span>
                      <Button
                        size="xs"
                        variant="default"
                        disabled={busy}
                        aria-label={`Return 1 ${kindLabel(kind)} from ${name}`}
                        onClick={() =>
                          run(() =>
                            returnDebtTokens(me.discordId, issuer.discordId, 1, kind),
                          )
                        }
                      >
                        Return 1
                      </Button>
                      <Button
                        size="xs"
                        variant="default"
                        disabled={busy}
                        aria-label={`Return all ${kindLabel(kind)} from ${name}`}
                        onClick={() =>
                          run(() =>
                            returnDebtTokens(me.discordId, issuer.discordId, count, kind),
                          )
                        }
                      >
                        Return all
                      </Button>
                    </div>
                  ))}
                  <Button
                    size="xs"
                    variant="default"
                    disabled={busy}
                    aria-label={`Return all from ${name}`}
                    leftSection={<IconHandStop size={14} />}
                    onClick={() =>
                      run(async () => {
                        for (const [kind, count] of kinds) {
                          await returnDebtTokens(me.discordId, issuer.discordId, count, kind);
                        }
                      })
                    }
                  >
                    Return all
                  </Button>
                </div>
              );
            })
          )}
          <h4 className={styles.sideTitle}>Your debt tokens held by others</h4>
          {myTokensElsewhere.length === 0 ? (
            <span className={styles.none}>You owe nothing.</span>
          ) : (
            myTokensElsewhere.map(({ holder, count }) => (
              <div key={holder.discordId} className={styles.ledgerRow}>
                <PromiseDots color={me.color} count={count} />
                <span className={styles.ledgerWho}>
                  You owe {getPlayerFactionDisplayName(holder)}
                </span>
              </div>
            ))
          )}
        </div>

        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>
            Close
          </Button>
        </Group>
      </Stack>
    </AppModal>
  );
}
