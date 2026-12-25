/*
 * One seat as a banner (T-0474, banner form T-0882): the player's colour as a full-height
 * strip (click = colour popover), who sits there, and the faction portrait with its name.
 * Six banners always fit the column; everything that edits the seat beyond colour, table
 * position and faction lives in `SeatEditor` for the selected seat. An open seat keeps its
 * "Add bot" here, one click away.
 *
 * Clicking the banner (host) selects the seat; its name is the button for the keyboard and
 * leads straight into the editor; the portrait also opens the faction preview
 * when a faction is set (LobbyRoom owns it). A guest edits only their own banner; an admin
 * guest can also open another guest's seat to remove them (T-0921).
 */
import { useMemo, useState, type CSSProperties } from "react";
import { Button, Popover } from "@/ds";
import { IconDice5 } from "@tabler/icons-react";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon/CircularFactionIcon";
import { useLobbyRole } from "@/domains/network/setupSync";
import type { FactionInfo } from "@/api/useNewGame";
import { RANDOM_FACTION } from "../useSetupStore";
import {
  colorAccent,
  colorLabel,
  colorSwatchBackground,
} from "../playerColors";
import { FactionThumb } from "./FactionThumb";
import { ColourPopover } from "./ColourPopover";
import { SeatPopover } from "./SeatPopover";
import type { LobbySeat, UseLobbyRoomResult } from "./useLobbyRoom";
import styles from "./SeatRow.module.css";

export interface SeatRowMilty {
  sliceLabel: string | null;
  factionId: string | null;
  position: number | null;
  isSpeaker: boolean;
  isCurrent: boolean;
  /** Draft started: seat controls (bots/order) lock; name/colour stay. */
  controlsLocked: boolean;
}

/** "Bot, random style" or the chosen difficulty and personality. */
function botLine(seat: LobbySeat): string {
  const chosen = [seat.slot.difficulty, seat.slot.personality].filter(Boolean);
  return chosen.length > 0 ? `Bot, ${chosen.join(", ")}` : "Bot, random style";
}

