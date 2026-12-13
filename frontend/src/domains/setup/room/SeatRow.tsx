/*
 * One seat row of the room table (T-0474): position chip, name, Host/You/Bot
 * badges, the faction plate (portrait art), the colour swatch and — on an
 * open seat — "Add bot". Colour and position open small popovers anchored to
 * the row; the faction plate opens the picker modal (handled by LobbyRoom).
 * A guest edits only their own row; the host edits every row.
 */
import { useEffect, useMemo, useState, type CSSProperties } from "react";
import { Popover } from "@/ds";
import { IconDice5 } from "@tabler/icons-react";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon/CircularFactionIcon";
import { useLobbyActions } from "@/domains/network/useLobby";
import { swapPlayers, useLobbyRole } from "@/domains/network/setupSync";
import type { FactionInfo } from "@/api/useNewGame";
import { MAX_NAME_LENGTH, RANDOM_FACTION } from "../useSetupStore";
import { colorAccent, colorLabel, colorSwatchBackground } from "../playerColors";
import { portraitCandidates } from "../FactionBackdrop";
import { ColourPopover } from "./ColourPopover";
import { SeatPopover } from "./SeatPopover";
import type { LobbySeat, UseLobbyRoomResult } from "./useLobbyRoom";
import styles from "./SeatRow.module.css";

/** Portrait thumb for the faction plate; walks the candidate chain on error. */
function PlatePortrait({ faction }: { faction: FactionInfo }) {
  const candidates = useMemo(() => portraitCandidates(faction), [faction]);
  const [index, setIndex] = useState(0);
  useEffect(() => setIndex(0), [faction.id]);
  const src = candidates[Math.min(index, candidates.length - 1)];
  return src ? (
    <img
      src={src}
      alt=""
      className={styles.platePortrait}
      loading="lazy"
      onError={() => setIndex((i) => i + 1)}
    />
  ) : null;
}

export interface BotOptions {
  difficulties: string[];
  personalities: string[];
}

export function SeatRow({
  seat,
  room,
  factionById,
  bot,
  seatFactions,
  factionName,
  onOpenFaction,
}: {
  seat: LobbySeat;
  room: UseLobbyRoomResult;
  factionById: ReadonlyMap<string, FactionInfo>;
  bot: BotOptions;
  seatFactions?: readonly (string | null)[] | null;
  factionName: (factionId: string) => string;
  onOpenFaction: (seatIndex: number) => void;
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
  const faction =
    seat.factionId !== RANDOM_FACTION ? factionById.get(seat.factionId) : undefined;
  const factionLabel = faction?.name ?? (seat.factionId === RANDOM_FACTION ? "Random faction" : seat.factionId);
  const canReorder = !room.isGuest;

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

  return (
    <article
      className={`${styles.row} ${isOpen ? styles.rowOpen : ""}`}
      style={{ "--pc": colorAccent(seat.color) } as CSSProperties}
      aria-label={`Seat ${index + 1}`}
    >
      <div className={styles.main}>
        {/* Position chip → seat popover */}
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
              onPickSeat={(target) => {
                room.pickSeatPosition(index, target);
                setSeatOpen(false);
              }}
            />
          </Popover.Dropdown>
        </Popover>

        <div className={styles.identity}>
          {isOpen ? (
            <>
              <span className={styles.openTitle}>Open seat</span>
              <span className={styles.openHint}>Waiting for a player to join…</span>
            </>
          ) : (
            <>
              <span className={styles.nameLine}>
                <span className={styles.name}>{seat.displayName}</span>
                {seat.owner === "host" && <span className={styles.badge}>Host</span>}
                {seat.isMine && <span className={styles.badge}>You</span>}
                {seat.isBot && <span className={styles.badge}>Bot</span>}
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

        {/* Faction plate → picker modal */}
        <button
          type="button"
          className={styles.factionPlate}
          aria-label={`Faction for seat ${index + 1}: ${factionLabel}`}
          disabled={!seat.canEdit}
          onClick={() => onOpenFaction(index)}
        >
          <span className={styles.plateArt} aria-hidden>
            {faction ? (
              <PlatePortrait faction={faction} />
            ) : (
              <span className={styles.randomDie}>
                <IconDice5 size={22} />
              </span>
            )}
          </span>
          <span className={styles.plateText}>
            <span className={styles.plateName}>{factionLabel}</span>
            <span className={styles.plateSub}>
              {seat.offer
                ? "Draw two — pick one of your offers"
                : seat.factionId === RANDOM_FACTION
                  ? "Click to choose"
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
          {isOpen && seat.canEdit && (
            <button
              type="button"
              className={styles.action}
              aria-label={`Add a bot as seat ${index + 1}`}
              onClick={() => room.setSeatControl(index, "BOT")}
            >
              Add bot
            </button>
          )}
          {seat.isBot && seat.canEdit && (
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
          {!seat.isBot && !isOpen && seat.canEdit && !room.isGuest && (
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
