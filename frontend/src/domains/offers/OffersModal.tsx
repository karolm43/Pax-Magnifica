import { useEffect, useMemo, useState } from "react";
import { useParams } from "react-router-dom";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useOfferActions, useOffers, type OfferView } from "@/api/useOffers";
import {
  buildActionCardParams,
  type FormValue,
  hasNoLegalOption,
  postReactionPrefs,
} from "@/api/useActionCard";
import { useActivityFeed } from "@/api/boardQueries";
import { getPlayerFactionDisplayName } from "@/entities/game/playerUtils";
import { tacticalFinishedText } from "@/domains/game-shell/components/ActivityPanel/describeActivity";
import { isTurnEndWindow } from "@/domains/game-shell/components/TurnControls/expeditionButton";
import { useGameData, useShipsArriving } from "@/state/useGameContext";
import { DecisionFrame } from "@/shared/ui/DecisionFrame";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import type { OfferDeal } from "@/api/useOffers";
import { Tech } from "@/domains/player/components/Tech";
import { getTechData } from "@/entities/lookup/tech";
import {
  CommandPools,
  POOLS,
  poolsLeft,
  type PoolAlloc,
} from "@/shared/ui/CommandPools/CommandPools";
import { DecisionFields } from "./DecisionFields";
import { cargoUseLabel } from "./UnitMovesField";
import { FrameTitleContext } from "./DecisionTiles";
import {
  HyperlaneConsentHint,
  HyperlaneConsentSeal,
  isHyperlaneConsent,
} from "./HyperlaneConsent";
import { isResearchOffer, ResearchOfferOverlay } from "./ResearchOfferOverlay";
import styles from "./OffersDock.module.css";

/** Wejścia rozdziału żetonów (Predictive Intelligence): trzy liczby o tych kluczach. */
const POOL_KEYS = { t: "tactical", f: "fleet", s: "strategic" } as const;

/** Predictive Intelligence's technology id (`technologies:pi`): the only redistribute offer. */
const PREDICTIVE_INTELLIGENCE = "pi";

function isPoolsOffer(offer: OfferView): boolean {
  const keys = new Set(
    offer.inputs.filter((i) => i.kind === "number").map((i) => i.key),
  );
  return (
    sourceTech(offer.source) === PREDICTIVE_INTELLIGENCE &&
    Object.values(POOL_KEYS).every((k) => keys.has(k))
  );
}

/** Id technologii źródłowej oferty (``technologies:<id>``) albo ``null``. */
function sourceTech(source: string | undefined): string | null {
  if (!source?.startsWith("technologies:")) return null;
  const id = source.slice("technologies:".length);
  return getTechData(id) ? id : null;
}

/** Przycisk „Use”, a gdy etykieta hooka mówi, co się stanie („…: spend 2 TG …”) — ta treść. */
/** Terms of a requested cooperative effect on its offer card (RULES.md 54.15). */
export function DealLine({ deal, decider }: { deal: OfferDeal; decider: string }) {
  const debt = deal.debtTokens ?? 0;
  const paid = deal.tradeGoods + deal.commodities + debt;
  const price =
    paid === 0
      ? "for free"
      : [
          deal.tradeGoods ? `${deal.tradeGoods} trade good${deal.tradeGoods === 1 ? "" : "s"}` : "",
          deal.commodities ? `${deal.commodities} commodit${deal.commodities === 1 ? "y" : "ies"}` : "",
          debt ? `${debt} debt token${debt === 1 ? "" : "s"}` : "",
        ]
          .filter(Boolean)
          .join(" + ");
  if (decider === deal.requester) {
    return (
      <span data-testid="deal-line">
        <PlayerTag playerId={deal.owner} size={14} /> agreed. You pay {price} when you use it.
      </span>
    );
  }
  return (
    <span data-testid="deal-line">
      <PlayerTag playerId={deal.requester} size={14} /> asks you to use this
      {paid === 0 ? ", for free" : `, paying ${price}`}. Paid only if you accept.
    </span>
  );
}

/** An offer of the held end-of-turn window carries its heading: "End of your turn" (T-0881). */
export type DecisionOffer = OfferView & { turnEnd?: string };

/** Entries that start something new: what lies before them is not the action that just ended. */
const NEW_START = /^(tactical\.(activate|component)|component\.use|strategy\.|turn\.(pass|end|next)|phase\.|round\.)/;

