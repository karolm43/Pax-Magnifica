/*
 * The game's settings as one line under the room's title (T-0882, before that a table in the
 * side column): read-only facts for everyone, and the host's "Game settings" button, which
 * reopens the creator in edit mode where only the editable fields change (R44.5c).
 */
import { useState } from "react";
import { Button, Modal } from "@/ds";
import { useLobbyActions } from "@/domains/network/useLobby";
import { useLobbyRole } from "@/domains/network/setupSync";
import { useSetupStore } from "../useSetupStore";
import {
  settingsSummaryLines,
  type CreatorValue,
} from "../creator/creatorModel";
import { LobbyCreator } from "../creator/LobbyCreator";
import type { UseLobbyRoomResult } from "./useLobbyRoom";
import type { FactionInfo } from "@/api/useNewGame";
import styles from "./SettingsStrip.module.css";

export function SettingsStrip({
  room,
  factions,
  pax,
}: {
  room: UseLobbyRoomResult;
  factions: readonly FactionInfo[];
  /** The content set of this lobby (a guest reads the host's choice). */
  pax: boolean;
}) {
  const settings = room.settings;
  const playerCount = useSetupStore((s) => s.playerCount);
  const mapString = useSetupStore((s) => s.mapString);
  const lobbyType = useSetupStore((s) => s.lobbyType);
  const factionMode = useSetupStore((s) => s.factionMode);
  const paxShardCopies = useSetupStore((s) => s.paxShardCopies);
  const miltySettings = useSetupStore((s) => s.miltySettings);
  const role = useLobbyRole();
  const lobbyActions = useLobbyActions();
  const [creatorOpen, setCreatorOpen] = useState(false);

  const summary = settingsSummaryLines({
    lobbyType,
    factionMode,
    playerCount,
    vpsToWin: settings.vpsToWin,
    undoPolicy: settings.undoPolicy,
    clock: settings.clock,
    pax,
    paxShardCopies,
    factionPoolCount:
      settings.factionPool === null ? null : settings.factionPool.length,
    drawTwo: settings.drawTwo,
    mapString,
    speakerIndex: settings.speakerIndex,
    miltySettings,
  });

  // The creator in edit mode: commit ONLY the editable fields (points, undo,
  // clock, Random map + speaker) plus the lobby facts the top bar also owns.
  // Fixed fields (PAX included, R44.5c) arrive disabled and are ignored here;
  // the server refuses them besides.
  const saveCreator = async (value: CreatorValue) => {
    room.setVpsToWin(value.vpsToWin);
    room.setUndoPolicy(value.undoPolicy);
    room.setClock(value.clock);
    if (value.lobbyType === "random") {
      useSetupStore.getState().setMapString(value.mapString);
      room.setSpeakerIndex(value.speakerIndex);
    }
    const name = value.lobbyName.trim();
    const facts: { name?: string; listed?: boolean } = {};
    if (name && name !== role.lobbyName) facts.name = name;
    if (value.listed !== role.listed) facts.listed = value.listed;
    if (Object.keys(facts).length > 0) await lobbyActions.open(facts);
    setCreatorOpen(false);
  };

  return (
    <section className={styles.strip} aria-label="Game settings summary">
      <dl className={styles.facts}>
        {summary.map((line) => (
          <div key={line.label} className={styles.fact}>
            <dt>{line.label}</dt>
            <dd>{line.value}</dd>
          </div>
        ))}
      </dl>
      <p className={styles.hint}>
        Set before the lobby opened. The host can still change the points, undo and time limit
        {lobbyType === "random" ? ", the map and the first speaker" : ""}.
      </p>
      {room.canEditSettings && (
        <Button variant="default" onClick={() => setCreatorOpen(true)}>
          Game settings
        </Button>
      )}

      <Modal
        opened={creatorOpen}
        onClose={() => setCreatorOpen(false)}
        title="Game settings"
        ariaLabel="Game settings"
        size={1080}
      >
        {creatorOpen && (
          <LobbyCreator
            mode="edit"
            factions={factions}
            initial={{ lobbyName: role.lobbyName, listed: role.listed }}
            onCancel={() => setCreatorOpen(false)}
            onSubmit={saveCreator}
          />
        )}
      </Modal>
    </section>
  );
}
