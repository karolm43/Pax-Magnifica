import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties } from "react";
import { createPortal } from "react-dom";
import { useParams } from "react-router-dom";
import {
  IconArrowsExchange,
  IconEye,
  IconGavel,
  IconMapPin,
} from "@tabler/icons-react";
import { DEFAULT_GAME_ID } from "@/config";
import { useBoardEditor, useActivityFeed } from "@/api/useBoardEditor";
import { usePlayerData } from "@/api/usePlayerData";
import { useCanActAs, useNetworkMe } from "@/domains/network/useNetworkMe";
import { humanHandOwners } from "@/domains/offers/handReactions";
import { setInlineRefusal } from "@/domains/game-shell/components/Notifications/inlineRefusal";
import { TransactionModal } from "@/domains/game-shell/components/TurnControls/TransactionModal";
import { useAppStore } from "@/state/appStore";
import { buttonClass } from "@/ds";
import { getAgenda } from "@/entities/lookup/agendas";
import { prettifyId } from "@/domains/game-shell/components/GameEventPanel/eventFormatting";
import { PHASE_WINDOW } from "@/hooks/useDecisionZone";
import type { AgendaPhaseData } from "@/entities/data/types";
import { AgendaCard, EmptyAgenda } from "./AgendaCard";
import { AgendaHistory } from "./AgendaHistory";
import { AgendaPassButtons } from "./AgendaPassButtons";
import { isPlanetAgenda, useAgendaMapPick } from "./AgendaMapPick";
import { Ballot } from "./Ballot";
import { CouncilStatus } from "./CouncilStatus";
import { FlightLayer, useCouncilMotion } from "./councilMotion";
import { resultStamp } from "./agendaView";
import { outcomeLabel } from "./outcomeLabel";
import { Outcomes } from "./Outcomes";
import { Senate } from "./Senate";
import { usePlayers, type LookOf } from "./usePlayers";
import { tutorialTarget } from "@/domains/tutorial/targets";
import styles from "./AgendaOverlay.module.css";

const BACKDROP = 'url("/static/extra/agenda2.jpg"), url("/static/extra/starfield.png")';

/** Who sits down at the transaction table from the Council: in a network game, me; locally, the voter or the first human. */
function useCouncilTrader(voter: string | null) {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: webData } = usePlayerData(gameId);
  const { data: networkMe } = useNetworkMe();
  const { data: feed } = useActivityFeed();
  const owners = humanHandOwners(networkMe, feed?.players);
  const meId = voter && owners.includes(voter) ? voter : (owners[0] ?? null);
  const players = (webData?.playerData ?? []).filter((p) => p.faction && p.faction !== "neutral");
  const me = players.find((p) => p.discordId === meId);
  return me ? { gameId, me, players } : null;
}

