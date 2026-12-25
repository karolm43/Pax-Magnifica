import { useEffect, useRef, useState } from "react";
import { useDealActions, useDealRecords } from "@/api/useDeals";
import { Button } from "@/ds";
import type { PromiseData } from "@/entities/data/types";
import { useTableGuard } from "@/domains/game-shell/components/TurnControls/TradingTable";
import { usePlayerNameById } from "@/domains/game-shell/components/TurnControls/transactionItems";
import { ObjectLabel, ObjectShell } from "@/domains/player/components/silhouettes/ObjectShell";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import { useIsSpectator } from "@/domains/network/useIsSpectator";
import { useViewerSeat } from "@/hooks/useViewerSeat";
import { debtText } from "./promiseText";
import styles from "./PromiseCard.module.css";

const RESULT = { open: "Not binding", kept: "Kept", broken: "Broken" } as const;

/**
 * A promise card (R47 47.9): as tall as a promissory note, but a plain dashed slip that says "Not binding".
 * Only the holder can end it. `me` = the seat at this screen, null for a watcher.
 */
export function PromiseCard({ promise, me }: { promise: PromiseData; me: string | null }) {
  const [opened, setOpened] = useState(false);
  const nameOf = usePlayerNameById();
  const debt = debtText(promise);
  const says = promise.hidden ? promise.text || "Private deal" : promise.text || `Owes ${debt}`;
  return (
    <SmoothPopover opened={opened} onChange={setOpened}>
      <SmoothPopover.Target>
        <ObjectShell
          className={styles.card}
          state={promise.state}
          label={`Promise from ${nameOf(promise.giver)} to ${nameOf(promise.holder)}: ${says}. ${RESULT[promise.state]}`}
          onClick={() => setOpened((open) => !open)}
        >
          <ObjectLabel>{says}</ObjectLabel>
          <span className={styles.tag}>{RESULT[promise.state]}</span>
        </ObjectShell>
      </SmoothPopover.Target>
      <SmoothPopover.Dropdown p={0}>
        <PromiseDetails promise={promise} me={me} debt={debt} />
      </SmoothPopover.Dropdown>
    </SmoothPopover>
  );
}

function PromiseDetails({ promise, me, debt }: { promise: PromiseData; me: string | null; debt: string }) {
  const { closePromise, revealPromise } = useDealActions();
  const { busy, run } = useTableGuard();
  const card = useRef<HTMLDivElement>(null);
  // The popover does not take the focus: without this the keyboard would not reach Kept and Broken.
  useEffect(() => card.current?.focus(), []);
  const holder = me !== null && me === promise.holder;
  const returned = debtText(promise.paid);
  return (
    <div ref={card} className={styles.details} role="dialog" aria-label="Promise" tabIndex={-1}>
      <p className={styles.who}>
        <PlayerTag playerId={promise.giver} /> promised <PlayerTag playerId={promise.holder} />
      </p>
      {promise.private && (
        <p className={styles.note}>
          {!promise.hidden
            ? `Private deal${promise.revealed ? ". Everyone can read the text now, not the amounts." : ""}`
            : promise.revealed
              ? "Private deal: its holder showed the text to everyone, not the amounts."
              : "Private deal: only the two of them know the terms."}
        </p>
      )}
      {promise.text && <p className={styles.text}>{promise.text}</p>}
      {debt && <p>Owes {debt} in debt tokens{returned && ` (${returned} already returned)`}</p>}
      <p className={styles.note}>
        {promise.state === "open"
          ? "Not binding: the game remembers this promise and does not enforce it."
          : `The holder marked it as ${promise.state}.`}
      </p>
      {holder && promise.state === "open" && (
        <div className={styles.actions}>
          <Button size="xs" disabled={busy} onClick={() => run(() => closePromise(me, promise.id, "kept"))}>Kept</Button>
          <Button size="xs" variant="default" disabled={busy} onClick={() => run(() => closePromise(me, promise.id, "broken"))}>Broken</Button>
        </div>
      )}
      {holder && promise.private && promise.state === "broken" && !promise.revealed && promise.text && (
        <div className={styles.actions}>
          <Button size="xs" variant="default" disabled={busy} onClick={() => run(() => revealPromise(me, promise.id))}>
            Show the text to everyone
          </Button>
        </div>
      )}
    </div>
  );
}

/** The promises one player holds; in their own panel also the ones they gave. Open ones come first. */
export function PromiseCards({ playerId }: { playerId: string }) {
  const { promises } = useDealRecords();
  const seat = useViewerSeat();
  const me = useIsSpectator() ? null : (seat?.discordId ?? null);
  const openFirst = (a: PromiseData, b: PromiseData) => Number(a.state !== "open") - Number(b.state !== "open");
  const held = promises.filter((p) => p.holder === playerId).sort(openFirst);
  const given = me === playerId ? promises.filter((p) => p.giver === playerId).sort(openFirst) : [];
  return (
    <>
      <PromiseRow label="Promises" from="giver" promises={held} me={me} />
      <PromiseRow label="Promises you gave" from="holder" promises={given} me={me} />
    </>
  );
}

function PromiseRow({ label, from, promises, me }: {
  label: string;
  /** Whose tag stands at the card: the other player of the promise. */
  from: "giver" | "holder";
  promises: PromiseData[];
  me: string | null;
}) {
  if (promises.length === 0) return null;
  return (
    <div className={styles.group} role="group" aria-label={label}>
      <span className={styles.label}>{label}</span>
      <ul className={styles.row}>
        {promises.map((promise) => (
          <li key={promise.id}>
            <span className={styles.note}>
              {from === "giver" ? "from" : "to"} <PlayerTag playerId={promise[from]} size={14} />
            </span>
            <PromiseCard promise={promise} me={me} />
          </li>
        ))}
      </ul>
    </div>
  );
}
