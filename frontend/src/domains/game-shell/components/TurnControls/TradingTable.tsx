import { useCallback, useRef, useState, type CSSProperties } from "react";
import {
  IconArrowsExchange,
  IconCheck,
  IconCircleFilled,
  IconCoins,
  IconDoorExit,
  IconRefresh,
} from "@tabler/icons-react";
import { Button, Group, ToggleChip } from "@/ds";
import { usePlayerHand } from "@/domains/game-shell/components/SecretHand/usePlayerHand";
import { getPlayerFactionDisplayName } from "@/entities/game/playerUtils";
import { tutorialTarget } from "@/domains/tutorial/targets";
import type { PlayerData } from "@/entities/data/types";
import {
  useBoardEditor,
  type DealTerm,
  type DealTermOffer,
  type TransactionSide,
  type TransactionTableView,
} from "@/api/useBoardEditor";
import {
  FragmentIcon,
  TradeCard,
  TradeSummary,
  capturedCounts,
  dealTermText,
  usePlayerNameById,
  termField,
  useTradeCardInfo,
  isEmptySide,
  planetName,
  unitName,
  unitSpriteId,
} from "./transactionItems";
import { Stepper } from "@/shared/ui/Stepper/Stepper";
import { Unit } from "@/shared/ui/Unit";
import { getColorAlias } from "@/entities/lookup/colors";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import { playerRgb } from "@/domains/strategy/PlayerChip";
import { useMapPick } from "@/domains/strategy/mapPick";
import styles from "./TransactionModal.module.css";

/** Pusta strona stołu. */
export const EMPTY_SIDE: TransactionSide = {
  tradeGoods: 0,
  commodities: 0,
  promissoryNote: null,
  relicFragments: [],
  actionCards: [],
  planets: [],
  capturedUnits: [],
  debtTokens: 0,
  promisedTg: 0,
  promisedCommodities: 0,
  tradeSecondary: false,
  wash: null,
  dealTerms: [],
};

/**
 * One in-flight guard for the whole trading window (T-0751): a table request is never posted
 * while another one is pending (Ready, side edit, open, close). The synchronous ref survives
 * two clicks in the same tick, before the busy state has re-rendered.
 */
export type TableGuard = {
  busy: boolean;
  /** Synchronous pending read for handlers that run before the re-render. */
  isBusy: () => boolean;
  /** Runs `fn` unless a table request is already in flight; returns whether it started. */
  run: (fn: () => Promise<void>) => boolean;
};

/** Shared table-request guard (see `TableGuard`). */
export function useTableGuard(): TableGuard {
  const [busy, setBusy] = useState(false);
  const busyRef = useRef(false);
  const isBusy = useCallback(() => busyRef.current, []);
  const run = useCallback((fn: () => Promise<void>): boolean => {
    // Synchronous guard: a same-tick double click cannot post twice.
    if (busyRef.current) return false;
    busyRef.current = true;
    setBusy(true);
    void fn()
      .catch(() => undefined) // the reason (422) is shown by useBoardEditor.post -> notice
      .finally(() => {
        busyRef.current = false;
        setBusy(false);
      });
    return true;
  }, []);
  return { busy, isBusy, run };
}

type Props = {
  gameId: string;
  /** Ja — kładę wyłącznie własne rzeczy (widzę tylko swoją rękę). */
  me: PlayerData;
  partner: PlayerData;
  table: TransactionTableView;
  /** Public table stamp from web-data; required on the Ready request (RULES.md 47.1c). */
  tableStamp: number;
  /** Planety, których kartę mogę oddać (Pride of Kenara). */
  myPlanets: string[];
  /**
   * Draw the Ready row inside the table (default). The Transaction window draws it as its own
   * footer instead, so it stays on screen while the table's middle scrolls.
   */
  footer?: boolean;
  /** Shared guard with the parent window; a standalone table keeps its own. */
  guard?: TableGuard;
  /** The table view is placeholder data from an older query key (T-0751): lock every control. */
  stale?: boolean;
};

