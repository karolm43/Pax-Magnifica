import { useState, type ReactNode } from "react";
import { IconArrowsMaximize } from "@tabler/icons-react";
import { WindowControlsHost } from "@/ds";
import { DraggablePill } from "@/shared/ui/DraggablePill";
import { MinimizeButton, WaitingWindows, useWindowStack } from "@/shared/ui/AppModal";
import modalStyles from "@/shared/ui/AppModal.module.css";
import styles from "./StrategyPrompt.module.css";

/**
 * Nieblokujący dok kroku karty strategii - u GÓRY ekranu, mapa pod nim zostaje klikalna
 * (wybór systemu / planety, akcja taktyczna). Można go zminimalizować do pastylki, jak
 * okna ``AppModal minimizable``. Przycisk „−” stoi w nagłówku karty (PromptShell ->
 * ``WindowControls``), jak w oknie modalnym; bez takiego nagłówka - w wąskim pasku nad treścią.
 *
 * The dock is a member of the floating window stack (T-0456, same stack as `AppModal`): a newer
 * decision window (fleet pool...) opens in front, the dock waits concealed - still mounted, so
 * its picks survive - as its pill and as a named handle in the front window's header, then
 * comes back when that window closes. `data-ds-window` makes the Decisions column yield to it.
 */
export function PromptDock({ label, children }: { label: string; children: ReactNode }) {
  const [minimized, setMinimized] = useState(false);
  const { waiting, waitingBehind, raise } = useWindowStack(!minimized, label, true);
  const minimize = () => setMinimized(true);
  const controls = (
    <>
      <WaitingWindows entries={waitingBehind} />
      <MinimizeButton onClick={minimize} />
    </>
  );
  return (
    <>
      {minimized ? null : (
        <div
          className={styles.topDock}
          role="dialog"
          aria-label={label}
          data-ds-window=""
          hidden={waiting || undefined}
        >
          <WindowControlsHost controls={controls}>
            {(hosted) => (
              <>
                {hosted ? null : <div className={styles.dockBar}>{controls}</div>}
                {children}
              </>
            )}
          </WindowControlsHost>
        </div>
      )}
      {minimized || waiting ? (
        <DraggablePill
          storageKey="minimizedPill.pos.v1"
          className={modalStyles.pill}
          title="Restore the window"
          onRestore={() => {
            setMinimized(false);
            raise();
          }}
        >
          <IconArrowsMaximize size={15} aria-hidden="true" />
          <span>{label}</span>
        </DraggablePill>
      ) : null}
    </>
  );
}
