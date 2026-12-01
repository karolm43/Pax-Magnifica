import { AudioSettingsButton } from "@/shared/audio/AudioSettingsButton";
import { SettingsIconButton } from "@/shared/ui/SettingsIconButton";
import zoomClasses from "@/shared/ui/map/ZoomControls.module.css";
import styles from "./SetupToolbar.module.css";

/**
 * Settings + sound in the setup top bar: one small frosted plate (same skin as the
 * map toolbar), pinned to the far right corner and separated from the Start button,
 * so the two round icons read as one utility group instead of loose glyphs.
 */
export function SetupToolbar({ onSettings }: { onSettings?: () => void }) {
  return (
    <div className={styles.toolbar} role="toolbar" aria-label="Settings and sound">
      {onSettings && (
        <>
          <SettingsIconButton onClick={onSettings} />
          <span className={zoomClasses.sep} aria-hidden />
        </>
      )}
      <AudioSettingsButton />
    </div>
  );
}
