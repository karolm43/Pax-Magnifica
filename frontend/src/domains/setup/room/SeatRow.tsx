/*
 * One seat row of the draft table's left list (T-0474, reshaped T-0527):
 * position chip, name, Host/You/Bot/Speaker badges, the faction plate
 * (portrait art), the colour swatch and — on an open seat — "Add bot".
 * A slice field is reserved here for the Milty draft (not rendered in
 * Standard). Colour and position open small popovers anchored to the row.
 * Clicking the row (host) or the plate selects the seat as the active
 * seat; the plate opens the faction preview when a faction is set
 * (handled by LobbyRoom, which owns the preview). A guest edits only
 * their own row; the host edits every row.
 */
import { useMemo, useState, type CSSProperties } from "react";
import { Popover } from "@/ds";
import { IconDice5 } from "@tabler/icons-react";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon/CircularFactionIcon";
import { useLobbyActions } from "@/domains/network/useLobby";
import { swapPlayers, useLobbyRole } from "@/domains/network/setupSync";
import type { FactionInfo } from "@/api/useNewGame";
import { MAX_NAME_LENGTH, RANDOM_FACTION } from "../useSetupStore";
import { colorAccent, colorLabel, colorSwatchBackground } from "../playerColors";
import { FactionThumb } from "./FactionThumb";
import { ColourPopover } from "./ColourPopover";
import { SeatPopover } from "./SeatPopover";
import type { LobbySeat, UseLobbyRoomResult } from "./useLobbyRoom";
import styles from "./SeatRow.module.css";

export interface BotOptions {
  difficulties: string[];
  personalities: string[];
}

export interface SeatRowMilty {
  sliceLabel: string | null;
  factionId: string | null;
  position: number | null;
  isSpeaker: boolean;
  isCurrent: boolean;
  /** Draft started: seat controls (bots/order) lock; name/colour stay. */
  controlsLocked: boolean;
}

