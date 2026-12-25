import { NoticeBox } from "@/domains/game-shell/components/Notifications/NoticeBox";
import { useAppMessages, useNoticeQueue } from "@/domains/game-shell/components/Notifications/useNotices";
import styles from "./PhaseNoticePanel.module.css";

/**
 * Refused actions and hints on a page without a game table (admin tools). At the table the same
 * messages are part of the one notice (`Notifications/NotificationArea`).
 */
export function PhaseNoticePanel() {
  const queue = useNoticeQueue(false);
  const repeated = useAppMessages(queue);
  if (!queue.current || repeated) return null;
  return (
    <div className={styles.wrap}>
      <NoticeBox
        key={queue.current.id}
        notice={queue.current}
        held={queue.held}
        onHold={queue.hold}
        onClose={queue.close}
      />
    </div>
  );
}