/** Why the tactical panel is gone: the feed's line about the action that led to this window. */
function ActionOver() {
  const { data } = useActivityFeed();
  const entries = (data?.entries ?? []).filter((e) => data?.current_seq == null || e.seq <= data.current_seq);
  for (const { activity } of entries.reverse()) {
    const finished = activity.facts.find((f) => f.type === "tactical_finished");
    if (finished) return <>Tactical action finished. {tacticalFinishedText(finished)}</>;
    if (NEW_START.test(activity.action)) return null;
  }
  return null;
}

/**
 * The first end-of-turn decision waits for the ships on the map to land (T-0881). A flight that
 * does not play (reduced motion, fast mode, reload) never holds it, and an open card stays open
 * until the end of the turn (`turn` = whose) is over; the next one waits for its own ships.
 */
function useLanding(turn: string | null): boolean {
  const arriving = useShipsArriving();
  const [open, setOpen] = useState<string | null>(null);
  useEffect(
    () => setOpen((was) => (turn !== null && (was === turn || !arriving) ? turn : null)),
    [turn, arriving],
  );
  return arriving && turn !== null && open !== turn;
}

function acceptLabel(offer: OfferView): string {
  const at = offer.label.indexOf(": ");
  const action = at >= 0 ? offer.label.slice(at + 2).trim() : "";
  if (!action || action.length > 42) return "Use";
  return action.charAt(0).toUpperCase() + action.slice(1);
}

/**
 * Jedna decyzja gracza: tekst karty z assetów + formularz z opcji policzonych przez silnik.
 * To NIEMODALNY panel przy dolnej krawędzi (bez przyciemnienia): plansza zostaje klikalna, a
 * decyzję zamyka jeden przycisk albo klawisz (Enter = użyj, Esc = pomiń).
 */
