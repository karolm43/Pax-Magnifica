/*
 * Head of the seats column (T-0882): its title and the host's shortcuts for all seats at once
 * ("Quick setup" in the side column before) - presets, colours, the faction roll or the
 * draw-two deal. A guest has only the title.
 */
import { Button } from "@/ds";
import { useSetupStore } from "../useSetupStore";
import type { FactionInfo } from "@/api/useNewGame";
import type { UseLobbyRoomResult } from "./useLobbyRoom";
import styles from "./SeatTools.module.css";

export function SeatTools({
  room,
  factionById,
}: {
  room: UseLobbyRoomResult;
  factionById: ReadonlyMap<string, FactionInfo>;
}) {
  const lobbyType = useSetupStore((s) => s.lobbyType);
  const factionMode = useSetupStore((s) => s.factionMode);
  const applyControlPreset = useSetupStore((s) => s.applyControlPreset);
  const applyPreferredColors = useSetupStore((s) => s.applyPreferredColors);
  const shuffleColors = useSetupStore((s) => s.shuffleColors);

  const title = <h2 className={styles.title}>Players around the table</h2>;
  if (room.isGuest) return title;

  return (
    <div className={styles.head} role="group" aria-label="Quick setup">
      <div className={styles.tools}>
        {title}
        <Button
          variant="default"
          size="xs"
          onClick={() => applyControlPreset("HUMAN")}
        >
          All humans
        </Button>
        <Button
          variant="default"
          size="xs"
          onClick={() => applyControlPreset("BOT")}
        >
          Me vs. bots
        </Button>
      </div>
      <div className={styles.tools}>
        <Button
          variant="default"
          size="xs"
          title="Each faction gets the colour it is known for"
          onClick={() => applyPreferredColors(new Map(factionById))}
        >
          Preferred colours
        </Button>
        <Button variant="default" size="xs" onClick={() => shuffleColors()}>
          Shuffle colours
        </Button>
        {factionMode === "choose" && lobbyType !== "milty" && (
          <Button
            variant="default"
            size="xs"
            onClick={() => room.rollRandomFactions()}
          >
            Random factions
          </Button>
        )}
        {room.settings.drawTwo && room.canEditSettings && (
          <Button
            variant="default"
            size="xs"
            title="Deals two factions to every seat"
            disabled={room.dealing}
            onClick={() => void room.deal()}
          >
            {room.dealing ? "Dealing…" : "Deal factions"}
          </Button>
        )}
      </div>
      {factionMode === "choose" && lobbyType !== "milty" && (
        <p className={styles.hint}>
          “Random factions” rolls a faction for every seat still on Random.
        </p>
      )}
      {room.dealError && (
        <p className={styles.error} role="alert">
          {room.dealError}
        </p>
      )}
    </div>
  );
}
