import { useState } from "react";
import { useParams } from "react-router-dom";
import { useDealActions, useDealRecords } from "@/api/useDeals";
import { DEFAULT_GAME_ID } from "@/config";
import { usePlayerHand } from "@/domains/game-shell/components/SecretHand/usePlayerHand";
import { useTableGuard } from "@/domains/game-shell/components/TurnControls/TradingTable";
import { TradeCard } from "@/domains/game-shell/components/TurnControls/transactionItems";
import { PrivacyChoice, PromiseFields } from "@/domains/player/components/PromiseCard/PromiseFields";
import { EMPTY_TERMS } from "@/domains/player/components/PromiseCard/promiseText";
import { PlayerChip, playerName } from "@/domains/strategy/PlayerChip";
import { Button, ToggleChip } from "@/ds";
import type { PlayerData, ProposalData, ProposalSideData } from "@/entities/data/types";
import { AppModal } from "@/shared/ui/AppModal";
import { Stepper } from "@/shared/ui/Stepper/Stepper";
import { useGameData } from "@/state/useGameContext";
import { STATE_TEXT, askable, filledSide, noteCatalogue } from "./proposalSides";
import styles from "./Proposal.module.css";

const EMPTY: ProposalSideData = { components: {}, promises: [] };
/** Both sides together (R47 47.9); the server refuses more. */
const MAX_PROMISES = 10;

/** One side of `base` as the form can show it: whatever it has no control for is not taken over. */
const takenOver = (side: ProposalSideData | undefined): ProposalSideData =>
  side ? { ...side, components: askable(side.components) } : EMPTY;
const hasOthers = (side: ProposalSideData | undefined): boolean =>
  Object.keys(side?.components ?? {}).some((name) => !(name in askable({})));

/**
 * "I give ... / You give ...": a new proposal, or (`base`) the answer to one, filled in from it. It may hold what
 * the players do not have yet, so the counters do not stop at their stocks; only Agree checks it.
 */
export function ProposalForm({ me, others, to, base, restore, onClose }: {
  me: string;
  others: PlayerData[];
  /** The player chosen in the chat; the form follows it until a player is picked here. */
  to: string | null;
  base?: ProposalData;
  /** A new value brings the form back from its pill. */
  restore?: unknown;
  onClose: () => void;
}) {
  const gameId = useParams<{ mapid: string }>().mapid ?? DEFAULT_GAME_ID;
  const { createProposal, changeProposal } = useDealActions();
  const { busy, run } = useTableGuard();
  const { data: hand } = usePlayerHand(gameId, { ignoreAuthGate: true, player: me });
  const mine = useGameData()?.playerData?.find((p) => p.discordId === me);
  const [picked, setPicked] = useState(base?.author ?? null);
  const chosen = picked ?? to;
  // The sides swap: what they asked for is what I give.
  const [give, setGive] = useState(() => takenOver(base?.get));
  const [asked, setAsked] = useState(() => takenOver(base?.give));
  const [isPrivate, setPrivate] = useState(base?.private ?? false);
  const partner = others.find((p) => p.discordId === chosen);

  // Only what the form shows is sent: a note of another player, or a fragment I no longer hold, has no control in it.
  const catalogue = partner ? noteCatalogue(partner) : [];
  const note = asked.components.promissory_note;
  const get: ProposalSideData = note && !catalogue.includes(note)
    ? { ...asked, components: { ...asked.components, promissory_note: undefined } }
    : asked;
  const fragments = mine?.relicFragmentCards ?? [];
  const held = give.components.relic_fragments?.filter((id) => fragments.some((f) => f.id === id));
  const content = {
    give: filledSide({ ...give, components: { ...give.components, relic_fragments: held } }),
    get: filledSide(get),
    private: isPrivate,
  };
  const lost = hasOthers(base?.give) || hasOthers(base?.get);
  // The other side can answer it or undo it while I write; my own request also ends it, just before the form closes.
  const { proposals } = useDealRecords();
  const state = base ? (proposals.find((p) => p.id === base.id)?.state ?? "gone") : "open";
  const closed = state !== "open" && !busy;
  const locked = busy || closed;
  const empty = [content.give, content.get].every((s) => Object.keys(s.components).length + s.promises.length === 0);
  const full = give.promises.length + get.promises.length >= MAX_PROMISES;
  const send = (partnerId: string) =>
    run(async () => {
      if (base) await changeProposal(me, base.id, content);
      else await createProposal(me, partnerId, content);
      onClose();
    });

  return (
    <AppModal floating minimizable restore={restore} opened onClose={onClose} size={860}
      title={base && partner ? `Change the proposal from ${playerName(partner)}` : partner ? `Propose a deal to ${playerName(partner)}` : "Propose a deal"}
      footer={<Button disabled={locked || empty || !partner} onClick={() => partner && send(partner.discordId)}>Send the proposal</Button>}
    >
      <div className={styles.form}>
        {closed && <p role="status">You cannot change this proposal any more: {STATE_TEXT[state].toLowerCase()}.</p>}
        {!base && (
          <div className={styles.players} role="group" aria-label="Propose to">
            {others.map((p) => (
              <PlayerChip key={p.discordId} player={p} selected={p.discordId === chosen} disabled={busy}
                onClick={() => setPicked(p.discordId)} />
            ))}
          </div>
        )}
        {partner && (
          <div className={styles.sides}>
            <SideEditor title="I give" side={give} onChange={setGive} disabled={locked} full={full}
              notes={hand?.promissoryNotes ?? []} fragments={fragments} />
            <SideEditor title={`${playerName(partner)} gives`} side={get} onChange={setAsked} disabled={locked} full={full}
              notes={catalogue} notesHint="Notes they could own; their hand stays hidden." />
          </div>
        )}
        {lost && <p className={styles.hint}>The proposal also held cards, fragments or planets. They are not taken over: only their owner can offer them, on the trading table.</p>}
        {base?.private
          ? <p className={styles.hint}>This talk is private and stays private.</p>
          : <PrivacyChoice value={isPrivate} onChange={setPrivate} disabled={locked} />}
        <p className={styles.hint}>Promises are not binding. Everything else goes on a trading table after Agree, where you both press Ready.</p>
      </div>
    </AppModal>
  );
}

