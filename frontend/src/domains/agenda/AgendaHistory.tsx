import { getActionCard } from "@/entities/lookup/actionCards";
import { getAgenda } from "@/entities/lookup/agendas";
import { prettifyId } from "@/domains/game-shell/components/GameEventPanel/eventFormatting";
import { Named } from "@/domains/game-shell/components/ActivityPanel/Named";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { PaxSeal } from "@/shared/ui/PaxCardMark";
import type { AgendaPhaseData } from "@/entities/data/types";
import { outcomeLabel } from "./outcomeLabel";
import type { LookOf } from "./usePlayers";
import styles from "./AgendaOverlay.module.css";

/** Action card name from data, with the id prettified as the last resort. */
function actionCardName(card: string): string {
  return getActionCard(card)?.name ?? prettifyId(card);
}

/** Riders on the current agenda and the agendas this phase already resolved. */
export function AgendaHistory({
  agenda,
  lookOf,
}: {
  agenda: AgendaPhaseData;
  lookOf: LookOf;
}) {
  const predictions = agenda.predictions ?? [];
  if (predictions.length === 0 && agenda.history.length === 0) return null;
  return (
    <aside className={styles.record} aria-label="Council record" tabIndex={0}>
      {predictions.length > 0 ? (
        <div className={styles.history} aria-label="Riders">
          <h4>Riders</h4>
          {predictions.map((r, i) => {
            const l = lookOf(r.playerId);
            return (
              <div key={`${r.card}-${i}`} className={styles.historyRow}>
                <b>
                  {l.faction ? <CircularFactionIcon faction={l.faction} size={16} /> : null}{" "}
                  {l.name}
                </b>
                <span>
                  <Named kind="actionCard" id={r.card} name={r.cardName} /> on{" "}
                  <em>{r.outcomeLabel}</em>
                </span>
              </div>
            );
          })}
        </div>
      ) : null}

      {agenda.history.length > 0 ? (
        <div className={styles.history}>
          <h4>Resolved this phase</h4>
          {agenda.history.map((h, i) => (
            <div
              key={`${h.agenda}-${i}`}
              className={styles.historyRow}
              data-quiet={
                h.emergency || h.vetoed || h.voided || h.discarded ? "" : undefined
              }
            >
              <b>
                {h.emergency ? (
                  <PaxSeal label="PAX component" className={styles.historySeal} />
                ) : null}
                {getAgenda(h.agenda)?.name ?? prettifyId(h.agenda)}
              </b>
              {h.emergency ? (
                <span>Grants one extra agenda this phase.</span>
              ) : (
                <span>
                  {h.vetoed
                    ? "vetoed"
                    : h.voided
                      ? "discarded without effect"
                      : h.discarded
                        ? "discarded"
                        : `${outcomeLabel(
                            { ...agenda, kind: h.kind ?? agenda.kind },
                            h.outcome ?? "",
                            lookOf,
                          )}${h.bySpeaker ? " (speaker)" : ""}${h.stays ? " · law in play" : ""}`}
                </span>
              )}
              {(h.riders ?? []).map((r, j) => (
                <span key={`${r.card}-${j}`} className={styles.riderResult}>
                  {lookOf(r.player).name}:{" "}
                  <Named kind="actionCard" id={r.card} name={actionCardName(r.card)} /> on{" "}
                  {outcomeLabel({ ...agenda, kind: h.kind ?? agenda.kind }, r.predicted, lookOf)}
                  {" - "}
                  {r.correct ? (r.skipped ? "correct, reward unavailable" : "correct") : "missed"}
                </span>
              ))}
            </div>
          ))}
        </div>
      ) : null}
    </aside>
  );
}
