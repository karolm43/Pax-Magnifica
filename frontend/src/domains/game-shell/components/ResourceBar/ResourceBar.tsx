/*
 * Pasek zasobów „jak w strategiach" — odczyt MOICH zasobów w pasku zakładek:
 * planety (suma i optymalnie, jak ledger w strefie gracza), trade goods, commodities, żetony
 * dowodzenia, statki na planszy według typu i fragmenty. Ikony to te same assety, co w strefie
 * gracza (`/pa_resources.png`, `InfluenceIcon`, `/tg.png`, `/comms.png`, `Unit`). Wszystkie
 * odczyty mają jeden wygląd (kolor niosą ikony). Gracz = biurko (`useDeskPlayer`).
 */
import { useRef, type CSSProperties, type ReactNode } from "react";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import { getPlayerCardLayoutFields } from "@/domains/player/components/PlayerCardShared/getPlayerCardLayoutFields";
import { usePlanetEconomics } from "@/domains/player/hooks/usePlanetEconomics";
import { FragmentsPool } from "@/domains/player/components/FragmentsPool";
import { EconomyGlyph } from "@/domains/player/components/ResourceInfluenceTable";
import { lookupUnit } from "@/entities/lookup/units";
import { getColorAlias } from "@/entities/lookup/colors";
import type { PlayerData } from "@/entities/data/types";
import InfluenceIcon from "@/shared/ui/InfluenceIcon";
import { Unit } from "@/shared/ui/Unit";
import { HelpPopover } from "@/domains/tutorial/HelpPopover";
import { tutorialTarget, type TutorialTargetId } from "@/domains/tutorial/targets";
import { useViewerSeat } from "@/hooks/useViewerSeat";
import { useTokenDrag } from "@/domains/map/components/hooks/useTokenDrag";
import { UnitDragGhost } from "@/domains/map/components/UnitDragGhost";
import { useFitStrip } from "./fitStrip";
import styles from "./ResourceBar.module.css";

/** Statki w kolejności jak w strefie gracza (`PlayerCardUnitsArea`). */
const SHIP_ORDER = ["ws", "fs", "dn", "cv", "ca", "dd", "ff"];

const floor = (n: number | null | undefined) => Math.floor(n ?? 0);

function Value({ value, total }: { value: number; total?: number }) {
  return (
    <>
      <b data-zero={value === 0 || undefined}>{value}</b>
      {total !== undefined && <i>/{total}</i>}
    </>
  );
}

/** Grupa odczytów z małym podpisem (TOTAL / OPTIMAL / SHIPS). */
function Group({
  label,
  title,
  group,
  target,
  children,
}: {
  label?: string;
  title: string;
  /** Klucz do ukrywania grupy na wąskich ekranach (CSS `data-group`). */
  group?: "total" | "optimal" | "ships";
  /** Tutorial target id of this group (tour spotlight, "Show me"). */
  target?: TutorialTargetId;
  children: ReactNode;
}) {
  return (
    <span
      className={styles.group}
      title={title}
      data-group={group}
      {...(target ? tutorialTarget(target) : {})}
    >
      {label && <small>{label}</small>}
      {children}
    </span>
  );
}

function Pair({ icon, value, total }: { icon: ReactNode; value: number; total?: number }) {
  return (
    <span className={styles.pair}>
      <span className={styles.icon}>{icon}</span>
      <Value value={value} total={total} />
    </span>
  );
}

/** The viewer's tactic count gives a token to the hand, like the pile in their field on the map. */
function TacticTokens({ player }: { player: PlayerData }) {
  const { dragRef, ghost, enabled } = useTokenDrag(player);
  return (
    <span
      ref={dragRef}
      className={styles.tactic}
      role="group"
      aria-label={`Tactic tokens: ${player.tacticalCC}`}
      data-draggable={enabled || undefined}
      title={enabled ? "Drag onto a system to activate it" : undefined}
    >
      <b>{player.tacticalCC - (ghost ? 1 : 0)}</b>
      <em>T</em>
      <UnitDragGhost
        ghost={ghost}
        faction={player.faction}
        colorAlias={getColorAlias(player.color)}
      />
    </span>
  );
}

const RES = <img src="/pa_resources.png" alt="" />;
const INF = <InfluenceIcon size={18} />;

