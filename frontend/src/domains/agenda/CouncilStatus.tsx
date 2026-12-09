import type { CSSProperties } from "react";
import type { AgendaPhaseData } from "@/entities/data/types";
import { useCanActAs } from "@/domains/network/useNetworkMe";
import { reactionBannerSlot } from "@/domains/game-shell/components/BottomHandDock/ReactionBannerShell";
import { HelpPopover } from "@/domains/tutorial/HelpPopover";
import type { MicroHelp } from "@/domains/tutorial/microHelps";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { chamberVotes, reactionBlocksStep, stepActor, stepSentence } from "./agendaView";
import type { LookOf } from "./usePlayers";
import styles from "./AgendaOverlay.module.css";

/*
 * The rules that used to be written out in every step. The trade-good line follows the same state
 * as the stepper in the ballot (Executive Order / Xander, `VoteStep`), and the last line carries
 * the note of the COMPLETE step that used to stand on the podium.
 */
function councilHelp(agenda: AgendaPhaseData): MicroHelp {
  const voter = agenda.currentVoter ? agenda.voters[agenda.currentVoter] : undefined;
  const tradeGoods = (voter?.tradeGoodsVotes ?? 0) > 0;
  const commodities = (voter?.commoditiesVotes ?? 0) > 0;
  const trade = tradeGoods && commodities
    ? "Trade goods cannot buy votes, except Executive Order (its player spends trade goods as votes) and Xander (commodities spent as trade goods)."
    : tradeGoods
      ? "Trade goods cannot buy votes, except Executive Order: its player may spend trade goods as votes."
      : commodities
        ? "Trade goods cannot buy votes, except Xander: the voter may spend commodities as trade goods."
        : "Trade goods cannot buy votes.";
  return {
    topic: "Voting in the Galactic Council",
    title: "Voting in the Galactic Council",
    lines: [
      "The speaker reveals the top card of the agenda deck. Everyone votes once, in the order of the seats; the speaker votes last.",
      `Exhaust planets to cast votes equal to their influence. All your votes go to one outcome. ${trade}`,
      "The outcome with the most votes resolves. On a tie, or without any vote, the speaker decides.",
      "After the count, players may still play action cards that react to it: drag them from your hand.",
      "Laws with a For or Elect outcome stay in play; everything else is discarded.",
      "Both agendas are resolved and every planet has been readied. The agenda phase then ends by itself and a new round begins with the strategy phase.",
    ],
    chapter: "agenda",
  };
}

/** One sentence, always in the same place: what happens now and whom the table waits for. */
export function CouncilStatus({
  agenda,
  lookOf,
  reactionLabel,
}: {
  agenda: AgendaPhaseData;
  lookOf: LookOf;
  reactionLabel: string | null;
}) {
  const canActAs = useCanActAs();
  const actor = stepActor(agenda);
  // Only the steps the engine really blocks lose their "your move" light (reactionBlocksStep).
  const paused = reactionLabel != null && reactionBlocksStep(agenda);
  const actsNow = !paused && canActAs(actor);
  const look = actor ? lookOf(actor) : null;
  const { cast, left } = chamberVotes(agenda);
  return (
    <div className={styles.statusRow}>
      <div
        className={styles.status}
        data-tone={actsNow ? "yours" : "waiting"}
        style={{ "--seat-rgb": look?.rgb } as CSSProperties}
      >
        <p role="status" aria-label="Council status">
          {look?.faction ? <CircularFactionIcon faction={look.faction} size={22} /> : null}
          <span>{stepSentence(agenda, { actsNow, nameOf: (id) => lookOf(id).name, reactionLabel })}</span>
        </p>
        {agenda.card && !agenda.unresolvable ? (
          <span className={styles.tally}>
            <b>{cast}</b> {cast === 1 ? "vote" : "votes"} cast
            {agenda.step === "VOTE" ? (
              <>
                {" · "}
                <b>{left}</b> still to spend
              </>
            ) : null}
          </span>
        ) : null}
        <HelpPopover help={councilHelp(agenda)} position="top" />
      </div>
      {/* An open reaction or Sabotage window takes the place of the sentence (ReactionBannerShell). */}
      <div ref={reactionBannerSlot} className={styles.bannerSlot} />
    </div>
  );
}
