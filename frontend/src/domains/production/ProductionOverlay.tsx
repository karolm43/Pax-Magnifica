import { CommoditiesSwitch } from "@/domains/offers/CommoditiesSwitch";
import { AutoButton } from "@/shared/ui/AutoButton/AutoButton";
import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type HTMLAttributes,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";
import { FullscreenWindow, MoreBelowCue, buttonClass, useMoreBelow } from "@/ds";
import { useParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import {
  IconAlertTriangle,
  IconArrowRight,
  IconBuildingFactory2,
  IconCards,
  IconCheck,
  IconInfoCircle,
  IconMinimize,
  IconMinus,
  IconPlanet,
  IconPlus,
  IconTrash,
} from "@tabler/icons-react";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useAfterDice } from "@/domains/dice/diceGate";
import { ToggleChip } from "@/ds";
import { ActiveTechs } from "@/shared/ui/ActiveTechs/ActiveTechs";
import { useBoardEditor } from "@/api/useBoardEditor";
import { useAppStore } from "@/state/appStore";
import { getTileById } from "@/entities/lookup/systems";
import { useGameData } from "@/state/useGameContext";
import { useCanActAs } from "@/domains/network/useNetworkMe";
import { Unit } from "@/shared/ui/Unit";
import { TechSkipIcon, type TechType } from "@/shared/ui/TechSkipIcon";
import { getTechData } from "@/entities/lookup/tech";
import { getPlanetData } from "@/entities/lookup/planets";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { usePlayerLook } from "@/domains/invasion/invasionUi";
import { PlanetCard } from "@/domains/player/components/PlanetCard";
import { FleetPoolWarning } from "@/domains/map/components/FleetPoolWarning";
import { getColorAlias } from "@/entities/lookup/colors";
import {
  SPACE,
  autoPay,
  bumpCart,
  capturedFor,
  cartCost,
  freeExtra,
  paidCart,
  trimPicks,
  type CapturedPick,
  slotsUsed,
  countOf,
  fundsTotal,
  maxMore,
  paymentTotal,
  whyNotAdd,
  type CartLine,
  type Payment,
} from "./productionMath";
import {
  skipProductionGrant,
  useProductionView,
  type ProductionBody,
  type ProductionProducer,
  type ProductionUnit,
} from "./useProduction";
import { IntegratedEconomySection } from "./IntegratedEconomy";
import { TradeConvoysPrompt } from "./TradeConvoysPrompt";
import { adjacentItems, trimMarks, type AdjacentMark } from "./integratedEconomyMath";
import { tutorialTarget } from "@/domains/tutorial/targets";
import { usePillTray } from "@/shared/ui/PillTray";
import styles from "./ProductionOverlay.module.css";

/* Grafika tła (podmienna, w `assets/extra/`, serwowana pod `/static`); brak pliku = gwiazdy + ciemne tło. */
const BACKDROP = 'url("/static/extra/production_bg.jpg"), url("/static/extra/starfield.png")';

const fmt = (n: number) => (Number.isInteger(n) ? String(n) : n.toFixed(1));

