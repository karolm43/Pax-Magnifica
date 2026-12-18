import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from "react";
import { useParams } from "react-router-dom";
import cx from "clsx";
import {
  IconChevronRight,
  IconChevronUp,
  IconFilter,
  IconLayoutGrid,
  IconPlanet,
  IconPlayerPlayFilled,
  IconTrash,
} from "@tabler/icons-react";
import { Box, Group, Popover, ToggleChip, UnstyledButton } from "@/ds";
import { DEFAULT_GAME_ID } from "@/config";
import { useFactionColors } from "@/hooks/useFactionColors";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { getActionCard } from "@/entities/lookup/actionCards";
import { getPromissoryNoteData } from "@/entities/lookup/promissoryNotes";
import { getRelicData } from "@/entities/lookup/relics";
import { getExploration } from "@/entities/lookup/explorations";
import { filterPlanetsByOcean } from "@/entities/game/planets";
import { Tech } from "@/domains/player/components/Tech";
import { PlanetCard } from "@/domains/player/components/PlanetCard";
import type { PseudoPlanetValues } from "@/shared/ui/PlanetCard";
import {
  PLANET_DRAG_TYPE,
  useTopPayment,
  type PaymentBridgeEntry,
} from "@/state/paymentBridge";
import { usePlayerHand } from "@/domains/game-shell/components/SecretHand/usePlayerHand";
import {
  loadStoredChoice,
  readStoredObject,
  saveJsonSettings,
  saveStoredChoice,
} from "@/utils/localStorageSettings";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import { useDockSide } from "@/domains/strategy/PromptDock";
import { useGameData } from "@/state/useGameContext";
import type { PlayerData } from "@/entities/data/types";
import { HoldControls } from "./HoldControls";
import { BoostsButton } from "./BoostsButton";
import { SecondaryQueueChip } from "./SecondaryQueueChip";
import {
  DRAG_TYPE,
  FRONTIER_DRAG_TYPE,
  HandCard,
  TABS,
  type CardTab,
  type HandTab,
  type TileKind,
} from "./HandCard";
import { UndoControls } from "./UndoControls";
import { useGameState } from "@/api/useGameState";
import { isTileQueued, queuedTileKeys } from "./queuedPlays";
import { ReactionPauseBanner } from "./ReactionPauseBanner";
import { HeldPlayBanner } from "./HeldPlayBanner";
import { ReactionBannerStack } from "./ReactionBannerShell";
import { ClaimableObjectivesBanner } from "./ClaimableObjectivesBanner";
import { useDockCovered } from "./useDockCovered";
import { useHandDockClear } from "./useHandDockClear";
import { leaveCleanView } from "@/domains/navigation/cleanView";
import { useTableView } from "@/domains/navigation/useTableView";
import { ActionCardPlayModal } from "@/domains/game-shell/components/TurnControls/ActionCardPlayModal";
import {
  postDiscardExcess,
  useActionCardPlayability,
  useHandLimit,
} from "@/api/useActionCard";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchJson } from "@/api/fetchJson";
import { FactionComponentUseModal } from "@/domains/game-shell/components/TurnControls/FactionComponentUseModal";
import {
  reactionPlayables,
  useDismissedReactionKeys,
  type ReactionComponent,
} from "./reactionPlayables";
import { useRelicPlayability } from "@/api/useRelics";
import { usePromissoryPlayability } from "@/api/useFactionComponents";
import { RelicForgePanel } from "@/domains/relics/RelicForgePanel";
import { readyReactions } from "./reactionReady";
import { playUi } from "@/shared/audio/uiSounds";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import hud from "@/shared/ui/hudChrome.module.css";
import styles from "./BottomHandDock.module.css";

/**
 * „Pasek ręki" aktywnego gracza u dołu mapy — styl stołu (TTS): karty leżą
 * wachlarzem jako kafelki z rewersem i nazwą, kliknięcie odsłania pełną kartę
 * (treść + grafika rewersu). Trzy kategorie jako segmenty z licznikami: karty
 * akcji, tajne cele i promissory notes (weksle). Rękę bierze z endpointu
 * ``/game/{id}/hand`` (usePlayerHand z pominięciem bramki — tryb lokalny,
 * operator widzi wszystko), który zwraca rękę AKTYWNEGO gracza.
 *
 * Podgląd jak przy fizycznym stole + ZAGRYWANIE: kartę akcji można przeciągnąć z ręki na strefę
 * „Drop to play" (otwiera formularz zagrania). Podnieść można tylko kartę, którą silnik pozwala
 * zagrać teraz (`/action-card/playable`: tura, faza, okno ACTION, legalne cele); pozostałe są
 * przyciemnione, a podpowiedź mówi dlaczego.
 *
 * Zakładka „Relics" pokazuje relikty gracza (leżą przed nim, nie w ręce). Te z „ACTION:" działają
 * jak karty akcji (`/relic/playable`, ta sama strefa zagrania; relikt zostaje po zagraniu),
 * pasywne są tylko do obejrzenia - działają same i są też w panelu gracza.
 *
 * Zakładka „Techs" to technologie gracza (te same kafelki `Tech` co w panelu gracza, klik =
 * pełna karta); najpierw te, które działają w turze (dawny rząd nad kartą strategii).
 */