/** Kolor gracza jako zmienna CSS ``--pc`` (obwódka miejsca i połowy stołu). */
const seatStyle = (player: PlayerData): CSSProperties =>
  ({ "--pc": playerRgb(player.color) }) as CSSProperties;

/** Nagłówek miejsca przy stole: kto to (logo + kolor jak na planszy) i czy dał Ready. */
function SeatHeader({
  player,
  label,
  ready,
}: {
  player: PlayerData;
  label: string;
  ready: boolean;
}) {
  return (
    <header className={styles.seatHead}>
      <small>{label}</small>
      <PlayerTag playerId={player.discordId} size={22} />
      {ready ? (
        <b className={styles.readyBadge}>
          <IconCheck size={12} aria-hidden="true" /> Ready
        </b>
      ) : (
        <span className={styles.notReady}>not ready</span>
      )}
    </header>
  );
}

/**
 * Stół transakcji (RULES.md 47.1b). Każda strona kładzie WYŁĄCZNIE własne rzeczy — rękę
 * partnera widać dopiero, gdy coś z niej wyłoży. Każda zmiana trafia od razu na stół (partner
 * widzi ją na żywo) i zdejmuje oba Ready; wymiana następuje, gdy obie strony dadzą Ready.
 * Żetony długu (47.3) to zwykły przedmiot na stole — z nie-sąsiadem tylko one. W kroku 3 Trade
 * (47.4) posiadacz karty kładzie „darmowe secondary", a drugi gracz cenę (dług / wash −N).
 */
/**
 * Pride of Kenara: dokąd przenieść własne jednostki z oddawanej planety - klik NA MAPIE na
 * świecącej planecie (decyzja użytkownika: nigdy lista planet), nie lista rozwijana.
 */
function UnitsDestination({
  current,
  choices,
  disabled,
  onPick,
}: {
  current: string;
  choices: string[];
  disabled: boolean;
  onPick: (planet: string) => void;
}) {
  const [picking, setPicking] = useState(false);
  useMapPick(
    "planet",
    choices,
    (target) => {
      onPick(target);
      setPicking(false);
    },
    { enabled: picking && !disabled, selected: current || null },
  );
  return (
    <span className={styles.tradeCardText}>
      Your units move to <b>{current ? planetName(current) : "—"}</b>{" "}
      <button
        type="button"
        className={styles.mapPickButton}
        aria-pressed={picking}
        disabled={disabled}
        onClick={() => setPicking((v) => !v)}
      >
        {picking ? "Click a glowing planet on the map…" : "Change on map"}
      </button>
    </span>
  );
}

/** Same term = the same fields (kind, note, planet, Space Cannon target ...). */
const sameTerm = (a: DealTerm, b: DealTerm): boolean => {
  const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
  return [...keys].every((k) => a[k] === b[k]);
};

/** One offered binding term: a toggle, or (``pick: "planet"``) a planet chosen on the map. */
export function DealTermOfferRow({
  offer,
  terms,
  disabled,
  onChange,
}: {
  offer: DealTermOffer;
  terms: DealTerm[];
  disabled: boolean;
  onChange: (terms: DealTerm[]) => void;
}) {
  const [picking, setPicking] = useState(false);
  const noteName = useTradeCardInfo();
  const playerName = usePlayerNameById();
  const mine = terms.filter((t) => t.kind === offer.kind);
  const picked = mine.map((t) => termField(t, "planet"));
  useMapPick(
    "planet",
    (offer.targets ?? []).filter((p) => !picked.includes(p)),
    (planet) => {
      onChange([...terms, { ...offer.term, planet }]);
      setPicking(false);
    },
    { enabled: picking && !disabled && offer.pick === "planet" },
  );
  if (offer.pick !== "planet") {
    const on = terms.some((t) => sameTerm(t, offer.term));
    return (
      <button
        type="button"
        className={styles.dealToggle}
        aria-pressed={on}
        disabled={disabled}
        onClick={() =>
          onChange(on ? terms.filter((t) => !sameTerm(t, offer.term)) : [...terms, offer.term])
        }
      >
        <IconCheck size={15} aria-hidden="true" />
        {offer.label}
        <small>performed the moment you both click Ready</small>
      </button>
    );
  }
  return (
    <div className={styles.group}>
      <button
        type="button"
        className={styles.dealToggle}
        aria-pressed={picking}
        disabled={disabled}
        onClick={() => setPicking((v) => !v)}
      >
        <IconCheck size={15} aria-hidden="true" />
        {offer.label}
        <small>{picking ? "Click a glowing planet on the map…" : "pick the planet on the map"}</small>
      </button>
      {mine.map((term) => (
        <span key={termField(term, "planet")} className={styles.tradeCardText}>
          {dealTermText(term, (id) => noteName("note", id).name, playerName)}{" "}
          <button
            type="button"
            className={styles.mapPickButton}
            disabled={disabled}
            onClick={() => onChange(terms.filter((t) => !sameTerm(t, term)))}
          >
            Remove
          </button>
        </span>
      ))}
    </div>
  );
}