function ProductionWindow({ view }: { view: ProductionBody }) {
  const gameData = useGameData();
  const look = usePlayerLook();
  const notice = useAppStore((s) => s.notice);
  const clearNotice = useAppStore((s) => s.clearNotice);
  const setHidden = useAppStore((s) => s.setProductionHidden);
  const { produce, tacticalNextStep } = useBoardEditor();
  const queryClient = useQueryClient();
  const grant = view.grant;
  const [busy, setBusy] = useState(false);
  const [cart, setCart] = useState<CartLine[]>([]);
  const [zone, setZone] = useState<string | null>(null);
  // Pusta rezerwa: wybrane przez gracza jednostki do zdjęcia z planszy (typ → źródła).
  const [boardPicks, setBoardPicks] = useState<Record<string, string[]>>({});
  // null = płatność automatyczna (liczona z koszyka); ręczny wybór planet/TG ją zastępuje.
  const [manual, setManual] = useState<Payment | null>(null);
  // Amalgamation (RULES.md 62.17): sztuki produkowane za przechwycone jednostki zamiast zasobów.
  const [picks, setPicks] = useState<CapturedPick>({});
  // PAX Integrated Economy: which cart lines go to an adjacent system (and where).
  const [adjacentMarks, setAdjacentMarks] = useState<AdjacentMark[]>([]);

  const player = view.faction ? look(view.faction) : null;
  const systemNameOf = (position: string) => {
    const t = gameData?.tiles?.[position];
    return t ? (getTileById(t.systemId)?.name ?? position) : position;
  };
  const systemName = systemNameOf(view.position);
  const nameOf = (id: string) =>
    id === SPACE
      ? "Space"
      : (view.planets.find((p) => p.planet === id)?.name ?? getPlanetData(id)?.name ?? id);

  const activeZone =
    zone && view.groundZones.includes(zone) ? zone : (view.groundZones[0] ?? null);
  const zoneChoices = view.groundZones;

  const queued = slotsUsed(view, cart);
  const free = Math.max(0, view.remaining - queued);
  // 2-for-1 units whose next copies cost nothing, from the same rules as the + button.
  const freeExtras = freeExtra(view, cart, activeZone);
  // Integrated Economy: zamiast slotów jest limit łącznego kosztu (zasoby planety).
  const costCap = grant?.maxCost ?? null;
  // Zniżki (RULES.md 57): hooki (Sarween Tools) działają od razu, AI Development Algorithm
  // tylko gdy gracz świadomie go wyczerpie przełącznikiem.
  const [useAida, setUseAida] = useState(false);
  const aidaOn = useAida && view.aida?.ready === true && queued > 0;
  // PAX Sarween Tools second clause (T-0110): exhaust for -1 per home-system dock.
  const [useSarween, setUseSarween] = useState(false);
  const sarweenOn = useSarween && view.sarween?.ready === true && queued > 0;
  // Tungstantus (RULES.md 62.18): 1 TG zdobyty PRZED zapłatą - można go wydać na te jednostki.
  // „Auto” = włączone; gracz może wyłączyć przełącznikiem.
  const [useCommanderTg, setUseCommanderTg] = useState(true);
  const commanderTg = useCommanderTg && !!view.commanderTradeGood && queued > 0 ? 1 : 0;
  // Xander (RULES.md 62.25): never preselected; the opt-in is for this one payment.
  const [useCommodities, setUseCommodities] = useState(false);
  const lendable = view.commodities ?? 0;
  const tradeGoods = view.tradeGoods + commanderTg + (useCommodities ? lendable : 0);
  const amalgam = trimPicks(picks, cart);
  // PAX Integrated Economy: marks kept only for units still in the order and within the room this
  // order has left (`allowance - placed`: an earlier order of this PRODUCTION use spent the rest).
  const ieRoom = Math.max(
    0,
    (view.integratedEconomy?.allowance ?? 0) - (view.integratedEconomy?.placed ?? 0),
  );
  const adjacent = trimMarks(adjacentMarks, cart, ieRoom);
  const rawCost = cartCost(view.units, paidCart(cart, amalgam));
  // Units produced without spending resources (Navarch Feng): their cost leaves the total.
  const freeDiscounts = (view.freeTypes ?? [])
    .map((free) => ({
      name: free.name,
      amount: cartCost(
        view.units,
        paidCart(cart, amalgam).filter((line) => line.baseType === free.baseType),
      ),
    }))
    .filter((d) => d.amount > 0);
  const freeCost = freeDiscounts.reduce((sum, d) => sum + d.amount, 0);
  const cost =
    queued > 0
      ? Math.max(
          0,
          rawCost - freeCost - (view.costReduction ?? 0) - (aidaOn ? (view.aida?.discount ?? 0) : 0) - (sarweenOn ? (view.sarween?.discount ?? 0) : 0),
        )
      : rawCost;
  // Zniżki do wyraźnego pokazania: każda z nazwą karty (z danych), AIDA tylko gdy włączona.
  const discounts = [
    ...freeDiscounts,
    ...(view.costReductionSources ?? []),
    ...(aidaOn && view.aida ? [{ name: "AI Development Algorithm", amount: view.aida.discount }] : []),
    ...(sarweenOn && view.sarween ? [{ name: "Sarween Tools (exhausted)", amount: view.sarween.discount }] : []),
  ];
  const discounted = queued > 0 && cost < rawCost;
  const funds = fundsTotal({ ...view, tradeGoods });
  const payment = useMemo<Payment>(
    () => manual ?? autoPay(view.planets, tradeGoods, cost, view.tradeGoodValue),
    [manual, view.planets, tradeGoods, cost],
  );
  const paid = paymentTotal(view.planets, payment, view.tradeGoodValue);
  const short = Math.max(0, cost - paid);
  const wasted = Math.max(0, paid - cost);
  const canProduce = queued > 0 && short === 0 && !busy;
  const costState =
    queued === 0 ? "empty" : short > 0 ? "short" : wasted > 0 ? "surplus" : "ok";
  // Myśliwce z koszyka trafiają do przestrzeni i zajmują capacity (dok: do N nie liczy się).
  const queuedFighters = countOf(cart, "fighter");
  // Statki z koszyka liczone do fleet pool (bez myśliwców) - do ostrzeżenia o przekroczeniu.
  const queuedShips = cart.reduce((n, l) => {
    const u = view.units.find((x) => x.baseType === l.baseType);
    return u?.placement === "space" && u.baseType !== "fighter" ? n + l.count : n;
  }, 0);

  const run = async (fn: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    try {
      await fn();
    } catch {
      // Powód (422) pokazuje panel komunikatów (post() → notice).
    } finally {
      setBusy(false);
    }
  };

  const add = (unit: ProductionUnit, delta: number) => {
    const target = unit.placement === "space" ? SPACE : activeZone;
    if (!target) return;
    setCart((c) => bumpCart(c, unit.baseType, target, delta));
  };

  const togglePlanet = (planet: string) => {
    const base = payment;
    const has = base.planets.includes(planet);
    setManual({
      planets: has ? base.planets.filter((p) => p !== planet) : [...base.planets, planet],
      tradeGoods: base.tradeGoods,
    });
  };
  const setTradeGoods = (delta: number) => {
    const next = Math.min(tradeGoods, Math.max(0, payment.tradeGoods + delta));
    setManual({ planets: payment.planets, tradeGoods: next });
  };

  const submit = () =>
    run(async () => {
      if (!view.faction) return;
      await produce(
        view.faction,
        cart.map((l, i) => ({
          baseType: l.baseType,
          count: l.count,
          zone: l.zone,
          // Źródła z planszy liczą się na typ - dokładamy je do pierwszej pozycji tego typu.
          sources:
            cart.findIndex((x) => x.baseType === l.baseType) === i
              ? (boardPicks[l.baseType] ?? [])
              : [],
        })),
        {
          planets: payment.planets,
          tradeGoods: payment.tradeGoods,
          commoditiesAsTradeGoods: useCommodities,
        },
        aidaOn,
        amalgam,
        commanderTg > 0,
        sarweenOn,
        // PAX Integrated Economy: the produced units that go to adjacent systems.
        adjacentItems(adjacent),
      );
      setCart([]);
      setPicks({});
      setBoardPicks({});
      setManual(null);
      setUseAida(false);
      setUseCommodities(false);
      setAdjacentMarks([]);
    });

  const sorted = [...view.planets].sort(
    (a, b) =>
      Number(a.exhausted) - Number(b.exhausted) ||
      b.payValue - a.payValue ||
      a.name.localeCompare(b.name),
  );
  const readyRes = view.planets
    .filter((p) => !p.exhausted)
    .reduce((n, p) => n + p.payValue, 0);

  // Amalgamation: tylko przechwycone jednostki typów obecnych w koszyku.
  const amalgamRows = (view.captured ?? []).filter((r) => countOf(cart, r.baseType) > 0);

  const unitName = (baseType: string) =>
    view.units.find((u) => u.baseType === baseType)?.name ?? baseType;

  const ships = view.units.filter((u) => u.placement === "space");
  const ground = view.units.filter((u) => u.placement === "planet");

  const togglePick = (baseType: string, source: string) =>
    setBoardPicks((all) => {
      const picks = all[baseType] ?? [];
      return {
        ...all,
        [baseType]: picks.includes(source)
          ? picks.filter((s) => s !== source)
          : [...picks, source],
      };
    });

  const card = (base: ProductionUnit) => {
    const n = countOf(cart, base.baseType);
    const picks = boardPicks[base.baseType] ?? [];
    // Jednostki zdjęte z planszy powiększają rezerwę tego zamówienia (R_component_limitations).
    const u =
      base.reinforcements === null
        ? base
        : { ...base, reinforcements: base.reinforcements + picks.length };
    const blocked = whyNotAdd(view, cart, u, activeZone);
    const more = maxMore(view, cart, u, activeZone);
    const showSources =
      base.reinforcements !== null &&
      (base.boardSources?.length ?? 0) > 0 &&
      (n >= base.reinforcements || picks.length > 0);
    return (
      <div className={styles.unitCard} key={u.baseType} data-active={n > 0 || undefined}>
        <div className={styles.unitSprite}>
          <Unit
            unitType={u.asyncId}
            colorAlias={player?.colorAlias ?? "gry"}
            faction={view.faction ?? undefined}
            scaleSprite
          />
        </div>
        {/* max+N sits in flow after the name (T-0499 J): a long name wraps above it
            instead of running underneath an absolutely-placed badge. T-0565 attempt 2: the name
            row spans the card, the figures and the stepper share the row under it. */}
        <span className={styles.nameLine}>
          <b className={styles.unitName}>{u.name}</b>
          <span
            className={styles.maxBadge}
            title="How many more you can add right now"
          >
            max +{more}
          </span>
        </span>
        <div className={styles.unitInfo}>
          <span className={styles.costLine} title="Resource cost">
            <b>{fmt(u.cost)}</b>
            <i>res{u.unitsPerCost > 1 ? ` for ${u.unitsPerCost}` : ""}</i>
          </span>
          <small className={styles.onBoard}>
            On board: {u.onBoard}
            {n > 0 ? ` (+${n})` : ""}
          </small>
          <small className={styles.reinf}>
            {u.reinforcements === null
              ? "Tokens: no limit"
              : `Reserve: ${u.reinforcements - n}/${u.reinforcements}`}
          </small>
        </div>
        <div className={styles.stepper}>
          <button
            type="button"
            className={styles.stepBtn}
            disabled={n === 0 || busy}
            onClick={() => add(u, -1)}
            aria-label={`Fewer ${u.name}`}
          >
            <IconMinus size={18} />
          </button>
          <b className={styles.stepVal}>{n}</b>
          <button
            type="button"
            className={styles.stepBtn}
            disabled={blocked !== null || busy}
            title={blocked ?? `Add ${u.name}`}
            onClick={() => add(u, 1)}
            aria-label={`More ${u.name}`}
          >
            <IconPlus size={18} />
          </button>
        </div>
        {blocked && n === 0 && <small className={styles.why}>{blocked}</small>}
        {showSources && (
          <div className={styles.boardSources} role="group" aria-label={`Take ${u.name} from the board`}>
            <small>Reserve empty - take from the board (no command token there):</small>
            {base.boardSources?.map((src) => (
              <button
                key={src.value}
                type="button"
                className={styles.sourceChip}
                aria-pressed={picks.includes(src.value)}
                disabled={busy}
                onClick={() => togglePick(base.baseType, src.value)}
              >
                {src.label.replace(/^Take from /, "")}
              </button>
            ))}
          </div>
        )}
      </div>
    );
  };

  // T-0565 (SHELL_REVIEW SC-12..16, AG-26): the shared scene shell owns the top-bar / banner
  // clearance, the hand-dock reserve, centring and the one outer scroll (+ its cue). `.window` is
  // its only panel: it hugs its content at 1920 and shrinks to the free area at 1366, where each
  // column scrolls in its own box with a "More below" strip under it (`ScrollPanel`). The granted
  // window keeps its layer through `.overlay[data-grant-window]` (guarded in zIndexVariables.test).
  return (
    <FullscreenWindow
      layout="scene"
      className={styles.overlay}
      {...tutorialTarget("production")}
      // The cart, read by the live guide (no store holds it): units picked, not yet built.
      data-tour-cart={queued}
      // Okno pełnoekranowe: dok ręki zwija się do paska, a okno rezerwuje pod nim miejsce.
      data-fullscreen-overlay=""
      // Produkcja przyznana kartą (T-0440) - także w trakcie walki - leży na warstwie
      // --z-grant-window: jej właściciel działa tutaj, a bitwa może wciąż wisieć pod spodem.
      data-grant-window={grant ? "" : undefined}
      label={`Production in ${systemName}`}
      style={
        { "--att-rgb": player?.rgb ?? "148 163 184", "--prod-backdrop": BACKDROP } as CSSProperties
      }
    >
      <div className={styles.window}>
      <header className={styles.topBar}>
        <span className={styles.title}>
          <IconBuildingFactory2 size={18} aria-hidden="true" />
          {grant ? grant.source : "Production"}
          <small>
            {view.position} · {systemName}
          </small>
        </span>
        <span className={styles.topStats}>
          {costCap == null ? (
            <span className={styles.stat}>
              <b>{view.remaining}</b> slots left
            </span>
          ) : (
            <span className={styles.stat} data-bad={cost > costCap || undefined}>
              Cost limit <b>{fmt(cost)}</b> / <b>{fmt(costCap)}</b>
            </span>
          )}
          <span
            className={styles.stat}
            title={
              grant?.influenceAsResources
                ? "Ready planets (resources or influence, whichever is higher) + trade goods"
                : "Ready resources + trade goods"
            }
          >
            <b>{readyRes}</b> {grant?.influenceAsResources ? "res/inf" : "res"} +{" "}
            <img className={styles.tgIcon} src="/tg.png" alt="Trade goods" />{" "}
            <b>{tradeGoods}</b>
          </span>
          <span className={styles.stat} data-kind="cost" data-bad={short > 0 || undefined}>
            Order cost {discounted && <s className={styles.oldCost}>{fmt(rawCost)}</s>}{" "}
            <b>{fmt(cost)}</b>
          </span>
        </span>
        <span className={styles.topActions}>
          {view.faction && (
            <span className={styles.player}>
              <CircularFactionIcon faction={view.faction} size={22} />
              {player?.name}
            </span>
          )}
          <button
            type="button"
            className={buttonClass("default", "sm")}
            onClick={() => setHidden(true)}
            title="Hide the window and look at the map"
          >
            <IconMinimize size={14} aria-hidden="true" /> Hide
          </button>
        </span>
      </header>

      {notice && (
        <div className={styles.notice} data-kind={notice.kind} role="alert">
          <span>{notice.text}</span>
          <button type="button" onClick={clearNotice} aria-label="Dismiss">
            ×
          </button>
        </div>
      )}

      <p className={styles.hint}>
        {grant && costCap != null
          ? `${grant.source}: produce any number of units; their combined cost may not exceed ${fmt(costCap)} (the planet's resource value). You still pay the normal cost. Ground forces go on that planet, ships to space. This is optional.`
          : grant
          ? `${grant.source}: produce ${grant.units} ${grant.shipsOnly ? "ship" : "unit"} in this system. ${
              grant.influenceAsResources
                ? "A planet's influence counts as resources (a planet pays with one or the other). "
                : ""
            }Ground forces go on a planet you control here, or to space. This is optional.`
          : "Pay with ready planets and trade goods (overpay is lost). Capped by system PRODUCTION; ground forces require a producing unit on that planet."}
      </p>

      {/* Technologie działające w produkcji (Sarween Tools, AI Development Algorithm...). */}
      <ActiveTechs context="production" faction={view.faction} className={styles.techRow} />
      {/* Trade Convoys (PAX): the note is playable before the first unit of this production. */}
      <TradeConvoysPrompt playerId={view.playerId} disabled={busy} />
      {discounts.length > 0 && (
        <div className={styles.discountRow} role="status" aria-label="Cost discounts">
          {discounts.map((d) => (
            <span className={styles.discountBadge} key={d.name}>
              <b>−{fmt(d.amount)}</b> {d.name}
            </span>
          ))}
          <small>
            {queued > 0
              ? "applied to the combined cost of this order"
              : "will reduce the combined cost of your order"}
          </small>
        </div>
      )}

      <div className={styles.grid}>
        {/* --- Pojemność produkcji --- */}
        <ScrollPanel aria-label="Production capacity">
          <h3>Capacity</h3>
          {costCap != null ? (
            <>
              <div className={styles.slotsHead}>
                <b>{fmt(Math.max(0, costCap - rawCost))}</b>
                <span>of {fmt(costCap)} cost left (no limit on the number of units)</span>
              </div>
              <progress
                value={Math.min(rawCost, costCap)}
                max={Math.max(costCap, 1)}
                aria-label={`Order cost ${fmt(rawCost)} of ${fmt(costCap)}`}
              />
            </>
          ) : (
            <>
              <div className={styles.slotsHead}>
                <b>{free}</b>
                <span>more units can be produced</span>
              </div>
              <div className={styles.slots} role="img" aria-label={`${view.used} used, ${queued} queued, ${free} free of ${view.limit}`}>
                {Array.from({ length: view.limit }, (_, i) => {
                  const state =
                    i < view.used ? "used" : i < view.used + queued ? "queued" : "free";
                  return (
                    <span className={styles.slot} data-state={state} key={i}>
                      {state === "used" && <IconCheck size={14} aria-hidden="true" />}
                    </span>
                  );
                })}
              </div>
              <div className={styles.legend}>
                <span data-state="used">built {view.used}</span>
                <span data-state="queued">queued {queued}</span>
                <span data-state="free">free {free}</span>
              </div>
            </>
          )}

          <FleetPoolWarning extra={queuedShips} extraFighters={queuedFighters} />

          <h4>{grant ? "Granted production" : "Producing units"}</h4>
          <div className={styles.producers}>
            {grant && (
              <span className={styles.empty}>
                Limit comes from the card, not from PRODUCTION values.
              </span>
            )}
            {!grant && view.producers.length === 0 && (
              <span className={styles.empty}>No unit with PRODUCTION in this system.</span>
            )}
            {(grant ? [] : view.producers).map((p) => (
              <div className={styles.producer} key={`${p.zone}-${p.baseType}`}>
                <span className={styles.producerSprite}>
                  <ProducerIcon
                    producer={p}
                    colorAlias={player?.colorAlias ?? "gry"}
                    faction={view.faction ?? undefined}
                  />
                </span>
                <span className={styles.producerText}>
                  <b>
                    {p.count > 1 ? `${p.count}× ` : ""}
                    {p.name}
                  </b>
                  <small>
                    {p.zone === SPACE ? "in space" : `on ${nameOf(p.zone)}`}
                    {p.count > 1 ? ` · PRODUCTION ${p.perUnit} each` : ""}
                  </small>
                  {p.forbids.length > 0 && (
                    <span className={styles.forbid}>
                      can&apos;t produce {p.forbids.map(unitName).join(", ")}
                    </span>
                  )}
                </span>
                <span className={styles.producerVal} title="PRODUCTION value">
                  {p.value}
                </span>
              </div>
            ))}
          </div>

          {!grant && view.producers.length > 1 && (
            <p className={styles.producerNote}>
              Each line is a separate PRODUCTION ability. Their values add up to the limit, but
              each keeps its own restrictions.
            </p>
          )}

          {view.blockaded && (
            <p className={styles.warn}>
              Enemy ships in the system: you cannot produce ships, only ground forces.
            </p>
          )}

          {zoneChoices.length > 0 && (
            <>
              <h4>Place ground forces on</h4>
              <div className={styles.zones}>
                {zoneChoices.map((z) => (
                  <button
                    type="button"
                    key={z}
                    className={styles.zoneChip}
                    data-active={z === activeZone || undefined}
                    aria-pressed={z === activeZone}
                    onClick={() => setZone(z)}
                  >
                    {nameOf(z)}
                  </button>
                ))}
              </div>
            </>
          )}

          {/* PAX Integrated Economy: production in the home system may send units next door. */}
          <IntegratedEconomySection
            view={view}
            cart={cart}
            marks={adjacent}
            onChange={setAdjacentMarks}
            systemName={systemNameOf}
            planetName={nameOf}
            colorAlias={player?.colorAlias ?? "gry"}
            disabled={busy}
          />
        </ScrollPanel>

        {/* --- Jednostki --- */}
        <ScrollPanel aria-label="Units" {...tutorialTarget("production-units")}>
          <h3>Units</h3>
          <h4>Ships · space</h4>
          <div className={styles.units}>{ships.map(card)}</div>
          {ground.length > 0 && (
            <>
              <h4>
                Ground forces · {activeZone ? nameOf(activeZone) : "no place"}
              </h4>
              <div className={styles.units}>{ground.map(card)}</div>
            </>
          )}
        </ScrollPanel>

        {/* --- Fundusze --- */}
        <ScrollPanel aria-label="Funds" {...tutorialTarget("production-funds")}>
          <h3>Funds</h3>
          <div className={styles.fundsHead}>
            <b>{funds}</b>
            <span>to spend</span>
            <AutoButton
              onClick={() => setManual(null)}
              pressed={manual === null}
              title="Let the engine pick the cheapest payment"
            />
          </div>
          <div className={styles.planets}>
            {sorted.length === 0 && <span className={styles.empty}>You control no planets.</span>}
            {sorted.map((p) => {
              const chosen = payment.planets.includes(p.planet);
              // Te same karty planet co w strefach graczy; wyczerpanej nie da się wybrać.
              const pickable = !p.exhausted && !busy;
              return (
                <div
                  className={styles.planetSlot}
                  key={p.planet}
                  data-here={p.inActiveSystem || undefined}
                >
                  <PlanetCard
                    planetId={p.planet}
                    isExhausted={p.exhausted}
                    values={{ resources: p.resources, influence: p.influence }}
                    picked={chosen}
                    onPick={pickable ? () => togglePlanet(p.planet) : undefined}
                  />
                  {p.inActiveSystem && <small>here</small>}
                </div>
              );
            })}
          </div>

          <div className={styles.tgRow}>
            <span className={styles.tgLabel}>
              <img className={styles.tgIcon} src="/tg.png" alt="" aria-hidden="true" /> Trade goods
            </span>
            <span className={styles.stepper}>
              <button
                type="button"
                className={styles.stepBtn}
                disabled={payment.tradeGoods === 0 || busy}
                onClick={() => setTradeGoods(-1)}
                aria-label="Spend fewer trade goods"
              >
                <IconMinus size={18} />
              </button>
              <b className={styles.stepVal}>{payment.tradeGoods}</b>
              <button
                type="button"
                className={styles.stepBtn}
                disabled={payment.tradeGoods >= tradeGoods || busy}
                onClick={() => setTradeGoods(1)}
                aria-label="Spend more trade goods"
              >
                <IconPlus size={18} />
              </button>
            </span>
            <small>of {tradeGoods}</small>
          </div>
          <CommoditiesSwitch
            available={lendable}
            checked={useCommodities}
            disabled={busy}
            onChange={(next) => {
              setUseCommodities(next);
              setManual(null);
            }}
          />

          <p className={styles.payLine} data-bad={short > 0 || undefined}>
            Paying <b>{paid}</b> of <b>{fmt(cost)}</b> needed
          </p>
        </ScrollPanel>
      </div>

      <footer className={styles.dock}>
        <section className={styles.queue} aria-label="Order">
          <h4>Order</h4>
          {cart.length === 0 ? (
            <span className={styles.empty}>Nothing queued. Add units above.</span>
          ) : (
            <div className={styles.chips}>
              {cart.map((l) => {
                const u = view.units.find((x) => x.baseType === l.baseType);
                return (
                  <span className={styles.chip} key={`${l.baseType}-${l.zone}`}>
                    <b>{l.count}×</b> {u?.name ?? l.baseType}
                    <small>{l.zone === SPACE ? "space" : nameOf(l.zone)}</small>
                    <button
                      type="button"
                      onClick={() => setCart((c) => bumpCart(c, l.baseType, l.zone, -l.count))}
                      aria-label={`Remove ${u?.name ?? l.baseType} from the order`}
                    >
                      ×
                    </button>
                  </span>
                );
              })}
            </div>
          )}
          {amalgamRows.length > 0 && (
            <div className={styles.chips} aria-label="Amalgamation">
              <small>Amalgamation · return captured units instead of resources:</small>
              {amalgamRows.map((row) => {
                const used = amalgam[row.baseType]?.[row.owner] ?? 0;
                const room = countOf(cart, row.baseType) - capturedFor(amalgam, row.baseType);
                const unit = view.units.find((u) => u.baseType === row.baseType);
                const label = `${unit?.name ?? row.baseType}${row.owner === "token" ? " token" : ""}`;
                const bump = (delta: number) =>
                  setPicks((p) => {
                    const owners = { ...(p[row.baseType] ?? {}) };
                    owners[row.owner] = Math.max(0, (owners[row.owner] ?? 0) + delta);
                    return { ...p, [row.baseType]: owners };
                  });
                return (
                  <span className={styles.chip} key={`${row.baseType}-${row.owner}`}>
                    <Unit
                      unitType={unit?.asyncId ?? row.baseType}
                      colorAlias={getColorAlias(row.color ?? undefined)}
                      faction={row.faction ?? undefined}
                      scaleSprite
                    />
                    <b>{used}</b>/{row.count} {label}
                    <button
                      type="button"
                      disabled={busy || used <= 0}
                      onClick={() => bump(-1)}
                      aria-label={`Return one captured ${label} less`}
                    >
                      <IconMinus size={12} aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      disabled={busy || used >= row.count || room <= 0}
                      onClick={() => bump(1)}
                      aria-label={`Return one more captured ${label}`}
                    >
                      <IconPlus size={12} aria-hidden="true" />
                    </button>
                  </span>
                );
              })}
            </div>
          )}
        </section>
        <div className={styles.costBox} data-state={costState} aria-live="polite">
          <span className={styles.costLabel}>Total cost</span>
          <span className={styles.costValue}>
            {discounted && <s className={styles.oldCost}>{fmt(rawCost)}</s>}
            <b>{fmt(cost)}</b>
            <i>res</i>
          </span>
          {discounted && (
            <span className={styles.costDiscount}>
              −{fmt(rawCost - cost)} discount
            </span>
          )}
          <span className={styles.costStatus}>
            {costState === "short" && <IconAlertTriangle size={14} aria-hidden="true" />}
            {costState === "ok" && <IconCheck size={14} aria-hidden="true" />}
            {costState === "surplus" && <IconInfoCircle size={14} aria-hidden="true" />}
            {costState === "empty" && "Nothing queued"}
            {costState === "short" && `Short by ${fmt(short)}`}
            {costState === "ok" && "Fully covered"}
            {costState === "surplus" && `${fmt(wasted)} surplus is lost`}
          </span>
          {freeExtras.length > 0 && (
            <span className={styles.costDiscount}>
              {freeExtras
                .map((e) => `${e.count} more ${e.unit.name} costs nothing`)
                .join(" · ")}
            </span>
          )}
        </div>
        <div className={styles.dockActions}>
          <button
            type="button"
            className={buttonClass("default", "lg")}
            disabled={cart.length === 0 || busy}
            onClick={() => {
              setCart([]);
              setPicks({});
              setAdjacentMarks([]);
              setManual(null);
            }}
          >
            <IconTrash size={14} aria-hidden="true" /> Clear
          </button>
          {view.commanderTradeGood && (
            <ToggleChip
              size="xs"
              label={`${view.commanderTradeGood}: gain 1 trade good`}
              checked={useCommanderTg}
              onChange={(event) => setUseCommanderTg(event.currentTarget.checked)}
              disabled={busy}
            />
          )}
          {view.aida?.ready && !grant && (
            <ToggleChip
              size="xs"
              label={`Exhaust AI Development Algorithm (-${view.aida.discount} cost)`}
              checked={useAida}
              onChange={(event) => setUseAida(event.currentTarget.checked)}
              disabled={busy}
            />
          )}
          {view.sarween?.ready && (!grant || view.standalone) && (
            <ToggleChip
              size="xs"
              label={`Exhaust Sarween Tools (-${view.sarween.discount} cost)`}
              checked={useSarween}
              onChange={(event) => setUseSarween(event.currentTarget.checked)}
              disabled={busy}
            />
          )}
          <button
            type="button"
            className={buttonClass("primary", "lg")}
            {...tutorialTarget("production-build")}
            disabled={!canProduce}
            onClick={() => void submit()}
          >
            <IconBuildingFactory2 size={14} aria-hidden="true" />
            {queued > 0 ? `Produce ${queued} for ${fmt(cost)}` : "Produce"}
          </button>
          {grant || view.standalone ? (
            <button
              type="button"
              className={buttonClass(queued > 0 ? "default" : "primary", "lg")}
              disabled={busy || queued > 0}
              title={
                queued > 0
                  ? "Produce or clear the order first"
                  : view.standalone
                    ? "Close the production and continue"
                    : "Do not produce"
              }
              onClick={() =>
                void run(async () => {
                  await skipProductionGrant();
                  void queryClient.invalidateQueries({ queryKey: ["exploration"] });
                })
              }
            >
              {view.standalone ? "Finish production" : "Skip production"}{" "}
              <IconArrowRight size={14} aria-hidden="true" />
            </button>
          ) : (
            <button
              type="button"
              className={buttonClass(queued > 0 ? "default" : "primary", "lg")}
              {...tutorialTarget("production-finish")}
              disabled={busy || queued > 0}
              title={queued > 0 ? "Produce or clear the order first" : "Finish the tactical action"}
              onClick={() => void run(tacticalNextStep)}
            >
              Finish action <IconArrowRight size={14} aria-hidden="true" />
            </button>
          )}
        </div>
      </footer>
      </div>
    </FullscreenWindow>
  );
}

