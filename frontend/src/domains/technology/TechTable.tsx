import { useEffect, useMemo, useRef, type CSSProperties } from "react";
import { createPortal } from "react-dom";
import { IconCpu, IconX } from "@tabler/icons-react";
import { SceneHeading, SceneShell, Tooltip, buttonClass } from "@/ds";
import { getScenePortalRoot } from "@/ds/overlays";
import { TechCard } from "@/domains/cards/components/TechCard/TechCard";
import { shortName } from "@/domains/game-shell/components/GameScreen/names";
import { useIsSpectator } from "@/domains/network/useIsSpectator";
import { getTurnOrder } from "@/domains/objectives/hooks/useOrderedFactions";
import { searchKey, searchTarget } from "@/domains/search/searchKeys";
import type { PlayerData } from "@/entities/data/types";
import { getPrimaryColorCSS } from "@/entities/lookup/colors";
import { useBlockingSceneOpen } from "@/hooks/useBlockingScene";
import { KEEPS_HAND } from "@/hooks/useDecisionZone";
import { useViewerSeat } from "@/hooks/useViewerSeat";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { PaxCardMark } from "@/shared/ui/PaxCardMark";
import { useGameData } from "@/state/useGameContext";
import { COLOR_HUE, TECHNOLOGY_BG } from "./techModel";
import { tableTechs, type TableTech, type TechOwner } from "./tableTechs";
import { useTechTableStore } from "./techTableStore";
import { CuedScroll, Pips, TechTree } from "./TechTree";
import styles from "./TechnologyOverlay.module.css";

const NO_PLAYERS: PlayerData[] = [];

/** The emblem of an owner at the edge of their colour; an exhausted copy is grey and struck through. */
function OwnerMark({ owner }: { owner: TechOwner }) {
  const { player, exhausted } = owner;
  return (
    <span
      className={styles.owner}
      data-exhausted={exhausted || undefined}
      title={`${shortName(player)}${exhausted ? ": exhausted" : ""}`}
      style={{ "--pc": getPrimaryColorCSS(player.color) } as CSSProperties}
    >
      <CircularFactionIcon faction={player.faction} size={20} />
    </span>
  );
}

function ownersInWords(owners: TechOwner[]): string {
  if (owners.length === 0) return "nobody has it";
  return `owned by ${owners.map(({ player, exhausted }) => `${shortName(player)}${exhausted ? " (exhausted)" : ""}`).join(", ")}`;
}

function TableTile({ row, viewer, selected, onRead }: { row: TableTech; viewer?: PlayerData; selected: boolean; onRead: () => void }) {
  const mine = row.owners.find((owner) => owner.player.faction === viewer?.faction);
  const status = mine ? (mine.exhausted ? "exhausted" : "owned") : row.owners.length > 0 ? "others" : "nobody";
  return (
    <Tooltip
      label={<TechCard techId={row.id} />}
      openDelay={350}
      position="right"
      offset={10}
      multiline
      className={styles.techTooltip}
      events={{ hover: true, focus: true, touch: false }}
    >
      <button
        type="button"
        className={styles.tile}
        style={{ "--tc": row.color ? COLOR_HUE[row.color] : "170 178 196" } as CSSProperties}
        data-status={status}
        data-selected={selected || undefined}
        aria-label={`${row.name} - ${ownersInWords(row.owners)}`}
        onClick={onRead}
        {...searchTarget(searchKey("tech", row.id))}
      >
        <span className={styles.tileTop}>
          {row.faction ? (
            <span className={styles.tileFaction}>
              <CircularFactionIcon faction={row.faction} size={18} />
            </span>
          ) : null}
          <span className={styles.tileName}>{row.name}</span>
          <PaxCardMark category="technologies" id={row.id} />
        </span>
        <span className={styles.tileBottom}>
          {row.prerequisites.length > 0 ? <Pips colors={row.prerequisites} size={15} /> : null}
          <span className={styles.owners}>
            {row.owners.map((owner) => <OwnerMark key={owner.player.faction} owner={owner} />)}
          </span>
        </span>
      </button>
    </Tooltip>
  );
}

