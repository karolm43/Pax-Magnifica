import type { ReactNode } from "react";
import { IconChevronDown, IconChevronUp, IconCircle, IconCircleCheck } from "@tabler/icons-react";
import { ActionIcon, CloseButton } from "@/ds";
import type { CalloutState } from "./TutorialSpotlight";
import styles from "./Callout.module.css";

export type Tick = { key: string | number; text: ReactNode; done: boolean; current?: boolean };

/** The list that ticks itself off. The current line is the one to read. */
export function Ticks({ items }: { items: Tick[] }) {
  return (
    <ol className={styles.ticks} aria-live="polite">
      {items.map(({ key, text, done, current }) => (
        <li
          key={key}
          data-done={done || undefined}
          data-current={current || undefined}
          aria-current={current ? "step" : undefined}
        >
          {done ? (
            <IconCircleCheck size={16} aria-label="Done" />
          ) : (
            <IconCircle size={16} aria-hidden="true" />
          )}
          <span>{text}</span>
        </li>
      ))}
    </ol>
  );
}

/**
 * The inside of the tutorial callout, the same for the tour and the live guides: where we are,
 * what it is about, one or two sentences or ticks, at most two buttons. Folded it is one line.
 */
export function Callout({
  kicker,
  position,
  total,
  title,
  titleId,
  foldedText,
  state,
  closeLabel,
  onClose,
  children,
  actions,
  foldedActions,
}: {
  kicker: string;
  position: number;
  total: number;
  title: string;
  titleId?: string;
  /** What the single line says: the thing to do now. */
  foldedText: string;
  state: CalloutState;
  closeLabel: string;
  onClose: () => void;
  children: ReactNode;
  actions?: ReactNode;
  /** Buttons of the folded line (the tour keeps Next/Back there). */
  foldedActions?: ReactNode;
}) {
  const { folded, setFolded } = state;
  const fold = (
    <ActionIcon
      variant="subtle"
      size="sm"
      aria-expanded={!folded}
      aria-label={folded ? "Unfold" : "Fold to one line"}
      title={folded ? "Unfold" : "Fold to one line"}
      onClick={() => setFolded(!folded)}
    >
      {folded ? <IconChevronDown size={15} /> : <IconChevronUp size={15} />}
    </ActionIcon>
  );
  const close = <CloseButton size="sm" aria-label={closeLabel} title={closeLabel} onClick={onClose} />;

  if (folded) {
    return (
      <div className={styles.line}>
        <span id={titleId} className={styles.lineText} title={foldedText}>
          {foldedText}
        </span>
        {foldedActions && <span className={styles.lineActions}>{foldedActions}</span>}
        {fold}
        {close}
      </div>
    );
  }
  return (
    <>
      <header className={styles.head}>
        <span className={styles.kicker}>{kicker}</span>
        <span className={styles.counter} aria-label={`Step ${position} of ${total}`}>
          {position} / {total}
        </span>
        {fold}
        {close}
      </header>
      <h3 id={titleId} className={styles.title}>
        {title}
      </h3>
      {children}
      {actions && <footer className={styles.actions}>{actions}</footer>}
    </>
  );
}