export function SeatRow({
  seat,
  room,
  factionById,
  bot,
  seatFactions,
  factionName,
  onOpenFaction,
  onSelectSeat,
  active = false,
  isSpeaker = false,
  milty,
}: {
  seat: LobbySeat;
  room: UseLobbyRoomResult;
  factionById: ReadonlyMap<string, FactionInfo>;
  bot: BotOptions;
  seatFactions?: readonly (string | null)[] | null;
  factionName: (factionId: string) => string;
  /** Opens the faction preview for a seat that has a faction set. */
  onOpenFaction: (seatIndex: number, factionId: string) => void;
  /** Makes this seat the active seat (host only; guests stay on their own). */
  onSelectSeat?: (seatIndex: number) => void;
  active?: boolean;
  isSpeaker?: boolean;
  /**
   * Milty draft (T-0536): this seat's draft picks. The faction plate shows
   * the drafted faction, the position chip is read-only, and the speaker
   * badge follows position 1 — the draft decides all three, not the slots.
   */
  milty?: SeatRowMilty | null;
}) {
  const [colourOpen, setColourOpen] = useState(false);
  const [seatOpen, setSeatOpen] = useState(false);
  const [removing, setRemoving] = useState(false);
  const lobbyActions = useLobbyActions();

  const { slot, index } = seat;
  // An open seat exists only in a network lobby: locally an ownerless HUMAN
  // seat is just a seat waiting for its faction/colour, not "open".
  const roleActive = useLobbyRole((r) => r.active);
  const isOpen = roleActive && seat.owner === null && !seat.isBot && seat.controlType === "HUMAN";
  const displayFactionId = milty ? (milty.factionId ?? "") : seat.factionId;
  const faction =
    displayFactionId !== RANDOM_FACTION && displayFactionId !== ""
      ? factionById.get(displayFactionId)
      : undefined;
  const factionLabel = milty
    ? (faction?.name ?? (displayFactionId ? displayFactionId : "No faction yet"))
    : (faction?.name ?? (seat.factionId === RANDOM_FACTION ? "Random faction" : seat.factionId));
  const speakerShown = milty ? milty.isSpeaker : isSpeaker;
  const controlsLocked = milty?.controlsLocked === true;
  const canReorder = !room.isGuest && !milty;

  const colourOwners = useMemo(() => {
    const map = new Map<string, number>();
    room.seats.forEach((s) => {
      if (s.index !== index) map.set(s.color, s.index + 1);
    });
    return map;
  }, [room.seats, index]);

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

  const hasFaction =
    displayFactionId !== RANDOM_FACTION && displayFactionId !== "";
  // The plate is disabled only when there is nothing to preview and the
  // seat cannot be edited; a set faction always opens its preview.
  const plateDisabled = !seat.canEdit && !hasFaction;

  const handlePlateClick = () => {
    if (!room.isGuest) onSelectSeat?.(index);
    if (hasFaction) onOpenFaction(index, displayFactionId);
  };

  const miltySub = milty
    ? [
        milty.sliceLabel ? `Slice ${milty.sliceLabel}` : "No slice yet",
        milty.position !== null ? `Position ${milty.position}` : "No position yet",
      ].join(" · ")
    : null;

  return (
    <article
      className={`${styles.row} ${isOpen ? styles.rowOpen : ""} ${active ? styles.rowActive : ""}`}
      style={{ "--pc": colorAccent(seat.color) } as CSSProperties}
      aria-label={`Seat ${index + 1}`}
      data-active={active || undefined}
      onClick={() => {
        if (!room.isGuest) onSelectSeat?.(index);
      }}
    >
      <div className={styles.main}>
        {/* Position chip → seat popover (Milty: read-only, the draft decides) */}
        {milty ? (
          <span className={`${styles.positionChip} ${milty.isSpeaker ? styles.positionChipSpeaker : ""}`} aria-label={`Draft position for seat ${index + 1}: ${milty.position !== null ? `position ${milty.position}` : "not picked yet"}`}>
            {milty.position !== null ? `Position ${milty.position}` : "Position —"}
          </span>
        ) : (
        <Popover opened={seatOpen} onChange={setSeatOpen} position="bottom-start" width={330}>
          <Popover.Target>
            <button
              type="button"
              className={styles.positionChip}
              aria-expanded={seatOpen}
              aria-label={`Seat position for seat ${index + 1}, position ${seat.position + 1}`}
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

        <div className={styles.identity}>
          {isOpen ? (
            <>
              <span className={styles.openTitle}>Open seat</span>
              <span className={styles.openHint}>Waiting for a player to join…</span>
            </>
          ) : (
            <>
              <span className={styles.nameLine}>
                <span className={styles.name} title={seat.displayName}>{seat.displayName}</span>
                {seat.owner === "host" && <span className={styles.badge}>Host</span>}
                {seat.isMine && <span className={styles.badge}>You</span>}
                {seat.isBot && <span className={styles.badge}>Bot</span>}
                {milty?.isCurrent && <span className={`${styles.badge} ${styles.badgeTurn}`}>Turn</span>}
                {speakerShown && <span className={`${styles.badge} ${styles.badgeSpeaker}`}>Speaker</span>}
              </span>
              {seat.canEdit && (
                <input
                  className={styles.nameInput}
                  type="text"
                  aria-label={`Name for seat ${index + 1}`}
                  placeholder="(empty → automatic name)"
                  value={slot.name}
                  maxLength={MAX_NAME_LENGTH}
                  onChange={(e) => room.updateSeat(index, { name: e.currentTarget.value })}
                />
              )}
            </>
          )}
        </div>

        {/* Faction plate → select the seat; preview its faction when set */}
        <button
          type="button"
          className={styles.factionPlate}
          aria-label={`Faction for seat ${index + 1}: ${factionLabel}`}
          disabled={plateDisabled}
          onClick={handlePlateClick}
        >
          <span className={styles.plateArt} aria-hidden>
            {faction ? (
              <FactionThumb faction={faction} imgClassName={styles.platePortrait} />
            ) : (
              <span className={styles.randomDie}>
                <IconDice5 size={22} />
              </span>
            )}
          </span>
          <span className={styles.plateText}>
            <span className={styles.plateName} title={factionLabel}>{factionLabel}</span>
            <span className={`${styles.plateSub} ${seat.offer && !milty ? styles.plateSubOffer : ""} ${milty ? styles.plateSubMilty : ""}`}>
              {milty
                ? miltySub
                : seat.offer
                ? "Draw two — pick one of your offers"
                : seat.factionId === RANDOM_FACTION
                  ? "Click to choose on the board"
                  : `${colorLabel(seat.color)} controls`}
            </span>
          </span>
          {faction && (
            <span className={styles.plateIcon} aria-hidden>
              <CircularFactionIcon faction={faction.id} size={30} />
            </span>
          )}
        </button>

        {/* Colour swatch → colour popover */}
        <Popover opened={colourOpen} onChange={setColourOpen} position="bottom-end" width={340}>
          <Popover.Target>
            <button
              type="button"
              className={styles.colourSwatch}
              style={{ background: colorSwatchBackground(seat.color) }}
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
      </div>

      {/* Secondary controls: open-seat bot, bot options, reorder, remove guest. */}
      {(isOpen || seat.isBot || canReorder || (seat.owner && seat.owner !== "host" && !room.isGuest)) && (
        <div className={styles.secondary}>
          {isOpen && seat.canEdit && !controlsLocked && (
            <button
              type="button"
              className={styles.action}
              aria-label={`Add a bot as seat ${index + 1}`}
              onClick={() => room.setSeatControl(index, "BOT")}
            >
              Add bot
            </button>
          )}
          {seat.isBot && seat.canEdit && !controlsLocked && (
            <>
              <label className={styles.field}>
                <span className={styles.fieldLabel}>Difficulty</span>
                <select
                  className={styles.select}
                  aria-label={`Seat ${index + 1} bot difficulty level`}
                  value={slot.difficulty ?? ""}
                  onChange={(e) =>
                    room.updateSeat(index, { difficulty: e.currentTarget.value || null })
                  }
                >
                  <option value="">Random</option>
                  {bot.difficulties.map((d) => (
                    <option key={d} value={d}>
                      {d}
                    </option>
                  ))}
                </select>
              </label>
              <label className={styles.field}>
                <span className={styles.fieldLabel}>Personality</span>
                <select
                  className={styles.select}
                  aria-label={`Seat ${index + 1} bot personality`}
                  value={slot.personality ?? ""}
                  onChange={(e) =>
                    room.updateSeat(index, { personality: e.currentTarget.value || null })
                  }
                >
                  <option value="">Random</option>
                  {bot.personalities.map((p) => (
                    <option key={p} value={p}>
                      {p}
                    </option>
                  ))}
                </select>
              </label>
              {!room.isGuest && (
                <button
                  type="button"
                  className={styles.action}
                  aria-label={`Make seat ${index + 1} human`}
                  onClick={() => room.setSeatControl(index, "HUMAN")}
                >
                  Make human
                </button>
              )}
            </>
          )}
          {!seat.isBot && !isOpen && seat.canEdit && !room.isGuest && !controlsLocked && (
            <button
              type="button"
              className={styles.action}
              aria-label={`Make seat ${index + 1} a bot`}
              onClick={() => room.setSeatControl(index, "BOT")}
            >
              Make bot
            </button>
          )}
          {canReorder && (
            <span className={styles.moveSet}>
              <button
                type="button"
                className={styles.moveButton}
                aria-label={`Make seat ${index + 1} seat ${index}`}
                disabled={index === 0}
                onClick={() => void swapPlayers(index, index - 1).catch(() => undefined)}
              >
                ◀
              </button>
              <button
                type="button"
                className={styles.moveButton}
                aria-label={`Make seat ${index + 1} seat ${index + 2}`}
                disabled={index === room.seats.length - 1}
                onClick={() => void swapPlayers(index, index + 1).catch(() => undefined)}
              >
                ▶
              </button>
            </span>
          )}
          {seat.owner && seat.owner !== "host" && !room.isGuest && (
            <button
              type="button"
              className={styles.action}
              aria-label={`Remove ${seat.ownerName ?? "player"} from the lobby`}
              disabled={removing}
              onClick={() => void removeGuest(seat.owner as string)}
            >
              Remove
            </button>
          )}
        </div>
      )}
    </article>
  );
}