export function SeatRow({
  seat,
  room,
  factionById,
  seatFactions,
  factionName,
  onOpenFaction,
  onSelectSeat,
  onEditSeat,
  canOpen = false,
  active = false,
  isSpeaker = false,
  milty,
}: {
  seat: LobbySeat;
  room: UseLobbyRoomResult;
  factionById: ReadonlyMap<string, FactionInfo>;
  seatFactions?: readonly (string | null)[] | null;
  factionName: (factionId: string) => string;
  /** Opens the faction preview for a seat that has a faction set. */
  onOpenFaction: (seatIndex: number, factionId: string) => void;
  /** Makes this seat the active seat (LobbyRoom decides who may; guests stay on their own). */
  onSelectSeat?: (seatIndex: number) => void;
  /** The seat's name was pressed from the keyboard: select it and go to its editor. */
  onEditSeat?: (seatIndex: number) => void;
  /** The viewer may open this seat in the editor without editing it (an admin guest). */
  canOpen?: boolean;
  active?: boolean;
  isSpeaker?: boolean;
  /**
   * Milty draft (T-0536): this seat's draft picks. The portrait shows the drafted faction,
   * the position is read-only, and the speaker mark follows position 1 - the draft decides
   * all three, not the slots.
   */
  milty?: SeatRowMilty | null;
}) {
  const [colourOpen, setColourOpen] = useState(false);
  const [seatOpen, setSeatOpen] = useState(false);

  const { index } = seat;
  // An open seat exists only in a network lobby: locally an ownerless HUMAN
  // seat is just a seat waiting for its faction/colour, not "open".
  const roleActive = useLobbyRole((r) => r.active);
  const isOpen =
    roleActive &&
    seat.owner === null &&
    !seat.isBot &&
    seat.controlType === "HUMAN";
  const displayFactionId = milty ? (milty.factionId ?? "") : seat.factionId;
  const hasFaction =
    displayFactionId !== RANDOM_FACTION && displayFactionId !== "";
  const faction = hasFaction ? factionById.get(displayFactionId) : undefined;
  const factionLabel = milty
    ? (faction?.name ??
      (displayFactionId ? displayFactionId : "No faction yet"))
    : (faction?.name ??
      (seat.factionId === RANDOM_FACTION ? "Random faction" : seat.factionId));
  const speakerShown = milty ? milty.isSpeaker : isSpeaker;

  const colourOwners = useMemo(() => {
    const map = new Map<string, number>();
    room.seats.forEach((s) => {
      if (s.index !== index) map.set(s.color, s.index + 1);
    });
    return map;
  }, [room.seats, index]);

  const select = () => onSelectSeat?.(index);

  const seatName = isOpen ? "Open seat" : seat.displayName;
  const subLine = isOpen
    ? "Waiting for a player"
    : seat.offer && !milty
      ? "Pick one of your two factions"
      : seat.isBot
        ? botLine(seat)
        : null;

  return (
    <article
      className={`${styles.row} ${active ? styles.rowActive : ""}`}
      style={{ "--pc": colorAccent(seat.color) } as CSSProperties}
      aria-label={`Seat ${index + 1}`}
      data-active={active || undefined}
      data-open={isOpen || undefined}
      onClick={select}
    >
      <Popover
        opened={colourOpen}
        onChange={setColourOpen}
        position="bottom-start"
        width={340}
      >
        <Popover.Target>
          <button
            type="button"
            className={styles.colour}
            style={{ background: colorSwatchBackground(seat.color) }}
            title={
              seat.canEdit
                ? `Colour: ${colorLabel(seat.color)}. Click to change.`
                : undefined
            }
            aria-expanded={colourOpen}
            aria-label={`Colour for seat ${index + 1}: ${colorLabel(seat.color)}`}
            disabled={!seat.canEdit}
            onClick={() => setColourOpen((o) => !o)}
          />
        </Popover.Target>
        <Popover.Dropdown p={0}>
          <ColourPopover
            alias={seat.color}
            faction={faction}
            colourOwners={colourOwners}
            onPick={(alias) => {
              room.pickColor(index, alias);
              setColourOpen(false);
            }}
          />
        </Popover.Dropdown>
      </Popover>

      <div className={styles.who}>
        <span className={styles.marks}>
          {milty ? (
            <span
              className={styles.position}
              aria-label={`Draft position for seat ${index + 1}: ${milty.position !== null ? `position ${milty.position}` : "not picked yet"}`}
            >
              {milty.position !== null
                ? `Position ${milty.position}`
                : "No position yet"}
            </span>
          ) : (
            <Popover
              opened={seatOpen}
              onChange={setSeatOpen}
              position="bottom-start"
              width={330}
            >
              <Popover.Target>
                <button
                  type="button"
                  className={styles.position}
                  aria-expanded={seatOpen}
                  aria-label={`Seat position for seat ${index + 1}, position ${seat.position + 1}`}
                  title={
                    seat.canEdit ? "Change the place at the table" : undefined
                  }
                  disabled={!seat.canEdit}
                  onClick={() => setSeatOpen((o) => !o)}
                >
                  Seat {seat.position + 1}
                </button>
              </Popover.Target>
              <Popover.Dropdown p={0}>
                <SeatPopover
                  slots={room.seats.map((s) => s.slot)}
                  activeIndex={index}
                  seatFactions={seatFactions}
                  factionName={factionName}
                  speakerIndex={room.settings.speakerIndex}
                  onPickSeat={(target) => {
                    room.pickSeatPosition(index, target);
                    setSeatOpen(false);
                  }}
                />
              </Popover.Dropdown>
            </Popover>
          )}
          {seat.owner === "host" && <span className={styles.mark}>Host</span>}
          {seat.isMine && <span className={styles.mark}>You</span>}
          {milty?.isCurrent && (
            <span className={`${styles.mark} ${styles.markTurn}`}>Turn</span>
          )}
          {speakerShown && (
            <span className={`${styles.mark} ${styles.markGold}`}>Speaker</span>
          )}
        </span>

        {seat.canEdit || canOpen ? (
          <button
            type="button"
            className={styles.name}
            data-seat-name=""
            title={isOpen ? undefined : seat.displayName}
            aria-label={`Edit seat ${index + 1}: ${seatName}`}
            // A mouse click only selects, like the rest of the banner.
            onClick={(e) => {
              if (e.detail === 0) onEditSeat?.(index);
            }}
          >
            {seatName}
          </button>
        ) : (
          <span className={styles.name} title={seat.displayName}>
            {seatName}
          </span>
        )}
        {subLine && <span className={styles.sub}>{subLine}</span>}
        {milty && (
          <span className={styles.sub}>
            {milty.sliceLabel ? `Slice ${milty.sliceLabel}` : "No slice yet"}
          </span>
        )}
        {isOpen && seat.canEdit && !milty?.controlsLocked && (
          <Button
            variant="default"
            size="xs"
            className={styles.addBot}
            aria-label={`Add a bot as seat ${index + 1}`}
            onClick={() => room.setSeatControl(index, "BOT")}
          >
            Add bot
          </Button>
        )}
      </div>

      <button
        type="button"
        className={styles.faction}
        aria-label={`Faction for seat ${index + 1}: ${factionLabel}`}
        // Off only when there is nothing to preview and nothing to edit.
        disabled={!seat.canEdit && !hasFaction}
        onClick={() => {
          select();
          if (hasFaction) onOpenFaction(index, displayFactionId);
        }}
      >
        <span className={styles.art} aria-hidden>
          {faction ? (
            <FactionThumb faction={faction} imgClassName={styles.portrait} />
          ) : (
            !milty && (
              <IconDice5 className={styles.die} size={40} stroke={1.2} />
            )
          )}
        </span>
        {faction && (
          <span className={styles.symbol} aria-hidden>
            <CircularFactionIcon faction={faction.id} size={28} />
          </span>
        )}
        <span className={styles.factionName}>{factionLabel}</span>
      </button>
    </article>
  );
}
