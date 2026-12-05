import type { CSSProperties, ReactNode } from "react";
import { IconChevronsRight, IconSparkles } from "@tabler/icons-react";
import type { AgendaPhaseData, AgendaRiderChoice } from "@/entities/data/types";
import { getAgenda } from "@/entities/lookup/agendas";
import { prettifyId } from "@/domains/game-shell/components/GameEventPanel/eventFormatting";
import { Named } from "@/domains/game-shell/components/ActivityPanel/Named";
import { useBoardEditor } from "@/api/useBoardEditor";
import { useCanActAs } from "@/domains/network/useNetworkMe";
import { buttonClass } from "@/ds";
import { tutorialTarget } from "@/domains/tutorial/targets";
import { outcomeLabel } from "./outcomeLabel";
import type { LookOf } from "./usePlayers";
import { VoteStep } from "./VoteStep";
import styles from "./AgendaOverlay.module.css";

type Run = (fn: () => Promise<void>) => void;

/** One step of the speaker: what it means in a line, and the button that moves the table on. */
function SpeakerStep({
  note,
  action,
}: {
  note?: ReactNode;
  action?: { label: ReactNode; disabled: boolean; why?: string | null; onClick: () => void } | null;
}) {
  if (!note && !action) return null;
  return (
    <div className={styles.step}>
      {note ? <p className={styles.note}>{note}</p> : null}
      {action ? (
        <div className={styles.action} {...tutorialTarget("agenda-action")}>
          <button
            type="button"
            className={buttonClass("primary", "lg")}
            disabled={action.disabled}
            onClick={action.onClick}
          >
            {action.label}
          </button>
          {action.disabled && action.why ? <p className={styles.why}>{action.why}</p> : null}
        </div>
      ) : null}
    </div>
  );
}

/** R_agenda_phase notes/9: a player with 2+ successful riders picks their order, one at a time. */
function RiderOrder({
  choice,
  lookOf,
  busy,
  reactionLabel,
  onPick,
}: {
  choice: AgendaRiderChoice;
  lookOf: LookOf;
  busy: boolean;
  /** Open reaction pause: the engine refuses the pick until it closes (core/agenda_riders.py:169). */
  reactionLabel: string | null;
  onPick: (card: string) => void;
}) {
  const look = lookOf(choice.player);
  return (
    <div className={styles.step} role="group" aria-label="Resolve riders in order">
      <p className={styles.note}>
        <b>{look.name}</b> predicted {choice.cards.length} riders correctly: pick the one that
        resolves next.
      </p>
      <div className={styles.riderChoices}>
        {choice.cards.map((option) => (
          <button
            key={option.card}
            type="button"
            className={`${styles.chip} ${styles.riderPick}`}
            style={{ "--seat-rgb": look.rgb } as CSSProperties}
            disabled={busy || reactionLabel != null}
            onClick={() => onPick(option.card)}
          >
            <Named kind="actionCard" id={option.card} name={option.cardName} />
          </button>
        ))}
      </div>
      {reactionLabel ? (
        <p className={styles.why} role="note">
          Players may react now ({reactionLabel}) - choose the rider order when the window closes.
        </p>
      ) : null}
    </div>
  );
}

/** The label of "continue" once an agenda is resolved. */
function continueLabel(agenda: AgendaPhaseData): string {
  if (agenda.revoteLaw) {
    return `Vote on ${getAgenda(agenda.revoteLaw)?.name ?? prettifyId(agenda.revoteLaw)}`;
  }
  // Executive Order: "continue" ends the vote and the action phase goes on (RULES.md 62.25).
  if (agenda.executive) return "Back to the action phase";
  return agenda.agendaNumber >= agenda.totalAgendas ? "Ready planets and finish" : "Next agenda";
}

