/*
 * "Live" / "Reconnecting" badge: shows whether the push socket is delivering changes.
 * While it is not open, web-data polls every 2 s (`api/pushStatus`), so the board still
 * moves; the badge just says why it is slower.
 */
import { usePushStatus } from "@/api/pushStatus";

export function LiveBadge() {
  const status = usePushStatus();
  if (status === "off") return null;
  const live = status === "open";
  return (
    <span
      role="status"
      title={
        live
          ? "Live: changes arrive instantly"
          : "Push channel is down: refreshing every 2 seconds"
      }
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 6,
        padding: "2px 8px",
        borderRadius: 999,
        fontSize: 12,
        fontWeight: 600,
        color: live ? "#6ee7a0" : "#f5c06a",
        border: `1px solid ${live ? "#2f8f57" : "#a8742a"}`,
      }}
    >
      <span
        aria-hidden="true"
        style={{
          width: 8,
          height: 8,
          borderRadius: "50%",
          background: live ? "#6ee7a0" : "#f5c06a",
        }}
      />
      {live ? "Live" : "Reconnecting"}
    </span>
  );
}
