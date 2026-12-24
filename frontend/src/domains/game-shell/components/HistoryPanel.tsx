import { UnstyledButton, Stack, Text, Loader, Center } from "@/ds";
import { useHistory, useBoardEditor } from "@/api/useBoardEditor";
import styles from "./HistoryPanel.module.css";

/**
 * Translates a technical snapshot label into a readable label.
 */
function describe(label: string): string {
  const exact: Record<string, string> = {
    initial: "Game start",
    "game:new": "New game",
    "move-units": "Units moved",
    "god-mode-patch": "God Mode correction",
    replace: "State overwritten",
    "turn:end": "End of turn",
    "turn:pass": "Pass",
    "phase:next": "Next phase",
    "round:next": "New round",
  };
  if (label in exact) return exact[label];

  if (label.startsWith("setup:")) {
    return `Faction setup · ${label.slice(6)}`;
  }
  if (label.startsWith("player:")) {
    return `Player edit · ${label.slice(7)}`;
  }
  if (label.startsWith("edit:")) {
    const [, pos, zone] = label.split(":");
    const where = zone === "space" ? "space" : zone ? `planet ${zone}` : "";
    return `Unit edit · ${pos}${where ? ` (${where})` : ""}`;
  }
  if (label.startsWith("space:")) {
    return `Units in space · ${label.slice(6)}`;
  }
  if (label.startsWith("planet:")) {
    const [, pos, planet] = label.split(":");
    return `Units on planet · ${planet ?? pos}`;
  }
  return label;
}

/**
 * Panel historii (Event Sourcing). Pokazuje wszystkie migawki stanu z backendu
 * i pozwala wrócić do dowolnego punktu (undo/redo do punktu) jednym kliknięciem.
 */
export function HistoryPanel() {
  const { data: entries, isLoading, isError } = useHistory();
  const { gotoHistory } = useBoardEditor();

  if (isLoading) {
    return (
      <Center className={styles.state}>
        <Loader size="sm" />
      </Center>
    );
  }
  if (isError || !entries) {
    return (
      <Text size="sm" c="dimmed" className={styles.state}>
        Failed to load history.
      </Text>
    );
  }

  // Najnowsze na górze.
  const ordered = [...entries].reverse();

  return (
    <Stack gap={2} className={styles.list}>
      {ordered.map((entry) => {
        const text = describe(entry.label);
        return (
          <UnstyledButton
            key={entry.seq}
            className={styles.row}
            data-current={entry.is_current || undefined}
            onClick={() => void gotoHistory(entry.seq)}
            title={`Go back to: ${text}`}
          >
            <span className={styles.label}>
              {text}
              {entry.is_current ? " (current)" : ""}
            </span>
            <span className={styles.seq}>#{entry.seq}</span>
          </UnstyledButton>
        );
      })}
    </Stack>
  );
}