/** Ballot: the action that belongs to the current step (reveal, vote, tiebreak, continue, end). */
export function Ballot({
  agenda,
  lookOf,
  selected,
  busy,
  canAdvance,
  reactionLabel,
  onSelect,
  run,
  passes,
}: {
  agenda: AgendaPhaseData;
  lookOf: LookOf;
  selected: string | null;
  busy: boolean;
  canAdvance: boolean;
  /** Open reaction pause, if any: no vote may be cast until it closes (RULES.md 54.10). */
  reactionLabel: string | null;
  onSelect: (outcome: string | null) => void;
  run: Run;
  /** "No whens" / "No afters", shown to every player while the table votes. */
  passes: ReactNode;
}) {
  const api = useBoardEditor();
  const canActAs = useCanActAs();
  const speaker = agenda.speakerId ?? "";
  const mine = canActAs(speaker);

  switch (agenda.step) {
    case "REVEAL":
      return (
        <SpeakerStep
          action={
            mine
              ? {
                  label: (
                    <>
                      <IconSparkles size={16} aria-hidden="true" /> Reveal agenda{" "}
                      {agenda.agendaNumber}
                    </>
                  ),
                  disabled: busy,
                  onClick: () => run(() => api.agendaReveal(speaker)),
                }
              : null
          }
        />
      );

    case "VOTE": {
      const voterId = agenda.currentVoter;
      const voter = voterId ? agenda.voters[voterId] : undefined;
      if (agenda.unresolvable) {
        return (
          <>
            <SpeakerStep
              action={
                mine
                  ? {
                      label: "Discard and reveal another",
                      disabled: busy,
                      onClick: () => run(() => api.agendaDiscard(speaker)),
                    }
                  : null
              }
            />
            {passes}
          </>
        );
      }
      if (!voterId || !voter || !canActAs(voterId)) return passes;
      return (
        <VoteStep
          agenda={agenda}
          lookOf={lookOf}
          voterId={voterId}
          voter={voter}
          selected={selected}
          busy={busy}
          reactionLabel={reactionLabel}
          onSelect={onSelect}
          run={run}
          api={api}
          passes={passes}
        />
      );
    }

    case "TIEBREAK":
      if (!mine) return null;
      return agenda.kind === "manual" ? (
        <SpeakerStep
          note="Describe the outcome under the card, then confirm."
          action={{
            label: "Resolve as chosen",
            disabled: busy || !selected,
            why: selected ? null : "Describe the outcome first.",
            onClick: () => run(() => api.agendaDecide(speaker, selected ?? "")),
          }}
        />
      ) : (
        <SpeakerStep note="Click the winning outcome. This is not a vote." />
      );

    case "COUNTED":
      return (
        <SpeakerStep
          note={
            <>
              Counted: <b>{outcomeLabel(agenda, agenda.pendingOutcome ?? "", lookOf)}</b>. To react,
              drag an action card from your hand now.
            </>
          }
          action={
            mine
              ? {
                  label: (
                    <>
                      Resolve the outcome <IconChevronsRight size={16} aria-hidden="true" />
                    </>
                  ),
                  disabled: busy,
                  onClick: () => run(() => api.agendaConfirm(speaker)),
                }
              : null
          }
        />
      );

    case "RESOLVED": {
      const choice = agenda.riderChoice ?? null;
      return (
        <>
          {choice && canActAs(choice.player) ? (
            <RiderOrder
              choice={choice}
              lookOf={lookOf}
              busy={busy}
              reactionLabel={reactionLabel}
              onPick={(card) => run(() => api.agendaRiderOrder(choice.player, card))}
            />
          ) : null}
          <SpeakerStep
            action={
              mine
                ? {
                    label: (
                      <>
                        {continueLabel(agenda)}
                        <IconChevronsRight size={16} aria-hidden="true" />
                      </>
                    ),
                    disabled: busy || choice != null,
                    why: choice
                      ? `${lookOf(choice.player).name} orders their riders first.`
                      : null,
                    onClick: () => run(() => api.agendaContinue(speaker)),
                  }
                : null
            }
          />
        </>
      );
    }

    case "COMPLETE":
      return (
        <SpeakerStep
          action={
            mine
              ? {
                  label: (
                    <>
                      End agenda phase <IconChevronsRight size={16} aria-hidden="true" />
                    </>
                  ),
                  disabled: busy || !canAdvance,
                  why: canAdvance ? null : "The table still has open decisions.",
                  onClick: () => run(() => api.nextPhase()),
                }
              : null
          }
        />
      );
  }
}