/**
 * One production column (T-0565): the cut-corner frame hugs its content and, when the free area
 * is shorter, its inner box scrolls. A "More below" strip (ds `MoreBelowCue` + `useMoreBelow`)
 * is its own row UNDER the box - never over a unit card or a planet tile (the T-0564 pattern) -
 * and exists only while content sits below the fold, so a short column and a column scrolled to
 * its end carry no empty band. The strip height lives only in the CSS (`.cueStrip`).
 * No oscillation (attempt 2): `useMoreBelow` re-measures after every render, on scroll and on a
 * resize of the box. Showing the strip only shrinks the box, so "more below" stays true; hiding
 * it only grows the box, so "more below" stays false - each toggle confirms itself.
 */
function ScrollPanel({
  children,
  ...rest
}: { children: ReactNode; "aria-label": string } & HTMLAttributes<HTMLElement>) {
  const box = useRef<HTMLDivElement>(null);
  const [more, scrollOn] = useMoreBelow(box);
  return (
    <section className={styles.panel} {...rest}>
      <div ref={box} className={styles.panelScroll}>
        {children}
      </div>
      {more ? (
        <div className={styles.cueStrip}>
          <MoreBelowCue onClick={scrollOn} />
        </div>
      ) : null}
    </section>
  );
}

/**
 * Okno PRODUKCJI (RULES.md 33.3) - pełnoekranowe, otwiera się samo w kroku PRODUCTION akcji
 * taktycznej. Pokazuje ile jednostek można zbudować (sloty), czym płacić (planety, TG) i prowadzi
 * zamówienie; walidację i płatność wykonuje silnik (`POST /tactical/produce`).
 */
