import { useState } from "react";
import { IconX } from "@tabler/icons-react";
import { cardPicture } from "../ActivityPanel/cardPicture";
import { HintBody, hintFor } from "../ActivityPanel/Named";
import { PlayerNames } from "../ActivityPanel/PlayerNames";
import type { Notice } from "./notices";
import styles from "./NoticeBox.module.css";

/**
 * The one notice. It informs and leaves by itself; the pointer or the focus on it keeps it open and
 * shows the text of the cards it names. Only an answer to the viewer can be closed by hand.
 */
export function NoticeBox({
  notice,
  held,
  onHold,
  onClose,
}: {
  notice: Notice;
  held: boolean;
  onHold: (held: boolean) => void;
  onClose: () => void;
}) {
  const [noPicture, setNoPicture] = useState(false);
  const [card] = notice.cards;
  const picture = card && cardPicture(card.kind, card.id);
  return (
    <div
      className={styles.notice}
      data-kind={notice.kind}
      role="status"
      aria-live="polite"
      tabIndex={0}
      onMouseEnter={() => onHold(true)}
      onMouseLeave={() => onHold(false)}
      onFocus={() => onHold(true)}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) onHold(false);
      }}
    >
      {picture && !noPicture && (
        <img className={styles.picture} src={picture} alt="" onError={() => setNoPicture(true)} />
      )}
      <span className={styles.text}>
        {notice.kind === "error" && <b className={styles.title}>Action not allowed</b>}
        {notice.parts.map((part, i) => (
          <span key={i}>{typeof part === "string" ? <PlayerNames text={part} /> : part}</span>
        ))}
        {notice.more > 0 && <small>+{notice.more} in Activity</small>}
        {held &&
          notice.cards.map((card) => {
            const hint = hintFor(card.kind, card.id);
            return hint && <HintBody key={`${card.kind}:${card.id}`} hint={hint} />;
          })}
      </span>
      {notice.kind !== "event" && (
        <button type="button" className={styles.close} onClick={onClose} aria-label="Dismiss message" title="Dismiss">
          <IconX size={18} aria-hidden="true" />
        </button>
      )}
    </div>
  );
}
