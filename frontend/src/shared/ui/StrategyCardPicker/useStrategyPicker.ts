/*
 * One source of truth for the Strategy Phase picker.
 *
 * The strategy picker is mounted twice: as the big card table over the map
 * (``StrategyCardTable``) and inside the player tab (``GameStatePanel`` full
 * variant). Historically each copy resolved the picker, the Checks & Balances
 * recipient and the "everyone has picked" gate on its own and drifted apart.
 * This hook owns that logic once; the two call sites only choose a layout.
 *
 * Data comes exclusively from the existing web-data hooks (R8.2):
 * - ``useGameState`` -> phase, active player (the picker), speaker, pick count;
 * - ``useStrategyCards`` -> the set's cards + their state (``StrategyCardState[]``);
 * - ``useGameData`` -> ``playerData`` (owner colour + faction mark);
 * - ``useBoardEditor`` -> pick / next phase / skip / set speaker actions.
 */
import { useCallback, useState } from "react";
import { useParams } from "react-router-dom";
import { useGameState } from "@/api/useGameState";
import {
  useBoardEditor,
  useStrategyCards,
  type StrategyCardState,
} from "@/api/useBoardEditor";
import { useSettingsStore } from "@/state/appStore";
import { useGameData } from "@/state/useGameContext";
import { DEFAULT_GAME_ID } from "@/config";
import type { PlayerData } from "@/entities/data/types";
import { filterPlayersWithAssignedFaction } from "@/entities/game/playerUtils";
import { useCanActAs } from "@/domains/network/useNetworkMe";

export type StrategyPicker = {
  /** Cards of the active set, in initiative order (empty while loading). */
  cards: StrategyCardState[];
  /** Seated players (faction assigned) — pick order, recipients, speaker chips. */
  players: PlayerData[];
  /** Seat whose turn it is to pick; ``undefined`` when nobody is up. */
  pickerPlayer: PlayerData | undefined;
  /** ``discordId`` the pick is sent for (``null`` when no picker is up). */
  pickerId: string | null;
  /**
   * This client picks for ``pickerId`` (network game: only the picker's own seat; local mode
   * or a host without a seat: always). Watchers see the table but cannot pick for others.
   */
  mayPick: boolean;
  speakerPlayer: PlayerData | undefined;
  /** Cards per player (``null`` when unknown — 3..8 players expected). */
  pickCount: number | null;
  /** Every player already holds ``pickCount`` cards (RULES.md 13). */
  allPicked: boolean;
  /** Speaker order, starting at the Speaker (falls back to seat order). */
  pickOrder: PlayerData[];
  /** Checks and Balances (RULES.md 51.6): picker must hand the card to someone. */
  needsRecipient: boolean;
  /** Players the picked card can still be given to (never the picker). */
  recipients: PlayerData[];
  recipient: string | null;
  setRecipient: (playerId: string | null) => void;
  /** Serialises requests: a second click is ignored while one is in flight. */
  busy: boolean;
  /** Settings -> Testing: God-Mode vents (skip phase) are available. */
  godMode: boolean;
  /** The Speaker (or host without a seat) may advance to the Action Phase. */
  canAdvance: boolean;
  pick: (initiative: number) => void;
  advance: () => void;
  skip: () => void;
  setSpeaker: (playerId: string) => void;
  isSpeaker: (player: PlayerData) => boolean;
};

export function useStrategyPicker(): StrategyPicker {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: gameState } = useGameState(gameId);
  const { data: cards } = useStrategyCards();
  const gameData = useGameData();
  const { pickStrategyCard, nextPhase, skipPhase, setSpeaker } = useBoardEditor();
  const godMode = useSettingsStore((s) => s.settings.skipPhases);
  const canActAs = useCanActAs();

  // Block a second request until the first one resolves (same guard the two
  // former pickers had).
  const [busy, setBusy] = useState(false);
  // Checks and Balances (RULES.md 51.6): who receives the chosen card.
  const [recipient, setRecipient] = useState<string | null>(null);

  const run = useCallback(
    async (fn: () => Promise<void>): Promise<void> => {
      if (busy) return;
      setBusy(true);
      try {
        await fn();
      } finally {
        setBusy(false);
      }
    },
    [busy],
  );

  const players = filterPlayersWithAssignedFaction(gameData?.playerData ?? []);
  const allCards = cards ?? [];

  const pickerColor = gameState?.activePlayer ?? null;
  const pickerPlayer = pickerColor
    ? players.find((p) => p.color === pickerColor)
    : undefined;
  const pickerId = pickerPlayer?.discordId ?? null;
  const mayPick = pickerId !== null && canActAs(pickerId);

  const speakerColor = gameState?.speaker ?? null;
  const speakerPlayer = speakerColor
    ? players.find((p) => p.color === speakerColor)
    : undefined;
  const isSpeaker = useCallback(
    (player: PlayerData) => speakerPlayer?.discordId === player.discordId,
    [speakerPlayer?.discordId],
  );

  const pickCount = gameState?.strategyPickCount ?? null;
  const allPicked =
    pickCount !== null &&
    players.length > 0 &&
    players.every((p) => (p.scs?.length ?? 0) >= pickCount);

  // Pick order = speaker order (seating rotates from the Speaker). Falls back
  // to the raw seat order when the backend does not provide one.
  const pickOrder = (gameState?.seatingOrder ?? [])
    .map((color) => players.find((p) => p.color === color))
    .filter((p): p is PlayerData => p !== undefined);
  const orderedPlayers = pickOrder.length > 0 ? pickOrder : players;

  // Checks and Balances: only while a picker is up, and only for the players
  // that can still receive a card (never the picker, never someone already done).
  const needsRecipient =
    Boolean(gameState?.strategyGivesCards) && pickerId !== null;
  const recipients = needsRecipient
    ? players.filter(
        (p) =>
          p.discordId !== pickerId &&
          (pickCount === null || (p.scs?.length ?? 0) < pickCount),
      )
    : [];

  const pick = (initiative: number) => {
    if (pickerId === null || !mayPick || busy) return;
    void run(() =>
      pickStrategyCard(pickerId, initiative, recipient ?? undefined),
    );
  };

  const advance = () => void run(nextPhase);
  const skip = () => void run(skipPhase);

  return {
    cards: allCards,
    players,
    pickerPlayer,
    pickerId,
    mayPick,
    speakerPlayer,
    pickCount,
    allPicked,
    pickOrder: orderedPlayers,
    needsRecipient,
    recipients,
    recipient,
    setRecipient,
    busy,
    godMode,
    // Only the Speaker (or a host without a seat / local mode) starts the
    // Action Phase, mirroring the backend's actor check.
    canAdvance: speakerPlayer?.discordId
      ? canActAs(speakerPlayer.discordId)
      : false,
    pick,
    advance,
    skip,
    setSpeaker: (playerId: string) => void run(() => setSpeaker(playerId)),
    isSpeaker,
  };
}
