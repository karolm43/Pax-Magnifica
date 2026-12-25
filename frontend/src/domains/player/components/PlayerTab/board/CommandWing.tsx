import type { CSSProperties, ReactNode } from "react";
import { DebtTokens } from "@/domains/player/components/DebtTokens";
import { FragmentsPool } from "@/domains/player/components/FragmentsPool";
import { reinforcementTokens } from "@/domains/player/components/ReinforcementTokensGroup";
import { ResourceInfluenceCompact } from "@/domains/player/components/ResourceInfluenceTable";
import { usePlayerCardComputedData } from "@/domains/player/components/PlayerCardShared/usePlayerCardComputedData";
import { useSettingsStore } from "@/state/appStore";
import { PlanetTraitIcon } from "@/shared/ui/PlanetTraitIcon";
import type { PlanetTrait } from "@/entities/game/planetTraits";
import { CommandCounter } from "@/domains/map/components/CommandCounter";
import { useFactionTokenImage } from "@/hooks/useFactionTokenImage";
import { getColorAlias } from "@/entities/lookup/colors";
import type { PlayerData } from "@/entities/data/types";
import type { EmpireStats } from "../empireStats";
import {
  COMMAND_TOKEN,
  HEX,
  PILE_WIDTH,
  PLACE,
  SECTORS,
  SPOKES,
  TRADE_GOOD,
  VIEW,
  band,
  field,
  pileLayout,
  type PileToken,
  type Pt,
  type SectorId,
} from "./commandSheetGeometry";
import styles from "./CommandWing.module.css";

/*
 * Right piece of the player zone: the command sheet as printed - a hexagon split by a frame
 * into TACTIC (top), FLEET (upper right), STRATEGY (lower right), TRADE GOODS (bottom left) and
 * the reinforcements (upper left). Every pool is one field: its name on the band along the wide edge,
 * the live tokens next to it, the number in the narrow corner. Under the mat the supply shelves with
 * the same bands: what the player can spend right now, planets, relic fragments, debts and the
 * faction's own tokens that are not on the board.
 */

const COMMAND_TOKEN_SUPPLY = 16;

const points = (pts: Pt[]) => pts.map((p) => p.map((n) => n.toFixed(2)).join(",")).join(" ");

const HUB: Pt[] = HEX.map(([x, y]) => [x * 0.15, y * 0.15] as Pt);

/** Centres a piece of a pool on a point of the mat. */
function at([x, y]: Pt): CSSProperties {
  return {
    left: `${((x - VIEW.x) / VIEW.w) * 100}%`,
    top: `${((y - VIEW.y) / VIEW.h) * 100}%`,
  };
}

/** The mat's printed shapes and the grey frame laid over it. */
function MatShapes({ warn }: { warn: boolean }) {
  return (
    <svg
      className={styles.svg}
      viewBox={`${VIEW.x} ${VIEW.y} ${VIEW.w} ${VIEW.h}`}
      aria-hidden="true"
    >
      {(Object.keys(SECTORS) as SectorId[]).map((id) => (
        <g key={id} className={styles.sector} data-sector={id} data-warn={(id === "fleet" && warn) || undefined}>
          <polygon className={styles.field} points={points(field(id))} />
          <polygon className={styles.band} points={points(band(id))} />
        </g>
      ))}
      <g className={styles.frame}>
        <polygon points={points(HEX)} />
        {SPOKES.map(([x, y]) => (
          <line key={`${x},${y}`} x1={0} y1={0} x2={x} y2={y} />
        ))}
      </g>
      <polygon className={styles.hub} points={points(HUB)} />
    </svg>
  );
}

/**
 * One overlapping row of tokens bounded by the pool's sector (`PILE_WIDTH`): the step tightens as
 * the count grows; what still does not fit is a "+n" badge on the last token, inside the row.
 */
