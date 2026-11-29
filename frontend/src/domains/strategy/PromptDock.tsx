import { useState, type ReactNode } from "react";
import { IconArrowsMaximize } from "@tabler/icons-react";
import { WindowControlsHost } from "@/ds";
import { DraggablePill } from "@/shared/ui/DraggablePill";
import { MinimizeButton } from "@/shared/ui/AppModal";
import modalStyles from "@/shared/ui/AppModal.module.css";
import styles from "./StrategyPrompt.module.css";

/**
 * Nieblokujący dok kroku karty strategii - u GÓRY ekranu, mapa pod nim zostaje klikalna
 * (wybór systemu / planety, akcja taktyczna). Można go zminimalizować do pastylki, jak
 * okna ``AppModal minimizable``. Przycisk „−” stoi w nagłówku karty (PromptShell ->
 * ``WindowControls``), jak w oknie modalnym; bez takiego nagłówka - w wąskim pasku nad treścią.
 */
export function PromptDock({ label, children }: { label: string; children: ReactNode }) {
  const [minimized, setMinimized] = useState(false);
  if (minimized) {
    return (
      <DraggablePill
        storageKey="minimizedPill.pos.v1"
        className={modalStyles.pill}
        title="Restore the window"
        onRestore={() => setMinimized(false)}
      >
        <IconArrowsMaximize size={15} aria-hidden="true" />
        <span>{label}</span>
      </DraggablePill>
    );
  }
  return (
    <div className={styles.topDock} role="dialog" aria-label={label}>
      <WindowControlsHost controls={<MinimizeButton onClick={() => setMinimized(true)} />}>
        {(hosted) => (
          <>
            {hosted ? null : (
              <div className={styles.dockBar}>
                <MinimizeButton onClick={() => setMinimized(true)} />
              </div>
            )}
            {children}
          </>
        )}
      </WindowControlsHost>
    </div>
  );
}
