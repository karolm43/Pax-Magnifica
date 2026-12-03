import { Fragment } from "react";
import type { BattleView } from "@/api/useBoardEditor";
import { trackSteps, type BattleStatus } from "./battleStatus";
import styles from "./BattleOverlay.module.css";

const STATE_LABEL = { done: "done", now: "now", next: "next" } as const;

/** Progress line of the round: finished steps, the current one and what is still to come. */
export function BattleTrack({ view }: { view: BattleView }) {
  return (
    <ol className={styles.track} aria-label="Combat steps">
      {trackSteps(view).map((s) => (
        <li
          key={s.key}
          data-state={s.state}
          aria-current={s.state === "now" ? "step" : undefined}
          title={`${s.label}: ${STATE_LABEL[s.state]}`}
        >
          <i aria-hidden="true" />
          <span>{s.label}</span>
        </li>
      ))}
    </ol>
  );
}

/** "Your move: …" / "Waiting for The Mentak Coalition: …" - one sentence, always present. */
export function BattleStatusLine({ status }: { status: BattleStatus }) {
  const lead = status.tone === "yours" ? "Your move" : "Waiting for";
  return (
    <div className={styles.status} data-tone={status.tone} role="status">
      <i className={styles.statusDot} aria-hidden="true" />
      <p>
        {status.tone !== "busy" && <small>{lead}</small>}
        {status.tone === "yours" && (status.entries[0]?.who.length ? " - " : ": ")}
        {status.tone === "waiting" && " "}
        {status.entries.map((entry, i) => (
          <Fragment key={`${entry.who.join()}:${entry.what}`}>
            {i > 0 && "; "}
            {entry.who.length > 0 && (
              <>
                <b>{entry.who.join(", ")}</b>:{" "}
              </>
            )}
            <span>{entry.what}</span>
          </Fragment>
        ))}
      </p>
    </div>
  );
}
