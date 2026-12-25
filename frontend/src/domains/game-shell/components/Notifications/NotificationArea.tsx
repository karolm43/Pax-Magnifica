import { createPortal } from "react-dom";
import { getPortalRoot } from "@/ds/overlays";
import { NoticeBox } from "./NoticeBox";
import { useAppMessages, useNoticeQueue, useSceneRunning, useTableNews } from "./useNotices";
import classes from "./NotificationArea.module.css";

/**
 * The one place that tells what has just happened (`docs/plans/notices-and-decisions.md` section 1):
 * one short notice at the top, above every scene, always in the same place. It reserves no room and
 * never asks anything; questions stand in the Decisions panel. Mounted once on the game page.
 */
export function NotificationArea() {
  const sceneRunning = useSceneRunning();
  const queue = useNoticeQueue(sceneRunning);
  useTableNews(queue, sceneRunning);
  const repeated = useAppMessages(queue);
  return createPortal(
    <div className={classes.area} data-notice-area="">
      {queue.current && !repeated && (
        <NoticeBox
          key={queue.current.id}
          notice={queue.current}
          held={queue.held}
          onHold={queue.hold}
          onClose={queue.close}
        />
      )}
    </div>,
    // The modal root: the text of a named card (its tooltips) lies above the notice.
    getPortalRoot() ?? document.body,
  );
}
