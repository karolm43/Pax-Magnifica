import type { ReactNode } from "react";
import { IconChevronUp } from "@tabler/icons-react";
import { tutorialTarget, type TutorialTargetId } from "@/domains/tutorial/targets";
import styles from "./FoldTab.module.css";

type Props = {
  slot: "phase" | "turn" | "tactical";
  /** What the tab opens, for screen readers ("Turn panel"). */
  name: string;
  open: boolean;
  onToggle: () => void;
  /** The viewer has something to do there. */
  alert?: boolean;
  icon?: ReactNode;
  /** The panel's own tutorial target: the tab stands for it while it is folded. */
  target?: TutorialTargetId;
  children: ReactNode;
};

/** The slim edge of a floating panel that stepped aside (`useStepAside`); a click opens it there. */
export function FoldTab({
  slot,
  name,
  open,
  onToggle,
  alert = false,
  icon,
  target,
  children,
}: Props) {
  return (
    <button
      type="button"
      className={styles.tab}
      data-fold-slot={slot}
      data-alert={alert || undefined}
      data-chrome
      aria-label={name}
      aria-expanded={open}
      title={open ? `Fold: ${name}` : `Open: ${name}`}
      onClick={onToggle}
      {...(target && !open ? tutorialTarget(target) : {})}
    >
      {icon}
      <span className={styles.label}>{children}</span>
      <IconChevronUp
        size={14}
        className={styles.chevron}
        data-open={open || undefined}
        aria-hidden="true"
      />
    </button>
  );
}