const EMPTY_COPY: Record<HandTab, string> = {
  planets: "No planets yet",
  actions: "No action cards in hand",
  secrets: "No objectives",
  notes: "No promissory notes in hand",
  relics: "No relics in play",
  techs: "No technologies",
};

const DOCK_OPEN_KEY = "ti4_bottom_hand_dock_open";
const HAND_TABS_KEY = "ti4_hand_tabs";
const ALL_TAB_KEYS: HandTab[] = TABS.map((t) => t.key);

/**
 * Which tabs the dock shows, remembered per device (`ti4_hand_tabs`). At least one stays on.
 * `show` turns a tab back on (used when the hand is over the limit, so the Action cards fan shows).
 */
function useVisibleHandTabs(): [
  Set<HandTab>,
  (key: HandTab) => void,
  (key: HandTab) => void,
] {
  const [visible, setVisible] = useState<Set<HandTab>>(() => {
    const stored = readStoredObject(HAND_TABS_KEY)?.tabs;
    if (Array.isArray(stored)) {
      const picked = stored.filter(
        (key): key is HandTab => typeof key === "string" && ALL_TAB_KEYS.includes(key as HandTab),
      );
      if (picked.length > 0) return new Set(picked);
    }
    return new Set(ALL_TAB_KEYS);
  });
  const save = (next: Set<HandTab>) => {
    setVisible(next);
    saveJsonSettings(HAND_TABS_KEY, { tabs: [...next] });
  };
  const toggle = (key: HandTab) => {
    const next = new Set(visible);
    if (next.has(key)) {
      if (next.size === 1) return;
      next.delete(key);
    } else {
      next.add(key);
    }
    save(next);
  };
  const show = (key: HandTab) => {
    if (visible.has(key)) return;
    save(new Set(visible).add(key));
  };
  return [visible, toggle, show];
}

function useDockOpen(): [boolean, (next: boolean) => void] {
  const [open, setOpen] = useState(() => {
    const stored = loadStoredChoice(DOCK_OPEN_KEY, ["true", "false"]);
    return stored === null ? true : stored === "true";
  });
  const set = (next: boolean) => {
    setOpen(next);
    saveStoredChoice(DOCK_OPEN_KEY, String(next), "bottom hand dock state");
  };
  return [open, set];
}

/**
 * Technologie gracza w doku ręki: najpierw działające w turze (Fleet Logistics, Transit
 * Diodes, Bio-Stims…), potem reszta. Te same kafelki `Tech` co w panelu gracza.
 */
