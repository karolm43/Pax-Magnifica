import { useMemo, useRef, type CSSProperties, type ReactNode } from "react";
import { MoreBelowCue, useMoreBelow } from "@/ds";
import {
  COLOR_ICON,
  COLOR_NAME,
  COLUMNS,
  layoutColumns,
  otherTechs,
  unitUpgrades,
  type TechColor,
  type TreeTech,
} from "./techModel";
import styles from "./TechnologyOverlay.module.css";

type Column = (typeof COLUMNS)[number];

export function Pips({ colors, size }: { colors: TechColor[]; size: number }) {
  return (
    <span className={styles.pips}>
      {colors.map((c, i) => (
        <img key={`${c}-${i}`} src={COLOR_ICON[c]} alt={COLOR_NAME[c]} width={size} height={size} />
      ))}
    </span>
  );
}

/** What a level shows about the reader's symbols; the table of all players shows nothing there. */
type LevelState = { reached?: string; lit?: string; path?: boolean; note?: string };

/**
 * The technology tree of the research and of the whole table: a technology has the same place in both. Four colour
 * columns by number of prerequisites, then the unit upgrades and the ones without a colour.
 */
export function TechTree<T extends TreeTech>({
  rows,
  legend,
  head,
  level: levelState,
  tile,
}: {
  rows: T[];
  legend: ReactNode;
  head: (column: Column) => ReactNode;
  level?: (column: Column, level: number) => LevelState;
  tile: (row: T) => ReactNode;
}) {
  const grid = useMemo(() => layoutColumns(rows), [rows]);
  const upgrades = useMemo(() => unitUpgrades(rows), [rows]);
  const others = useMemo(() => otherTechs(rows), [rows]);
  return (
    <>
      <div className={styles.tree}>
        {COLUMNS.map((c) => (
          <div key={c.color} className={styles.column} style={{ "--tc": c.hue } as CSSProperties}>
            {head(c)}
            {grid[c.color].map((cell, level) => {
              const state = levelState?.(c, level) ?? {};
              return (
                <div
                  key={level}
                  className={styles.level}
                  // The wire runs from this level down to the next one.
                  data-wired={level < grid[c.color].length - 1 || undefined}
                  data-lit={state.lit}
                  data-path={state.path || undefined}
                >
                  <span
                    className={styles.levelTag}
                    data-reached={state.reached}
                    title={level === 0 ? "No prerequisites" : `Needs ${level} ${c.label.toLowerCase()}${state.note ?? ""}`}
                  >
                    {level}
                  </span>
                  <div className={styles.levelTiles}>{cell.map(tile)}</div>
                </div>
              );
            })}
          </div>
        ))}
      </div>

      <div className={styles.plate}>
        <div className={styles.plateHead}>
          <h4>Unit upgrades</h4>
          <div className={styles.legend}>{legend}</div>
        </div>
        <div className={styles.upgrades}>{upgrades.map(tile)}</div>
        {others.length > 0 ? (
          <>
            <h4>Other</h4>
            <div className={styles.upgrades}>{others.map(tile)}</div>
          </>
        ) : null}
      </div>
    </>
  );
}

/**
 * A pane's scrolling box plus its "More below" strip (T-0564 attempt 2). The strip is its own
 * row UNDER the scroll box, never laid over it (the battle centre cue, T-0494): the ds cue
 * button (`MoreBelowCue` + `useMoreBelow`, the parts `MoreBelowAnchor` is built from) shows while
 * tiles sit below the fold, and the row keeps its height when the end is reached so nothing jumps.
 * The shell's zero-tall `sceneCue` anchor would float the cue over the tiles instead.
 * Mounted with its box, so the scroll listener follows the box across a hide / show of the window.
 */
export function CuedScroll({ cue, children }: { cue: boolean; children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  const [more, scrollOn] = useMoreBelow(box);
  return (
    <>
      <div ref={box} className={styles.panelScroll}>
        {children}
      </div>
      {cue ? (
        <div className={styles.cueStrip}>
          {more ? <MoreBelowCue onClick={scrollOn} /> : null}
        </div>
      ) : null}
    </>
  );
}
