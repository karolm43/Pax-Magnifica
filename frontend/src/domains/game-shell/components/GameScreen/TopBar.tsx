import type { ReactNode } from "react";
import { IconCards, IconCpu } from "@tabler/icons-react";
import { Link } from "react-router-dom";
import { MAIN_TAB_CONFIGS } from "@/domains/game-shell/components/mainTabs";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import { CommandCounter } from "@/domains/map/components/CommandCounter";
import { UnitDragGhost } from "@/domains/map/components/UnitDragGhost";
import { useTokenDrag } from "@/domains/map/components/hooks/useTokenDrag";
import { useMainTabStore } from "@/domains/navigation/mainTabStore";
import { FragmentsPool } from "@/domains/player/components/FragmentsPool";
import { getPlayerCardLayoutFields } from "@/domains/player/components/PlayerCardShared/getPlayerCardLayoutFields";
import { usePlanetEconomics } from "@/domains/player/hooks/usePlanetEconomics";
import { BoardSearch } from "@/domains/search/BoardSearch";
import { useTechTableStore } from "@/domains/technology/techTableStore";
import { HelpPopover } from "@/domains/tutorial/HelpPopover";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import type { PlayerData } from "@/entities/data/types";
import { getColorAlias } from "@/entities/lookup/colors";
import { lookupUnit } from "@/entities/lookup/units";
import InfluenceIcon from "@/shared/ui/InfluenceIcon";
import { Unit } from "@/shared/ui/Unit";
import { ScreenMenu } from "./ScreenMenu";
import { TableStatus } from "./TableStatus";
import { Tip } from "./Tip";
import styles from "./TopBar.module.css";

/**
 * The one bar over the whole game (T-0867): stores left and units right mirror each other about the
 * command tokens in the middle, whose axis is also the board's. Over the board their tray hangs below it and
 * every window starts under the tray; over a full view they stand in the bar (`--low`, gameScreen.css). Nothing cuts a token (T-0877).
 */
export function TopBar({ onCards }: { onCards?: () => void }) {
  const desk = useDeskPlayer();
  const onMap = useMainTabStore((s) => s.current === "map");
  return (
    <>
    <header className={styles.bar} data-chrome>
      <div className={styles.left}>
        <Link className={styles.brand} to="/" aria-label="Custodian Engine">C<span>ustodian </span>E<span>ngine</span></Link>
        <BoardSearch />
        {desk && <Stores desk={desk} />}
      </div>
      {desk ? <Tokens desk={desk} /> : <span />}
      <div className={styles.right}>
        {desk && <Forces desk={desk} />}
        <Pages onCards={onCards} />
      </div>
    </header>
    {/* On the map the players' column says it. */}
    {!onMap && <TableStatus float="page" />}
    </>
  );
}

/** One store and its number. */
function Stat({ icon, value, of, tip }: { icon: ReactNode; value: number; of?: number; tip: string }) {
  return (
    <span className={styles.stat} tabIndex={0} role="img" aria-label={tip}>
      {icon}
      <b>{value}{of !== undefined && <i>/{of}</i>}</b>
      <Tip>{tip}</Tip>
    </span>
  );
}

type Line = [word: string, value: number | string];
type PlanetNumbers = { best: number; most: number; label: string; lines: Line[] };

/** Three quarters of a circle, open at the bottom. */
const DIAL = "M9.15 38.85A21 21 0 1 1 38.85 38.85";

/**
 * What the ready planets pay in one kind, as a dial: filled up to the best use, and the most they can pay written at its far
 * end. Best equal to the most: a full dial and one number.
 */
function PlanetStat({ kind, icon, best, most, label, lines }: PlanetNumbers & { kind: "res" | "inf"; icon: ReactNode }) {
  return (
    <span className={styles.stat} data-kind={kind} tabIndex={0} role="img" aria-label={label}>
      {icon}
      <b>{best}</b>
      <svg className={styles.gauge} viewBox="0 0 48 48" aria-hidden="true">
        <path d={DIAL} />
        {best > 0 && <path data-part="best" d={DIAL} pathLength={100} strokeDasharray={`${Math.min(100, (best / most) * 100)} 100`} />}
      </svg>
      {most > best && <small>{most}</small>}
      <Lines title={kind === "res" ? "Resources" : "Influence"} lines={lines} />
    </span>
  );
}

/** What the planets with two equal values add to one kind or the other: one number between the dials, in a hexagon that is
 *  half resources, half influence. */