/** Every technology of the game and who has it, for reading only: a click opens the card in the rail. */
export function TechTable() {
  const playerData = useGameData()?.playerData ?? NO_PLAYERS;
  const seat = useViewerSeat();
  // For an observer the seat is only a point of view on the board: nothing is theirs.
  const viewer = useIsSpectator() ? undefined : seat;
  const rows = useMemo(() => tableTechs(getTurnOrder(playerData)), [playerData]);
  const selectedId = useTechTableStore((s) => s.selected);
  const show = useTechTableStore((s) => s.show);
  const selected = rows.find((row) => row.id === selectedId);

  return (
    <div className={styles.body} data-tech-table="">
      <section className={styles.middle} aria-label="Technologies of the whole table">
        <CuedScroll cue>
          <TechTree
            rows={rows}
            head={(c) => (
              <div className={styles.columnHead}>
                <div className={styles.headTop}>
                  <img src={c.icon} alt="" width={22} height={22} />
                  <span>{c.label}</span>
                </div>
              </div>
            )}
            legend={
              <>
                {viewer ? <span data-status="owned">yours</span> : null}
                {viewer ? <span data-status="exhausted">yours, exhausted</span> : null}
                <span data-status="others">{viewer ? "another player has it" : "a player has it"}</span>
                <span data-status="locked">nobody has it</span>
              </>
            }
            tile={(row) => (
              <TableTile key={row.id} row={row} viewer={viewer} selected={row.id === selectedId} onRead={() => show(row.id)} />
            )}
          />
        </CuedScroll>
      </section>
      <aside className={styles.rail}>
        <section className={styles.detail} aria-label="Technology card">
          <CuedScroll cue={selected != null}>
            {selected ? (
              <>
                <TechCard techId={selected.id} fluid />
                <h4>Who has it</h4>
                {selected.owners.length > 0 ? (
                  <ul className={styles.ownerList}>
                    {selected.owners.map((owner) => (
                      <li key={owner.player.faction}>
                        <OwnerMark owner={owner} />
                        <b>
                          {shortName(owner.player)}
                          {owner.player.faction === viewer?.faction && <i> (you)</i>}
                        </b>
                        <span>{owner.exhausted ? "Exhausted" : "Ready"}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className={styles.small}>Nobody has this technology.</p>
                )}
              </>
            ) : (
              <div className={styles.placeholder}>
                <IconCpu size={36} aria-hidden="true" />
                <p>Click a technology to read it.</p>
                <small>
                  The emblems on a technology are the players who have it. A grey emblem with a line through it is an
                  exhausted copy.
                </small>
              </div>
            )}
          </CuedScroll>
        </section>
      </aside>
    </div>
  );
}

/** The same table as a scene of its own, when no research window is there to show it. */
export function TechTableScene() {
  const shown = useTechTableStore((s) => s.open && s.hosts === 0);
  return shown ? <Scene /> : null;
}

function Scene() {
  const close = useTechTableStore((s) => s.close);
  // An exploration or a relic owns the screen; the table waits under it (as the research does).
  const blocked = useBlockingSceneOpen();
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const before = document.activeElement;
    return () => {
      if (before instanceof HTMLElement && before.isConnected) before.focus();
    };
  }, []);
  // On opening, or when the scene that covered it from the start ends. A focus already back on a technology stays there.
  useEffect(() => {
    if (!blocked && !root.current?.contains(document.activeElement)) root.current?.focus();
  }, [blocked]);

  return createPortal(
    <div
      ref={root}
      tabIndex={-1}
      hidden={blocked || undefined}
      onKeyDown={(e) => {
        if (e.key !== "Escape") return;
        e.stopPropagation();
        close();
      }}
    >
      <SceneShell className={styles.overlay} data-fullscreen-overlay="" {...(blocked ? {} : KEEPS_HAND)} label="Technologies">
        <div className={styles.window}>
          <div className={styles.backdrop} style={{ backgroundImage: `url("${TECHNOLOGY_BG}")` }} aria-hidden="true" />
          <SceneHeading icon={<IconCpu size={20} aria-hidden="true" />} title="Technologies" subtitle="Every technology in the game and who has it">
            <button type="button" className={buttonClass("default", "sm")} onClick={close}>
              <IconX size={15} aria-hidden="true" /> Close
            </button>
          </SceneHeading>
          <TechTable />
        </div>
      </SceneShell>
    </div>,
    getScenePortalRoot() ?? document.body,
  );
}
