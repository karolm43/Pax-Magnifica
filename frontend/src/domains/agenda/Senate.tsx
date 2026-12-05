import type { CSSProperties } from "react";
import { IconCrown } from "@tabler/icons-react";
import type { AgendaPhaseData } from "@/entities/data/types";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import {
  outcomeColor,
  possibleVotes,
  realVotes,
  seatPlaces,
  seatState,
  votingOrder,
  type SeatPlace,
} from "./agendaView";
import { outcomeLabel } from "./outcomeLabel";
import type { LookOf } from "./usePlayers";
import { tutorialTarget } from "@/domains/tutorial/targets";
import styles from "./AgendaOverlay.module.css";

/*
 * SENATE: the half circle around the agenda card. One seat per player in voting order, from the
 * bottom left over the card to the speaker; each seat carries its votes as marks (hollow = still
 * to spend, filled = cast, in the colour of the outcome). It only reads the engine's state.
 */

/** The arcs of the chamber floor, stretched over the whole room. */
function ChamberArcs() {
  return (
    <svg className={styles.arcs} viewBox="0 0 1000 500" preserveAspectRatio="none" aria-hidden="true">
      {[495, 455, 330, 300].map((r) => (
        <path key={r} d={`M ${500 - r} 500 A ${r} ${r} 0 0 1 ${500 + r} 500`} />
      ))}
    </svg>
  );
}

function VoteMarks({ real, possible, cast }: { real: number; possible: number; cast: boolean }) {
  return (
    <span className={styles.marks} data-cast={cast || undefined} aria-hidden="true">
      {Array.from({ length: real + possible }, (_, i) => (
        <i key={i} data-possible={i >= real || undefined} />
      ))}
    </span>
  );
}

function SenateSeat({
  agenda,
  id,
  index,
  last,
  place,
  lookOf,
}: {
  agenda: AgendaPhaseData;
  id: string;
  index: number;
  last: boolean;
  place: SeatPlace;
  lookOf: LookOf;
}) {
  const look = lookOf(id);
  const state = seatState(agenda, id);
  const vote = agenda.votes[id];
  const voter = agenda.voters[id];
  const isSpeaker = id === agenda.speakerId;
  const possible = possibleVotes(agenda, id);
  const toSpend = (voter?.available ?? 0) + (voter?.extra ?? 0);
  return (
    <li
      className={styles.seat}
      data-seat={id}
      data-state={state}
      data-side={place.side}
      aria-current={state === "now" ? "step" : undefined}
      style={
        {
          "--seat-rgb": look.rgb,
          "--up": place.up,
          "--inset": place.inset,
          ...(vote ? { "--ring": outcomeColor(agenda, vote.outcome) } : null),
        } as CSSProperties
      }
    >
      <span className={styles.seatIcon}>
        {look.faction ? <CircularFactionIcon faction={look.faction} size={38} /> : null}
        <span className={styles.seatNo}>{index + 1}</span>
      </span>
      <span className={styles.seatText}>
        <b>{look.name}</b>
        {isSpeaker ? (
          <small className={styles.seatRole}>
            <IconCrown size={13} aria-hidden="true" />
            {agenda.executive ? "Acting speaker" : "Speaker"}
            {last && !agenda.executive ? " · votes last" : ""}
          </small>
        ) : null}
        <span className={styles.seatVote}>
          {state === "voted" && vote ? (
            <span className={styles.pick}>
              <b>{vote.votes}</b> {outcomeLabel(agenda, vote.outcome, lookOf)}
            </span>
          ) : state === "abstained" ? (
            "abstains"
          ) : state === "blocked" ? (
            "cannot vote"
          ) : (
            <>
              {state === "now" ? <strong>voting · </strong> : null}
              <span>
                <b>{toSpend}</b> to spend
                {possible > 0 ? (
                  <span title="Possible votes: Predictive Intelligence"> (+{possible})</span>
                ) : null}
              </span>
            </>
          )}
        </span>
        {state === "abstained" || state === "blocked" ? null : (
          <VoteMarks real={realVotes(agenda, id)} possible={possible} cast={state === "voted"} />
        )}
      </span>
    </li>
  );
}

export function Senate({ agenda, lookOf }: { agenda: AgendaPhaseData; lookOf: LookOf }) {
  const order = votingOrder(agenda);
  const places = seatPlaces(order.length);
  return (
    <section className={styles.senate} aria-label="Senate" {...tutorialTarget("agenda-seats")}>
      <ChamberArcs />
      <ol className={styles.seats} aria-label="Voting order">
        {order.map((id, i) => {
          const place = places[i];
          return place ? (
            <SenateSeat
              key={id}
              agenda={agenda}
              id={id}
              index={i}
              last={i === order.length - 1}
              place={place}
              lookOf={lookOf}
            />
          ) : null;
        })}
      </ol>
    </section>
  );
}
