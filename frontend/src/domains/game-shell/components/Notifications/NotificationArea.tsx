import { createPortal } from "react-dom";
import { PhaseNoticePanel } from "@/domains/game-shell/components/PhaseNoticePanel";
import { CardRevealBanner } from "@/domains/game-shell/components/ActivityPanel";
import classes from "./NotificationArea.module.css";

/**
 * ONE place for the game's top messages: rejected actions (422/403,
 * ``PhaseNoticePanel``) above the reveal banner for cards shown to everyone.
 *
 * Player actions are no longer toasted here — the tester asked for the board to
 * stay uncovered, so opponents' moves are read in the Events panel (unread
 * badge + "since your last action" digest).
 *
 * Top-centre column, under the header/tab strip, between the game state panel
 * (left) and the map toolbar (right), so it covers neither. A full-screen window
 * (battle, invasion, agenda…) has no notice bar of its own; this column rides
 * over its header instead. It always starts below a floating reaction banner
 * (`--banner-slot-h`), and the reveal folds into a chip while a decision window
 * is open (T-0491). Mounted once on the game page.
 */
export function NotificationArea() {
  return createPortal(
    <div className={classes.area} aria-label="Notifications">
      <PhaseNoticePanel />
      <CardRevealBanner />
    </div>,
    document.body,
  );
}
