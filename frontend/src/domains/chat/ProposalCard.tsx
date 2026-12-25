import { useState } from "react";
import { useDealActions } from "@/api/useDeals";
import { Button } from "@/ds";
import type { ProposalData, ProposalSideData } from "@/entities/data/types";
import { useTableGuard } from "@/domains/game-shell/components/TurnControls/TradingTable";
import { TradeSummary, usePlayerNameById } from "@/domains/game-shell/components/TurnControls/transactionItems";
import { debtText } from "@/domains/player/components/PromiseCard/promiseText";
import { useAppStore } from "@/state/appStore";
import { STATE_TEXT, hasComponents, tableSide } from "./proposalSides";
import styles from "./Proposal.module.css";

/**
 * A proposal in the chat (R47 47.9): what each side gives, how it stands, and the answers of the two players.
 * `gone` = the game state no longer has it (its step was undone, or it was dropped after it ended).
 */
export function ProposalCard({ proposal, gone = false, atTable = false, me, onChange }: {
  proposal: ProposalData;
  gone?: boolean;
  /** Its components lie on the open table of the two (`proposalsAtTable`). */
  atTable?: boolean;
  me: string | null;
  onChange: (proposal: ProposalData) => void;
}) {
  const { agreeProposal, declineProposal } = useDealActions();
  const { busy, run } = useTableGuard();
  const talkTo = useAppStore((s) => s.talkTo);
  const nameOf = usePlayerNameById();
  // Why Agree was refused; the proposal itself stays open.
  const [refusal, setRefusal] = useState<string | null>(null);
  const { id, author, recipient, give, get } = proposal;
  const open = !gone && proposal.state === "open";
  const gives = (player: string) => (player === me ? "You give" : `${nameOf(player)} gives`);

  const agree = (player: string) =>
    run(async () => {
      setRefusal(null);
      try {
        await agreeProposal(player, id);
      } catch (error) {
        setRefusal(error instanceof Error ? error.message : String(error));
        return;
      }
      // The server has put the components on a table of the two; both still press Ready there.
      if (hasComponents(give) || hasComponents(get)) talkTo(author, "trade");
    });

  return (
    <div className={styles.card} role="group" aria-label={`Proposal ${id}`} data-state={gone ? "gone" : proposal.state}>
      {give && get ? (
        <>
          <Side title={gives(author)} side={give} />
          <Side title={gives(recipient)} side={get} />
        </>
      ) : (
        <p>Private deal</p>
      )}
      <p className={styles.state}>
        {STATE_TEXT[gone ? "gone" : proposal.state]}
        {open && author === me && `, waiting for ${nameOf(recipient)}`}
      </p>
      {open && refusal && <p className={styles.refusal} role="status">{refusal}</p>}
      {open && me !== null && me === recipient && (
        <div className={styles.answers}>
          <Button size="xs" disabled={busy} onClick={() => agree(me)}>Agree</Button>
          <Button size="xs" variant="default" disabled={busy} onClick={() => run(() => declineProposal(me, id))}>Decline</Button>
          <Button size="xs" variant="default" disabled={busy} onClick={() => onChange(proposal)}>Change</Button>
        </div>
      )}
      {/* The author was not here when it was agreed: their window does not open by itself over what they do. */}
      {atTable && (me === author || me === recipient) && (
        <div className={styles.answers}>
          <Button size="xs" onClick={() => talkTo(me === author ? recipient : author, "trade")}>Open the transaction</Button>
        </div>
      )}
      {open && me !== null && me === author && (
        <div className={styles.answers}>
          <Button size="xs" variant="default" disabled={busy} onClick={() => run(() => declineProposal(me, id))}>Take it back</Button>
        </div>
      )}
    </div>
  );
}

function Side({ title, side }: { title: string; side: ProposalSideData }) {
  const exchanged = hasComponents(side);
  return (
    <section className={styles.side} aria-label={title}>
      <h4>{title}</h4>
      {exchanged && <TradeSummary title="In a transaction" side={tableSide(side.components)} />}
      {side.promises.length > 0 && (
        <ul aria-label="Promises, not binding">
          {side.promises.map((terms, i) => {
            const debt = debtText(terms);
            return (
              <li key={i}>
                {terms.text}{terms.text && debt && " "}{debt && `(owes ${debt})`} <i>Not binding</i>
              </li>
            );
          })}
        </ul>
      )}
      {!exchanged && side.promises.length === 0 && <p>Nothing</p>}
    </section>
  );
}
