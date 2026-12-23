import type { ReactNode } from "react";
import { IconCards } from "@tabler/icons-react";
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
 * command tokens in the middle, whose axis is also the board's. `low` = over a full view, where the
 * tokens stay inside the bar instead of hanging over the page.
 */
export function TopBar({ low = false, onCards }: { low?: boolean; onCards?: () => void }) {
  const desk = useDeskPlayer();
  const onMap = useMainTabStore((s) => s.current === "map");
  return (
    <>
    <header className={styles.bar} data-low={low || undefined} data-chrome>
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

/** `best`: what the ready planets give when each pays its better value; shown when it says something new. */
function Stat({ icon, value, max, best, tip }: { icon: ReactNode; value: number; max?: number; best?: number; tip: string }) {
  return (
    <span className={styles.stat} tabIndex={0} role="img" aria-label={tip}>
      {best !== undefined && best !== value && <small><span>best </span>{best}</small>}
      <b>{value}{max !== undefined && <i>/{max}</i>}</b>
      {icon}
      <Tip>{tip}</Tip>
    </span>
  );
}

function Stores({ desk }: { desk: PlayerData }) {
  const { total, optimal, flex, flexSpendOnly } = usePlanetEconomics(desk);
  const { fragments, tg, commodities, commoditiesTotal } = getPlayerCardLayoutFields(desk);
  const n = Math.floor;
  // A flex-only economy (every planet pays for either) has one number for both.
  const res = flexSpendOnly ? [flex.currentFlex, flex.totalFlex] : [total.currentResources, total.totalResources];
  const inf = flexSpendOnly ? [flex.currentFlex, flex.totalFlex] : [total.currentInfluence, total.totalInfluence];
  const best = (now: number, all: number) =>
    flexSpendOnly ? "" : `; ${n(now)} of ${n(all)} when each planet pays its better value`;
  const either = !flexSpendOnly && n(flex.totalFlex) > 0 ? `, plus ${n(flex.currentFlex)} of either kind` : "";
  return (
    <>
      {fragments.length > 0 && <span className={styles.fragments}><FragmentsPool fragments={fragments} /></span>}
      <div className={styles.stats} role="group" aria-label="Your stores" {...tutorialTarget(TUTORIAL_TARGETS.economy)}>
        <Stat icon={<img src="/pa_resources.png" alt="" />} value={n(res[0])} max={n(res[1])} best={flexSpendOnly ? undefined : n(optimal.currentResources)}
          tip={`Resources: ${n(res[0])} ready of ${n(res[1])}${best(optimal.currentResources, optimal.totalResources)}${either}`} />
        <Stat icon={<img src="/tg.png" alt="" />} value={tg ?? 0} tip={`Trade goods: ${tg ?? 0}`} />
        <Stat icon={<InfluenceIcon size={24} />} value={n(inf[0])} max={n(inf[1])} best={flexSpendOnly ? undefined : n(optimal.currentInfluence)}
          tip={`Influence: ${n(inf[0])} ready of ${n(inf[1])}${best(optimal.currentInfluence, optimal.totalInfluence)}${either}`} />
        <Stat icon={<img src="/comms.png" alt="" />} value={commodities ?? 0} max={commoditiesTotal ?? 0}
          tip={`Commodities: ${commodities ?? 0} of ${commoditiesTotal ?? 0}`} />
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
  return (
    <div className={styles.nav}>
      <nav className={styles.pages} aria-label="Game pages" {...tutorialTarget(TUTORIAL_TARGETS.mainTabs)}>
        {MAIN_TAB_CONFIGS.map(({ value, label, Icon }) => (
          <button key={value} type="button" aria-label={label} aria-current={current === value ? "page" : undefined} onClick={() => open(value)}>
            <Icon size={21} />
            <span className={styles.word}>{label}</span>
            <Tip>{label}</Tip>
          </button>
        ))}
      </nav>
      {onCards && (
        <button type="button" aria-label="Your cards" onClick={onCards}><IconCards size={21} stroke={1.7} aria-hidden="true" /><Tip>Your cards</Tip></button>
      )}
      <ScreenMenu />
    </div>
  );
}