export function ProductionOverlay() {
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  const queryClient = useQueryClient();
  const hidden = useAppStore((s) => s.productionHidden);
  const setHidden = useAppStore((s) => s.setProductionHidden);
  const grantOpen = gameState?.productionGrant != null;
  // Okno produkcji otwiera się w kroku PRODUCTION ALBO przy jednorazowej produkcji z karty
  // (Freelancers z eksploracji, RULES.md 46).
  const active = gameState?.tacticalStep === "PRODUCTION" || grantOpen;
  const { data: view } = useProductionView(active);
  // Only the producing player sees the window (network game) - watchers get "Waiting for X".
  const canActAs = useCanActAs();

  // Zmiana stanu gry (płatność, ruch innego gracza...) odświeża widok produkcji.
  useEffect(() => {
    if (active) {
      void queryClient.invalidateQueries({ queryKey: ["production"] });
      void queryClient.invalidateQueries({ queryKey: ["fleetPool"] });
    }
  }, [gameState, active, queryClient]);

  // Produkcja z karty otwiera okno od razu (gracz właśnie ją wybrał).
  useEffect(() => {
    if (grantOpen) setHidden(false);
  }, [grantOpen, setHidden]);

  // Poza krokiem PRODUCTION okno wraca do stanu zamkniętego - kolejna produkcja zaczyna się
  // od przycisku „Open production", a nie od okna wyskakującego samo.
  useEffect(() => {
    if (!active && !hidden) setHidden(true);
  }, [active, hidden, setHidden]);

  // A production opened by a hero / card waits until its key moment has played (``diceGate``).
  const ready = useAfterDice(active && view?.active ? `${view.playerId}@${view.position}` : "");

  if (!active || !view?.active || !canActAs(view.playerId) || !ready) return null;
  if (hidden) {
    return <ReturnPill onOpen={() => setHidden(false)} />;
  }
  return <ProductionWindow key={view.position} view={view} />;
}