function PileRow({
  sector,
  count,
  token,
  noun,
  faded,
  render,
}: {
  sector: SectorId;
  count: number;
  token: PileToken;
  /** What the pile holds, e.g. "your fleet tokens" - the "+n" counts only these. */
  noun: string;
  faded?: boolean;
  render: (i: number) => ReactNode;
}) {
  const { shown, step, more } = pileLayout(count, PILE_WIDTH[sector], token);
  const style = {
    ...at(PLACE[sector].pile),
    "--pile-w": `${PILE_WIDTH[sector]}cqi`,
    "--token-w": `${token.width}cqi`,
    "--step": `${step}cqi`,
  } as CSSProperties;
  // The pool's number may count more than the pile (fleet + Edict), so a cut pile names what
  // its "+n" counts; a whole pile only repeats the pool's own name and stays hidden.
  const moreText = `+${more} more of ${noun} (${shown} of ${count} drawn)`;
  const a11y = more > 0 ? { role: "img", "aria-label": moreText } : { "aria-hidden": true };
  return (
    <span className={styles.pile} style={style} data-faded={faded || undefined} {...a11y}>
      {Array.from({ length: shown }, (_, i) => render(i))}
      {more > 0 && (
        <span className={styles.more} title={moreText}>
          +{more}
        </span>
      )}
    </span>
  );
}

/**
 * Command tokens lying in the pool - the same token the map draws (`CommandCounter`: colour
 * triangle + faction emblem; fleet side up in the fleet pool).
 */
function Pile({
  sector,
  count,
  colorAlias,
  faction,
  type = "command",
  faded,
}: {
  sector: SectorId;
  count: number;
  colorAlias: string;
  faction?: string;
  type?: "command" | "fleet";
  faded?: boolean;
}) {
  const noun =
    type === "fleet"
      ? "your fleet tokens"
      : sector === "reinf"
        ? "your command tokens in reinforcements"
        : "your command tokens";
  return (
    <PileRow
      sector={sector}
      count={count}
      token={COMMAND_TOKEN}
      noun={noun}
      faded={faded}
      render={(i) => (
        <CommandCounter
          key={i}
          fluid
          className={styles.token}
          colorAlias={colorAlias}
          faction={faction}
          type={type}
        />
      )}
    />
  );
}

/** A pile of trade goods (no faction mark). */
function TgPile({ count }: { count: number }) {
  return (
    <PileRow
      sector="tg"
      count={count}
      token={TRADE_GOOD}
      noun="your trade goods"
      render={(i) => <img key={i} className={styles.tgToken} src="/tg.png" alt="" />}
    />
  );
}

function Pool({
  id,
  label,
  note,
  value,
  title,
  warn,
  children,
}: {
  id: SectorId;
  label: string;
  /** Said beside the name, on the same band. */
  note?: ReactNode;
  value: ReactNode;
  title: string;
  warn?: boolean;
  children?: ReactNode;
}) {
  return (
    <div className={styles.pool} data-kind={id} data-warn={warn || undefined} role="group" aria-label={title} title={title}>
      <span className={styles.label} style={at(PLACE[id].label)}>
        {label}
        {note}
      </span>
      <b className={styles.value} style={at(PLACE[id].value)}>{value}</b>
      {children}
    </div>
  );
}

const TRAITS: PlanetTrait[] = ["cultural", "hazardous", "industrial"];

/** One shelf of the supply tray: the name (and what is said beside it) on a band, like the pools of the mat. */
function Shelf({ label, note, children }: { label: string; note?: ReactNode; children: ReactNode }) {
  return (
    <div className={styles.shelf} role="group" aria-label={label}>
      <span className={styles.shelfHead}>
        {label}
        {note && <small>{note}</small>}
      </span>
      <div className={styles.shelfBody}>{children}</div>
    </div>
  );
}

