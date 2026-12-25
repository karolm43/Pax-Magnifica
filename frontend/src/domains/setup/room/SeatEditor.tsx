/*
 * The one place where a seat is edited (T-0882): name, human or bot, bot style, order and
 * "Remove" of the selected seat. It stands under the six seats at a fixed height, so a seat
 * banner only shows who sits there and selecting another seat moves nothing. LobbyRoom keys it by
 * the player, so what is typed or pending here never lands on somebody else.
 */
import { useState, type CSSProperties } from "react";
import { Button } from "@/ds";
import { useLobbyActions } from "@/domains/network/useLobby";
import { swapPlayers, useLobbyRole } from "@/domains/network/setupSync";
import { MAX_NAME_LENGTH, useSetupStore } from "../useSetupStore";
import { colorAccent } from "../playerColors";
import type { LobbySeat, UseLobbyRoomResult } from "./useLobbyRoom";
import styles from "./SeatEditor.module.css";

export interface BotOptions {
  difficulties: string[];
  personalities: string[];
}

function BotSelect({
  label,
  ariaLabel,
  value,
  options,
  onChange,
}: {
  label: string;
  ariaLabel: string;
  value: string | null | undefined;
  options: readonly string[];
  onChange: (value: string | null) => void;
}) {
  return (
    <label className={styles.field}>
      <span className={styles.fieldLabel}>{label}</span>
      <select
        className={styles.input}
        aria-label={ariaLabel}
        value={value ?? ""}
        onChange={(e) => onChange(e.currentTarget.value || null)}
      >
        <option value="">Random</option>
        {options.map((option) => (
          <option key={option} value={option}>
            {option}
          </option>
        ))}
      </select>
    </label>
  );
}

export function SeatEditor({
  seat,
  room,
  bot,
  canReorder,
  controlsLocked,
  canRemove,
  onLeave,
}: {
  seat: LobbySeat;
  room: UseLobbyRoomResult;
  bot: BotOptions;
  /** Host in a Random lobby; Milty positions come from the draft. */
  canReorder: boolean;
  /** Milty draft started: human/bot is fixed. */
  controlsLocked: boolean;
  /** Another person sits here and the viewer (the host, or an admin guest) may remove them. */
  canRemove: boolean;
  /** Escape: back to the seat's banner. */
  onLeave: () => void;
}) {
  const [nameDraft, setNameDraft] = useState<string | null>(null);
  const [removing, setRemoving] = useState(false);
  const lobbyActions = useLobbyActions();
  const roleActive = useLobbyRole((r) => r.active);
  const { slot, index } = seat;
  const isOpen = roleActive && seat.owner === null && !seat.isBot;
  const guestId = canRemove ? seat.owner : null;
  const canSwitchControl = seat.canEdit && !room.isGuest && !controlsLocked;

  // Like the lobby's name: kept on Enter or on leaving the field, not sent letter by letter.
  const commitName = () => {
    if (nameDraft === null) return;
    const name = nameDraft.trim();
    setNameDraft(null);
    if (name !== slot.name) room.updateSeat(index, { name });
  };

  const moveTo = async (target: number) => {
    const owner = seat.owner;
    const name = slot.name;
    try {
      await swapPlayers(index, target);
    } catch {
      return; // the server's message is already on screen
    }
    // The server's answer replaces the seats; a name kept a moment ago may not be in it yet.
    // Only a seat that still has the same owner may get it (T-0924).
    const role = useLobbyRole.getState();
    const sameOwner = !role.active || (role.owners[target] ?? null) === owner;
    if (sameOwner && useSetupStore.getState().slots[target]?.name !== name) {
      room.updateSeat(target, { name });
    }
  };

  const removeGuest = async (memberId: string) => {
    setRemoving(true);
    try {
      await lobbyActions.kick(memberId);
    } catch {
      // the lobby poll shows who is really there
    } finally {
      setRemoving(false);
    }
  };

  return (
    <section
      className={styles.editor}
      style={{ "--pc": colorAccent(seat.color) } as CSSProperties}
      aria-label={`Edit seat ${index + 1}`}
      data-seat-editor=""
      onKeyDown={(e) => {
        // Escape in a native select closes its list; it must not leave the editor.
        if (e.key === "Escape" && !(e.target instanceof HTMLSelectElement)) onLeave();
      }}
    >
      <div className={styles.head}>
        <h3 className={styles.title}>
          {room.isGuest && !canRemove ? "Your seat" : `Edit seat ${index + 1}`}
        </h3>
        <span className={styles.group}>
          {canSwitchControl && !isOpen && (
            <Button
              variant="default"
              size="xs"
              aria-label={
                seat.isBot
                  ? `Make seat ${index + 1} human`
                  : `Make seat ${index + 1} a bot`
              }
              onClick={() =>
                room.setSeatControl(index, seat.isBot ? "HUMAN" : "BOT")
              }
            >
              {seat.isBot ? "Make human" : "Make bot"}
            </Button>
          )}
          {canReorder && (
            <>
              <Button
                variant="default"
                size="xs"
                aria-label={`Make seat ${index + 1} seat ${index}`}
                disabled={index === 0}
                onClick={() => void moveTo(index - 1)}
              >
                Move up
              </Button>
              <Button
                variant="default"
                size="xs"
                aria-label={`Make seat ${index + 1} seat ${index + 2}`}
                disabled={index === room.seats.length - 1}
                onClick={() => void moveTo(index + 1)}
              >
                Move down
              </Button>
            </>
          )}
        </span>
      </div>
      <div className={styles.fields}>
        {isOpen ? (
          <p className={styles.hint}>
            Nobody sits here yet. Invite a friend or add a bot.
          </p>
        ) : seat.canEdit ? (
          <label className={styles.field}>
            <span className={styles.fieldLabel}>Name</span>
            <input
              className={styles.input}
              type="text"
              aria-label={`Name for seat ${index + 1}`}
              placeholder="Automatic name"
              value={nameDraft ?? slot.name}
              maxLength={MAX_NAME_LENGTH}
              onChange={(e) => setNameDraft(e.currentTarget.value)}
              onBlur={commitName}
              onKeyDown={(e) => {
                if (e.key === "Enter") commitName();
              }}
            />
          </label>
        ) : (
          <p className={styles.hint}>
            This seat belongs to {seat.displayName}.
          </p>
        )}
        {seat.isBot && canSwitchControl && (
          <>
            <BotSelect
              label="Difficulty"
              ariaLabel={`Seat ${index + 1} bot difficulty level`}
              value={slot.difficulty}
              options={bot.difficulties}
              onChange={(difficulty) => room.updateSeat(index, { difficulty })}
            />
            <BotSelect
              label="Personality"
              ariaLabel={`Seat ${index + 1} bot personality`}
              value={slot.personality}
              options={bot.personalities}
              onChange={(personality) =>
                room.updateSeat(index, { personality })
              }
            />
          </>
        )}
        {guestId !== null && (
          <Button
            variant="default"
            size="sm"
            aria-label={`Remove ${seat.ownerName ?? "player"} from the lobby`}
            disabled={removing}
            onClick={() => void removeGuest(guestId)}
          >
            Remove
          </Button>
        )}
      </div>
    </section>
  );
}
