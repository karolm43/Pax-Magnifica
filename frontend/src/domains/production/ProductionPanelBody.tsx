import { CommoditiesSwitch } from "@/domains/offers/CommoditiesSwitch";
import { AutoButton } from "@/shared/ui/AutoButton/AutoButton";
import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type DragEvent,
  type ReactNode,
} from "react";
import { useParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import {
  IconArrowRight,
  IconBuildingFactory2,
  IconCards,
  IconCheck,
  IconMinus,
  IconPlanet,
  IconPlus,
  IconTrash,
} from "@tabler/icons-react";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useAfterDice } from "@/domains/dice/diceGate";
import { buttonClass, MoreBelowCue, ToggleChip, useMoreBelow } from "@/ds";
import { ActiveTechs } from "@/shared/ui/ActiveTechs/ActiveTechs";
import { useBoardEditor } from "@/api/useBoardEditor";
import { useAppStore } from "@/state/appStore";
import { PLANET_DRAG_TYPE, usePaymentBridge } from "@/state/paymentBridge";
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
  orderCost,
  paymentTotal,
  whyNotAdd,
  type CartLine,
  type Payment,
  type Pricing,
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
import styles from "./ProductionPanelBody.module.css";

const fmt = (n: number) => (Number.isInteger(n) ? String(n) : n.toFixed(1));

/**
 * Production body (RULES.md 33.3): the capacity/producers, unit grid, funds (planets + trade
 * goods), order and a single finish control. The tactical PRODUCTION step and a granted
 * production share it. `scene` (desktop, T-0877) lays the same parts out over the whole screen:
 * what produces on the left, the units in the middle, the order and its payment on the right,
 * the two sides standing beside the hand. Without it they are one column in the action panel (phone).
 * `onMapPick` tells the scene that the map is needed for a destination.
 *
 * The selection state (`manual` / `setManual`, the effective `payment` and `togglePlanet`) lives
 * in one place and is registered with the hand-dock payment bridge (T-0589), so planet cards
 * spent from the hand toggle the same payment as the planet cards here.
 */
