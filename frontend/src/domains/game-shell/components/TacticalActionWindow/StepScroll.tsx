import { useRef, type ReactNode } from "react";
import { MoreBelowCue, useMoreBelow } from "@/ds";
import styles from "./TacticalActionWindow.module.css";

/** Mount the observer with the scroll box, not with the always-mounted
 * response window. The cue gets its own row outside the clipped content. */
export function StepScroll({ children, cue = true }: { children: ReactNode; cue?: boolean }) {
  const scroll = useRef<HTMLDivElement>(null);
  const [more, scrollOn] = useMoreBelow(scroll);
  return (
    <>
      <div ref={scroll} className={styles.scroll}>{children}</div>
      {cue && more && <MoreBelowCue className={styles.cue} onClick={scrollOn} />}
    </>
  );
}