function Ships({ player }: { player: PlayerData }) {
  const colorAlias = getColorAlias(player.color);
  const ships = SHIP_ORDER.flatMap((asyncId) => {
    const count = player.unitCounts?.[asyncId]?.deployedCount ?? 0;
    const unit = lookupUnit(asyncId, player.faction, player);
    return count > 0 && unit ? [{ asyncId, count, name: unit.name }] : [];
  });
  if (ships.length === 0) return null;
  return (
    <Group
      label="Ships"
      group="ships"
      title={`Ships on the board: ${ships.map((s) => `${s.count} ${s.name}`).join(", ")}`}
    >
      {ships.map((s) => (
        <span key={s.asyncId} className={styles.pair}>
          <span className={styles.ship} style={{ "--unit-fit": "22px" } as CSSProperties}>
            <Unit
              unitType={s.asyncId}
              colorAlias={colorAlias}
              faction={player.faction}
              scaleSprite
              showFactionTokens={false}
            />
          </span>
          <b>{s.count}</b>
        </span>
      ))}
    </Group>
  );
}

/** Pasek zasobów dowolnego gracza (panel dowódcy pokazuje też innych graczy). */
export function ResourceBarFor({
  desk,
  label = "Your stores",
  strip = false,
}: {
  desk: PlayerData;
  label?: string;
  /** Wersja w pasku zakładek: gdy brakuje miejsca, ukrywa mniej ważne grupy (fitStrip.ts). */
  strip?: boolean;
}) {
  const player = getPlayerCardLayoutFields(desk);
  const { total, optimal, flex, flexSpendOnly } = usePlanetEconomics(desk);
  const tg = player.tg ?? 0;
  const comms = player.commodities ?? 0;
  const commsMax = player.commoditiesTotal ?? 0;
  const fleet = player.fleetCC + (desk.mahactEdict?.length ?? 0);
  const showFlex = floor(flex.totalFlex) > 0;
  const viewer = useViewerSeat();
  const ownStrip = strip && viewer?.faction === desk.faction;
  const slot = useRef<HTMLDivElement>(null);
  const bar = useRef<HTMLDivElement>(null);
  useFitStrip(slot, bar, strip);

  const stores = (
    <div
      ref={bar}
      className={styles.bar}
      role="group"
      aria-label={label}
      data-strip={strip || undefined}
      {...(strip ? tutorialTarget("economy") : {})}
    >
      {!flexSpendOnly && (
        <Group
          label="Total"
          group="total"
          title={`Planets, ready of all - resources ${floor(total.currentResources)}/${floor(total.totalResources)}, influence ${floor(total.currentInfluence)}/${floor(total.totalInfluence)}`}
        >
          <Pair icon={RES} value={floor(total.currentResources)} total={floor(total.totalResources)} />
          <Pair icon={INF} value={floor(total.currentInfluence)} total={floor(total.totalInfluence)} />
        </Group>
      )}
      <Group
        label="Optimal"
        // Flex-only economies have no "Total": this group is then the one that must stay longest.
        group={flexSpendOnly ? "total" : "optimal"}
        title="Optimal spend: each planet counted for its better value (ready of all)"
      >
        {!flexSpendOnly && (
          <>
            <Pair icon={RES} value={floor(optimal.currentResources)} total={floor(optimal.totalResources)} />
            <Pair icon={INF} value={floor(optimal.currentInfluence)} total={floor(optimal.totalInfluence)} />
          </>
        )}
        {(showFlex || flexSpendOnly) && (
          <span className={styles.pair}>
            <span className={styles.icon} title="Flex (resources or influence)">
              <EconomyGlyph kind="flex" />
            </span>
            <Value value={floor(flex.currentFlex)} total={floor(flex.totalFlex)} />
          </span>
        )}
      </Group>
      <Group title={`Trade goods: ${tg} · commodities: ${comms} of ${commsMax}`}>
        <Pair icon={<img src="/tg.png" alt="" />} value={tg} />
        <Pair icon={<img src="/comms.png" alt="" />} value={comms} total={commsMax} />
        {strip && <HelpPopover help="tradeGoods" className={styles.help} />}
      </Group>
      <Group
        label="CC"
        target={strip ? "command-pools" : undefined}
        title={`Command tokens: ${player.tacticalCC} tactic · ${fleet} fleet · ${player.strategicCC} strategy`}
      >
        <span className={styles.cc}>
          {ownStrip ? (
            <TacticTokens player={desk} />
          ) : (
            <>
              <b>{player.tacticalCC}</b>
              <em>T</em>
            </>
          )}
          <b>{fleet}</b>
          <em>F</em>
          <b>{player.strategicCC}</b>
          <em>S</em>
        </span>
        {strip && <HelpPopover help="commandPools" className={styles.help} />}
      </Group>
      <Ships player={desk} />
      {player.fragments.length > 0 && (
        <span className={styles.fragments}>
          <FragmentsPool fragments={player.fragments} />
        </span>
      )}
    </div>
  );
  if (!strip) return stores;
  // The slot takes the free room of the tab bar; the strip inside is as wide as its content.
  return (
    <div ref={slot} className={styles.slot}>
      {stores}
    </div>
  );
}

export function ResourceBar() {
  const desk = useDeskPlayer();
  return desk ? <ResourceBarFor desk={desk} strip /> : null;
}
