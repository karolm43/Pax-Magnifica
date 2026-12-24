import { AutoButton } from "@/shared/ui/AutoButton/AutoButton";
import { useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { focusFirstFocusable } from "@/shared/ui/PillTray";
import { createPortal } from "react-dom";
import {
  IconArrowLeft,
  IconBolt,
  IconCpu,
  IconEye,
  IconMinus,
  IconPlus,
  IconSparkles,
  IconX,
} from "@tabler/icons-react";
import { useBlockingSceneOpen } from "@/hooks/useBlockingScene";
import { KEEPS_HAND } from "@/hooks/useDecisionZone";
import { getTechData } from "@/entities/lookup/tech";
import {
  MoreBelowAnchor,
  MoreBelowCue,
  SceneShell,
  Tooltip,
  buttonClass,
  useMoreBelow,
} from "@/ds";
import { tutorialTarget } from "@/domains/tutorial/targets";
import { ComponentCard } from "@/domains/cards/components/ComponentInfo/ComponentInfo";
import { TechCard } from "@/domains/cards/components/TechCard/TechCard";
import { PlanetCard } from "@/domains/player/components/PlanetCard";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { ActiveTechs } from "@/shared/ui/ActiveTechs/ActiveTechs";
import { Unit } from "@/shared/ui/Unit";
import { getColorAlias } from "@/entities/lookup/colors";
import { units as unitData } from "@/entities/data/units";
import { CommoditiesSwitch } from "@/domains/offers/CommoditiesSwitch";
import { PaymentPicker, paymentTotal } from "@/domains/strategy/PromptParts";
import {
  AIDA_SKIP,
  COLOR_HUE,
  COLOR_ICON,
  COLUMNS,
  autoPay,
  compoundChoices,
  autoSkips,
  layoutColumns,
  paidSkipValue,
  otherTechs,
  remainingAfter,
  specialtyChoices,
  tier,
  totalMissing,
  unitUpgrades,
  type BreakthroughInfo,
  type ResearchOptions,
  type TechColor,
  type TechRow,
} from "./techModel";
import { anyColourEffects, tallySymbols, type SymbolTally } from "./symbolTally";
import styles from "./TechnologyOverlay.module.css";

/*
 * TECHNOLOGY RESEARCH (RULES.md 49): a scene of the battle / invasion / production family (T-0878).
 * [heading: title, cost of this research, already researched, player, "Show board"]
 * [tree: 4 colour columns by number of prerequisites, unit upgrades, breakthrough]
 * [rail beside the hand: the picked technology, prerequisites, skips, payment, Research].
 * The engine validates everything (`plan_research`); the UI only hints and pre-fills.
 */

/** The painted backdrop; a file in `assets/extra/`, replaceable by the user. */
const TECHNOLOGY_BG = "/static/extra/tech1.jpeg";

export type TechnologyOverlayProps = {
  options: ResearchOptions;
  title: string;
  subtitle: string;
  playerName: string;
  faction?: string | null;
  busy: boolean;
  /** Etykieta przycisku rezygnacji (np. „Don't research"); brak = brak przycisku. */
  declineLabel?: string;
  onDecline?: () => void;
  onBack?: () => void;
  onResearch: (payload: ResearchPayload) => void;
  /**
   * Stage of a multi-pick in the SAME window (first / second research, picked count): when it
   * changes, the selection and payment reset while the window stays open (no close-and-reopen).
   */
  stage?: string;
};

export type ResearchPayload = {
  tech: string;
  skips: string[];
  planets: string[];
  trade_goods: number;
  commodities_as_trade_goods?: boolean;
  /** Specialist Compounds: planeta ze specjalnością płaci zamiast zasobów. */
  compound_planet?: string;
  /** Aello: players whose -1 resource discount is used. */
  discounts?: string[];
};

const STATUS_LABEL: Record<TechRow["status"], string> = {
  owned: "Owned",
  exhausted: "Owned · exhausted",
  available: "Can research",
  skippable: "Needs a specialty",
  locked: "Locked",
};

/**
 * The word a tile shows: the state, or in gain mode the fleet-token price. A locked tile
 * with nothing missing says "Locked", never "Missing 0" (an offer can lock a tile that has
 * no missing prerequisite, `research_offer`). The accessible name repeats this word, except
 * the fleet price, which it spells out ("remove 2 fleet tokens", never "-2 fleet").
 */
function tileStateText(row: TechRow, gain: boolean): string {
  const owned = row.status === "owned" || row.status === "exhausted";
  if (!owned && row.tokenCost != null)
    return row.tokenCost > 0 ? `-${row.tokenCost} fleet` : "free";
  const n = totalMissing(row.missing);
  switch (row.status) {
    case "owned":
      return "Owned";
    case "exhausted":
      return "Exhausted";
    case "available":
      return gain ? "Can gain" : "Can research";
    case "skippable":
      return `Skip ${n}`;
    case "locked":
      return n > 0 ? `Missing ${n}` : "Locked";
  }
}

function statusWords(status: TechRow["status"], gain: boolean): string {
  return status === "available" && gain ? "Can gain" : STATUS_LABEL[status];
}

const COLOR_NAME: Record<TechColor, string> = {
  PROPULSION: "propulsion",
  BIOTIC: "biotic",
  CYBERNETIC: "cybernetic",
  WARFARE: "warfare",
};

function Pips({ colors, size }: { colors: TechColor[]; size: number }) {
  return (
    <span className={styles.pips}>
      {colors.map((c, i) => (
        <img
          key={`${c}-${i}`}
          src={COLOR_ICON[c]}
          alt={COLOR_NAME[c]}
          width={size}
          height={size}
        />
      ))}
    </span>
  );
}

function TechTile({
  row,
  selected,
  onPath,
  gain,
  onSelect,
}: {
  row: TechRow;
  selected: boolean;
  onPath: boolean;
  gain: boolean;
  onSelect: () => void;
}) {
  const hue = row.color ? COLOR_HUE[row.color] : "170 178 196";
  const owned = row.status === "owned" || row.status === "exhausted";
  const stateWords = tileStateText(row, gain);
  const ariaWords =
    !owned && row.tokenCost != null && row.tokenCost > 0
      ? `remove ${row.tokenCost} fleet token${row.tokenCost === 1 ? "" : "s"}`
      : stateWords;
  return (
    // Najechanie pokazuje tę samą kartę technologii co w panelach graczy (TechCard).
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
        style={{ "--tc": hue } as CSSProperties}
        data-status={row.status}
        data-selected={selected || undefined}
        data-path={onPath || undefined}
        onClick={onSelect}
        aria-label={`${row.name} - ${ariaWords}`}
      >
        <span className={styles.tileTop}>
          {row.faction ? (
            <span className={styles.tileFaction}>
              <CircularFactionIcon faction={row.faction} size={18} />
            </span>
          ) : null}
          <span className={styles.tileName}>{row.name}</span>
        </span>
        <span className={styles.tileBottom}>
          {row.prerequisites.length > 0 ? <Pips colors={row.prerequisites} size={15} /> : null}
          {/* The state in words: never told by colour or outline alone. */}
          {!owned && row.tokenCost != null ? (
            <span
              className={styles.tileState}
              data-kind="tokens"
              title={`Remove ${row.tokenCost} fleet token(s)`}
            >
              {stateWords}
            </span>
          ) : (
            <span className={styles.tileState}>{stateWords}</span>
          )}
        </span>
      </button>
    </Tooltip>
  );
}

export function TechnologyOverlay(props: TechnologyOverlayProps) {
  const { options, busy } = props;
  // A blocking scene owns the screen (T-0521, T-0490 residual): this overlay and its
  // "Open technology research" pill portal to `document.body`, outside any `hidden`
  // wrapper a scene-hiding parent could offer, so they paint under an exploration /
  // relic / key-moment scene unless they wait themselves. While a scene is up they stay
  // MOUNTED under a `hidden` wrapper (the StrategyPrimaryStepModal pattern): returning
  // `null` would unmount the portal and lose the focused tile's DOM node (T-0515 focus
  // restore needs it connected) and the `.panelScroll` scroll positions. The wrapper -
  // not `.overlay` itself, whose `display:flex` would override `hidden` - carries it.
  const sceneBlocked = useBlockingSceneOpen();
  const gain = options.gain;
  const [hidden, setHidden] = useState(false);
  const pill = useRef<HTMLButtonElement>(null);
  const overlayRoot = useRef<HTMLDivElement>(null);
  // Show board steps aside to the pill: keyboard focus lands on it (as in production, T-0877) -
  // also when the pill only becomes visible once a blocking scene clears.
  useEffect(() => {
    if (hidden && !sceneBlocked) pill.current?.focus();
  }, [hidden, sceneBlocked]);
  // Reopening from the pill puts focus back in the scene (this shell is no Dialog: nothing
  // restores it for us) - only on a real hide -> show, never on the first mount.
  const wasHidden = useRef(false);
  const reopenFocus = useRef(false);
  useEffect(() => {
    if (wasHidden.current && !hidden) reopenFocus.current = true;
    wasHidden.current = hidden;
    if (reopenFocus.current && !sceneBlocked && overlayRoot.current) {
      reopenFocus.current = false;
      if (!focusFirstFocusable(overlayRoot.current)) overlayRoot.current.focus();
    }
  }, [hidden, sceneBlocked]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [skips, setSkips] = useState<string[]>([]);
  const [payment, setPayment] = useState<{
    planets: string[];
    tradeGoods: number;
  } | null>(null);
  const [compound, setCompound] = useState<string | null>(null);
  // Xander (RULES.md 62.25): for the research cost only, never preselected.
  const [useCommodities, setUseCommodities] = useState(false);
  const lendable = options.commodities ?? 0;
  const tgForCost = options.tradeGoods + (useCommodities ? lendable : 0);
  // Aello: toggled by the researcher only - never by "Auto" (RULES.md 62.26).
  const [discounts, setDiscounts] = useState<string[]>([]);
  // Inheritance Systems: karta + jej OSOBNA zapłata (null = „Auto”).
  const [paidCard, setPaidCard] = useState<string | null>(null);
  const [paidPayment, setPaidPayment] = useState<{
    planets: string[];
    tradeGoods: number;
  } | null>(null);
  // A new stage in the same window: start from a clean selection (React "reset on prop change").
  const [stage, setStage] = useState(props.stage);
  if (stage !== props.stage) {
    setStage(props.stage);
    setSelectedId(null);
    setSkips([]);
    setPayment(null);
    setCompound(null);
    setUseCommodities(false);
    setDiscounts([]);
    setPaidCard(null);
    setPaidPayment(null);
  }

  const grid = useMemo(() => layoutColumns(options.tree), [options.tree]);
  const upgrades = useMemo(() => unitUpgrades(options.tree), [options.tree]);
  const others = useMemo(() => otherTechs(options.tree), [options.tree]);
  const selected = options.tree.find((r) => r.id === selectedId) ?? null;
  const researchable =
    selected != null &&
    (selected.status === "available" || selected.status === "skippable");

  const select = (row: TechRow) => {
    setSelectedId(row.id);
    const auto = autoSkips(row, options);
    const nextSkips = row.status === "skippable" ? auto.skips : [];
    setSkips(nextSkips);
    setPayment(null); // płatność liczona automatycznie, dopóki gracz nie zmieni ręcznie
    setCompound(null);
    setUseCommodities(false);
    setDiscounts([]);
    setPaidCard(null);
    setPaidPayment(null);
  };

  // Inheritance Systems: osobna zapłata z planet spoza skipów (i spoza ręcznej płatności kosztu).
  const paidSkip = options.paidSkips.find((p) => p.card === paidCard) ?? null;
  const paidValues = Object.fromEntries(
    Object.entries(options.planets).filter(
      ([id]) => !skips.includes(id) && !(payment?.planets ?? []).includes(id),
    ),
  );
  const paidTgMax = Math.max(0, options.tradeGoods - (payment?.tradeGoods ?? 0));
  const paidPay = paidSkip
    ? (paidPayment ??
      autoPay(paidValues, [], paidTgMax, paidSkip.cost, options.tradeGoodValue))
    : { planets: [], tradeGoods: 0 };
  const paidShort = paidSkip
    ? Math.max(0, paidSkip.cost - paymentTotal(paidValues, paidPay, options.tradeGoodValue))
    : 0;
  const allSkips = paidSkip
    ? [...skips, paidSkipValue(paidSkip.card, paidPay.planets, paidPay.tradeGoods)]
    : skips;

  const used = discounts.filter((d) => options.costDiscounts.some((h) => h.player === d));
  const cost = Math.max(0, options.cost - used.length);
  const left = selected ? remainingAfter(selected, allSkips, options) : {};
  const stillMissing = selected ? totalMissing(left) : 0;
  const pay =
    payment ??
    autoPay(
      options.planets,
      [...skips, ...paidPay.planets],
      tgForCost - paidPay.tradeGoods,
      cost,
      options.tradeGoodValue,
    );
  const paid =
    pay.planets.reduce((s, id) => s + (options.planets[id] ?? 0), 0) +
    pay.tradeGoods * options.tradeGoodValue;
  const compoundOptions = compoundChoices(selected, options, skips);
  const compoundUsed = compound != null && compoundOptions.includes(compound);
  const short = compoundUsed ? 0 : Math.max(0, cost - paid);
  // Focused Research: „Spend 4 trade goods” - płaci się tylko TG (bez planet).
  const costUnit = options.tradeGoodsOnly ? "trade goods" : "resources";
  const canResearch =
    researchable && stillMissing === 0 && short === 0 && paidShort === 0 && !busy;

  const togglePlanetSkip = (planet: string) =>
    setSkips((cur) =>
      cur.includes(planet) ? cur.filter((p) => p !== planet) : [...cur, planet],
    );
  const togglePay = (planet: string) => {
    const base = pay;
    setPayment({
      ...base,
      planets: base.planets.includes(planet)
        ? base.planets.filter((p) => p !== planet)
        : [...base.planets, planet],
    });
  };
  const stepTg = (delta: number) =>
    setPayment({
      ...pay,
      tradeGoods: Math.max(
        0,
        Math.min(tgForCost, pay.tradeGoods + delta),
      ),
    });

  // Ścieżka: posiadane technologie, które spełniają prerekwizyty wybranej.
  const pathColors = new Set(selected?.prerequisites ?? []);
  const onPath = (row: TechRow) =>
    selected != null &&
    row.id !== selected.id &&
    (row.status === "owned" || row.status === "exhausted") &&
    row.color != null &&
    pathColors.has(row.color);

  const tallies = Object.fromEntries(
    COLUMNS.map((c) => [c.color, tallySymbols(options, c.color)]),
  ) as Record<TechColor, SymbolTally>;
  // A bare "gain" pick (TechPickField) carries no symbols at all: no totals instead of false zeros.
  const showSymbols = !gain || Object.keys(options.symbolSources).length > 0;
  const synergyPair = options.breakthrough?.synergy ?? [];
  const headNotes =
    synergyPair.length > 1 || COLUMNS.some((c) => tallies[c.color].exhausted.length > 0);
  const specialtyPlanets = Object.keys(options.specialties);
  const payPlanets = Object.keys(options.planets)
    .filter((id) => !skips.includes(id) && !paidPay.planets.includes(id))
    .sort(
      (a, b) =>
        (options.planets[b] ?? 0) - (options.planets[a] ?? 0) ||
        a.localeCompare(b),
    );

  if (hidden) {
    return createPortal(
      <div hidden={sceneBlocked || undefined}>
        <button
          ref={pill}
          type="button"
          className={buttonClass("primary", "lg", styles.returnPill)}
          onClick={() => setHidden(false)}
        >
          <IconCpu size={16} aria-hidden="true" />
          Open technology research
        </button>
      </div>,
      document.body,
    );
  }

  const selectedText = selected ? getTechData(selected.id)?.text : undefined;

  // Keep the research selection mounted under a blocking scene without trapping focus (T-0521).
  return createPortal(
    <div ref={overlayRoot} tabIndex={-1} hidden={sceneBlocked || undefined}>
    <SceneShell
      className={styles.overlay}
      data-fullscreen-overlay=""
      // The hand stays on the scene as in battle and production; not while another scene covers this one.
      {...(sceneBlocked ? {} : KEEPS_HAND)}
      {...tutorialTarget("technology")}
      label="Technology research"
    >
      <div className={styles.window}>
      <div
        className={styles.backdrop}
        style={{ backgroundImage: `url("${TECHNOLOGY_BG}")` }}
        aria-hidden="true"
      />
      <header data-scene-heading="">
        <span>
          <IconCpu size={20} aria-hidden="true" />
          {props.title}
          <small>{props.subtitle}</small>
        </span>
        {/* The colour counts stand on the column heads, which stay in view while the tree scrolls. */}
        <span className={styles.topStats}>
          {gain ? (
            <span className={styles.stat} data-kind="free">
              <b>Gain</b> · no cost, prerequisites ignored
              {gain.tokenPool ? (
                <>
                  {" "}
                  · fleet pool <b>{gain.tokens}</b>
                </>
              ) : null}
            </span>
          ) : options.cost > 0 ? (
            <span className={styles.stat} data-kind="cost">
              Cost <b>{options.cost}</b> {costUnit}
            </span>
          ) : (
            <span className={styles.stat} data-kind="free">
              <b>Free</b> research
            </span>
          )}
          {options.researched.length > 0 ? (
            <span className={styles.stat} data-kind="researched" title="Researched this action">
              Researched:{" "}
              <b>
                {options.researched
                  .map((id) => getTechData(id)?.name ?? id)
                  .join(", ")}
              </b>
            </span>
          ) : null}
        </span>
        <span className={styles.topActions}>
          {/* Psychoarchaeology, AI Development Algorithm - they affect research. */}
          <ActiveTechs context="technology" faction={props.faction} />
          <span
            className={styles.player}
            role="img"
            aria-label={props.playerName}
            title={props.playerName}
          >
            {props.faction ? (
              <CircularFactionIcon faction={props.faction} size={22} />
            ) : null}
            <span>{props.playerName}</span>
          </span>
          <button
            type="button"
            className={buttonClass("default", "sm")}
            onClick={() => setHidden(true)}
          >
            <IconEye size={15} aria-hidden="true" /> Show board
          </button>
        </span>
      </header>

      <div className={styles.body}>
        <section className={styles.middle} aria-label="Technology tree" {...tutorialTarget("technology-tree")}>
      {options.propagation ? (
        <p className={styles.notice} role="note">
          <b>Propagation:</b> you cannot research technology - pick what you would research and
          gain <b>3 command tokens</b> instead (no prerequisites are spent).
        </p>
      ) : null}

          {gain ? null : <AnyColourStrip options={options} />}

          <CuedScroll cue>
          <div className={styles.tree}>
            {COLUMNS.map((c) => (
              <div
                key={c.color}
                className={styles.column}
                style={{ "--tc": c.hue } as CSSProperties}
              >
                <ColumnHead
                  column={c}
                  tally={showSymbols ? tallies[c.color] : null}
                  synergy={
                    synergyPair.includes(c.color)
                      ? {
                          others: synergyPair.filter((other) => other !== c.color),
                          active: options.breakthrough?.active === true,
                        }
                      : null
                  }
                  notesLine={headNotes}
                />
                {grid[c.color].map((cell, level) => (
                  <div
                    key={level}
                    className={styles.level}
                    // The wire runs from this level down to the next one.
                    data-wired={level < grid[c.color].length - 1 || undefined}
                    data-lit={reach(tallies[c.color], level + 1)}
                    data-path={
                      (selected?.color === c.color && tier(selected) > level) || undefined
                    }
                  >
                    <span
                      className={styles.levelTag}
                      data-reached={reach(tallies[c.color], level)}
                      title={
                        level === 0
                          ? "No prerequisites"
                          : `Needs ${level} ${c.label.toLowerCase()}${
                              reach(tallies[c.color], level) === "planet"
                                ? " - reached with a specialty planet"
                                : ""
                            }`
                      }
                    >
                      {level}
                    </span>
                    <div className={styles.levelTiles}>
                      {cell.map((row) => (
                        <TechTile
                          key={row.id}
                          row={row}
                          selected={row.id === selectedId}
                          onPath={onPath(row)}
                          gain={gain != null}
                          onSelect={() => select(row)}
                        />
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            ))}
          </div>

          <div className={styles.plate}>
          <div className={styles.plateHead}>
            <h4>Unit upgrades</h4>
            <div className={styles.legend}>
              <span data-status="owned">owned</span>
              <span data-status="exhausted">exhausted</span>
              <span data-status="available">can research</span>
              <span data-status="skippable">needs a specialty planet</span>
              <span data-status="locked">locked</span>
            </div>
          </div>
          <div className={styles.upgrades}>
            {upgrades.map((row) => (
              <TechTile
                key={row.id}
                row={row}
                selected={row.id === selectedId}
                onPath={false}
                gain={gain != null}
                onSelect={() => select(row)}
              />
            ))}
          </div>
          {others.length > 0 ? (
            <>
              <h4>Other</h4>
              <div className={styles.upgrades}>
                {others.map((row) => (
                  <TechTile
                    key={row.id}
                    row={row}
                    selected={row.id === selectedId}
                    onPath={false}
                    gain={gain != null}
                    onSelect={() => select(row)}
                  />
                ))}
              </div>
            </>
          ) : null}
          </div>

          {options.breakthrough ? (
            <BreakthroughSlot info={options.breakthrough} />
          ) : null}
          </CuedScroll>
        </section>

        <aside className={styles.rail}>
        <section className={styles.detail} aria-label="Selected technology">
          <CuedScroll cue={selected != null}>
          {selected == null ? (
            <div className={styles.placeholder}>
              <IconCpu size={36} aria-hidden="true" />
              <p>Pick a technology in the tree.</p>
              <small>
                A solid outline can be researched now. A dashed one needs a
                skipped prerequisite, for example with a technology specialty planet.
              </small>
            </div>
          ) : (
            <>
              <h3
                style={
                  {
                    "--tc": selected.color
                      ? COLOR_HUE[selected.color]
                      : "170 178 196",
                  } as CSSProperties
                }
              >
                {selected.name}
              </h3>
              <p className={styles.detailMeta}>
                {selected.unitUpgrade
                  ? "Unit upgrade"
                  : selected.color
                    ? COLOR_NAME[selected.color]
                    : "Technology"}
                {selected.faction ? " · faction technology" : ""} ·{" "}
                {statusWords(selected.status, gain != null)}
              </p>
              {selectedText ? (
                <p className={styles.detailText}>{selectedText}</p>
              ) : null}
              {gain && selected.tokenCost != null && researchable ? (
                <p className={styles.payLine} data-bad={selected.tokenCost > gain.tokens || undefined}>
                  {selected.tokenCost === 0
                    ? "No prerequisites - you keep all your fleet tokens."
                    : `Gaining it removes ${Math.min(selected.tokenCost, gain.tokens)} of your ${gain.tokens} fleet pool token(s)` +
                      (selected.tokenCost > gain.tokens
                        ? ` (needs ${selected.tokenCost} - you lose all of them).`
                        : ".")}
                </p>
              ) : null}

              <h4>Prerequisites</h4>
              <PrereqList row={selected} options={options} left={left} />

              {!researchable ? null : (
                <>
                  {/* Nothing missing = nothing to ignore: the payment moves up instead. */}
                  {(totalMissing(selected.missing) > 0 || skips.length > 0) &&
                  (specialtyPlanets.length > 0 ||
                    (selected.unitUpgrade && options.aida)) ? (
                    <>
                      <h4>Ignore prerequisites</h4>
                      <p className={styles.small}>
                        Exhaust a ready planet with a technology specialty to
                        ignore one matching symbol per specialty (a planet with two
                        specialties covers both of them at once).
                      </p>
                      <div className={styles.planets}>
                        {specialtyPlanets.map((id) => {
                          const useful =
                            skips.includes(id) ||
                            (options.specialties[id] ?? []).some(
                              (c) => (left[c] ?? 0) > 0,
                            );
                          return (
                            <div className={styles.planetSlot} key={id}>
                              <PlanetCard
                                planetId={id}
                                picked={skips.includes(id)}
                                onPick={
                                  busy || !useful
                                    ? undefined
                                    : () => togglePlanetSkip(id)
                                }
                              />
                              <small>
                                <Pips
                                  colors={specialtyChoices(options, id)
                                    .map((choices) => choices[0])
                                    .filter((c): c is TechColor => Boolean(c))}
                                  size={12}
                                />
                              </small>
                            </div>
                          );
                        })}
                      </div>
                      {selected.unitUpgrade && options.aida ? (
                        <button
                          type="button"
                          className={styles.toggle}
                          data-on={skips.includes(AIDA_SKIP) || undefined}
                          disabled={busy}
                          onClick={() =>
                            setSkips((cur) =>
                              cur.includes(AIDA_SKIP)
                                ? cur.filter((s) => s !== AIDA_SKIP)
                                : [...cur, AIDA_SKIP],
                            )
                          }
                        >
                          <IconBolt size={14} aria-hidden="true" /> Exhaust AI
                          Development Algorithm (ignore any 1)
                        </button>
                      ) : null}
                    </>
                  ) : null}

                  {selected.infantrySkip && options.infantrySkips.length > 0 ? (
                    <>
                      <h4>Brother Omar · return 1 infantry</h4>
                      <p className={styles.small}>
                        Another player owns this technology: return 1 of your
                        infantry to reinforcements to ignore its prerequisites.
                      </p>
                      {options.infantrySkips.map((option) => (
                        <button
                          key={option.value}
                          type="button"
                          className={styles.toggle}
                          data-on={skips.includes(option.value) || undefined}
                          disabled={busy}
                          onClick={() =>
                            setSkips((cur) =>
                              cur.includes(option.value) ? [] : [option.value],
                            )
                          }
                        >
                          {option.label}
                        </button>
                      ))}
                    </>
                  ) : null}

                  {selected.capturedSkips && selected.capturedSkips.length > 0 ? (
                    <>
                      <h4>Riftmeld · return 1 captured unit</h4>
                      <p className={styles.small}>
                        Return 1 captured unit of this type to ignore all of the
                        technology&apos;s prerequisites.
                      </p>
                      {selected.capturedSkips.map((option) => {
                        const asyncId =
                          unitData.find((u) => u.baseType === option.unit)?.asyncId ??
                          option.unit;
                        return (
                          <button
                            key={option.value}
                            type="button"
                            className={styles.toggle}
                            data-on={skips.includes(option.value) || undefined}
                            disabled={busy}
                            aria-label={`Return a captured ${option.unit} (${option.count} held)`}
                            onClick={() =>
                              setSkips((cur) =>
                                cur.includes(option.value) ? [] : [option.value],
                              )
                            }
                          >
                            <Unit
                              unitType={asyncId}
                              colorAlias={getColorAlias(option.color ?? undefined)}
                              faction={option.faction ?? undefined}
                              scaleSprite
                            />{" "}
                            ×{option.count}
                          </button>
                        );
                      })}
                    </>
                  ) : null}

                  {options.paidSkips.length > 0 && !gain && selected.status === "skippable"
                    ? options.paidSkips.map((paid) => (
                        <div key={paid.card}>
                          <h4>
                            {paid.name} · exhaust and spend {paid.cost} resources
                          </h4>
                          <p className={styles.small}>
                            Ignore all prerequisites of this technology. Paid
                            separately from the research cost.
                          </p>
                          <button
                            type="button"
                            className={styles.toggle}
                            data-on={paidCard === paid.card || undefined}
                            disabled={busy}
                            onClick={() => {
                              const on = paidCard !== paid.card;
                              setPaidCard(on ? paid.card : null);
                              setPaidPayment(null);
                              // Karta ignoruje wszystko - planety specjalności są zbędne.
                              if (on) setSkips([]);
                            }}
                          >
                            <IconBolt size={14} aria-hidden="true" /> Use {paid.name}
                          </button>
                          {paidCard === paid.card ? (
                            <>
                              <PaymentPicker
                                values={paidValues}
                                tradeGoodsAvailable={paidTgMax}
                                tradeGoodValue={options.tradeGoodValue}
                                value={paidPay}
                                onChange={setPaidPayment}
                                unit="resources"
                                busy={busy}
                                target={paid.cost}
                              />
                              <p
                                className={styles.payLine}
                                data-bad={paidShort > 0 || undefined}
                              >
                                {paidShort > 0
                                  ? `${paidShort} resource(s) short`
                                  : `Paying ${paid.cost} for ${paid.name}`}
                              </p>
                            </>
                          ) : null}
                        </div>
                      ))
                    : null}

                  {compoundOptions.length > 0 ? (
                    <>
                      <h4>Specialist Compounds · pay with a specialty planet</h4>
                      <div className={styles.planets}>
                        {compoundOptions.map((id) => (
                          <div className={styles.planetSlot} key={id}>
                            <PlanetCard
                              planetId={id}
                              picked={compound === id}
                              onPick={
                                busy
                                  ? undefined
                                  : () => setCompound((cur) => (cur === id ? null : id))
                              }
                            />
                            <small>instead of resources</small>
                          </div>
                        ))}
                      </div>
                    </>
                  ) : null}

                  {options.grantSkips.length > 0 && !gain && selected.prerequisites.length > 0
                    ? options.grantSkips.map((grant) => (
                        <button
                          key={grant.value}
                          type="button"
                          className={styles.toggle}
                          data-on={skips.includes(grant.value) || undefined}
                          disabled={busy}
                          onClick={() =>
                            setSkips((cur) =>
                              cur.includes(grant.value)
                                ? cur.filter((s) => s !== grant.value)
                                : [...cur, grant.value],
                            )
                          }
                        >
                          <IconSparkles size={14} aria-hidden="true" /> {grant.label}: ignore 1
                          prerequisite
                        </button>
                      ))
                    : null}

                  {options.costDiscounts.length > 0 && !gain && !compoundUsed ? (
                    <>
                      <h4>Aello · pay 1 resource less</h4>
                      {options.costDiscounts.map((holder) => (
                        <button
                          key={holder.player}
                          type="button"
                          className={styles.toggle}
                          data-on={used.includes(holder.player) || undefined}
                          aria-pressed={used.includes(holder.player)}
                          disabled={busy || (!used.includes(holder.player) && cost <= 0)}
                          onClick={() => {
                            setDiscounts((cur) =>
                              cur.includes(holder.player)
                                ? cur.filter((d) => d !== holder.player)
                                : [...cur, holder.player],
                            );
                            setPayment(null);
                          }}
                        >
                          {holder.faction ? (
                            <CircularFactionIcon faction={holder.faction} size={16} />
                          ) : null}{" "}
                          {holder.name}
                        </button>
                      ))}
                    </>
                  ) : null}

                  {options.cost > 0 && !compoundUsed ? (
                    <>
                      {options.discount > 0 ? (
                        <p className={styles.payLine}>
                          Doctor Sucaban: cost reduced by <b>{options.discount}</b>
                        </p>
                      ) : null}
                      <h4>
                        Pay {cost} {costUnit}
                        <AutoButton onClick={() => setPayment(null)} pressed={payment == null} />
                      </h4>
                      <div className={styles.planets}>
                        {payPlanets.length === 0 ? (
                          <span className={styles.empty}>
                            No ready planets.
                          </span>
                        ) : (
                          payPlanets.map((id) => (
                            <div className={styles.planetSlot} key={id}>
                              <PlanetCard
                                planetId={id}
                                picked={pay.planets.includes(id)}
                                onPick={busy ? undefined : () => togglePay(id)}
                              />
                              <small>{options.planets[id]} res</small>
                            </div>
                          ))
                        )}
                      </div>
                      <div className={styles.tgRow}>
                        <span className={styles.tgLabel}>
                          <img
                            className={styles.tgIcon}
                            src="/tg.png"
                            alt=""
                            aria-hidden="true"
                          />
                          Trade goods
                        </span>
                        <button
                          type="button"
                          className={styles.stepBtn}
                          disabled={busy || pay.tradeGoods <= 0}
                          onClick={() => stepTg(-1)}
                          aria-label="Spend fewer trade goods"
                        >
                          <IconMinus size={16} />
                        </button>
                        <b className={styles.stepVal}>{pay.tradeGoods}</b>
                        <button
                          type="button"
                          className={styles.stepBtn}
                          disabled={
                            busy || pay.tradeGoods >= tgForCost
                          }
                          onClick={() => stepTg(1)}
                          aria-label="Spend more trade goods"
                        >
                          <IconPlus size={16} />
                        </button>
                        <small>of {tgForCost}</small>
                      </div>
                      <CommoditiesSwitch
                        available={lendable}
                        checked={useCommodities}
                        disabled={busy}
                        onChange={(next) => {
                          setUseCommodities(next);
                          setPayment(null);
                        }}
                      />
                    </>
                  ) : null}
                </>
              )}
            </>
          )}
          </CuedScroll>
        </section>

      <footer className={styles.dock}>
        <div className={styles.dockInfo}>
          {selected ? (
            <>
              <b>{selected.name}</b>
              <small>
                {!researchable
                  ? statusWords(selected.status, gain != null)
                  : stillMissing > 0
                    ? `${stillMissing} prerequisite(s) still missing`
                    : short > 0
                      ? `${short} resource(s) short`
                      : gain
                        ? "Ready to gain"
                        : "Ready to research"}
              </small>
            </>
          ) : (
            <small>No technology selected</small>
          )}
          {/* The bill stays in view while the planets above it scroll. */}
          {researchable && options.cost > 0 && !compoundUsed ? (
            <p className={styles.payLine} data-bad={short > 0 || undefined}>
              Paying <b>{paid}</b> of <b>{cost}</b>
              {short > 0
                ? ` - ${short} short`
                : paid > cost
                  ? ` (+${paid - cost} wasted)`
                  : ""}
            </p>
          ) : null}
        </div>
        <div className={styles.dockActions} {...tutorialTarget("technology-research")}>
          {props.onBack ? (
            <button
              type="button"
              className={buttonClass("default", "lg")}
              disabled={busy}
              onClick={props.onBack}
            >
              <IconArrowLeft size={14} aria-hidden="true" /> Back
            </button>
          ) : null}
          {props.declineLabel && props.onDecline ? (
            <button
              type="button"
              className={buttonClass("default", "lg")}
              disabled={busy}
              onClick={props.onDecline}
            >
              <IconX size={14} aria-hidden="true" /> {props.declineLabel}
            </button>
          ) : null}
          <button
            type="button"
            className={buttonClass("primary", "lg")}
            data-sound="none"
            disabled={!canResearch}
            onClick={() =>
              selected &&
              props.onResearch({
                tech: selected.id,
                skips: allSkips,
                planets: options.cost > 0 && !compoundUsed ? pay.planets : [],
                trade_goods: options.cost > 0 && !compoundUsed ? pay.tradeGoods : 0,
                ...(useCommodities && !compoundUsed
                  ? { commodities_as_trade_goods: true }
                  : {}),
                ...(compoundUsed && compound ? { compound_planet: compound } : {}),
                ...(used.length > 0 && !compoundUsed ? { discounts: used } : {}),
              })
            }
          >
            <IconCpu size={15} aria-hidden="true" />
            {selected
              ? `${gain ? "Gain" : "Research"} ${selected.name}`
              : gain
                ? "Gain"
                : "Research"}
          </button>
        </div>
      </footer>
        </aside>
        {/* Narrow (`data-lw-max-1200`): `.body` itself scrolls and the panes do not, so the
            cue hangs on the box that really scrolls. Wide the anchor is `display: none`
            (`.bodyCue`), so the wide grid takes no row for it; the panes carry their own cues. */}
        <MoreBelowAnchor className={styles.bodyCue} />
      </div>
      </div>
    </SceneShell>
    </div>,
    document.body,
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
function CuedScroll({ cue, children }: { cue: boolean; children: ReactNode }) {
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

/** How the player reaches a level: with symbols that stay, only with planets they would exhaust, or not. */
function reach(tally: SymbolTally, level: number): "lasting" | "planet" | undefined {
  if (tally.lasting >= level) return "lasting";
  return tally.total >= level ? "planet" : undefined;
}

const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

/** One symbol of a colour in its head; the shape says where it comes from. */
function SymbolMark({ color, kind }: { color: TechColor; kind: "technology" | "effect" | "planet" | "exhausted" }) {
  return (
    <span className={styles.mark} data-kind={kind}>
      <span>
        <img src={COLOR_ICON[color]} alt="" />
      </span>
    </span>
  );
}

/**
 * Head of a colour: its symbols one by one, and apart from them the number of technologies in words.
 * The total stands in no digit on the screen (it was read as the number of technologies), only in the accessible name.
 */
function ColumnHead({
  column,
  tally,
  synergy,
  notesLine,
}: {
  column: (typeof COLUMNS)[number];
  tally: SymbolTally | null;
  synergy: { others: TechColor[]; active: boolean } | null;
  /** Some head has a note: every head keeps that line, so the trees start level. */
  notesLine: boolean;
}) {
  const { color, label } = column;
  const title = (
    <>
      <img src={column.icon} alt="" width={22} height={22} />
      <span>{label}</span>
    </>
  );
  if (!tally) {
    return (
      <div className={styles.columnHead}>
        <div className={styles.headTop}>{title}</div>
      </div>
    );
  }
  const names = (from: SymbolTally["planets"]) => from.map((s) => s.name).join(", ");
  // One planet with two equal specialties (Tiamat) is ONE planet with 2 symbols, never
  // "2 planets: Tiamat, Tiamat". The two symbols still count in the total.
  const planetNames = (from: SymbolTally["planets"]) => {
    const groups = new Map<string, { name: string; n: number }>();
    for (const s of from) {
      const g = groups.get(s.id) ?? { name: s.name, n: 0 };
      g.n += 1;
      groups.set(s.id, g);
    }
    return [...groups.values()]
      .map((g) => (g.n > 1 ? `${g.name} (${g.n} symbols)` : g.name))
      .join(", ");
  };
  const distinctPlanets = (from: SymbolTally["planets"]) =>
    new Set(from.map((s) => s.id)).size;
  const parts = [
    { text: plural(tally.technologies.length, "technology", "technologies"), from: tally.technologies, label: names(tally.technologies) },
    { text: plural(tally.effects.length, "effect"), from: tally.effects, label: names(tally.effects) },
    { text: plural(distinctPlanets(tally.planets), "planet"), from: tally.planets, label: planetNames(tally.planets) },
    { text: `${plural(distinctPlanets(tally.exhausted), "exhausted planet")}, not counted`, from: tally.exhausted, label: planetNames(tally.exhausted) },
  ]
    .filter((part) => part.from.length > 0)
    .map((part) => ({ text: part.text, names: part.label }));
  if (synergy) {
    const others = synergy.others.map((other) => COLOR_NAME[other]).join(", ");
    parts.push({
      text: "Synergy",
      names: synergy.active
        ? `each ${COLOR_NAME[color]} symbol may count as ${others} instead`
        : `with ${others}, locked until you unlock your breakthrough`,
    });
  }
  return (
    <Tooltip
      disabled={parts.length === 0}
      multiline
      position="bottom"
      label={
        <span className={styles.sourceTip}>
          {parts.map((part) => (
            <span key={part.text}>
              <b>{part.text}:</b> {part.names}
            </span>
          ))}
        </span>
      }
    >
      <div
        className={styles.columnHead}
        role="group"
        // Focusable like the "Any colour" cards, so the tip also opens by keyboard.
        tabIndex={parts.length > 0 ? 0 : undefined}
        aria-label={`${label}: ${plural(tally.total, "symbol")}${parts
          .map((part) => `; ${part.text}: ${part.names}`)
          .join("")}`}
      >
        <div className={styles.headTop}>
          {title}
          <span className={styles.techCount}>{plural(tally.technologies.length, "tech")}</span>
        </div>
        <div className={styles.headRow}>
          <span className={styles.symbols}>
            {tally.total === 0 ? "No symbols" : null}
            {(["technology", "effect", "planet"] as const).flatMap((kind) =>
              tally[SOURCE_LIST[kind]].map((_, i) => <SymbolMark key={`${kind}-${i}`} color={color} kind={kind} />),
            )}
          </span>
          {notesLine ? (
            <span className={styles.headNotes}>
              {tally.exhausted.length > 0 ? (
                <span className={styles.spent}>
                  {tally.exhausted.map((_, i) => (
                    <SymbolMark key={i} color={color} kind="exhausted" />
                  ))}
                  exhausted
                </span>
              ) : null}
              {synergy ? (
                <span className={styles.synergy} data-active={synergy.active || undefined}>
                  {synergy.active ? "Synergy: also counts as" : "Synergy with"}
                  {synergy.others.map((other) => (
                    <img key={other} src={COLOR_ICON[other]} alt={COLOR_NAME[other]} />
                  ))}
                  {synergy.active ? null : "locked"}
                </span>
              ) : null}
            </span>
          ) : null}
        </div>
      </div>
    </Tooltip>
  );
}

const SOURCE_LIST = { technology: "technologies", effect: "effects", planet: "planets" } as const;

/** Effects that fit any colour: a symbol of all four and the card's name; the card itself on hover or focus. */
function AnyColourStrip({ options }: { options: ResearchOptions }) {
  const effects = anyColourEffects(options);
  if (effects.length === 0) return null;
  return (
    <div className={styles.anyColour}>
      <span id="tech-any-colour">Any colour</span>
      <ul aria-labelledby="tech-any-colour">
        {effects.map((effect) => (
          <li key={effect.id}>
            <Tooltip
              label={<ComponentCard componentRef={effect.card} />}
              multiline
              position="bottom"
              className={styles.techTooltip}
            >
              <span className={styles.anyEffect} tabIndex={0}>
                <span className={styles.anySymbol} aria-hidden="true">
                  {COLUMNS.map((c) => (
                    <img key={c.color} src={c.icon} alt="" />
                  ))}
                </span>
                <b>{effect.name}</b>
                {effect.limit ? <span>{effect.limit}</span> : null}
              </span>
            </Tooltip>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Lista symboli prerekwizytów wybranej technologii: spełniony / pominięty / brakuje. */
function PrereqList({
  row,
  options,
  left,
}: {
  row: TechRow;
  options: ResearchOptions;
  left: Partial<Record<TechColor, number>>;
}) {
  if (row.prerequisites.length === 0) {
    return <p className={styles.small}>No prerequisites.</p>;
  }
  const counts = new Map<TechColor, number>();
  for (const c of row.prerequisites) counts.set(c, (counts.get(c) ?? 0) + 1);
  return (
    <ul className={styles.prereqs}>
      {[...counts.entries()].map(([color, need]) => {
        const missing = row.missing[color] ?? 0;
        const stillLeft = Math.max(0, left[color] ?? 0);
        const skipped = missing - stillLeft;
        const have = Math.min(need, options.ownedColors[color] ?? 0);
        // Reszta spełniona technologią drugiego koloru pary synergii przełomu.
        const effects = tallySymbols(options, color).effects;
        const viaEffect = effects.slice(0, Math.max(0, need - have - missing));
        const viaSynergy = Math.max(0, need - have - missing - viaEffect.length);
        return (
          <li key={color}>
            <img src={COLOR_ICON[color]} alt="" width={16} height={16} />
            <span>
              {need}× {COLOR_NAME[color]}
            </span>
            <span className={styles.prereqState}>
              {have > 0 ? <em data-ok>{have} owned</em> : null}
              {viaEffect.map((s, i) => (
                // The backend may send the same effect twice (two symbols): index the key.
                <em key={`${s.id}-${i}`} data-ok>1 via {s.name}</em>
              ))}
              {viaSynergy > 0 ? (
                <em data-synergy>{viaSynergy} via synergy</em>
              ) : null}
              {skipped > 0 ? <em data-skip>{skipped} via specialty</em> : null}
              {stillLeft > 0 ? <em data-bad>{stillLeft} missing</em> : null}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

/**
 * Miejsce na PRZEŁOM frakcji (Thunder's Edge). Pokazany zawsze; zablokowany jest wyszarzony
 * i NIE działa. Odblokowany daje synergię dwóch kolorów: posiadane technologie i
 * specjalności planet jednego koloru pary liczą się jako drugi (R_synergy) - silnik
 * uwzględnia to w prerekwizytach i skipach.
 * Only what matters for research stands here: no ability text of the card.
 */
function BreakthroughSlot({ info }: { info: BreakthroughInfo }) {
  const [a, b] = info.synergy;
  const state = info.active ? "active" : info.unlocked ? "noSynergy" : "locked";
  return (
    <div className={styles.breakthrough} data-state={state}>
      <div className={styles.btHead}>
        <span className={styles.btLabel}>Breakthrough</span>
        <b>{info.name}</b>
        <span className={styles.btStatus}>
          {info.active
            ? "Synergy active"
            : info.unlocked
              ? "No colour synergy"
              : "Locked - not in effect"}
        </span>
      </div>
      {a && b ? (
        <div className={styles.btSynergy}>
          <span>
            <img src={COLOR_ICON[a]} alt="" width={18} height={18} />{" "}
            {COLOR_NAME[a]}
          </span>
          <i>and</i>
          <span>
            <img src={COLOR_ICON[b]} alt="" width={18} height={18} />{" "}
            {COLOR_NAME[b]}
          </span>
          <small>
            {info.active
              ? "Your technologies and planet specialties of either colour count as the other when researching."
              : "Unlock the breakthrough to treat these colours as each other when researching."}
          </small>
        </div>
      ) : null}
    </div>
  );
}