export function ProductionPanelBody({
  view,
  scene = false,
  away = false,
  onMapPick,
}: {
  view: ProductionBody;
  scene?: boolean;
  /** The scene is stepped aside (hidden, or a map pick owns the map): stay mounted with the order
   *  and its picks, but register no hand payment - the hand must not pay for a window nobody sees. */
  away?: boolean;
  onMapPick?: (picking: boolean) => void;
}) {
  const catalogue = useRef<HTMLDivElement>(null);
  const [more, scrollOn] = useMoreBelow(catalogue);
  const gameData = useGameData();
  const look = usePlayerLook();
  const notice = useAppStore((s) => s.notice);
  const clearNotice = useAppStore((s) => s.clearNotice);
  const { produce, tacticalNextStep } = useBoardEditor();
  const queryClient = useQueryClient();
  const grant = view.grant;
  const standalone = view.standalone === true;
  const [busy, setBusy] = useState(false);
  const busyRef = useRef(false);
  const [cart, setCart] = useState<CartLine[]>([]);
  const [zone, setZone] = useState<string | null>(null);
  // Empty reserve: units picked by the player to take from the board (type -> sources).
  const [boardPicks, setBoardPicks] = useState<Record<string, string[]>>({});
  // null = automatic payment (computed from the cart); a manual planet/TG pick replaces it.
  const [manual, setManual] = useState<Payment | null>(null);
  // Amalgamation (RULES.md 62.17): units built by returning captured units instead of resources.
  const [picks, setPicks] = useState<CapturedPick>({});
  // PAX Integrated Economy: which cart lines go to an adjacent system (and where).
  const [adjacentMarks, setAdjacentMarks] = useState<AdjacentMark[]>([]);

  const player = view.faction ? look(view.faction) : null;
  const systemNameOf = (position: string) => {
    const t = gameData?.tiles?.[position];
    return t ? (getTileById(t.systemId)?.name ?? position) : position;
  };
  const nameOf = (id: string) =>
    id === SPACE
      ? "Space"
      : (view.planets.find((p) => p.planet === id)?.name ?? getPlanetData(id)?.name ?? id);

  const activeZone =
    zone && view.groundZones.includes(zone) ? zone : (view.groundZones[0] ?? null);
  const zoneChoices = view.groundZones;

  const queued = slotsUsed(view, cart);
  const free = Math.max(0, view.remaining - queued);
  // Integrated Economy: instead of slots the limit is the combined cost (planet resources).
  const costCap = grant?.maxCost ?? null;
  // Discounts (RULES.md 57): hooks (Sarween Tools) apply at once, AI Development Algorithm
  // only when the player deliberately exhausts it with the toggle.
  const [useAida, setUseAida] = useState(false);
  // T-0805: the toggles/commander TG feed the pricing even with an empty cart, so they can make
  // the FIRST unit affordable (an empty order still costs 0 in `orderCost`).
  const aidaOn = useAida && view.aida?.ready === true;
  // PAX Sarween Tools second clause (T-0110): exhaust for -1 per home-system dock.
  const [useSarween, setUseSarween] = useState(false);
  const sarweenOn = useSarween && view.sarween?.ready === true;
  // Tungstantus (RULES.md 62.18): 1 TG gained BEFORE payment - can be spent on these units.
  // "Auto" = on; the player can switch it off.
  const [useCommanderTg, setUseCommanderTg] = useState(true);
  const commanderTg = useCommanderTg && !!view.commanderTradeGood ? 1 : 0;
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
  // Server combined-cost cap (Integrated Economy) counts the printed cost of ALL orders.
  const printedCost = cartCost(view.units, cart);
  // T-0805: one effective cost / funds pair feeds the display and every add check (the server's
  // `order_cost` plus the window's toggles, commander TG and commodities).
  const funds = fundsTotal({ ...view, tradeGoods });
  const discount =
    (aidaOn ? (view.aida?.discount ?? 0) : 0) +
    (sarweenOn ? (view.sarween?.discount ?? 0) : 0);
  const pricing: Pricing = {
    cost: (lines) =>
      orderCost(view, lines, { discount, picks: trimPicks(picks, lines) }),
    funds,
  };
  const cost = pricing.cost(cart);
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
  // Discounts to show explicitly: each with its card's name (from data), AIDA only when on.
  const discounts = [
    ...freeDiscounts,
    ...(view.costReductionSources ?? []),
    ...(grant?.costOverride != null && cost < rawCost
      ? [{ name: grant.source, amount: rawCost - cost }]
      : []),
    ...(view.freeCost && cost < rawCost
      ? [{ name: "Cost reduced to 0", amount: rawCost - cost }]
      : []),
    ...(aidaOn && view.aida ? [{ name: "AI Development Algorithm", amount: view.aida.discount }] : []),
    ...(sarweenOn && view.sarween ? [{ name: "Sarween Tools (exhausted)", amount: view.sarween.discount }] : []),
  ];
  // T-0805: the old-cost strikethrough and footer discount only when a named discount explains it.
  const discounted = queued > 0 && cost < rawCost && discounts.length > 0;
  // 2-for-1 units whose next copies cost nothing, from the same rules as the + button.
  const freeExtras = freeExtra(view, cart, activeZone, pricing);
  const payment = useMemo<Payment>(
    () => manual ?? autoPay(view.planets, tradeGoods, cost, view.tradeGoodValue),
    [manual, view.planets, tradeGoods, cost, view.tradeGoodValue],
  );
  const paid = paymentTotal(view.planets, payment, view.tradeGoodValue);
  const short = Math.max(0, cost - paid);
  const wasted = Math.max(0, paid - cost);
  const canProduce = queued > 0 && short === 0 && !busy;
  const costState =
    queued === 0 ? "empty" : short > 0 ? "short" : wasted > 0 ? "surplus" : "ok";
  // Fighters from the cart go to space and use capacity (dock: up to N does not count).
  const queuedFighters = countOf(cart, "fighter");
  // Ships from the cart count toward the fleet pool (fighters excluded) - for the warning.
  const queuedShips = cart.reduce((n, l) => {
    const u = view.units.find((x) => x.baseType === l.baseType);
    return u?.placement === "space" && u.baseType !== "fighter" ? n + l.count : n;
  }, 0);

  const run = async (fn: () => Promise<void>) => {
    // Synchronous guard: a same-tick double click cannot post twice.
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    try {
      await fn();
    } catch {
      // The reason (422) is shown by the notice panel (post() -> notice).
    } finally {
      busyRef.current = false;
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
  // Paying with planets from the hand dock (T-0589): the same pickable planets and toggle the
  // cards in the Funds section use.
  const pickablePlanetIds = view.planets
    .filter((p) => !p.exhausted && !busy)
    .map((p) => p.planet);
  usePaymentBridge(
    away
      ? null
      : {
          pickable: pickablePlanetIds,
          picked: payment.planets,
          toggle: togglePlanet,
        },
  );
  const dropPlanet = (event: DragEvent<HTMLElement>) => {
    if (busy) return;
    const planetId = event.dataTransfer.getData(PLANET_DRAG_TYPE);
    if (!planetId || !pickablePlanetIds.includes(planetId)) return;
    event.preventDefault();
    togglePlanet(planetId);
  };

  const resetOrder = () => {
    setCart([]);
    setPicks({});
    setBoardPicks({});
    setManual(null);
    setUseAida(false);
    setUseCommodities(false);
    setAdjacentMarks([]);
  };

  const produceOrder = async () => {
    if (!view.faction) return;
    await produce(
      view.faction,
      cart.map((l, i) => ({
        baseType: l.baseType,
        count: l.count,
        zone: l.zone,
        // Board sources count per type - they are attached to the first line of that type.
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
    resetOrder();
  };

  const skip = async () => {
    await skipProductionGrant();
    void queryClient.invalidateQueries({ queryKey: ["exploration"] });
  };

  // One finish control: tactical production produces the order (if any) and ends the action in
  // one click; a granted production produces (the grant closes itself) or skips; a standalone
  // strategy-card production produces, and the same button then closes the production use.
  const finish = () =>
    run(async () => {
      if (!view.faction) return;
      if (cart.length > 0) {
        await produceOrder();
        if (standalone || grant) return;
        await tacticalNextStep();
        return;
      }
      if (grant || standalone) {
        await skip();
        return;
      }
      await tacticalNextStep();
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

  // Amalgamation: only captured units of types present in the cart.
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
    const picked = boardPicks[base.baseType] ?? [];
    // Units taken from the board enlarge this order's reserve (R_component_limitations).
    const u =
      base.reinforcements === null
        ? base
        : { ...base, reinforcements: base.reinforcements + picked.length };
    const blocked = whyNotAdd(view, cart, u, activeZone, pricing);
    const more = maxMore(view, cart, u, activeZone, pricing);
    const showSources =
      base.reinforcements !== null &&
      (base.boardSources?.length ?? 0) > 0 &&
      (n >= base.reinforcements || picked.length > 0);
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
          <span className={styles.maxBadge} title="How many more you can add right now">
            max +{more}
          </span>
        </span>
        <div className={styles.unitInfo}>
          <span className={styles.costLine} title="Resource cost">
            <b>{fmt(u.cost)}</b>
            <i>res{u.unitsPerCost > 1 ? ` for ${u.unitsPerCost}` : ""}</i>
          </span>
          <span className={styles.figures}>
            <small className={styles.onBoard}>
              On board: {u.onBoard}
              {n > 0 ? ` (+${n})` : ""}
            </small>
            <small className={styles.reinf}>
              {u.reinforcements === null
                ? "Tokens: no limit"
                : `Reserve: ${u.reinforcements - n}/${u.reinforcements}`}
            </small>
          </span>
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
                aria-pressed={picked.includes(src.value)}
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

  const finishLabel =
    queued > 0
      ? grant || standalone
        ? `Produce ${queued} for ${fmt(cost)}`
        : `Produce ${queued} for ${fmt(cost)} and end action`
      : grant
        ? "Skip production"
        : standalone
          ? "Finish production"
          : "End action";
  const finishDisabled = busy || (queued > 0 && !canProduce);
  const finishTitle =
    queued > 0 && short > 0
      ? `Short by ${fmt(short)} - pick more planets or trade goods`
      : grant || standalone
        ? queued > 0
          ? standalone
            ? "Produce the order; Finish production closes the production use"
            : "Produce the order"
          : grant
            ? "Do not produce"
            : "Close the production and continue"
        : queued > 0
          ? "Produce the order and end the action"
          : "End the tactical action";

  const tradeGoodsStepper = (
    <span className={styles.stepper}>
      <button type="button" className={styles.stepBtn}
        disabled={payment.tradeGoods === 0 || busy}
        onClick={() => setTradeGoods(-1)} aria-label="Spend fewer trade goods">
        <IconMinus size={18} />
      </button>
      <b className={styles.stepVal}>{payment.tradeGoods}</b>
      <button type="button" className={styles.stepBtn}
        disabled={payment.tradeGoods >= tradeGoods || busy}
        onClick={() => setTradeGoods(1)} aria-label="Spend more trade goods">
        <IconPlus size={18} />
      </button>
    </span>
  );

  const topStats = (
      <div className={styles.topStats}>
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
          <img className={styles.tgIcon} src="/tg.png" alt="Trade goods" />
          {tradeGoodsStepper}
          of <b>{tradeGoods}</b>
        </span>
        <span className={styles.stat} data-kind="cost" data-bad={short > 0 || undefined}>
          Order cost {discounted && <s className={styles.oldCost}>{fmt(rawCost)}</s>}{" "}
          <b>{fmt(cost)}</b>
        </span>
        {view.faction && (
          <span className={styles.stat} data-kind="player">
            <CircularFactionIcon faction={view.faction} size={16} /> {player?.name}
          </span>
        )}
      </div>
  );

  const zones = zoneChoices.length > 0 && (
        <div className={styles.zones} role="group" aria-label="Place ground forces on">
          <strong>Place ground forces on</strong>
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
  );

  const messages = (
    <>
      {notice && (
        <div className={styles.notice} data-kind={notice.kind} role="alert">
          <span>{notice.text}</span>
          <button type="button" onClick={clearNotice} aria-label="Dismiss">
            ×
          </button>
        </div>
      )}

      {/* Trade Convoys (PAX): the note is playable before the first unit of this production. */}
      <TradeConvoysPrompt playerId={view.playerId} disabled={busy} />
    </>
  );

  // Under the units, so the first ship is in view without scrolling.
  const notes = (
    <>
      <FleetPoolWarning extra={queuedShips} extraFighters={queuedFighters} />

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

      {/* Technologies active during production (Sarween Tools, AI Development Algorithm...). */}
      <ActiveTechs context="production" faction={view.faction} className={styles.techRow} />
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
    </>
  );

  // The balance stays first (and the fleet pool, once it is exceeded). Put the full breakdown after
  // the choices so a long list of producers cannot push the unit grid away.
  const capacity = (
      <section className={styles.panel} aria-label="Production capacity">
        <div className={styles.panelScroll}>
          <h3>Capacity</h3>
          {costCap != null ? (
            <>
              <div className={styles.slotsHead}>
                <b>{fmt(Math.max(0, costCap - printedCost))}</b>
                <span>of {fmt(costCap)} cost left (no limit on the number of units)</span>
              </div>
              <progress
                value={Math.min(printedCost, costCap)}
                max={Math.max(costCap, 1)}
                aria-label={`Order cost ${fmt(printedCost)} of ${fmt(costCap)}`}
              />
            </>
          ) : (
            <>
              <div className={styles.slotsHead}>
                <b>{free}</b>
                <span>more units can be produced</span>
              </div>
              <div
                className={styles.slots}
                role="img"
                aria-label={`${view.used} used, ${queued} queued, ${free} free of ${view.limit}`}
              >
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
            onMapPick={onMapPick}
          />
        </div>
      </section>

  );

  const unitGrid = (
      <section className={styles.panel} aria-label="Units" data-units {...tutorialTarget("production-units")}>
        <div className={styles.panelScroll}>
          <h3>Units</h3>
          <h4>Ships · space</h4>
          <div className={styles.units}>{ships.map(card)}</div>
          {ground.length > 0 && (
            <>
              <h4>Ground forces · {activeZone ? nameOf(activeZone) : "no place"}</h4>
              {scene && zones}
              <div className={styles.units}>{ground.map(card)}</div>
            </>
          )}
        </div>
      </section>
  );

  const fundsPanel = (
      <section
        className={styles.panel}
        aria-label="Funds"
        data-planet-drop
        onDragOver={(event) => {
          if (busy) return;
          event.preventDefault();
          event.dataTransfer.dropEffect = "move";
        }}
        onDrop={dropPlanet}
        {...tutorialTarget("production-funds")}
      >
        <div className={styles.panelScroll}>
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
          {scene && tradeGoods > 0 && (
            <div className={styles.tradeGoods}>
              <img className={styles.tgIcon} src="/tg.png" alt="" />
              <span>Trade goods</span>
              {tradeGoodsStepper}
              <small>of {tradeGoods}</small>
            </div>
          )}
          <div className={styles.planets}>
            {sorted.length === 0 && <span className={styles.empty}>You control no planets.</span>}
            {sorted.map((p) => {
              const chosen = payment.planets.includes(p.planet);
              // The same planet cards as in the player areas; an exhausted one cannot be picked.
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
        </div>
      </section>
  );

  const clearButton = (
    <button
      type="button"
      className={buttonClass("default", scene ? "sm" : "lg")}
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
  );

  const order = (
        <section className={styles.queue} aria-label="Order">
          <div className={styles.orderHead}>
            <h4>Order</h4>
            {scene && clearButton}
          </div>
          {cart.length === 0 ? (
            <span className={styles.empty}>Nothing queued.{!scene && " Add units above."}</span>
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
  );

  const till = (
      <footer className={styles.dock}>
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
          {!scene && clearButton}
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
          <span className={styles.finishWrap} {...tutorialTarget("production-build")}>
            <button
              type="button"
              className={buttonClass("primary", "lg")}
              {...tutorialTarget("production-finish")}
              disabled={finishDisabled}
              title={finishTitle}
              onClick={() => void finish()}
            >
              <IconArrowRight size={14} aria-hidden="true" />
              {finishLabel}
            </button>
          </span>
        </div>
      </footer>
  );

  const root = {
    className: scene ? styles.sceneBody : styles.body,
    style: { "--att-rgb": player?.rgb ?? "148 163 184" } as CSSProperties,
    "data-tour-cart": queued,
    ...tutorialTarget("production"),
  };
  if (scene)
    return (
      <div {...root}>
        <div className={styles.side}>
          {capacity}
          {notes}
        </div>
        <div className={styles.middle}>
          <div ref={catalogue} className={styles.catalogue} role="region" aria-label="Production planning">
            {messages}
            {unitGrid}
          </div>
          {more && <MoreBelowCue className={styles.cue} onClick={scrollOn} />}
        </div>
        <div className={styles.side} data-till>
          <div className={styles.bill}>
            {order}
            {fundsPanel}
          </div>
          {till}
        </div>
      </div>
    );
  return (
    <div {...root}>
      <div ref={catalogue} className={styles.catalogue} role="region" aria-label="Production planning">
        {topStats}
        {zones}
        {messages}
        {unitGrid}
        {notes}
        {fundsPanel}
        {capacity}
        {order}
      </div>
      {more && <MoreBelowCue className={styles.cue} onClick={scrollOn} />}
      {till}
    </div>
  );
}

/**
 * Tactical PRODUCTION step inside the action panel (T-0641): reads the production view, refreshes
 * it on game-state changes, waits for dice/key moments and gates by seat (network clients act
 * only for the producing seat). The panel only mounts this while `tacticalStep === "PRODUCTION"`.
 * `inScene` (desktop, T-0877): the units are built in the scene (`ProductionOverlay`), so only the
 * waiting line stays here.
 */
export function TacticalProductionStep({ inScene = false }: { inScene?: boolean }) {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: gameState } = useGameState(gameId);
  const queryClient = useQueryClient();
  const active = gameState?.tacticalStep === "PRODUCTION";
  const { data: view } = useProductionView(active);
  const canActAs = useCanActAs();

  // Any game state change (a payment, another player's move) refreshes the production view.
  // In the scene (`ProductionOverlay`) the scene owns the view, its refresh and the dice gate;
  // this step then only tells a bystander that production is running - no second invalidations,
  // no "Loading production…" flash ahead of the scene.
  useEffect(() => {
    if (active && !inScene) {
      void queryClient.invalidateQueries({ queryKey: ["production"] });
      void queryClient.invalidateQueries({ queryKey: ["fleetPool"] });
    }
  }, [gameState, active, inScene, queryClient]);

  // A production opened during a battle / hero moment waits until its key moment has played.
  const ready = useAfterDice(
    !inScene && active && view?.active ? `${view.playerId}@${view.position}` : "",
  );

  if (!active) return null;
  if (inScene) {
    return view?.active && !canActAs(view.playerId) ? (
      <p className={styles.loading}>Waiting for the producing player…</p>
    ) : null;
  }
  if (!view?.active) return <p className={styles.loading}>Loading production…</p>;
  if (!canActAs(view.playerId)) {
    return <p className={styles.loading}>Waiting for the producing player…</p>;
  }
  if (!ready) return <p className={styles.loading}>Loading production…</p>;
  return (
    <ProductionPanelBody
      key={productionViewKey(view)}
      view={view}
    />
  );
}

/**
 * Remount key for the production body: a grant -> tactical flip at the same position (or a
 * standalone strategy-card use) starts with fresh manual payment picks/order.
 */
export function productionViewKey(view: ProductionBody): string {
  const mode = view.grant ? "grant" : view.standalone ? "standalone" : "tactical";
  return `${view.playerId}@${view.position}@${mode}`;
}

/** Producer icon: a unit sprite, or the planet/technology/breakthrough's own mark (no empty image). */
export function ProducerIcon({
  producer,
  colorAlias,
  faction,
}: {
  producer: ProductionProducer;
  colorAlias: string;
  faction?: string;
}): ReactNode {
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

export default ProductionPanelBody;