function Mixed({ value }: { value: number }) {
  return (
    <span className={`${styles.stat} ${styles.mixed}`} tabIndex={0} role="img" aria-label={`Mixed planets: ${value} more, as resources or as influence.`}>
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path data-kind="res" d="M11 2H6L2 12L6 22H11" />
        <path data-kind="inf" d="M13 2H18L22 12L18 22H13" />
      </svg>
      <b>+{value}</b>
      <Lines title="Mixed" lines={[["Either kind", `+${value}`]]} />
    </span>
  );
}

/** A tip of a title and a few short rows: words left, numbers right. */
const Lines = ({ title, lines }: { title: string; lines: Line[] }) => (
  <Tip>
    <span className={styles.lines}>
      <b>{title}</b>
      {lines.map(([word, value]) => <span key={word}>{word}<i>{value}</i></span>)}
    </span>
  </Tip>
);

function Stores({ desk }: { desk: PlayerData }) {
  const { total, optimal, flex, flexSpendOnly } = usePlanetEconomics(desk);
  const { fragments, tg, commodities, commoditiesTotal } = getPlayerCardLayoutFields(desk);
  const n = Math.floor;
  const either = flexSpendOnly ? 0 : n(flex.currentFlex);
  // The number to plan with is what the ready planets give when each pays its better value; the maximum is every
  // ready planet paying for this one kind. A planet is exhausted once, so the two kinds never add up to both maxima.
  const planets = (kind: "Resources" | "Influence", best: number, now: number, all: number): PlanetNumbers => {
    // What the exhausted planets would add, for whichever pair of numbers this branch reads.
    const exhaustedOf = (ready: number, total: number): { lines: Line[]; spent: string } => ({
      lines: n(total) > n(ready) ? [["Exhausted", `+${n(total) - n(ready)}`]] : [],
      spent: n(total) > n(ready) ? ` With the exhausted planets: ${n(total)}.` : "",
    });
    const { lines: used, spent } = exhaustedOf(now, all);
    if (flexSpendOnly) {
      const flexExhausted = exhaustedOf(flex.currentFlex, flex.totalFlex);
      return {
        best: n(flex.currentFlex), most: n(flex.currentFlex),
        lines: [["Either kind", n(flex.currentFlex)], ...flexExhausted.lines],
        label: `${kind}: ${n(flex.currentFlex)}. Every ready planet pays its full value as resources or influence.${flexExhausted.spent}`,
      };
    }
    const more = either > 0 ? ` Another ${either} can be either kind (planets with two equal values).` : "";
    if (n(best) === n(now)) return { best: n(now), most: n(now), lines: [["Ready", n(now)], ...used], label: `${kind}: ${n(now)} from your ready planets.${spent}` };
    return {
      best: n(best), most: n(now),
      lines: [["Best", n(best)], ...(either > 0 ? [["Mixed", `+${either}`] as Line] : []), ["Most", n(now)], ...used],
      label: `${kind}: best use ${n(best)}, when each ready planet pays its better value.${more} At most ${n(now)}, when all of them pay ${kind.toLowerCase()}.${spent}`,
    };
  };
  const res = planets("Resources", optimal.currentResources, total.currentResources, total.totalResources);
  const inf = planets("Influence", optimal.currentInfluence, total.currentInfluence, total.totalInfluence);
  return (
    <>
      {fragments.length > 0 && <span className={styles.fragments}><FragmentsPool fragments={fragments} /></span>}
      <div className={styles.stats} role="group" aria-label="Your stores" {...tutorialTarget(TUTORIAL_TARGETS.economy)}>
        <div className={styles.planets}>
          <PlanetStat kind="res" icon={<img src="/pa_resources.png" alt="" />} {...res} />
          {either > 0 && <Mixed value={either} />}
          <PlanetStat kind="inf" icon={<InfluenceIcon size={24} />} {...inf} />
        </div>
        <div className={styles.goods}>
          <Stat icon={<img src="/tg.png" alt="" />} value={tg ?? 0} tip={`Trade goods: ${tg ?? 0}`} />
          <Stat icon={<img src="/comms.png" alt="" />} value={commodities ?? 0} of={commoditiesTotal ?? 0}
            tip={`Commodities: ${commodities ?? 0} of ${commoditiesTotal ?? 0}`} />
        </div>
        <HelpPopover help="tradeGoods" className={styles.help} />
      </div>
    </>
  );
}

