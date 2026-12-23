import type { ReactNode, Ref } from "react";
import { IconChevronLeft, IconChevronRight } from "@tabler/icons-react";
import { tutorialTarget, type TutorialTargetId } from "@/domains/tutorial/targets";
import styles from "./EdgeTab.module.css";

/** What stays at the edge of the screen of a side panel that was folded away (T-0867); a click brings it back. */
export function EdgeTab({ side, title, icon, target, onOpen, ref, children }: {
  side: "left" | "right";
  title: string;
  icon: ReactNode;
  /** The panel's own tutorial target: the tab stands for it. */
  target: TutorialTargetId;
  onOpen: () => void;
  ref: Ref<HTMLButtonElement>;
  children: ReactNode;
}) {
  return (
    <button ref={ref} type="button" className={styles.tab} data-side={side} data-hud-side={side} data-chrome aria-expanded={false} title={title} onClick={onOpen} {...tutorialTarget(target)}>
      {side === "right" && <IconChevronLeft size={17} aria-hidden="true" />}
      {icon}
      <span>{children}</span>
      {side === "left" && <IconChevronRight size={17} aria-hidden="true" />}
    </button>
  );
}
