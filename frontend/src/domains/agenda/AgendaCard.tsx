import { useRef, type ReactNode } from "react";
import { IconGavel, IconScale } from "@tabler/icons-react";
import { MoreBelowCue, useMoreBelow } from "@/shared/ui/MoreBelow";
import type { AgendaPhaseData } from "@/entities/data/types";
import { getAgenda } from "@/entities/lookup/agendas";
import { lookupCardLore } from "@/entities/lore/lookupLore";
import { PaxCardMark } from "@/shared/ui/PaxCardMark";
import { tutorialTarget } from "@/domains/tutorial/targets";
import type { ResultStamp } from "./agendaView";
import styles from "./AgendaOverlay.module.css";

/** The agenda card in the middle of the chamber, with its type, target, texts and lore. */
type Card = NonNullable<AgendaPhaseData["card"]>;

/** Above this many characters the rules need the room of the lore on a low screen. */
const LONG_TEXT = 330;

/** Quiet lore under the card text (from `cardLore.ts`); no entry, no line. */
export function AgendaLore({ id }: { id: string }) {
  const lore = lookupCardLore("agenda", id);
  return lore ? <p className={styles.agendaLore}>{lore}</p> : null;
}

/**
 * The rules text of the card. On a low screen a long agenda does not fit the card, so the box
 * scrolls; a fade and a "More below" button then show that the text goes on (T-0437, review N5:
 * the text ended at "Against: All players except the player who cast" with no cue). Same hook and
 * button as the battle centre column (`shared/ui/MoreBelow`, T-0436).
 */
function AgendaTextBox({ children }: { children: ReactNode }) {
  const ref = useRef<HTMLDivElement | null>(null);
  const [more, scrollOn] = useMoreBelow(ref);
  return (
    <div className={styles.agendaTextBox} data-more-below={more || undefined}>
      <div ref={ref} className={styles.agendaText}>
        {children}
      </div>
      {more ? <MoreBelowCue onClick={scrollOn} className={styles.agendaMore} /> : null}
    </div>
  );
}

export function AgendaCard({
  card,
  kicker,
  flip,
  stamp,
  stampNow,
}: {
  card: Card;
  /** Replaces the card type in the band, e.g. "Hidden · only you see it". */
  kicker?: string;
  /** Turn the card over: it was revealed while the window was open. */
  flip?: boolean;
  stamp?: ResultStamp | null;
  /** The result came while the window was open, so the stamp comes down. */
  stampNow?: boolean;
}) {
  const data = getAgenda(card.id);
  const name = card.name ?? data?.name;
  const type = card.type ?? data?.type;
  const target = card.target ?? data?.target;
  const text1 = card.text1 ?? data?.text1;
  const text2 = card.text2 ?? data?.text2;
  const long = (text1?.length ?? 0) + (text2?.length ?? 0) > LONG_TEXT;
  return (
    <article
      className={styles.agendaCard}
      data-type={(type ?? "").toLowerCase()}
      data-long={long || undefined}
      data-flip={flip || undefined}
      data-agenda-card=""
      {...tutorialTarget("agenda-card")}
    >
      <header>
        <span className={styles.agendaType}>
          <IconScale size={14} aria-hidden="true" />
          {kicker ?? type ?? "Agenda"}
        </span>
        <b>
          {name} <PaxCardMark category="agendas" id={card.id} />
        </b>
        {target ? <small>{target}</small> : null}
      </header>
      <AgendaTextBox>
        {text1 ? <p>{text1}</p> : null}
        {text2 ? <p>{text2}</p> : null}
        <AgendaLore id={card.id} />
      </AgendaTextBox>
      {stamp ? (
        <p
          className={styles.stamp}
          data-tone={stamp.tone}
          data-now={stampNow || undefined}
          role="status"
        >
          <b>{stamp.word}</b>
          {stamp.detail ? <span>{stamp.detail}</span> : null}
        </p>
      ) : null}
    </article>
  );
}

/** Nothing revealed yet: the back of the card. */
export function EmptyAgenda({ agenda }: { agenda: AgendaPhaseData }) {
  return (
    <div className={styles.cardBack} data-agenda-card="" {...tutorialTarget("agenda-card")}>
      <span className={styles.cardBackSeal}>
        <IconGavel size={44} stroke={1.4} aria-hidden="true" />
      </span>
      <b>{agenda.step === "COMPLETE" ? "The Council rises" : `Agenda ${agenda.agendaNumber}`}</b>
      <span>
        {agenda.step === "REVEAL"
          ? "Not revealed yet"
          : agenda.step === "COMPLETE"
            ? "Every agenda is resolved and the planets are ready again"
            : "No agenda in the chamber"}
      </span>
    </div>
  );
}