/** The player's own command tokens as the map draws them. The tactic token is dragged onto a system to activate it. */
function Tokens({ desk }: { desk: PlayerData }) {
  const { dragRef, ghost, enabled } = useTokenDrag(desk);
  const colorAlias = getColorAlias(desk.color);
  const pools = [
    ["Tactic", desk.tacticalCC - (ghost ? 1 : 0), "command"],
    // Tokens held by Mahact's Edict count towards its fleet pool.
    ["Fleet", desk.fleetCC + (desk.mahactEdict?.length ?? 0), "fleet"],
    ["Strategy", desk.strategicCC, "command"],
  ] as const;
  return (
    <div className={styles.tokens} role="group" aria-label="Command tokens" {...tutorialTarget(TUTORIAL_TARGETS.commandPools)}>
      <svg viewBox="0 0 318 98" aria-hidden="true"><path d="M0 0H318L284 95.5H34Z" /></svg>
      {pools.map(([name, count, type]) => {
        const drag = name === "Tactic" && enabled;
        return (
          <span key={name} ref={name === "Tactic" ? dragRef : undefined} className={styles.token} data-pool={name}
            data-draggable={drag || undefined} role="img" aria-label={`${name} tokens: ${count}`}
            title={drag ? "Drag onto a system to activate it" : undefined}>
            <CommandCounter fluid colorAlias={colorAlias} faction={desk.faction} type={type} />
            <small>{name}</small>
            <b>{count}</b>
          </span>
        );
      })}
      <HelpPopover help="commandPools" className={styles.help} />
      <UnitDragGhost ghost={ghost} faction={desk.faction} colorAlias={colorAlias} />
    </div>
  );
}

/** Row and first column of each group in the unit wing. */
const FORCES = [
  ["Ships", ["ws", "fs", "dn", "cv", "ca", "dd", "ff"], 1, 1],
  ["Ground forces", ["gf", "mf"], 2, 1],
  ["Structures", ["sd", "pd"], 2, 4],
] as const;

function Forces({ desk }: { desk: PlayerData }) {
  return (
    <div className={styles.forces}>
      {FORCES.map(([group, ids, row, first]) => (
        <div key={group} role="group" aria-label={group}>
          {ids.map((id, i) => {
            const have = desk.unitCounts?.[id]?.deployedCount ?? 0;
            const cap = desk.unitCounts?.[id]?.unitCap ?? 0;
            const left = cap > 0 ? `, ${Math.max(0, cap - have)} left to build` : "";
            const tip = `${lookupUnit(id, desk.faction, desk)?.name ?? id}: ${have} on the board${left}`;
            return (
              <span key={id} className={styles.force} style={{ gridArea: `${row} / ${first + i}` }}
                data-none={have === 0 || undefined} tabIndex={0} role="img" aria-label={tip}>
                <i>
                  <Unit unitType={id} colorAlias={getColorAlias(desk.color)} faction={desk.faction} scaleSprite showFactionTokens={false} />
                </i>
                <b>{have}</b>
                <Tip>{tip}</Tip>
              </span>
            );
          })}
        </div>
      ))}
    </div>
  );
}

/** `onCards` = the own cards over a full view, where the hand dock of the map is out of sight. */
function Pages({ onCards }: { onCards?: () => void }) {
  const open = useMainTabStore((s) => s.open);
  const current = useMainTabStore((s) => s.current);
  const techsOpen = useTechTableStore((s) => s.open);
  const showTechs = useTechTableStore((s) => s.show);
  const closeTechs = useTechTableStore((s) => s.close);
  return (
    <div className={styles.nav}>
      <nav className={styles.pages} aria-label="Game pages" {...tutorialTarget(TUTORIAL_TARGETS.mainTabs)}>
        {MAIN_TAB_CONFIGS.map(({ value, label, Icon }) => (
          <button key={value} type="button" aria-label={label} aria-current={current === value && !techsOpen ? "page" : undefined} onClick={() => open(value)}>
            <Icon size={21} />
            <span className={styles.word}>{label}</span>
            <Tip>{label}</Tip>
          </button>
        ))}
      </nav>
      <button type="button" aria-label="Technologies" aria-pressed={techsOpen} onClick={() => (techsOpen ? closeTechs() : showTechs())} {...tutorialTarget(TUTORIAL_TARGETS.techTable)}>
        <IconCpu size={21} aria-hidden="true" />
        <span className={styles.word}>Technologies</span>
        <Tip>Technologies of the whole table</Tip>
      </button>
      {onCards && (
        <button type="button" aria-label="Your cards" onClick={onCards}><IconCards size={21} stroke={1.7} aria-hidden="true" /><Tip>Your cards</Tip></button>
      )}
      <ScreenMenu />
    </div>
  );
}