/**
 * "Open production": joins the shared pill tray (T-0457) next to minimized window pills, so it
 * never sits on top of them. A hidden grant window leaves this pill as the only way back in, so
 * it must stay above the battle window too (T-0440): the tray's layer (--z-minimized-pill) is.
 */
function ReturnPill({ onOpen }: { onOpen: () => void }) {
  const tray = usePillTray();
  if (!tray) return null;
  return createPortal(
    <button
      type="button"
      className={buttonClass("primary", "lg", styles.returnPill)}
      onClick={onOpen}
    >
      <IconBuildingFactory2 size={16} aria-hidden="true" />
      Open production
    </button>,
    tray,
  );
}

export default ProductionOverlay;

/** Ikona producenta: sprite jednostki, a dla planety/technologii/przełomu ich własny znak (bez pustego obrazka). */
export function ProducerIcon({
  producer,
  colorAlias,
  faction,
}: {
  producer: ProductionProducer;
  colorAlias: string;
  faction?: string;
}) {
  if (producer.kind === "technology") {
    const type = getTechData(producer.sourceId ?? "")?.types?.[0]?.toLowerCase();
    return type && ["biotic", "propulsion", "cybernetic", "warfare"].includes(type) ? (
      <TechSkipIcon techType={type as TechType} size={28} />
    ) : (
      <IconBuildingFactory2 size={26} aria-hidden="true" />
    );
  }
  if (producer.kind === "breakthrough") {
    // A breakthrough is a card, not a unit: its asyncId ("system") has no sprite.
    return <IconCards size={26} aria-hidden="true" />;
  }
  if (producer.kind === "planet" || producer.kind === "other") {
    return <IconPlanet size={26} aria-hidden="true" />;
  }
  return <Unit unitType={producer.asyncId} colorAlias={colorAlias} faction={faction} scaleSprite />;
}