export function TradingTable({
  gameId,
  me,
  partner,
  table,
  tableStamp,
  myPlanets,
  footer = true,
  guard,
  stale = false,
}: Props) {
  const { setTableSide, setTableReady, closeTable } = useBoardEditor();
  const ownGuard = useTableGuard();
  const { busy, run } = guard ?? ownGuard;
  // Disabled while a table request is in flight or while the view is stale placeholder data.
  const locked = busy || stale;
  const { data: myHand } = usePlayerHand(gameId, { ignoreAuthGate: true, player: me.discordId });
  const mine: TransactionSide = { ...EMPTY_SIDE, ...table.mine };
  const theirs: TransactionSide = { ...EMPTY_SIDE, ...table.theirs };
  const meId = me.discordId;
  const partnerId = partner.discordId;
  const partnerName = getPlayerFactionDisplayName(partner);

  const put = (patch: Partial<TransactionSide>) => {
    if (stale) return;
    run(() => setTableSide(meId, partnerId, patch));
  };
  // Both players may edit both columns (RULES.md 47.1c): "you get" edits the partner's side.
  const putTheirs = (patch: Partial<TransactionSide>) => {
    if (stale) return;
    run(() => setTableSide(meId, partnerId, patch, partnerId));
  };

  // Umowa Trade: komponenty i wash przejdą po uzupełnieniu (tylko z sąsiadem / Guild Ships).
  const tradeDeal = table.tradeHolder || table.tradePartner;
  const components = table.components || (tradeDeal && table.dealComponents);
  const myNotes = myHand?.promissoryNotes ?? [];
  const requestedMissingNote =
    mine.promissoryNote && !myNotes.includes(mine.promissoryNote)
      ? mine.promissoryNote
      : null;
  const myCards = table.actionCards ? (myHand?.actionCards ?? []) : [];
  const fragments = me.relicFragmentCards ?? [];
  const tradableRelics = components ? (table.tradableRelics ?? []) : [];
  const planets = table.components ? myPlanets : [];
  const theirsEmpty = isEmptySide(table.theirs);
  // Przechwycone statki/mechy partnera z mojego arkusza (Nombox). Myśliwców i piechoty nie
  // wolno zwracać w transakcji (R_capture), więc ich nie pokazujemy.
  const returnable = components
    ? capturedCounts(
        (me.nombox?.[partner.faction] ?? []).flatMap((entry) => {
          const [baseType, n] = entry.split(",");
          if (baseType === "fighter" || baseType === "infantry") return [];
          return Array<string>(parseInt(n, 10) || 0).fill(baseType);
        }),
      )
    : [];
  const pickedCaptured = new Map(capturedCounts(mine.capturedUnits));
  const bumpCaptured = (baseType: string, delta: number) => {
    const list = [...(mine.capturedUnits ?? [])];
    if (delta > 0) list.push(baseType);
    else list.splice(list.lastIndexOf(baseType), 1);
    put({ capturedUnits: list });
  };

  const toggleFragment = (id: string) =>
    put({
      relicFragments: mine.relicFragments.includes(id)
        ? mine.relicFragments.filter((f) => f !== id)
        : [...mine.relicFragments, id],
    });
  const toggleRelic = (id: string) => {
    const picked = mine.relics ?? [];
    put({
      relics: picked.includes(id) ? picked.filter((r) => r !== id) : [...picked, id],
    });
  };
  const toggleCard = (id: string) => {
    const picked = mine.actionCards ?? [];
    const at = picked.indexOf(id);
    put({
      actionCards: at >= 0 ? picked.filter((_, i) => i !== at) : [...picked, id],
    });
  };
  const togglePlanet = (planet: string) => {
    const list = mine.planets ?? [];
    const entry = list.find((e) => e.split(">")[0] === planet);
    const others = (me.planets ?? []).filter((p) => p !== planet);
    put({
      planets: entry
        ? list.filter((e) => e !== entry)
        : [...list, `${planet}>${others[0] ?? ""}`],
    });
  };

  return (
    <div
      className={styles.table}
      aria-label={`Trading table with ${partnerName}`}
      {...tutorialTarget("transaction-table")}
      // What the tutorials read: the table is not empty yet.
      data-tour-given={!isEmptySide(mine) || !theirsEmpty ? 1 : 0}
    >
      {table.prefilled && (
        <p className={styles.notice}>
          <IconRefresh size={14} aria-hidden="true" />
          Your Trade deal, filled in after replenishing. It is not binding — both of you
          still confirm with Ready.
        </p>
      )}
      <div className={styles.board}>
        <section
          className={styles.seat}
          style={seatStyle(me)}
          aria-label="Your things"
          {...tutorialTarget("transaction-side")}
        >
          <SeatHeader player={me} label="You" ready={table.myReady} />
          <span className={styles.seatHint}>Pick what you put on the table</span>
          {table.tradeHolder && (
            <button
              type="button"
              className={styles.dealToggle}
              aria-pressed={Boolean(mine.tradeSecondary)}
              disabled={locked}
              onClick={() => put({ tradeSecondary: !mine.tradeSecondary })}
            >
              <IconRefresh size={15} aria-hidden="true" />
              Free Trade secondary
              <small>they replenish commodities without a command token</small>
            </button>
          )}
          {table.tradePartner && table.dealComponents && (
            <div className={styles.group}>
              <button
                type="button"
                className={styles.dealToggle}
                aria-pressed={mine.wash != null}
                disabled={locked}
                onClick={() => put({ wash: mine.wash == null ? 1 : null })}
              >
                <IconArrowsExchange size={15} aria-hidden="true" />
                Wash after replenishing
                <small>all your commodities for their trade goods</small>
              </button>
              {mine.wash != null && (
                <Stepper
                  label="Wash discount"
                  icon={<IconCoins size={15} aria-hidden="true" />}
                  value={mine.wash}
                  max={9}
                  hint={`they give ${mine.wash} trade good${mine.wash === 1 ? "" : "s"} less`}
                  disabled={locked}
                  onChange={(v) => put({ wash: v })}
                />
              )}
            </div>
          )}
          {components && (
            <>
              <Stepper
                label="Trade goods"
                icon={<IconCoins size={15} aria-hidden="true" />}
                value={mine.tradeGoods}
                max={Math.max(me.tg, mine.tradeGoods)}
                disabled={locked}
                onChange={(v) => put({ tradeGoods: v })}
              />
              <Stepper
                label="Commodities"
                icon={<IconCoins size={15} aria-hidden="true" />}
                value={mine.commodities}
                max={Math.max(me.commodities, mine.commodities)}
                disabled={locked}
                onChange={(v) => put({ commodities: v })}
              />
              <div className={styles.group}>
                <span className={styles.groupLabel}>
                  Promissory note <small>(max 1, from your hand)</small>
                </span>
                {myNotes.length === 0 && !requestedMissingNote ? (
                  <span className={styles.none}>No notes in hand</span>
                ) : (
                  <div className={styles.cardList}>
                    {requestedMissingNote && (
                      <TradeCard
                        key={requestedMissingNote}
                        kind="note"
                        id={requestedMissingNote}
                        selected
                        disabled={locked}
                        onToggle={() => put({ promissoryNote: null })}
                      />
                    )}
                    {myNotes.map((id) => (
                      <TradeCard
                        key={id}
                        kind="note"
                        id={id}
                        selected={mine.promissoryNote === id}
                        disabled={locked}
                        onToggle={() =>
                          put({
                            promissoryNote: mine.promissoryNote === id ? null : id,
                          })
                        }
                      />
                    ))}
                  </div>
                )}
              </div>
              {fragments.length > 0 && (
                <div className={styles.group}>
                  <span className={styles.groupLabel}>Relic fragments</span>
                  <div className={styles.chips}>
                    {fragments.map((f) => (
                      <button
                        key={f.id}
                        type="button"
                        className={styles.fragChip}
                        aria-pressed={mine.relicFragments.includes(f.id)}
                        data-selected={mine.relicFragments.includes(f.id) || undefined}
                        disabled={locked}
                        onClick={() => toggleFragment(f.id)}
                      >
                        <FragmentIcon id={f.id} />
                        {f.name}
                      </button>
                    ))}
                  </div>
                </div>
              )}
              {tradableRelics.length > 0 && (
                <div className={styles.group}>
                  <span className={styles.groupLabel}>Relics</span>
                  <div className={styles.cardList}>
                    {tradableRelics.map((id) => (
                      <TradeCard
                        key={id}
                        kind="relic"
                        id={id}
                        selected={(mine.relics ?? []).includes(id)}
                        disabled={locked}
                        onToggle={() => toggleRelic(id)}
                      />
                    ))}
                  </div>
                </div>
              )}
              {myCards.length > 0 && (
                <div className={styles.group}>
                  <span className={styles.groupLabel}>
                    Action cards <small>(Arbiters / Black Market Dealings)</small>
                  </span>
                  <div className={styles.cardList}>
                    {myCards.map((id, i) => (
                      <TradeCard
                        key={`${i}:${id}`}
                        kind="action"
                        id={id}
                        selected={(mine.actionCards ?? []).includes(id)}
                        disabled={locked}
                        onToggle={() => toggleCard(id)}
                      />
                    ))}
                  </div>
                </div>
              )}
              {returnable.length > 0 && (
                <div className={styles.group}>
                  <span className={styles.groupLabel}>
                    Captured units <small>(return to {partnerName})</small>
                  </span>
                  {returnable.map(([baseType, held]) => (
                    <Stepper
                      key={baseType}
                      label={unitName(baseType)}
                      icon={
                        <span className={styles.unitIcon}>
                          <Unit
                            unitType={unitSpriteId(baseType)}
                            colorAlias={getColorAlias(partner.color)}
                            faction={partner.faction}
                            scaleSprite
                          />
                        </span>
                      }
                      value={pickedCaptured.get(baseType) ?? 0}
                      max={held}
                      hint={`${held} captured`}
                      disabled={locked}
                      onChange={(v) =>
                        bumpCaptured(baseType, v - (pickedCaptured.get(baseType) ?? 0))
                      }
                    />
                  ))}
                </div>
              )}
              {planets.length > 0 && (
                <div className={styles.group}>
                  <span className={styles.groupLabel}>
                    Planet cards <small>(Pride of Kenara)</small>
                  </span>
                  {planets.map((planet) => {
                    const entry = (mine.planets ?? []).find((e) => e.split(">")[0] === planet);
                    const others = (me.planets ?? []).filter((p) => p !== planet);
                    return (
                      <div
                        key={planet}
                        className={styles.tradeCard}
                        data-selected={entry ? true : undefined}
                      >
                        <div className={styles.tradeCardHead}>
                          <ToggleChip
                            checked={Boolean(entry)}
                            disabled={locked || others.length === 0}
                            onChange={() => togglePlanet(planet)}
                            label={<b>{planetName(planet)}</b>}
                          />
                        </div>
                        {entry && (
                          <UnitsDestination
                            current={entry.split(">")[1] ?? ""}
                            choices={others}
                            disabled={locked}
                            onPick={(target) =>
                              put({
                                planets: (mine.planets ?? []).map((x) =>
                                  x === entry ? `${planet}>${target}` : x,
                                ),
                              })
                            }
                          />
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </>
          )}
          {(table.dealTermOffers ?? []).length > 0 && (
            <div className={styles.group} aria-label="Binding deal terms">
              <span className={styles.groupLabel}>
                Binding deal terms <small>(things you do right now, RULES 47.7)</small>
              </span>
              {(table.dealTermOffers ?? []).map((offer) => (
                <DealTermOfferRow
                  key={`${offer.kind}:${termField(offer.term, "note")}`}
                  offer={offer}
                  terms={mine.dealTerms ?? []}
                  disabled={locked}
                  onChange={(dealTerms) => put({ dealTerms })}
                />
              ))}
            </div>
          )}
          <div className={styles.group} role="group" aria-label="Promised for later">
            <span className={styles.groupLabel}>
              Promised for later <small>(not binding — debt tokens on exchange)</small>
            </span>
            <Stepper
              label="Promised TG"
              icon={<IconCoins size={15} aria-hidden="true" />}
              value={mine.promisedTg ?? 0}
              max={20}
              disabled={locked}
              onChange={(v) => put({ promisedTg: v })}
            />
            <Stepper
              label="Promised commodities"
              icon={<IconCoins size={15} aria-hidden="true" />}
              value={mine.promisedCommodities ?? 0}
              max={20}
              disabled={locked}
              onChange={(v) => put({ promisedCommodities: v })}
            />
          </div>
          <Stepper
            label="Debt tokens"
            icon={<IconCircleFilled size={13} aria-hidden="true" />}
            value={mine.debtTokens ?? 0}
            max={20}
            hint="your tokens as a promise (table custom)"
            disabled={locked}
            onChange={(v) => put({ debtTokens: v })}
          />
          {!components && (
            <span className={styles.none}>
              {tradeDeal
                ? `${partnerName} is not your neighbor — agree on debt tokens.`
                : "No transaction with this player now — only debt tokens."}
            </span>
          )}
        </section>
        <section className={styles.center} aria-label="On the table">
          <h4 className={styles.centerTitle}>On the table</h4>
          <div className={styles.half} style={seatStyle(me)}>
            <span className={styles.halfWho}>
              <PlayerTag playerId={meId} size={16} /> gives
            </span>
            <TradeSummary title="You give" side={mine} issuerColor={me.color} />
          </div>
          <IconArrowsExchange className={styles.swap} size={22} aria-hidden="true" />
          <div className={styles.half} style={seatStyle(partner)}>
            <span className={styles.halfWho}>
              <PlayerTag playerId={partnerId} size={16} /> gives
            </span>
            <TradeSummary
              title={`${partnerName} gives`}
              side={table.theirs}
              issuerColor={partner.color}
            />
          </div>
        </section>
        <section
          className={styles.seat}
          style={seatStyle(partner)}
          aria-label={`${partnerName}'s seat`}
        >
          <SeatHeader player={partner} label="Partner" ready={table.theirReady} />
          <span className={styles.seatHint}>
            {theirsEmpty
              ? "Their hand stays hidden; ask from the catalogue of notes they could own."
              : "What they put down is shown on the table."}
          </span>
          <dl className={styles.seatStats}>
            <dt>Trade goods</dt>
            <dd>{partner.tg ?? 0}</dd>
            <dt>Commodities</dt>
            <dd>
              {partner.commodities ?? 0}/{partner.commoditiesTotal ?? 0}
            </dd>
          </dl>
          <div className={styles.group} role="group" aria-label="You get">
            <span className={styles.groupLabel}>
              You get <small>(request from {partnerName})</small>
            </span>
            {components && (
              <>
                <Stepper
                  label="Their trade goods"
                  icon={<IconCoins size={15} aria-hidden="true" />}
                  value={theirs.tradeGoods}
                  max={Math.max(partner.tg ?? 0, theirs.tradeGoods)}
                  hint={`they have ${partner.tg ?? 0}`}
                  disabled={locked}
                  onChange={(v) => putTheirs({ tradeGoods: v })}
                />
                <Stepper
                  label="Their commodities"
                  icon={<IconCoins size={15} aria-hidden="true" />}
                  value={theirs.commodities}
                  max={Math.max(partner.commodities ?? 0, theirs.commodities)}
                  hint={`they have ${partner.commodities ?? 0}`}
                  disabled={locked}
                  onChange={(v) => putTheirs({ commodities: v })}
                />
              </>
            )}
            <div className={styles.group} aria-label="Their promises">
              <span className={styles.groupLabel}>
                Promised for later <small>(not binding — debt tokens on exchange)</small>
              </span>
              <Stepper
                label="Their promised TG"
                icon={<IconCoins size={15} aria-hidden="true" />}
                value={theirs.promisedTg ?? 0}
                max={20}
                disabled={locked}
                onChange={(v) => putTheirs({ promisedTg: v })}
              />
              <Stepper
                label="Their promised commodities"
                icon={<IconCoins size={15} aria-hidden="true" />}
                value={theirs.promisedCommodities ?? 0}
                max={20}
                disabled={locked}
                onChange={(v) => putTheirs({ promisedCommodities: v })}
              />
            </div>
            {components && (
              <div className={styles.group} role="group" aria-label="Their note catalogue">
                <span className={styles.groupLabel}>
                  Promissory notes <small>(max 1, their hand is hidden)</small>
                </span>
                {(table.partnerNoteCatalog ?? []).length === 0 ? (
                  <span className={styles.none}>No notes in their catalogue</span>
                ) : (
                  <div className={styles.cardList}>
                    {(table.partnerNoteCatalog ?? []).map((id) => (
                      <TradeCard
                        key={id}
                        kind="note"
                        id={id}
                        selected={theirs.promissoryNote === id}
                        disabled={locked}
                        onToggle={() =>
                          putTheirs({
                            promissoryNote: theirs.promissoryNote === id ? null : id,
                          })
                        }
                      />
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </section>
      </div>
      {footer && (
        <TradingFooter
          ready={table.myReady}
          partnerName={partnerName}
          busy={locked}
          empty={isEmptySide(mine) && theirsEmpty}
          onLeave={() => run(() => closeTable(meId, partnerId))}
          onReady={(ready) => run(() => setTableReady(meId, partnerId, ready, tableStamp))}
        />
      )}
    </div>
  );
}

/**
 * The table's decision row: leave, or confirm the offer. It is also drawn by the Transaction
 * window itself (`footer` of the window), where it stays on screen while the table scrolls.
 */
export function TradingFooter({
  ready,
  partnerName,
  busy,
  empty,
  onLeave,
  onReady,
}: {
  ready: boolean;
  partnerName: string;
  busy: boolean;
  /** Nothing on the table yet: Ready has nothing to confirm. */
  empty: boolean;
  onLeave: () => void;
  onReady: (ready: boolean) => void;
}) {
  return (
    <Group justify="space-between" gap="sm" aria-label="Confirm the deal" className={styles.footerRow}>
      <Button variant="default" disabled={busy} leftSection={<IconDoorExit size={16} />} onClick={onLeave}>
        Leave the table
      </Button>
      {ready ? (
        <Button
          variant="default"
          disabled={busy}
          {...tutorialTarget("transaction-ready")}
          onClick={() => onReady(false)}
        >
          Not ready — waiting for {partnerName}
        </Button>
      ) : (
        <Button
          disabled={busy || empty}
          leftSection={<IconCheck size={16} />}
          {...tutorialTarget("transaction-ready")}
          onClick={() => onReady(true)}
        >
          Ready
        </Button>
      )}
    </Group>
  );
}