function TechFan({ player }: { player: PlayerData }) {
  const exhausted = new Set(player.exhaustedTechs);
  const turn = new Set(
    (player.techEffects ?? []).filter((t) => t.contexts.includes("turn")).map((t) => t.alias),
  );
  const groups = [
    { label: "This turn", ids: player.techs.filter((id) => turn.has(id)) },
    { label: turn.size ? "Other" : "", ids: player.techs.filter((id) => !turn.has(id)) },
  ].filter((g) => g.ids.length > 0);
  if (groups.length === 0) {
    return (
      <p className={styles.empty}>
        <IconLayoutGrid size={14} aria-hidden="true" />
        {EMPTY_COPY.techs}
      </p>
    );
  }
  return (
    <div className={styles.techFan} role="tabpanel">
      {groups.map((g) => (
        <div key={g.label || "all"} className={styles.techGroup} role="list" aria-label={g.label || "Technologies"}>
          {g.label && <span className={styles.techGroupLabel}>{g.label}</span>}
          {g.ids.map((id) => (
            <div key={id} role="listitem">
              <Tech techId={id} isExhausted={exhausted.has(id)} playerId={player.discordId ?? undefined} />
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}

/**
 * Planets tab: the viewer's own planet cards, the same `PlayerCardPlanetsArea` as the player
 * panel (real planets, ocean planets, relic pseudo-planets with live values, exhausted state).
 */
function PlanetFan({
  player,
  payment,
}: {
  player: PlayerData;
  payment: PaymentBridgeEntry | null;
}) {
  const planets = player.planets ?? [];
  const pseudoPlanets = player.pseudoPlanets ?? [];
  if (planets.length === 0 && pseudoPlanets.length === 0) {
    return (
      <p className={styles.empty}>
        <IconPlanet size={14} aria-hidden="true" />
        {EMPTY_COPY.planets}
      </p>
    );
  }
  const { regularPlanets, oceanPlanets } = filterPlanetsByOcean(planets);
  const pickable = new Set(payment?.pickable ?? []);
  const pickedIds = new Set(payment?.picked ?? []);
  const exhaustedPlanets = new Set(player.exhaustedPlanets ?? []);
  const exhaustedAbilities = new Set(player.exhaustedPlanetAbilities ?? []);

  const card = (
    id: string,
    options: { isExhausted?: boolean; values?: PseudoPlanetValues } = {},
  ) => {
    const canPick = payment !== null && pickable.has(id);
    const picked = pickedIds.has(id);
    return (
      <div
        key={id}
        data-pickable={canPick || undefined}
        data-picked={payment && picked ? true : undefined}
        draggable={payment !== null ? canPick : undefined}
        onDragStart={(event) => {
          if (!payment || !canPick) {
            event.preventDefault();
            return;
          }
          event.dataTransfer.setData(PLANET_DRAG_TYPE, id);
          event.dataTransfer.effectAllowed = "move";
        }}
      >
        <PlanetCard
          planetId={id}
          legendaryAbilityExhausted={exhaustedAbilities.has(id)}
          isExhausted={options.isExhausted ?? exhaustedPlanets.has(id)}
          picked={picked}
          onPick={canPick && payment ? () => payment.toggle(id) : undefined}
          values={options.values}
          playerId={player.discordId ?? undefined}
        />
      </div>
    );
  };

  return (
    <div className={styles.planetFan} role="tabpanel" aria-label="Planets">
      <Group gap={4} wrap="nowrap" align="flex-start">
        {regularPlanets.map((planetId) => card(planetId))}
        {pseudoPlanets.map((pseudo) =>
          card(pseudo.id, {
            isExhausted: pseudo.exhausted,
            values: pseudo.spendable
              ? { resources: pseudo.resources, influence: pseudo.influence }
              : { influence: pseudo.influence },
          }),
        )}
      </Group>
      {oceanPlanets.length > 0 && (
        <>
          <Box style={{ marginLeft: "2px" }} />
          <Group gap={1} wrap="nowrap" align="flex-start">
            {oceanPlanets.map((planetId) => card(planetId))}
          </Group>
        </>
      )}
    </div>
  );
}

/** Tiles of `fan` that end past its visible right edge (offsets are relative to the frame). */
function tilesPastEdge(fan: HTMLElement): number {
  const edge = fan.scrollLeft + fan.clientWidth + 1;
  let past = 0;
  for (const tile of Array.from(fan.children) as HTMLElement[]) {
    if (tile.getAttribute("role") === "separator") continue;
    if (tile.offsetLeft + tile.offsetWidth > edge) past += 1;
  }
  return past;
}

/**
 * The horizontal card fan with a right-edge cue (PT-08): while tiles remain past the edge, the
 * last visible one fades out and a "+N more" button scrolls one page right. `size` is the tile
 * count, so a new card re-measures the fan.
 */
export function HandFan({ size, children }: { size: number; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const frameRef = useRef<HTMLDivElement>(null);
  const [past, setPast] = useState(0);
  const measure = useCallback(() => {
    const fan = ref.current;
    if (!fan) return;
    setPast(fan.scrollWidth > fan.clientWidth + 1 ? tilesPastEdge(fan) : 0);
  }, []);
  // Re-measure in EVERY commit (T-0520): a tab switch changes the tiles (their widths/counts) even
  // when the tile count - the old effect's only dependency - stays the same, and a dock width moved
  // by a HUD slot changes the fan's visible strip. Waiting for scroll/resize/observer left the
  // "+N" cue describing the previous tab. One layout read per commit, written only on a change.
  useLayoutEffect(measure);
  useEffect(() => {
    const fan = ref.current;
    if (!fan) return;
    measure();
    fan.addEventListener("scroll", measure, { passive: true });
    window.addEventListener("resize", measure);
    const observer = typeof ResizeObserver !== "undefined" ? new ResizeObserver(measure) : null;
    observer?.observe(fan);
    // The frame, not only the fan: the strip the fan can show is the frame's width.
    if (frameRef.current) observer?.observe(frameRef.current);
    return () => {
      fan.removeEventListener("scroll", measure);
      window.removeEventListener("resize", measure);
      observer?.disconnect();
    };
    // `size` stays a dependency: a new card remounts nothing, but re-subscribing harms no one and
    // keeps the first measure of a fresh fan synchronous with its mount commit.
  }, [size, measure]);
  const scrollOn = () => {
    const fan = ref.current;
    if (!fan) return;
    const step = Math.max(84, Math.round(fan.clientWidth * 0.8));
    if (typeof fan.scrollBy === "function") {
      const calm = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
      fan.scrollBy({ left: step, behavior: calm ? "auto" : "smooth" });
    } else {
      fan.scrollLeft += step;
    }
  };
  return (
    <div ref={frameRef} className={styles.fanFrame} data-more={past > 0 || undefined}>
      <div ref={ref} className={styles.fan} role="tabpanel">
        {children}
      </div>
      {past > 0 && (
        <button
          type="button"
          className={styles.fanMore}
          aria-label={`Show ${past} more card${past === 1 ? "" : "s"}`}
          onClick={scrollOn}
        >
          +{past}
          <IconChevronRight size={14} aria-hidden="true" />
        </button>
      )}
    </div>
  );
}

export function BottomHandDock() {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  // „Gracz pulpitu" — aktywny → mówca → pierwszy posadzony. Dzięki temu dok ręki
  // jest widoczny CAŁY CZAS (także w status/agenda, gdy brak aktywnego gracza).
  const deskPlayer = useDeskPlayer();
  // Ręka = zawsze gracz pulpitu (bez podglądu cudzych rąk — decyzja użytkownika 2026-11-14).
  const active = deskPlayer;

  const { data: hand } = usePlayerHand(gameId, {
    ignoreAuthGate: true,
    player: active?.discordId ?? null,
  });
  const [storedOpen, setStoredOpen] = useDockOpen();
  // Przy oknie pełnoekranowym albo oknie decyzji, które wchodzi na rękę (U3), dok startuje
  // ZWINIĘTY; rozwinięcie w tym czasie jest chwilowe (`peek`) i nie nadpisuje zapamiętanego
  // wyboru gracza. Dok leży NAD tymi oknami (karty reakcji, RULES.md 53.5), więc rozwinięty
  // zasłaniałby ich dół.
  const [dockNode, setDockNode] = useState<HTMLElement | null>(null);
  const covered = useDockCovered(dockNode);
  // The player areas on screen: the hand folds to its header the same way, unless it is over the
  // limit (the discard happens here, so it must stay open).
  const inAreas = useTableView() === "areas";
  const [peek, setPeek] = useState(false);
  const [rawTab, setTab] = useState<HandTab>("actions");
  const [visibleTabs, toggleTab, showTab] = useVisibleHandTabs();
  const [filterOpen, setFilterOpen] = useState(false);
  // A hidden tab never stays active: fall back to the first tab still shown in the bar.
  const tab: HandTab = visibleTabs.has(rawTab)
    ? rawTab
    : (TABS.find((t) => visibleTabs.has(t.key))?.key ?? "actions");
  // While a payment window is open (T-0589) the dock shows Planets by itself, then restores
  // the tab the player had before - unless they picked another tab while paying.
  const payment = useTopPayment();
  const paymentOpen = payment !== null;
  const rawTabRef = useRef(rawTab);
  rawTabRef.current = rawTab;
  const paymentWasOpen = useRef(false);
  const paymentReturnTab = useRef<HandTab | null>(null);
  const tabChangedInPayment = useRef(false);
  useEffect(() => {
    if (paymentOpen && !paymentWasOpen.current) {
      paymentWasOpen.current = true;
      paymentReturnTab.current = rawTabRef.current;
      tabChangedInPayment.current = false;
      showTab("planets");
      setTab("planets");
      return;
    }
    if (!paymentOpen && paymentWasOpen.current) {
      paymentWasOpen.current = false;
      const previous = paymentReturnTab.current;
      paymentReturnTab.current = null;
      if (!tabChangedInPayment.current && previous) setTab(previous);
      tabChangedInPayment.current = false;
    }
  }, [paymentOpen, showTab]);
  const selectTab = (key: HandTab) => {
    if (key === tab) return;
    setTab(key);
    if (paymentOpen) tabChangedInPayment.current = true;
  };
  const onToggleTab = (key: HandTab) => {
    if (visibleTabs.has(key) && visibleTabs.size > 1 && key === tab) {
      const next = TABS.find((t) => t.key !== key && visibleTabs.has(t.key))?.key;
      if (next) selectTab(next);
    }
    toggleTab(key);
  };
  // Przeciąganie karty akcji na strefę zagrania; po upuszczeniu otwiera formularz (RULES.md 53).
  const [dragCard, setDragCard] = useState<{
    id: string;
    tab: HandTab;
    frontier?: boolean;
    /** Przeciąganie na stos odrzuconych (ręka ponad limitem), nie zagranie. */
    discard?: boolean;
  } | null>(null);
  const [zoneOver, setZoneOver] = useState(false);
  const [playingCard, setPlayingCard] = useState<{
    id: string;
    tab: HandTab;
    frontier?: boolean;
  } | null>(null);
  // Faction component opened from a reaction banner's "Use <name>" button (T-0423):
  // the same modal DecisionCenter opens for an available-now ability.
  const [usingComponent, setUsingComponent] = useState<ReactionComponent | null>(null);
  // Karty akcji i notki sprawdzamy ZAWSZE (nie tylko przy otwartej zakładce): okno reakcji mija
  // z następnym krokiem gry, więc dok musi je zasygnalizować także zwinięty (RULES.md 54.8).
  const { data: playability } = useActionCardPlayability(
    active?.discordId ?? null,
    (hand?.actionCards.length ?? 0) > 0,
  );
  // Limit ręki (R_action_cards, RULES.md 53.8): nadwyżkę gracz odrzuca SAM, przeciągając karty.
  const { data: handLimit } = useHandLimit(
    active?.discordId ?? null,
    (hand?.actionCards.length ?? 0) > 0,
  );
  const mustDiscard = handLimit?.discard ?? 0;
  const { side } = useDockSide(!!dockNode && !paymentOpen && mustDiscard === 0, dockNode);
  const overlayOpen = covered || side !== "top" || (inAreas && mustDiscard === 0);
  useEffect(() => {
    if (!overlayOpen) setPeek(false);
  }, [overlayOpen]);
  const open = overlayOpen ? peek : storedOpen;
  const setOpen = (next: boolean) => (overlayOpen ? setPeek(next) : setStoredOpen(next));
  const [discardError, setDiscardError] = useState<string | null>(null);
  const queryClient = useQueryClient();
  const discardCard = async (cardId: string) => {
    if (!active?.discordId) return;
    const error = await postDiscardExcess(active.discordId, cardId);
    setDiscardError(error);
    for (const key of ["playerHand", "actionCardPlayable"]) {
      void queryClient.invalidateQueries({ queryKey: [key] });
    }
  };
  // Nadwyżka sama się pokazuje: dok otwiera się na kartach akcji (komponent wyskakuje sam).
  // Tylko przy POJAWIENIU się nadwyżki (zmiana false → true), więc ref zamiast zależności.
  const overLimit = mustDiscard > 0;
  const surfaced = useRef(false);
  useEffect(() => {
    if (!overLimit) {
      surfaced.current = false;
      return;
    }
    if (surfaced.current) return;
    surfaced.current = true;
    leaveCleanView();
    // The over-limit banner names Action cards: that tab (and its fan) must be the one shown.
    showTab("actions");
    setTab("actions");
    if (overlayOpen) setPeek(true);
    else setStoredOpen(true);
  });
  // Fetched while the dock is open: another player's relic agent copied through a proxy (Ssruu:
  // JR-XS455-O) joins the Relics tab, so its count must be known before the tab is opened.
  const { data: relicPlayability } = useRelicPlayability(active?.discordId ?? null, open);
  const noteColors = useFactionColors();
  // Promissory notes (RULES.md 61.2): zagrywalne w otwartym oknie, nigdy własne.
  const { data: notePlayability } = usePromissoryPlayability(
    active?.discordId ?? null,
    (hand?.promissoryNotes.length ?? 0) > 0,
  );
  const reactions = useMemo(
    () => readyReactions(playability, notePlayability),
    [playability, notePlayability],
  );
  const reactionTabs = useMemo(
    () => new Set<HandTab>(reactions.map((r) => r.tab)),
    [reactions],
  );
  const reactionIds = useMemo(
    () => new Set(reactions.map((r) => `${r.tab}:${r.id}`)),
    [reactions],
  );
  // The viewer's own plays queued during a protective reaction pause (RULES.md 54.17): the tile
  // stays in hand, marked "Queued" and not draggable, until it resolves after the pause.
  const { data: gameState } = useGameState(gameId);
  const queuedKeys = useMemo(
    () => queuedTileKeys(gameState?.queuedPlays),
    [gameState?.queuedPlays],
  );
  // Faction components usable now (same shared query as DecisionCenter, RULES.md 62.0):
  // the banners name them next to Pass, from this viewer's own row only (T-0423).
  const availableNow = useQuery({
    queryKey: ["factionComponentAvailableNow"],
    staleTime: 0,
    enabled: Boolean(active?.discordId),
    queryFn: async () =>
      (await fetchJson<{ components: ReactionComponent[] }>(
        "/bot/faction-component/available-now",
        "available abilities",
      )).components,
  });
  // Every game step can open or close a component window.
  useEffect(() => {
    void availableNow.refetch();
  }, [gameState]);
  // "Not now" dismissals from the hand DecisionFrames are shared (reactionPlayables store):
  // a card dismissed there stays hidden as a banner button in the same window (attempt 2).
  const bannerDismissedKeys = useDismissedReactionKeys(active?.discordId, gameId);
  // Named play buttons for the reaction banners, from the desk player's own playability:
  // ready reaction cards/notes (muted ones excluded) plus available-now components. A card
  // click runs the same `setPlayingCard` path as dropping the card; a component click opens
  // the same use modal as DecisionCenter.
  const bannerPlayables = useMemo(
    () =>
      reactionPlayables({
        viewerId: active?.discordId ?? null,
        actions: playability,
        notes: notePlayability,
        components: availableNow.data,
        mutedCards: active?.reactionPrefs?.mutedCards,
        dismissedKeys: bannerDismissedKeys,
        nameOfCard: (id) => getActionCard(id)?.name,
        nameOfNote: (id) => getPromissoryNoteData(id, noteColors)?.displayName,
        onPlayCard: (tab, id) => {
          playUi("drop");
          setPlayingCard({ id, tab });
        },
        onUseComponent: setUsingComponent,
      }),
    [
      active?.discordId,
      active?.reactionPrefs?.mutedCards,
      bannerDismissedKeys,
      playability,
      notePlayability,
      availableNow.data,
      noteColors,
    ],
  );
  // Karta, której okno minęło ostatnim krokiem (Public Disgrace): zagranie przez hold-rewind.
  const holdSeq =
    playingCard && playingCard.tab === "actions" && !playingCard.frontier
      ? playability?.[playingCard.id]?.hold_seq
      : undefined;
  // Karty frontier (Enigmatic Device) są jawne i wchodzą do zakładki Action cards.
  const frontierIds = useMemo(() => active?.frontierCards ?? [], [active?.frontierCards]);
  const { data: frontierPlayability } = useRelicPlayability(
    active?.discordId ?? null,
    open && tab === "actions" && frontierIds.length > 0,
    "frontier-card",
  );
  // Relikty są jawne (leżą przed graczem), więc lista idzie z danych gracza, nie z endpointu ręki.
  const relicIds = useMemo(() => {
    const own = active?.relics ?? [];
    const copied = Object.values(relicPlayability ?? {})
      .filter((row) => row.copied_by && !own.includes(row.relic_id))
      .map((row) => row.relic_id);
    return copied.length > 0 ? [...own, ...copied] : own;
  }, [active?.relics, relicPlayability]);
  const exhaustedRelics = useMemo(
    () => new Set(active?.exhaustedRelics ?? []),
    [active?.exhaustedRelics],
  );

  // "Objectives" tab: secret objectives in hand, then (after a divider) the revealed public ones.
  const objectives = useGameData()?.objectives;
  const publicTiles = useMemo(
    () => [
      ...(objectives?.stage1Objectives ?? [])
        .filter((o) => o.revealed)
        .map((o) => ({ id: o.key, kind: "public1" as TileKind })),
      ...(objectives?.stage2Objectives ?? [])
        .filter((o) => o.revealed)
        .map((o) => ({ id: o.key, kind: "public2" as TileKind })),
    ],
    [objectives],
  );

  const counts = useMemo(
    () => ({
      planets:
        (active?.planets?.length ?? 0) + (active?.pseudoPlanets?.length ?? 0),
      actions: (hand?.actionCards.length ?? 0) + frontierIds.length,
      secrets: (hand?.secretObjectives.length ?? 0) + publicTiles.length,
      notes: hand?.promissoryNotes.length ?? 0,
      relics: relicIds.length,
      techs: active?.techs.length ?? 0,
    }),
    [
      hand,
      relicIds,
      frontierIds,
      active?.techs.length,
      active?.planets?.length,
      active?.pseudoPlanets?.length,
      publicTiles.length,
    ],
  );

  const ids = useMemo(() => {
    if (tab === "planets") return [] as string[];
    if (tab === "relics") return relicIds;
    if (tab === "techs") return [] as string[];
    if (!hand) return [] as string[];
    if (tab === "actions") return [...hand.actionCards, ...frontierIds];
    if (tab === "secrets") return hand.secretObjectives;
    return hand.promissoryNotes;
  }, [hand, tab, relicIds, frontierIds]);
  const shownPublics = tab === "secrets" ? publicTiles : [];


  // Mierzymy wysokość doku (zwinięty / rozwinięty) i wystawiamy ją jako zmienną CSS
  // ``--hand-dock-clear`` na <html> - pastylki powrotu do okien (produkcja, technologie…)
  // ustawiają się NAD dokiem, także gdy wachlarz kart jest otwarty.
  useHandDockClear(dockNode, open);

  // Dock pojawia się tylko, gdy jest aktywny gracz (jego rękę pokazujemy).
  if (!active) return null;
  const planetsCount =
    (active.planets?.length ?? 0) + (active.pseudoPlanets?.length ?? 0);

  return (
    <>
    <section
      ref={setDockNode}
      className={`${hud.plate} ${styles.dock}`}
      data-open={open || undefined}
      aria-label="Your hand"
      // Over the hand limit the discard is a decision: the clean view leaves the hand alone.
      data-chrome={mustDiscard > 0 ? undefined : ""}
      {...tutorialTarget(TUTORIAL_TARGETS.hand)}
    >
      <div className={styles.bar}>
        <span className={styles.who}>
          {active.faction && (
            <CircularFactionIcon faction={active.faction} size={20} />
          )}
          <span className={styles.whoName}>
            {active.flexibleDisplayName || active.faction || "Active player"}
          </span>
        </span>

        {/* Segmenty kategorii z licznikami (jak zakładki ręki). */}
        <div className={styles.tabs} role="tablist" aria-label="Hand category">
          {TABS.filter((t) => visibleTabs.has(t.key)).map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.key}
                type="button"
                role="tab"
                aria-selected={tab === t.key}
                className={styles.tab}
                style={{ "--hk": t.tone } as CSSProperties}
                data-hand-tab={t.key}
                data-active={tab === t.key || undefined}
                data-reaction={reactionTabs.has(t.key) || undefined}
                title={
                  reactionTabs.has(t.key)
                    ? "A reaction card here can be played right now"
                    : undefined
                }
                onClick={() => selectTab(t.key)}
              >
                <Icon size={14} aria-hidden="true" />
                <span className={styles.tabLabel}>{t.label}</span>
                <b className={styles.tabCount}>{counts[t.key]}</b>
              </button>
            );
          })}
        </div>

        <div className={styles.tools}>
        {active.discordId && <UndoControls playerId={active.discordId} />}
        {active.discordId && <HoldControls playerId={active.discordId} />}
        {/* Cooperative agents of others, only while one is available (RULES.md 54.15). */}
        <BoostsButton player={active} />
        {active.discordId && <SecondaryQueueChip playerId={active.discordId} />}
        <span className={styles.toolsSep} aria-hidden="true" />

        <Popover
          opened={filterOpen}
          onChange={setFilterOpen}
          position="top-end"
          offset={8}
        >
          <Popover.Target>
            <UnstyledButton
              type="button"
              className={styles.filter}
              aria-haspopup="dialog"
              aria-expanded={filterOpen}
              aria-label="Filter"
              title="Choose which tabs the dock shows"
              onClick={() => setFilterOpen((o) => !o)}
            >
              <IconFilter size={14} aria-hidden="true" />
              <span className={styles.filterLabel}>Filter</span>
            </UnstyledButton>
          </Popover.Target>
          <Popover.Dropdown className={styles.filterPanel} p={8}>
            <div role="dialog" aria-label="Filter tabs" className={styles.filterChips}>
              {TABS.map((t) => (
                <ToggleChip
                  key={t.key}
                  checked={visibleTabs.has(t.key)}
                  disabled={visibleTabs.has(t.key) && visibleTabs.size === 1}
                  label={t.label}
                  onChange={() => onToggleTab(t.key)}
                />
              ))}
            </div>
          </Popover.Dropdown>
        </Popover>

        <UnstyledButton
          className={styles.collapse}
          aria-expanded={open}
          aria-label={open ? "Collapse hand" : "Expand hand"}
          title={open ? "Collapse hand" : "Expand hand"}
          onClick={() => setOpen(!open)}
        >
          <IconChevronUp
            size={16}
            className={cx(styles.chevron, open && styles.chevronOpen)}
            aria-hidden="true"
          />
        </UnstyledButton>
        </div>
      </div>

      {/* Hand limit: a row of the dock header (PT-07), so it counts in --hand-dock-clear and the
          windows that stand above the hand stand above it too - never over their Confirm row. */}
      {mustDiscard > 0 && (
        <div className={styles.discardBanner} role="status">
          <IconTrash size={14} aria-hidden="true" />
          <span>
            Hand limit {handLimit?.handLimit ?? 7}: drag {mustDiscard} action card
            {mustDiscard === 1 ? "" : "s"} onto the discard pile.
          </span>
          {discardError && <b className={styles.discardError}>{discardError}</b>}
        </div>
      )}

      {/* The expanded part has a MINIMUM height (CSS ``.body``) and grows with extra rows
          (relic fragments / forge) instead of scrolling. */}
      {open && (
      <div
        className={styles.body}
        // Pusta zakładka (np. brak kart akcji na starcie) nie trzyma 176 px pustej tacy
        // nad planszą - ręka kurczy się do jednej linii komunikatu.
        data-empty={
          (tab === "planets"
            ? planetsCount === 0
            : tab !== "techs" && tab !== "relics" && ids.length === 0 && shownPublics.length === 0) ||
          undefined
        }
      >

      {/* Fragmenty -> relikt (RULES.md 59.7): przycisk „Forge relic" nad reliktami. */}
      {tab === "relics" && active.discordId && (
        <RelicForgePanel playerId={active.discordId} enabled />
      )}


      {tab === "planets" && <PlanetFan player={active} payment={payment} />}
      {tab === "techs" && <TechFan player={active} />}

      {tab !== "techs" && tab !== "planets" && (
        <HandFan size={ids.length + shownPublics.length}>
          {ids.length === 0 && shownPublics.length === 0 ? (
            <p className={styles.empty}>
              <IconLayoutGrid size={14} aria-hidden="true" />
              {EMPTY_COPY[tab]}
            </p>
          ) : (
            ids.map((id, index) => {
              const relic = tab === "relics" ? relicPlayability?.[id] : undefined;
              const passive = relic?.kind === "passive";
              const relicTag =
                tab === "relics"
                  ? [
                      relic ? (passive ? "Passive" : "Action") : undefined,
                      relic?.copied_by ? "Copied" : undefined,
                      (relic?.copied_by ? relic.exhausted : exhaustedRelics.has(id))
                        ? "Exhausted"
                        : undefined,
                    ]
                      .filter(Boolean)
                      .join(" · ") || undefined
                  : undefined;
              const frontier = tab === "actions" && frontierIds.includes(id);
              return (
                <HandCard
                  key={`${tab}-${id}-${index}`}
                  tab={tab as CardTab}
                  id={id}
                  frontier={frontier}
                  queued={isTileQueued(queuedKeys, tab, id)}
                  reaction={!frontier && reactionIds.has(`${tab}:${id}`)}
                  discardable={mustDiscard > 0 && tab === "actions" && !frontier}
                  play={
                    frontier
                      ? frontierPlayability?.[id]
                      : tab === "actions"
                        ? playability?.[id]
                        : tab === "notes"
                          ? notePlayability?.[id]
                          : relic
                  }
                  relicTag={relicTag}
                  passive={passive}
                  onPlay={() => {
                    // Ta sama ścieżka co upuszczenie na strefę zagrania / stos odrzuconych.
                    playUi("drop");
                    if (mustDiscard > 0 && tab === "actions" && !frontier) {
                      void discardCard(id);
                      return;
                    }
                    setPlayingCard({ id, tab, frontier });
                  }}
                  onDragChange={(cardId) => {
                    setDragCard(
                      cardId === null
                        ? null
                        : {
                            id: cardId,
                            tab,
                            frontier,
                            discard: mustDiscard > 0 && tab === "actions" && !frontier,
                          },
                    );
                    if (cardId === null) setZoneOver(false);
                  }}
                />
              );
            })
          )}
          {shownPublics.length > 0 && ids.length > 0 && (
            <span className={styles.fanDivider} role="separator" aria-orientation="vertical" />
          )}
          {shownPublics.map((o) => (
            <HandCard key={`${o.kind}-${o.id}`} tab={o.kind} id={o.id} />
          ))}
        </HandFan>
      )}
      </div>
      )}
    </section>

    {/* One top slot for both windows (T-0434): never two banners painted over each other. */}
    <ReactionBannerStack
      live={Boolean(
        gameState?.heldPlay ||
          gameState?.reactionPause ||
          (gameState?.pendingWindow?.windowType === "REACTION" &&
            !gameState.pendingWindow.isComplete),
      )}
      label={
        gameState?.heldPlay && gameState?.reactionPause
          ? "Sabotage and reaction windows"
          : gameState?.heldPlay
            ? "Sabotage window"
            : "Reaction window"
      }
    >
      <HeldPlayBanner
        viewerId={active.discordId ?? null}
        playables={bannerPlayables}
        playing={dragCard !== null || playingCard !== null}
        onNeedHand={() => {
          setOpen(true);
          selectTab("actions");
        }}
      />
      <ReactionPauseBanner
        viewerId={active.discordId ?? null}
        playables={bannerPlayables}
        onNeedHand={() => {
          setOpen(true);
          selectTab("actions");
        }}
      />
    </ReactionBannerStack>
    <ClaimableObjectivesBanner
      viewerId={active.discordId ?? null}
      objectives={hand?.claimableObjectives ?? []}
    />

    {/* Strefa zagrania - poza <section>, bo transform doku zmieniłby pozycję `fixed`. */}
    {dragCard && (
      <div
        className={styles.dropZone}
        data-over={zoneOver || undefined}
        data-discard={dragCard.discard || undefined}
        onDragOver={(e) => {
          e.preventDefault();
          e.dataTransfer.dropEffect = "move";
          setZoneOver(true);
        }}
        onDragLeave={() => setZoneOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          const dragged = dragCard;
          setZoneOver(false);
          setDragCard(null);
          if (!dragged) return;
          playUi("drop");
          if (dragged.discard) {
            const discarded = e.dataTransfer.getData("text/x-actioncard") || dragged.id;
            void discardCard(discarded);
            return;
          }
          const type = dragged.frontier
            ? FRONTIER_DRAG_TYPE
            : (DRAG_TYPE[dragged.tab] ?? "text/x-actioncard");
          const cardId = e.dataTransfer.getData(type);
          if (cardId) {
            setPlayingCard({
              id: cardId,
              tab: dragged.tab,
              frontier: dragged.frontier,
            });
          }
        }}
      >
        <span className={styles.dropLabel}>
        {dragCard.discard ? (
          <IconTrash size={18} aria-hidden="true" />
        ) : (
          <IconPlayerPlayFilled size={18} aria-hidden="true" />
        )}
        <span>
          {dragCard.discard
            ? "Drop to discard"
            : `Drop to ${dragCard.tab === "relics" ? "use" : "play"}`}{" "}
          {dragCard.tab === "relics"
            ? (getRelicData(dragCard.id)?.name ?? dragCard.id)
            : dragCard.tab === "notes"
              ? (getPromissoryNoteData(dragCard.id, noteColors)?.displayName || dragCard.id)
            : dragCard.frontier
              ? (getExploration(dragCard.id)?.name ?? dragCard.id)
              : (getActionCard(dragCard.id)?.name ?? dragCard.id)}
        </span>
        </span>
      </div>
    )}

    {playingCard && active.discordId && (
      <ActionCardPlayModal
        key={`${playingCard.tab}-${playingCard.id}`}
        kind={
          playingCard.frontier
            ? "frontier"
            : playingCard.tab === "relics"
              ? "relic"
              : playingCard.tab === "notes"
                ? "note"
                : "card"
        }
        cardId={playingCard.id}
        cardName={
          playingCard.tab === "relics"
            ? (getRelicData(playingCard.id)?.name ?? playingCard.id)
            : playingCard.tab === "notes"
              ? (getPromissoryNoteData(playingCard.id, noteColors)?.displayName || playingCard.id)
            : playingCard.frontier
              ? (getExploration(playingCard.id)?.name ?? playingCard.id)
              : (getActionCard(playingCard.id)?.name ?? playingCard.id)
        }
        playerId={active.discordId}
        seq={holdSeq ?? undefined}
        onClose={() => setPlayingCard(null)}
        onPlayed={() => setPlayingCard(null)}
      />
    )}

    {usingComponent && (
      <FactionComponentUseModal
        kind={usingComponent.kind}
        componentId={usingComponent.component_id}
        name={usingComponent.name}
        playerId={usingComponent.player_id}
        onClose={() => setUsingComponent(null)}
        onDone={() => {
          setUsingComponent(null);
          void queryClient.invalidateQueries({ queryKey: ["factionComponentAvailableNow"] });
        }}
      />
    )}
    </>
  );
}

export default BottomHandDock;