function OfferDock({ offer, queued }: { offer: DecisionOffer; queued: number }) {
  const actions = useOfferActions();
  const [values, setValues] = useState<Record<string, FormValue>>({});
  const [busy, setBusy] = useState(false);
  // Predictive Intelligence: pule żetonów (− / +) startują od obecnego rozdziału gracza.
  const pools = isPoolsOffer(offer);
  const gameData = useGameData();
  const decider = gameData?.playerData?.find((p) => p.discordId === offer.player_id);
  const foreign = Boolean(offer.owner_id) && offer.owner_id !== offer.player_id;
  const tacticInput = offer.inputs.find((i) => i.key === POOL_KEYS.t);
  const poolsTotal = tacticInput?.kind === "number" ? tacticInput.max : 0;
  const num = (key: string, fallback: number) =>
    typeof values[key] === "number" ? values[key] : fallback;
  // The player's pools right now: the steppers start here and the "now → after" line shows it.
  const before: PoolAlloc = {
    t: decider?.tacticalCC ?? 0,
    f: decider?.fleetCC ?? 0,
    s: decider?.strategicCC ?? 0,
  };
  const alloc: PoolAlloc = {
    t: num(POOL_KEYS.t, before.t),
    f: num(POOL_KEYS.f, before.f),
    s: num(POOL_KEYS.s, before.s),
  };
  const poolsToPlace = poolsLeft(alloc, poolsTotal);

  // Nowa oferta → czysty formularz i rozwinięty panel (nie przeoczymy kolejnej decyzji).
  useEffect(() => {
    setValues({});
  }, [offer.id]);

  // Pule: wartości startowe (obecny rozdział) idą do parametrów, choć gracz ich nie ruszał.
  const formValues = useMemo(
    () =>
      pools
        ? {
            ...values,
            [POOL_KEYS.t]: alloc.t,
            [POOL_KEYS.f]: alloc.f,
            [POOL_KEYS.s]: alloc.s,
          }
        : values,
    [pools, values, alloc.t, alloc.f, alloc.s],
  );
  const cargoLabel = cargoUseLabel(offer.inputs, formValues);
  const { params, ready } = useMemo(
    () => buildActionCardParams(offer.inputs, formValues),
    [offer.inputs, formValues],
  );
  const noOptions = hasNoLegalOption(offer.inputs);
  const canUse =
    !busy &&
    ready &&
    (!pools || poolsToPlace === 0) &&
    !noOptions;

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    try {
      await fn();
    } catch {
      // Powód (422) pokazał komunikat; panel zostaje do poprawki wyboru.
    } finally {
      setBusy(false);
    }
  };
  const use = () => void run(() => actions.accept(offer.player_id, offer.id, params));
  const skip = () => void run(() => actions.decline(offer.player_id, offer.id));
  // „Never ask” (RULES.md 54.12): odmowa + wyciszenie ofert tego komponentu (odwołanie w panelu
  // „Reactions” panelu akcji).
  const neverAsk = () =>
    void run(async () => {
      if (!offer.source) return;
      await postReactionPrefs(offer.player_id, { mute_offers: { [offer.source]: true } });
      await actions.decline(offer.player_id, offer.id);
    });

  const techId = sourceTech(offer.source);
  const hyperlane = isHyperlaneConsent(offer);
  return (
    <DecisionFrame
      ariaLabel={`Decision: ${offer.name}`}
      kind={
        offer.turnEnd ? (
          <>
            <b className={styles.turnEnd}>
              {offer.turnEnd}
              {queued > 0 && ` · ${queued} more effect${queued === 1 ? "" : "s"} waiting`}
            </b>
            {offer.kind}
          </>
        ) : (
          offer.kind || undefined
        )
      }
      icon={hyperlane ? <HyperlaneConsentSeal /> : undefined}
      ownerId={foreign ? offer.owner_id : undefined}
      // Technologia źródłowa = TEN SAM chip co w panelu gracza (pełna karta po kliknięciu)
      // i jest tytułem - bez drugiej, dublującej nazwy obok.
      title={techId ? <Tech techId={techId} /> : offer.name}
      subtitle={
        offer.deal ? <DealLine deal={offer.deal} decider={offer.player_id} />
          : offer.turnEnd ? <ActionOver /> : undefined
      }
      required={offer.mandatory}
      queued={offer.turnEnd ? 0 : queued}
      text={offer.text || undefined}
      warnings={noOptions ? ["There is no legal option for this right now."] : []}
      busy={busy}
      canUse={canUse}
      onUse={use}
      useLabel={
        pools
          ? poolsToPlace === 0
            ? "Confirm"
            : `Place ${poolsToPlace} more`
          : cargoLabel ??
            (offer.deal
              ? offer.deal.requester === offer.player_id
                ? "Use and pay"
                : "Accept deal"
              : offer.mandatory
                ? "Confirm"
                : acceptLabel(offer))
      }
      onSkip={offer.mandatory ? undefined : skip}
      // „Nie używam” wprost (punkt 6 planu): para do przycisku użycia, zamiast ogólnego „Skip”.
      skipLabel={offer.deal ? (offer.deal.requester === offer.player_id ? "Cancel" : "Decline") : "Don't use"}
      onNeverAsk={!offer.mandatory && offer.source && !offer.deal ? neverAsk : undefined}
    >
      {hyperlane && <HyperlaneConsentHint systems={offer.systems ?? []} />}
      {pools && (
        <div className={styles.poolsBox}>
          <p className={styles.poolsHint}>
            Move tokens between your pools with − / +.{" "}
            <b data-ok={poolsToPlace === 0 || undefined}>
              {poolsToPlace === 0
                ? `All ${poolsTotal} placed`
                : `${poolsToPlace} to place`}
            </b>
          </p>
          <p className={styles.poolsHint} aria-label="Pools now and after">
            {POOLS.map(({ key, label }) => `${label} ${before[key]} to ${alloc[key]}`).join(
              " · ",
            )}
          </p>
          <CommandPools
            alloc={alloc}
            total={poolsTotal}
            disabled={busy}
            onChange={(next) =>
              setValues((prev) => ({
                ...prev,
                [POOL_KEYS.t]: next.t,
                [POOL_KEYS.f]: next.f,
                [POOL_KEYS.s]: next.s,
              }))
            }
          />
        </div>
      )}
      {!pools && offer.inputs.length > 0 && (
        <FrameTitleContext.Provider value={offer.name}>
          <DecisionFields
            inputs={offer.inputs}
            values={values}
            disabled={busy}
            onChange={(key, next) => setValues((prev) => ({ ...prev, [key]: next }))}
          />
        </FrameTitleContext.Provider>
      )}
    </DecisionFrame>
  );
}

/** The identity fields that decide whether a viewer acts for every seat. */
export type SeatControl = {
  network?: boolean;
  host?: boolean;
  player_id?: string | null;
  spectator?: boolean;
};

/**
 * Whether this viewer controls every seat on screen (T-0707):
 * - local/solo play (not a network game);
 * - a network host without a seat: host test mode, the same state the top bar's `controlAll`
 *   names (`waitStatus.ts`) and `canActAs` allows (`useNetworkMe.ts`).
 * A seated network player, spectator or anonymous viewer sees only their own seat; while
 * `/network/me` is still loading (`undefined`) this stays false (the T-0514 conservative gate).
 */