export function CommandWing({ player, empire }: { player: PlayerData; empire?: EmpireStats }) {
  const settings = useSettingsStore((s) => s.settings);
  const { planetEconomics } = usePlayerCardComputedData(player);
  // Most non-fighter ships in one system; null while the board is unknown.
  const largestFleet = empire ? empire.largestFleet : null;
  const factionToken = useFactionTokenImage(player.faction);
  const colorAlias = getColorAlias(player.color);
  const faction = player.faction || undefined;
  const edict = player.mahactEdict?.length ?? 0;
  const fleet = player.fleetCC + edict;
  const fleetFull = largestFleet !== null && fleet > 0 && largestFleet >= fleet;
  const tg = player.tg ?? 0;
  const debts = player.debtTokens ?? {};
  const hasDebts = Object.values(debts).some(
    (d) => (d.tg ?? 0) + (d.commodities ?? 0) > 0,
  );
  const reinf = player.ccReinf;

  return (
    <section className={styles.wing} aria-label="Command sheet">
      <div className={styles.mat}>
        <div className={styles.matBg} aria-hidden="true" />
        <MatShapes warn={fleetFull} />
        {player.faction && (
          <img className={styles.hubMark} src={factionToken} alt="" aria-hidden="true" />
        )}

        <Pool
          id="tactic"
          label="Tactic"
          value={player.tacticalCC}
          title={`Tactic pool: ${player.tacticalCC} command tokens`}
        >
          <Pile sector="tactic" count={player.tacticalCC} colorAlias={colorAlias} faction={faction} />
        </Pool>

        <Pool
          id="fleet"
          label="Fleet"
          value={`${fleet}${edict > 0 ? "*" : ""}`}
          title={`Fleet pool: ${fleet} command tokens${edict > 0 ? ` (${edict} from Edict)` : ""}`}
          warn={fleetFull}
          note={
            largestFleet !== null && (
              <small
                className={styles.fleetUse}
                title={
                  fleetFull
                    ? "Fleet pool full: the largest fleet (non-fighter ships in one system) equals the fleet pool tokens"
                    : "Largest fleet (non-fighter ships in one system) vs. fleet pool tokens"
                }
              >
                {fleetFull ? `Full ${largestFleet}/${fleet}` : `Largest ${largestFleet}/${fleet}`}
              </small>
            )
          }
        >
          <Pile sector="fleet" count={player.fleetCC} colorAlias={colorAlias} faction={faction} type="fleet" />
        </Pool>

        <Pool
          id="strategy"
          label="Strategy"
          value={player.strategicCC}
          title={`Strategy pool: ${player.strategicCC} command tokens`}
        >
          <Pile sector="strategy" count={player.strategicCC} colorAlias={colorAlias} faction={faction} />
        </Pool>

        <Pool id="tg" label="Trade goods" value={tg} title={`Trade goods: ${tg}`}>
          <TgPile count={tg} />
        </Pool>

        {reinf !== undefined && (
          <Pool
            id="reinf"
            label="Reinforcements"
            value={reinf}
            title={`Reinforcements: ${reinf} of ${COMMAND_TOKEN_SUPPLY} command tokens`}
          >
            <Pile sector="reinf" count={reinf} colorAlias={colorAlias} faction={faction} faded />
          </Pool>
        )}
      </div>

      <div className={styles.supply}>
        <Shelf label="Ready to spend">
          <ResourceInfluenceCompact
            planetEconomics={planetEconomics}
            showTotalSpend={settings.showPlayerAreaTotalSpend}
          />
        </Shelf>
        {empire && (
          <Shelf label="Planets" note={`${empire.planets.ready}/${empire.planets.total} ready`}>
            <span className={styles.traits}>
              {TRAITS.map((t) => (
                <span key={t} title={`${empire.traits[t]} ${t} planets`}>
                  <PlanetTraitIcon trait={t} size={20} />
                  <b data-zero={empire.traits[t] === 0 || undefined}>{empire.traits[t]}</b>
                </span>
              ))}
              {empire.planets.legendary > 0 && (
                <span title={`${empire.planets.legendary} legendary planets`}>
                  <b>Legendary {empire.planets.legendary}</b>
                </span>
              )}
            </span>
          </Shelf>
        )}
        <Shelf label="Relic fragments">
          <FragmentsPool fragments={player.fragments ?? []} reserveSpace />
        </Shelf>
        {hasDebts && (
          <Shelf label="Debts">
            <DebtTokens debts={debts} compact />
          </Shelf>
        )}
        {settings.showPlayerAreaReinforcements &&
          reinforcementTokens(player).map(({ name, tokens }) => (
            <Shelf key={name} label={name} note={`${tokens.length} not on the board`}>
              <span className={styles.own}>
                {tokens.map(({ key, src, alt }) => (
                  <img key={key} src={src} alt={alt} />
                ))}
              </span>
            </Shelf>
          ))}
      </div>
    </section>
  );
}
