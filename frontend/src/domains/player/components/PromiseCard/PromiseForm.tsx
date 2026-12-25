import { useState } from "react";
import { useDealActions } from "@/api/useDeals";
import { Button } from "@/ds";
import type { PlayerData } from "@/entities/data/types";
import { useTableGuard } from "@/domains/game-shell/components/TurnControls/TradingTable";
import { getPlayerFactionDisplayName } from "@/entities/game/playerUtils";
import { AppModal } from "@/shared/ui/AppModal";
import { PrivacyChoice, PromiseFields } from "./PromiseFields";
import { EMPTY_TERMS, isEmptyPromise } from "./promiseText";
import styles from "./PromiseCard.module.css";

/** "Promise" in the portrait menu: write a promise card for one player. */
export function PromiseForm({ me, partner, restore, onClose }: {
  me: string;
  partner: PlayerData;
  /** A new value brings the form back from its pill. */
  restore?: unknown;
  onClose: () => void;
}) {
  const { givePromise } = useDealActions();
  const { busy, run } = useTableGuard();
  const [terms, setTerms] = useState(EMPTY_TERMS);
  const [isPrivate, setPrivate] = useState(false);
  return (
    <AppModal floating minimizable restore={restore} opened onClose={onClose} size={460}
      title={`Promise to ${getPlayerFactionDisplayName(partner)}`}
      footer={
        <Button disabled={busy || isEmptyPromise(terms)}
          onClick={() => run(async () => {
            await givePromise(me, partner.discordId, terms, isPrivate);
            onClose();
          })}>
          Give the promise
        </Button>
      }
    >
      <div className={styles.fields}>
        <p className={styles.note}>Not binding: the game remembers this promise and does not enforce it.</p>
        <PromiseFields value={terms} onChange={setTerms} disabled={busy} />
        <PrivacyChoice value={isPrivate} onChange={setPrivate} disabled={busy} />
      </div>
    </AppModal>
  );
}