export function controlsAllSeats(me: SeatControl | null | undefined): boolean {
  if (!me || me.spectator === true) return false;
  return me.network === false || (me.network === true && me.host === true && !me.player_id);
}

/** Scope of `decisionOffersForPlayer` / `useDecisionOffers` (T-0514). */
export type DecisionOfferScope = {
  /**
   * Explicit "every offer" opt-in for local/solo and God-Mode/dev surfaces. Without it an
   * empty or missing seat (a spectator or a seatless host) sees NO offers - a falsy seat
   * must never mean "show everything".
   */
  showAll?: boolean;
};

/**
 * The offers the viewer can act on: theirs (`forPlayer` = my seat), minus the ones another
 * window already shows. An empty/missing seat returns nothing unless the caller passes the
 * explicit `showAll` flag above. The one filter behind `useDecisionOffers` - exported so
 * other surfaces (the game-state panel) reuse the same selector instead of filtering a
 * second time (T-0502, T-0514).
 */
export function decisionOffersForPlayer(
  offers: readonly OfferView[] | undefined,
  forPlayer: string | null | undefined,
  shownElsewhere: readonly string[] = [],
  scope: DecisionOfferScope = {},
): OfferView[] {
  if (!scope.showAll && !forPlayer) return [];
  return (offers ?? []).filter(
    (o) =>
      (scope.showAll || o.player_id === forPlayer) && !shownElsewhere.includes(o.id),
  );
}

/**
 * Decyzje graczy (RULES.md 56): technologie i zdolności z „may" oraz wybory celu (np. ofiara
 * Assault Cannon, cel Magen Defense Grid, naprawa Duranium Armor). Kolejka z
 * `gameState.pendingOffers`; pierwsza decyzja to karta w centrum decyzji (`DecisionCenter`),
 * a decyzja badania otwiera pełne okno badania. Gracz zawsze wybiera sam.
 */
export function useDecisionOffers(
  forPlayer: string | null = null,
  /** Decisions another window already shows with its own buttons (battle: "pick a unit"). */
  shownElsewhere: readonly string[] = [],
  scope: DecisionOfferScope = {},
): {
  first: DecisionOffer | null;
  queued: number;
  /** My end-of-turn decision waits for the ships to land. */
  landing: boolean;
} {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: gameState } = useGameState(gameId);
  const pending = (gameState?.pendingOffers ?? []).length > 0;
  const { data: offers, refetch } = useOffers(pending);
  const players = useGameData()?.playerData;
  const turnEnd = isTurnEndWindow(gameState?.pendingWindow);
  const landing = useLanding(turnEnd ? (gameState?.activeTurnPlayer ?? "") : null);

  // Każda zmiana stanu gry odświeża opcje (zależą od bieżącej planszy).
  useEffect(() => {
    if (pending) void refetch();
  }, [gameState, pending, refetch]);

  // Gra sieciowa: decyzja cudzego gracza nie jest moją - nie pokazujemy jej (`forPlayer` = moje miejsce);
  // brak miejsca (widz / gospodarz bez miejsca) nie pokazuje nic, chyba że wywołujący jawnie poda `showAll`.
  const mine = decisionOffersForPlayer(offers, forPlayer, shownElsewhere, scope);
  if (!pending || mine.length === 0) return { first: null, queued: 0, landing: false };
  if (landing) return { first: null, queued: 0, landing };
  // Decyzja badania czeka na końcu: najpierw zdolności „przed zapłatą” (Doctor Sucaban zdejmuje
  // piechotę), potem pełne okno badania z obniżonym kosztem.
  const ordered = [
    ...mine.filter((o) => !isResearchOffer(o)),
    ...mine.filter((o) => isResearchOffer(o)),
  ];
  const queued = ordered.length - 1;
  if (!turnEnd) return { first: ordered[0], queued, landing };
  const turn = players?.find((p) => p.color === gameState?.activeTurnPlayer);
  const heading = !turn
    ? "End of turn"
    : turn.discordId === ordered[0].player_id
      ? "End of your turn"
      : `End of ${getPlayerFactionDisplayName(turn)}'s turn`;
  return { first: { ...ordered[0], turnEnd: heading }, queued, landing };
}

/** Bieżąca decyzja: pełne okno badania albo karta decyzji (formularz). */
export function OfferCard({ offer, queued }: { offer: DecisionOffer; queued: number }) {
  if (isResearchOffer(offer)) return <ResearchOfferOverlay key={offer.id} offer={offer} />;
  return <OfferDock key={offer.id} offer={offer} queued={queued} />;
}
