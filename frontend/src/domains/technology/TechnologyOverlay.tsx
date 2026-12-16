import { AutoButton } from "@/shared/ui/AutoButton/AutoButton";
import { useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { createPortal } from "react-dom";
import {
  IconArrowLeft,
  IconArrowsExchange,
  IconBolt,
  IconCheck,
  IconCpu,
  IconEye,
  IconLock,
  IconMinus,
  IconPlus,
  IconSparkles,
  IconX,
} from "@tabler/icons-react";
import { useBlockingSceneOpen } from "@/hooks/useBlockingScene";
import { getTechData } from "@/entities/lookup/tech";
import { getBreakthroughData } from "@/entities/lookup/breakthroughs";
import { MoreBelowAnchor, MoreBelowCue, Tooltip, buttonClass, useMoreBelow } from "@/ds";
// T-0564: the shared scene shell's own classes (clearance, centring, one scroll, cue anchor).
// Composed here instead of `<FullscreenWindow layout="scene">`, see the overlay JSX below.
// HOOK-CANDIDATE: this reaches into a private ds CSS module (`.sceneShell` / `.sceneCue`). ds
// should expose a public scene-shell composition (e.g. a non-modal `SceneShell` or exported
// class names via `@/ds`) for windows that must stay mounted under a blocking scene (T-0521);
// follow-up outside T-0564 (ds is out of scope there).
import shellStyles from "@/ds/FullscreenWindow.module.css";
import { tutorialTarget } from "@/domains/tutorial/targets";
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
import styles from "./TechnologyOverlay.module.css";

/*
 * OKNO BADANIA TECHNOLOGII (RULES.md 49) - pełny ekran, w stylu okna produkcji.
 * [pasek: tytuł, kolory posiadane, koszt, „pokaż planszę"]
 * [drzewo: 4 kolumny kolorów × poziomy prerekwizytów + połączenia | ulepszenia jednostek]
 * [panel: wybrana technologia, prerekwizyty, specjalności planet do wyczerpania, płatność]
 * [dok: zbadane w tej akcji | rezygnacja | Research].
 * Silnik waliduje wszystko (`plan_research`); UI tylko podpowiada i dobiera automatycznie.
 */

export type TechnologyOverlayProps = {
  options: ResearchOptions;
  title: string;
  subtitle: string;
  /** Kolor gracza jako składowe RGB oddzielone spacjami (`rgb(var(--att-rgb) / a)`). */
  playerRgb: string;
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

const COLOR_NAME: Record<TechColor, string> = {
  PROPULSION: "propulsion",
  BIOTIC: "biotic",
  CYBERNETIC: "cybernetic",
  WARFARE: "warfare",
};

function Pips({ colors, size = 14 }: { colors: TechColor[]; size?: number }) {
  if (colors.length === 0)
    return <span className={styles.noPrereq}>no prerequisites</span>;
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
  onSelect,
}: {
  row: TechRow;
  selected: boolean;
  onPath: boolean;
  onSelect: () => void;
}) {
  const hue = row.color ? COLOR_HUE[row.color] : "170 178 196";
  const owned = row.status === "owned" || row.status === "exhausted";
  const missingCount = totalMissing(row.missing);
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
        aria-label={`${row.name} - ${STATUS_LABEL[row.status]}`}
      >
        <span className={styles.tileTop}>
          {row.faction ? (
            <span className={styles.tileFaction}>
              <CircularFactionIcon faction={row.faction} size={16} />
            </span>
          ) : null}
          <span className={styles.tileName}>{row.name}</span>
          <span className={styles.tileState}>
            {owned ? (
              <IconCheck size={14} aria-hidden="true" />
            ) : row.status === "locked" ? (
              <IconLock size={13} aria-hidden="true" />
            ) : row.status === "skippable" ? (
              <IconSparkles size={13} aria-hidden="true" />
            ) : null}
          </span>
        </span>
        <span className={styles.tileBottom}>
          <Pips colors={row.prerequisites} size={13} />
          {!owned && row.tokenCost != null ? (
            <span
              className={styles.tileMissing}
              data-kind="tokens"
              title={`Remove ${row.tokenCost} fleet token(s)`}
            >
              {row.tokenCost > 0 ? `-${row.tokenCost} fleet` : "free"}
            </span>
          ) : !owned && missingCount > 0 ? (
            <span className={styles.tileMissing}>-{missingCount}</span>
          ) : null}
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

  const ownedCount = (c: TechColor) => options.ownedColors[c] ?? 0;
  const synergyPair = options.breakthrough?.synergy ?? [];
  const synergyActive = options.breakthrough?.active === true;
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

  // T-0564 (SHELL_REVIEW SC-02..04): the overlay sits on the shared scene shell - the shell's
  // classes give it the banner / top-bar clearance, the hand-dock reserve, safe centring, the
  // one outer scroll and its "More below" cue. It composes those classes rather than mounting
  // `<FullscreenWindow layout="scene">` because FullscreenWindow is an always-open MODAL
  // Dialog portaled to the ds root: it would escape the `hidden` wrapper above (T-0521 needs
  // the window mounted but hidden under a blocking scene) and its focus trap / aria-hidden would
  // fight that scene and the reaction banner. The window fills the free area so the header and
  // the Research dock stay on screen; the tree and the detail pane scroll inside, each with a
  // "More below" strip under it (`CuedScroll`). The top gap is the skin's own (`.overlay` in the
  // module CSS, attempt 2).
  return createPortal(
    <div hidden={sceneBlocked || undefined}>
    <div
      className={`${shellStyles.sceneShell} ${styles.overlay}`}
      // Okno pełnoekranowe: dok ręki zwija się do paska, a okno rezerwuje pod nim miejsce.
      data-fullscreen-overlay=""
      {...tutorialTarget("technology")}
      style={{ "--att-rgb": props.playerRgb } as CSSProperties}
      role="dialog"
      aria-label="Technology research"
    >
      <div className={styles.window}>
      {/* T-0564 attempt 2: one compact header row - the subtitle sits under the title, the
          colour counters drop their word label below 1600 px (kept for assistive tech and as a
          tooltip; the column heads below name the colours), and "Researched this action" is a
          chip in the counters instead of a row of its own. */}
      <header className={styles.topBar}>
        <div className={styles.title}>
          <IconCpu size={20} aria-hidden="true" />
          <span className={styles.titleText}>
            {props.title}
            <small>{props.subtitle}</small>
          </span>
        </div>
        <div className={styles.topStats}>
          {COLUMNS.map((c) => (
            <span
              key={c.color}
              className={styles.stat}
              style={{ "--tc": c.hue } as CSSProperties}
              data-kind="color"
              title={`${ownedCount(c.color)} ${c.label}`}
            >
              {/* The icon's alt names the colour; the word is a visual extra (hidden < 1600 px). */}
              <img src={c.icon} alt={c.label} width={14} height={14} />{" "}
              <b>{ownedCount(c.color)}</b>{" "}
              <span className={styles.statLabel} aria-hidden="true">
                {c.label}
              </span>
            </span>
          ))}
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
              <IconCheck size={14} role="img" aria-label="Researched this action" />{" "}
              <span className={styles.statLabel} aria-hidden="true">
                Researched:
              </span>{" "}
              <b>
                {options.researched
                  .map((id) => getTechData(id)?.name ?? id)
                  .join(", ")}
              </b>
            </span>
          ) : null}
        </div>
        <div className={styles.topActions}>
          {/* Psychoarchaeology, AI Development Algorithm - wpływają na badanie. T-0564: inside
              the actions cell, so the 3-column header never wraps the actions to a new row. */}
          <ActiveTechs context="technology" faction={props.faction} />
          {/* Below 1600 px only the faction icon shows (the top bar names the player); the
              chip keeps the name as its accessible name and tooltip. */}
          <span
            className={styles.player}
            role="img"
            aria-label={props.playerName}
            title={props.playerName}
          >
            {props.faction ? (
              <CircularFactionIcon faction={props.faction} size={22} />
            ) : null}
            <span className={styles.playerName}>{props.playerName}</span>
          </span>
          <button
            type="button"
            className={buttonClass("default", "sm")}
            onClick={() => setHidden(true)}
          >
            <IconEye size={15} aria-hidden="true" /> Show board
          </button>
        </div>
      </header>

      {options.propagation ? (
        <p className={styles.notice} role="note">
          <b>Propagation:</b> you cannot research technology - pick what you would research and
          gain <b>3 command tokens</b> instead (no prerequisites are spent).
        </p>
      ) : null}

      {/* T-0564 (SC-04): nothing selected = the detail pane is a narrow hint strip and the
          tree takes the width; a selection opens it to full width. */}
      <div className={styles.grid} data-detail={selected ? "open" : "empty"}>
        <section className={styles.panel} aria-label="Technology tree" {...tutorialTarget("technology-tree")}>
          {/* T-0499 (PT-13): the cut-corner frame is this non-scrolling section; the inner
              box scrolls, padded clear of the cuts, so no row is sliced by a corner. */}
          <CuedScroll cue>
          <div className={styles.tree}>
            {COLUMNS.map((c) => (
              <div
                key={c.color}
                className={styles.column}
                style={{ "--tc": c.hue } as CSSProperties}
              >
                <div className={styles.columnHead}>
                  <img src={c.icon} alt="" width={22} height={22} />
                  <span>{c.label}</span>
                  {synergyPair.includes(c.color) ? (
                    <span
                      className={styles.synergyBadge}
                      data-active={synergyActive || undefined}
                      title={
                        synergyActive
                          ? "Breakthrough synergy: these two colours count as each other"
                          : "Breakthrough synergy - locked"
                      }
                    >
                      <IconArrowsExchange size={12} aria-hidden="true" />
                    </span>
                  ) : null}
                  <b>{ownedCount(c.color)}</b>
                </div>
                {grid[c.color].map((cell, level) => (
                  <div key={level} className={styles.levelWrap}>
                    {level > 0 ? (
                      <span
                        className={styles.connector}
                        data-lit={ownedCount(c.color) >= level || undefined}
                        data-path={
                          (selected?.color === c.color &&
                            tier(selected) >= level) ||
                          undefined
                        }
                        aria-hidden="true"
                      />
                    ) : null}
                    <div className={styles.level}>
                      <span className={styles.levelTag}>
                        {level === 0 ? "base" : `${level}×`}
                      </span>
                      {cell.length === 0 ? (
                        <span className={styles.levelEmpty} />
                      ) : (
                        cell.map((row) => (
                          <TechTile
                            key={row.id}
                            row={row}
                            selected={row.id === selectedId}
                            onPath={onPath(row)}
                            onSelect={() => select(row)}
                          />
                        ))
                      )}
                    </div>
                  </div>
                ))}
              </div>
            ))}
          </div>

          {options.breakthrough ? (
            <BreakthroughSlot info={options.breakthrough} />
          ) : null}

          <h4>Unit upgrades</h4>
          <div className={styles.upgrades}>
            {upgrades.map((row) => (
              <TechTile
                key={row.id}
                row={row}
                selected={row.id === selectedId}
                onPath={false}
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
                    onSelect={() => select(row)}
                  />
                ))}
              </div>
            </>
          ) : null}
          <div className={styles.legend}>
            <span data-status="owned">owned</span>
            <span data-status="available">can research</span>
            <span data-status="skippable">needs a specialty planet</span>
            <span data-status="locked">locked</span>
          </div>
          </CuedScroll>
        </section>

        <section className={styles.panel} aria-label="Selected technology">
          {/* The empty strip only holds a hint: no cue row under it. */}
          <CuedScroll cue={selected != null}>
          {selected == null ? (
            <div className={styles.placeholder}>
              <IconCpu size={36} aria-hidden="true" />
              <p>Pick a technology in the tree.</p>
              <small>
                Glowing tiles can be researched now; sparkling ones need a
                planet with a matching technology specialty.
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
                {STATUS_LABEL[selected.status]}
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
                  {specialtyPlanets.length > 0 ||
                  (selected.unitUpgrade && options.aida) ? (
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
                      <p
                        className={styles.payLine}
                        data-bad={short > 0 || undefined}
                      >
                        Paying <b>{paid}</b> of <b>{cost}</b>
                        {short > 0
                          ? ` - ${short} short`
                          : paid > cost
                            ? ` (+${paid - cost} wasted)`
                            : ""}
                      </p>
                    </>
                  ) : null}
                </>
              )}
            </>
          )}
          </CuedScroll>
        </section>
      </div>

      <footer className={styles.dock}>
        <div className={styles.dockInfo}>
          {selected ? (
            <>
              <b>{selected.name}</b>
              <small>
                {!researchable
                  ? STATUS_LABEL[selected.status]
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
      </div>
      <MoreBelowAnchor className={shellStyles.sceneCue} />
    </div>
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
      <div ref={box} className={styles.panelScroll} data-cued={cue || undefined}>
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
        const viaSynergy = Math.max(0, need - have - missing);
        return (
          <li key={color} style={{ "--tc": COLOR_HUE[color] } as CSSProperties}>
            <img src={COLOR_ICON[color]} alt="" width={16} height={16} />
            <span>
              {need}× {COLOR_NAME[color]}
            </span>
            <span className={styles.prereqState}>
              {have > 0 ? <em data-ok>{have} owned</em> : null}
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
 */
function BreakthroughSlot({ info }: { info: BreakthroughInfo }) {
  const text = getBreakthroughData(info.id)?.text;
  const [a, b] = info.synergy;
  const state = info.active ? "active" : info.unlocked ? "noSynergy" : "locked";
  return (
    <div className={styles.breakthrough} data-state={state}>
      <div className={styles.btHead}>
        <span className={styles.btLabel}>Breakthrough</span>
        <b>{info.name}</b>
        <span className={styles.btStatus}>
          {info.active ? (
            <>
              <IconCheck size={13} aria-hidden="true" /> Synergy active
            </>
          ) : info.unlocked ? (
            "No colour synergy"
          ) : (
            <>
              <IconLock size={13} aria-hidden="true" /> Locked - not in effect
            </>
          )}
        </span>
      </div>
      {a && b ? (
        <div className={styles.btSynergy}>
          <span style={{ "--tc": COLOR_HUE[a] } as CSSProperties}>
            <img src={COLOR_ICON[a]} alt="" width={18} height={18} />{" "}
            {COLOR_NAME[a]}
          </span>
          <IconArrowsExchange size={18} aria-hidden="true" />
          <span style={{ "--tc": COLOR_HUE[b] } as CSSProperties}>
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
      {text ? <p className={styles.btText}>{text}</p> : null}
    </div>
  );
}