function SideEditor({ title, side, onChange, disabled, full, notes, notesHint, fragments = [] }: {
  title: string;
  side: ProposalSideData;
  onChange: (side: ProposalSideData) => void;
  disabled: boolean;
  /** No more promises fit in the proposal. */
  full: boolean;
  notes: string[];
  notesHint?: string;
  fragments?: { id: string; name: string }[];
}) {
  const { components, promises } = side;
  const put = (patch: ProposalSideData["components"]) => onChange({ ...side, components: { ...components, ...patch } });
  const picked = components.relic_fragments ?? [];
  // A note asked of me stays visible even when I do not hold it.
  const asked = components.promissory_note;
  const listed = asked && !notes.includes(asked) ? [asked, ...notes] : notes;
  return (
    <section className={styles.editor} aria-label={title}>
      <h4>{title}</h4>
      <Stepper label="Trade goods" value={components.trade_goods ?? 0} max={20} showMax={false} disabled={disabled}
        onChange={(trade_goods) => put({ trade_goods })} />
      <Stepper label="Commodities" value={components.commodities ?? 0} max={20} showMax={false} disabled={disabled}
        onChange={(commodities) => put({ commodities })} />
      {listed.length > 0 && (
        <div className={styles.notes} role="group" aria-label="Promissory note">
          <span className={styles.hint}>Promissory note, one at most. {notesHint}</span>
          {listed.map((id) => (
            <TradeCard key={id} kind="note" id={id} selected={asked === id} disabled={disabled}
              onToggle={() => put({ promissory_note: asked === id ? undefined : id })} />
          ))}
        </div>
      )}
      {fragments.length > 0 && (
        <div className={styles.players} role="group" aria-label="Relic fragments">
          {fragments.map(({ id, name }) => (
            <ToggleChip key={id} label={name} checked={picked.includes(id)} disabled={disabled}
              onChange={() => put({ relic_fragments: picked.includes(id) ? picked.filter((f) => f !== id) : [...picked, id] })} />
          ))}
        </div>
      )}
      {promises.map((terms, i) => (
        <div key={i} className={styles.promise}>
          <PromiseFields label={promises.length > 1 ? `Promise ${i + 1}` : "Promise"} value={terms} disabled={disabled}
            onChange={(next) => onChange({ ...side, promises: promises.map((p, at) => (at === i ? next : p)) })} />
          <Button size="xs" variant="default" disabled={disabled}
            onClick={() => onChange({ ...side, promises: promises.filter((_, at) => at !== i) })}>
            Remove this promise
          </Button>
        </div>
      ))}
      <Button size="xs" variant="default" disabled={disabled || full}
        onClick={() => onChange({ ...side, promises: [...promises, EMPTY_TERMS] })}>
        Add a promise
      </Button>
    </section>
  );
}
