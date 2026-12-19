/*
 * The lobby's settings column after T-0533 (R44.5c): the lobby itself only shows
 * seats, the faction board, the map and chat — game settings were set in the
 * creator before the lobby opened. What stays here is a read-only summary of
 * those settings for everyone, the host's "Game settings" button (reopens the
 * creator in edit mode, where only the editable fields change), the invite
 * links, and the quick *seat* presets (they are about seats, not settings).
 */
import { useState } from "react";
import { Modal } from "@/ds";
import { useLobbyActions } from "@/domains/network/useLobby";
import { useLobbyRole } from "@/domains/network/setupSync";
import { useSetupStore } from "../useSetupStore";
import { settingsSummaryLines, type CreatorValue } from "../creator/creatorModel";
import { LobbyCreator } from "../creator/LobbyCreator";
import type { UseLobbyRoomResult } from "./useLobbyRoom";
import type { FactionInfo } from "@/api/useNewGame";
import styles from "./SettingsColumn.module.css";

export function SettingsColumn({
  room,
  factions,
  factionById,
  roleActive,
  isGuest,
  rolePax,
  links,
  listed,
  openSeats,
}: {
  room: UseLobbyRoomResult;
  factions: readonly FactionInfo[];
  factionById: ReadonlyMap<string, FactionInfo>;
  roleActive: boolean;
  isGuest: boolean;
  /** Host's PAX choice from the draft (guests read it from the role). */
  rolePax: boolean;
  links: readonly string[];
  listed: boolean;
  openSeats: number;
}) {
  const settings = room.settings;
  const canEdit = room.canEditSettings;
  const playerCount = useSetupStore((s) => s.playerCount);
  const mapString = useSetupStore((s) => s.mapString);
  const lobbyType = useSetupStore((s) => s.lobbyType);
  const factionMode = useSetupStore((s) => s.factionMode);
  const pax = useSetupStore((s) => s.pax);
  const paxShardCopies = useSetupStore((s) => s.paxShardCopies);
  const miltySettings = useSetupStore((s) => s.miltySettings);
  const applyControlPreset = useSetupStore((s) => s.applyControlPreset);
  const applyPreferredColors = useSetupStore((s) => s.applyPreferredColors);
  const shuffleColors = useSetupStore((s) => s.shuffleColors);
  const role = useLobbyRole();
  const lobbyActions = useLobbyActions();

  const [copied, setCopied] = useState<string | null>(null);
  const [creatorOpen, setCreatorOpen] = useState(false);

  const paxShown = isGuest && roleActive ? rolePax : pax;

  const copy = async (link: string) => {
    try {
      await navigator.clipboard.writeText(link);
      setCopied(link);
    } catch {
      window.prompt("Copy this link:", link);
    }
  };

  const summary = settingsSummaryLines({
    lobbyType,
    factionMode,
    playerCount,
    vpsToWin: settings.vpsToWin,
    undoPolicy: settings.undoPolicy,
    clock: settings.clock,
    pax: paxShown,
    paxShardCopies,
    factionPoolCount: settings.factionPool === null ? null : settings.factionPool.length,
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
    <div className={styles.column}>
      {/* Invites matter only while a seat is open; a solo game never shows them. */}
      {roleActive && !isGuest && openSeats > 0 && (
        <section className={styles.section} aria-label="Invite friends">
          <h2 className={styles.sectionTitle}>Invite friends</h2>
          <p className={styles.hint}>
            {listed
              ? "Friends in your network see this lobby under Play. You can also send a link:"
              : "This lobby is not listed. Send your friends a link:"}
          </p>
          {links.length === 0 ? (
            <p className={styles.error}>No network address found - is ZeroTier connected?</p>
          ) : (
            links.map((link) => (
              <div key={link} className={styles.inviteRow}>
                <code className={styles.inviteLink}>{link}</code>
                <button
                  type="button"
                  className={styles.action}
                  aria-label={`Copy ${link}`}
                  onClick={() => void copy(link)}
                >
                  {copied === link ? "Copied" : "Copy"}
                </button>
              </div>
            ))
          )}
        </section>
      )}

      <section className={styles.section} aria-label="Game settings summary">
        <h2 className={styles.sectionTitle}>Game settings</h2>
        <dl className={styles.summaryList}>
          {summary.map((line) => (
            <div key={line.label} className={styles.summaryRow}>
              <dt className={styles.summaryLabel}>{line.label}</dt>
              <dd className={styles.summaryValue}>{line.value}</dd>
            </div>
          ))}
        </dl>
        {canEdit && (
          <button
            type="button"
            className={styles.action}
            aria-label="Game settings"
            onClick={() => setCreatorOpen(true)}
          >
            Game settings
          </button>
        )}
        <p className={styles.hint}>
          Set in the creator before the lobby opened. The host can still change the points, undo,
          clock and (Random) the map and first speaker.
        </p>
        {settings.drawTwo && canEdit && (
          <div className={styles.dealBox}>
            <button
              type="button"
              className={styles.action}
              disabled={room.dealing}
              onClick={() => void room.deal()}
            >
              {room.dealing ? "Dealing…" : "Deal factions"}
            </button>
            {room.dealError && (
              <p className={styles.error} role="alert">
                {room.dealError}
              </p>
            )}
          </div>
        )}
      </section>

      <section className={styles.section}>
        <h2 className={styles.sectionTitle}>Quick setup</h2>
        <div className={styles.actionList}>
          <button type="button" className={styles.action} onClick={() => applyControlPreset("HUMAN")}>
            All humans
          </button>
          <button type="button" className={styles.action} onClick={() => applyControlPreset("BOT")}>
            Me vs. bots
          </button>
          <button
            type="button"
            className={styles.action}
            onClick={() => applyPreferredColors(new Map(factionById))}
          >
            Preferred colours
          </button>
          <button type="button" className={styles.action} onClick={() => shuffleColors()}>
            Shuffle colours
          </button>
          {factionMode === "choose" && lobbyType !== "milty" && (
            <button type="button" className={styles.action} onClick={() => room.rollRandomFactions()}>
              Random factions
            </button>
          )}
        </div>
        <p className={styles.hint}>
          Picking a taken colour in a seat row swaps the two seats.
          {factionMode === "choose" &&
            " “Random factions” rolls a faction for every seat still on Random."}
        </p>
      </section>

      <Modal
        opened={creatorOpen}
        onClose={() => setCreatorOpen(false)}
        title="Game settings"
        ariaLabel="Game settings"
        size={880}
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
    </div>
  );
}
