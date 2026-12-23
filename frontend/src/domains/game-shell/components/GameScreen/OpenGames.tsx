import { IconPencil, IconX } from "@tabler/icons-react";
import { EditableTabLabel } from "@/domains/tabs/components/EditableTabLabel";
import { useTabLabelEditing } from "@/domains/tabs/hooks/useTabLabelEditing";
import { useTabManagement } from "@/domains/tabs/hooks/useTabManagement";
import { ESCAPE_PRIORITY, useEscapeLayer } from "@/ds/escapeLayer";
import styles from "./ScreenMenu.module.css";

/** The games open in this browser (the old header's tabs): switch, rename, close. Nothing without another one. */
export function OpenGames({ gameId }: { gameId: string }) {
  const { activeTabs, changeTab, removeTab } = useTabManagement();
  const names = useTabLabelEditing();
  // Escape leaves the name first, then the menu.
  useEscapeLayer(ESCAPE_PRIORITY.transient, names.cancelEditing, names.editingTabId !== null);
  if (activeTabs.every(({ id }) => id === gameId)) return null;
  return (
    <div role="group" aria-label="Open games" className={styles.games}>
      <h3>Open games</h3>
      <ul>
        {activeTabs.map(({ id }) => (
          <li key={id}>
            <EditableTabLabel tabId={id} editingApi={names} inputProps={{ className: styles.rename, "aria-label": "Name of the game" }}
              renderDisplay={(name) => (
                <>
                  <button type="button" data-close className={styles.game} aria-current={id === gameId || undefined} onClick={() => changeTab(id)}>
                    <span>{name}</span>{id === gameId && <small>on screen</small>}
                  </button>
                  <button type="button" aria-label={`Rename ${name}`} title="Rename" onClick={(event) => names.toggleEditing(id, event)}>
                    <IconPencil size={17} stroke={1.6} aria-hidden="true" />
                  </button>
                  <button type="button" aria-label={`Close ${name}`} title="Take off this list (the game stays saved)" onClick={() => removeTab(id)}>
                    <IconX size={17} stroke={1.6} aria-hidden="true" />
                  </button>
                </>
              )} />
          </li>
        ))}
      </ul>
    </div>
  );
}