/** The middle of the chamber: the card with everything that belongs to it, the outcomes beside it. */
function Podium({
  agenda,
  lookOf,
  canPick,
  selected,
  onSelect,
  manual,
  setManual,
  covertCard,
}: {
  agenda: AgendaPhaseData;
  lookOf: LookOf;
  canPick: boolean;
  selected: string | null;
  onSelect: (outcome: string) => void;
  manual: string;
  setManual: (value: string) => void;
  covertCard: AgendaPhaseData["card"];
}) {
  const card = agenda.card;
  // Motion plays only for what happens while the window is open, not when it opens.
  const cardKey = `${agenda.agendaNumber}:${card?.id ?? ""}`;
  const [initialCard] = useState(cardKey);
  const startMapPick = useAgendaMapPick((s) => s.start);
  const live = card != null && !agenda.unresolvable;
  // Covert Legislation: whoever may see the hidden agenda gets it as the card of the vote.
  const hidden = agenda.covert ? covertCard : null;
  return (
    <section className={styles.podium} aria-label="Agenda">
      <div className={styles.cardColumn}>
        {card ? (
          <AgendaCard
            key={cardKey}
            card={hidden ?? card}
            kicker={hidden ? "Hidden · only you see it" : undefined}
            flip={cardKey !== initialCard}
          />
        ) : (
          <EmptyAgenda agenda={agenda} />
        )}

        {card && agenda.covert ? (
          <p className={styles.note}>
            Covert Legislation: you vote on the outcomes of a <b>hidden agenda</b>. It is revealed
            when it resolves.
          </p>
        ) : null}

        {agenda.revoteLaw ? (
          <p className={styles.note}>
            Miscount Disclosed: players vote again on{" "}
            <b>{getAgenda(agenda.revoteLaw)?.name ?? prettifyId(agenda.revoteLaw)}</b>.
          </p>
        ) : null}

        {card && agenda.unresolvable ? (
          <p className={styles.warn}>This agenda has no valid outcome right now.</p>
        ) : null}

        {live && isPlanetAgenda(agenda.kind) && canPick ? (
          // "Elect Planet" (U6): the planet is picked ONLY on the map.
          <button
            type="button"
            className={buttonClass(selected ? "default" : "primary", "lg", styles.mapPickBtn)}
            onClick={startMapPick}
            {...tutorialTarget("agenda-map-pick")}
          >
            <IconMapPin size={16} aria-hidden="true" />
            {selected ? "Choose another planet on the map" : "Choose a planet on the map"}
          </button>
        ) : null}

        {live && agenda.kind === "manual" ? (
          <input
            className={styles.manualInput}
            value={manual}
            maxLength={80}
            disabled={!canPick}
            aria-label="Outcome in your own words"
            placeholder="Describe the outcome"
            onChange={(e) => {
              setManual(e.target.value);
              onSelect(e.target.value);
            }}
          />
        ) : null}
      </div>

      {live ? (
        <Outcomes
          agenda={agenda}
          lookOf={lookOf}
          canPick={canPick}
          selected={selected}
          onSelect={onSelect}
        />
      ) : null}
    </section>
  );
}
export function CouncilWindow({
  agenda,
  canAdvance,
  covertCard,
  reactionLabel,
}: {
  agenda: AgendaPhaseData;
  canAdvance: boolean;
  covertCard: AgendaPhaseData["card"];
  /** Label of the open reaction pause; the engine refuses votes until it closes (RULES.md 54.10). */
  reactionLabel: string | null;
}) {
  const { lookOf, round } = usePlayers();
  const api = useBoardEditor();
  const setHidden = useAppStore((s) => s.setAgendaHidden);
  const [busy, setBusy] = useState(false);
  const [refusal, setRefusal] = useState<string | null>(null);
  const [tradeOpen, setTradeOpen] = useState(false);
  const trader = useCouncilTrader(agenda.currentVoter ?? null);
  const [selected, setSelected] = useState<string | null>(null);
  const [manual, setManual] = useState("");
  const room = useRef<HTMLDivElement>(null);
  const { flights, done } = useCouncilMotion(agenda, lookOf);
  const laws = Object.keys(agenda.lawsInPlay);
  const voterLook = agenda.currentVoter ? lookOf(agenda.currentVoter) : null;
  const stamp = agenda.card && resultStamp(agenda, (o) => outcomeLabel(agenda, o, lookOf));
  const [initialResult] = useState(stamp ? agenda.agendaNumber : null);

  // A new agenda or a new step starts with no outcome selected and no stale refusal.
  useEffect(() => {
    setSelected(null);
    setManual("");
    setRefusal(null);
  }, [agenda.agendaNumber, agenda.card?.id, agenda.step]);

  // The line above the ballot is the only place of a refusal: the notice does not repeat it.
  useLayoutEffect(() => {
    setInlineRefusal(refusal);
    return () => setInlineRefusal(null);
  }, [refusal]);

  const run = (fn: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    void fn()
      .then(() => setRefusal(null))
      .catch((error: unknown) =>
        // The engine's message (422 from `post()`) stays by the action.
        setRefusal(error instanceof Error ? error.message : String(error)),
      )
      .finally(() => setBusy(false));
  };
  // Tie (U4): the speaker resolves it by clicking an outcome beside the card.
  const tiebreakClick = agenda.step === "TIEBREAK" && agenda.kind !== "manual";
  // Only the voter (VOTE) or the speaker (TIEBREAK) picks on the podium / map; the other seats
  // only watch, so their podium stays inert and no map highlight is offered to them.
  const canActAs = useCanActAs();
  const canPick =
    !busy &&
    ((agenda.step === "VOTE" &&
      agenda.currentVoter != null &&
      !agenda.unresolvable &&
      canActAs(agenda.currentVoter)) ||
      (agenda.step === "TIEBREAK" && agenda.kind === "manual" && canActAs(agenda.speakerId)) ||
      (tiebreakClick && canActAs(agenda.speakerId)));
  const pickOutcome = (outcome: string) => {
    if (tiebreakClick) run(() => api.agendaDecide(agenda.speakerId ?? "", outcome));
    else setSelected(outcome);
  };
  // A planet picked on the map (U6) becomes the selected outcome on return to the Council (the
  // speaker's decision during a tie). Runs after the reset above, so it is not overwritten.
  const takeMapPick = useAgendaMapPick((s) => s.take);
  useEffect(() => {
    const planet = takeMapPick();
    if (planet != null && canPick) pickOutcome(planet);
    // Only on opening the window (returning from the map).
  }, []);

  return createPortal(
    <div
      ref={room}
      className={styles.overlay}
      // Full-screen window: the hand dock collapses to a strip, and the window reserves its space.
      data-fullscreen-overlay=""
      // Reaction banners sit in the status row, notices beside the card (their CSS reads this).
      data-council=""
      {...tutorialTarget("agenda-window")}
      // A phase window (U3): the Decisions centre waits as "+N" and does not cover the Ballot.
      {...PHASE_WINDOW}
      style={{ "--att-rgb": voterLook?.rgb ?? "var(--ds-cta-rgb)" } as CSSProperties}
      role="dialog"
      aria-label="Galactic Council - agenda phase"
    >
      <div className={styles.backdrop} style={{ backgroundImage: BACKDROP }} aria-hidden="true" />
      <header className={styles.topBar}>
        <h2 className={styles.title}>
          <IconGavel size={20} aria-hidden="true" />
          Galactic Council
          <small>
            {agenda.executive
              ? `Round ${round ?? "?"} · Executive Order (action phase)`
              : `Round ${round ?? "?"} · Agenda ${agenda.agendaNumber} of ${agenda.totalAgendas}`}
          </small>
        </h2>
        <p className={styles.topStats}>
          <span>
            Deck <b>{agenda.deckSize}</b>
            {agenda.deckSeeded ? "" : " (not shuffled yet)"}
          </span>
          <span>
            Discard <b>{agenda.discardSize}</b>
          </span>
          <span data-laws="" title={laws.map((id) => getAgenda(id)?.name ?? prettifyId(id)).join(", ")} {...tutorialTarget("agenda-laws")}>
            Laws in play <b>{laws.length}</b>
          </span>
        </p>
        {/* Transactions at the agenda (RULES.md 47.5): one per pair per agenda, no adjacency. */}
        {trader && (
          <button
            type="button"
            className={buttonClass("default", "sm")}
            onClick={() => setTradeOpen(true)}
            {...tutorialTarget("agenda-trade")}
            title="Trade with any player: one transaction with each player during each agenda"
          >
            <IconArrowsExchange size={15} aria-hidden="true" /> Transaction
          </button>
        )}
        <button type="button" className={buttonClass("default", "sm")} onClick={() => setHidden(true)}>
          <IconEye size={15} aria-hidden="true" /> Show board
        </button>
      </header>
      {tradeOpen && trader && (
        <TransactionModal
          opened
          onClose={() => setTradeOpen(false)}
          gameId={trader.gameId}
          me={trader.me}
          players={trader.players}
        />
      )}
      <CouncilStatus agenda={agenda} lookOf={lookOf} reactionLabel={reactionLabel} />
      <div className={styles.chamber}>
        <Senate agenda={agenda} lookOf={lookOf} />
        <Podium
          agenda={agenda}
          lookOf={lookOf}
          canPick={canPick}
          selected={selected}
          onSelect={pickOutcome}
          manual={manual}
          setManual={setManual}
          covertCard={covertCard}
        />
      </div>
      {refusal ? (
        <p className={styles.warn} role="alert">
          {refusal}
        </p>
      ) : null}
      <div className={styles.foot}>
        <AgendaHistory agenda={agenda} lookOf={lookOf} />
        {stamp && (
          <p
            className={styles.stamp}
            data-tone={stamp.tone}
            data-now={agenda.agendaNumber !== initialResult || undefined}
            role="status"
            aria-label="Agenda result"
          >
            <b>{stamp.word}</b>
            {stamp.detail ? <span>{stamp.detail}</span> : null}
          </p>
        )}
        <section className={styles.ballot} aria-label="Ballot">
          <Ballot
            agenda={agenda}
            lookOf={lookOf}
            selected={selected}
            busy={busy}
            canAdvance={canAdvance}
            reactionLabel={reactionLabel}
            onSelect={setSelected}
            run={run}
            // "No whens" / "No afters" right after the agenda is revealed (RULES.md 54.12).
            passes={
              trader && agenda.step === "VOTE" && agenda.card ? (
                <AgendaPassButtons me={trader.me} />
              ) : null
            }
          />
        </section>
      </div>
      <FlightLayer flights={flights} room={room} onDone={done} />
    </div>,
    document.body,
  );
}
