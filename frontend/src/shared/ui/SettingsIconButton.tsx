import { IconSettings } from "@tabler/icons-react";
import cx from "clsx";
import zoomClasses from "@/shared/ui/map/ZoomControls.module.css";

/**
 * Round icon button that opens the shared Settings modal.
 *
 * Settings must be reachable everywhere a player can be before the board loads:
 * the lobby/join screen and the three setup steps (a guest never sees the main
 * menu), and the phone drawer in game. Same skin as the zoom/audio buttons so
 * the setup top bar and the map toolbar agree.
 */
export function SettingsIconButton({
  onClick,
  className,
}: {
  onClick: () => void;
  className?: string;
}) {
  return (
    <button
      type="button"
      className={cx(zoomClasses.zoomButton, className)}
      aria-label="Settings"
      title="Settings"
      onClick={onClick}
    >
      <IconSettings size={15} />
    </button>
  );
}
