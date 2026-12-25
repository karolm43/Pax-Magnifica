import { useEffect, useMemo, useState, type CSSProperties } from "react";
import { useParams } from "react-router-dom";
import { useGameData } from "@/state/useGameContext";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import { voterSeats } from "@/domains/agenda/agendaView";
import { playerName, playerRgb } from "@/domains/strategy/PlayerChip";
import { loadFactionAccent, loadPortrait } from "@/domains/setup/FactionBackdrop";
import { filterPlayersWithAssignedFaction } from "@/entities/game/playerUtils";
import { PlayerBoard } from "./board/PlayerBoard";
import { briefingMode, commanderTips, vpRank } from "./commanderTips";
import { compareEmpires } from "./empireCompare";
import { Playmat } from "./board/Playmat";
import { Advisor } from "./EmpireDock";
import { empireStats } from "./empireStats";
import { TablePieces } from "./TablePanels";
import { SeatSwitcher, TableBadges } from "./TableStrip";
import styles from "./PlayerTab.module.css";

/*
 * PLAYER TAB - one player with the COMPLETE information, always available: it does not depend on
 * anyone having the turn. Shows the desk player (``useDeskPlayer``) by default; the seat switcher
 * at the top shows anyone else.
 * [seat row: every player | state of the shown one]
 * [playmat: leaders | faction sheet | command sheet, then technologies, strategy card, planets,
 *  cards in play and the hand]
 * [advisor: briefing / opponent intel, the player against the table, shipyard, army strength]
 * Turn actions live in the control panel on the map - not duplicated here.
 */

export function PlayerTab() {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const gameData = useGameData();
  const { data: gameState } = useGameState(gameId);
  const desk = useDeskPlayer();
  const players = useMemo(
    () => filterPlayersWithAssignedFaction(gameData?.playerData ?? []),
    [gameData?.playerData],
  );
  const [chosenColor, setChosenColor] = useState<string | null>(null);
  // Zmiana gracza pulpitu (np. logowanie do miejsca) wraca do niego.
  useEffect(() => setChosenColor(null), [desk?.color]);
  const player = players.find((p) => p.color === chosenColor) ?? desk ?? players[0];

  // Every board is ready before it is looked at: no empty scene on a change of player.
  // Keyed by text: `players` is a new array after every move, and a missing picture is not asked for again each time.
  const seats = JSON.stringify(players.map((p) => ({ id: p.faction, leaders: p.leaderIDs ?? [] })));
  useEffect(() => {
    for (const seat of JSON.parse(seats) as { id: string; leaders: string[] }[]) {
      void loadFactionAccent(seat.id);
      void loadPortrait(seat);
    }
  }, [seats]);

  const empire = useMemo(
    () => (player ? empireStats(player, gameData?.tiles) : undefined),
    [player, gameData?.tiles],
  );

  const compare = useMemo(
    () => (player ? compareEmpires(player, players, gameData?.tiles) : []),
    [player, players, gameData?.tiles],
  );

  if (!player) {
    return (
      <div className={styles.empty}>
        <p>No players seated in this game yet.</p>
      </div>
    );
  }

  const phase = gameState?.phase ?? "unknown";
  const turnColor = gameState?.activeTurnPlayer ?? gameState?.activePlayer ?? null;
  const isDesk = desk != null && player.color === desk.color;
  const vpsToWin = gameData?.vpsToWin ?? 10;
  const objectives = [
    ...(gameData?.objectives?.stage1Objectives ?? []),
    ...(gameData?.objectives?.stage2Objectives ?? []),
    ...(gameData?.objectives?.customObjectives ?? []),
  ];
  const agenda = gameState?.agendaPhase ?? null;
  const tipContext = {
    player,
    players,
    objectives,
    vpsToWin,
    phase,
    isTurn: turnColor === player.color,
    agenda,
    empire,
    viewer: desk ?? null,
  };
  const tips = commanderTips(tipContext);
  const scouting = briefingMode(tipContext) === "scout";
  const voter = phase.startsWith("agenda") ? agenda?.voters[player.discordId] : undefined;

  return (
    <div className={styles.layout} style={{ "--pc": playerRgb(player.color) } as CSSProperties}>
      <div className={styles.strip}>
        <SeatSwitcher
          players={players}
          selectedColor={player.color}
          turnColor={turnColor}
          vpsToWin={vpsToWin}
          onSelect={(color) => setChosenColor(color === desk?.color ? null : color)}
        />
        <TableBadges
          player={player}
          vpsToWin={vpsToWin}
          rank={vpRank(player, players)}
          votes={voter ? voterSeats(voter) : null}
          scouting={scouting}
        />
      </div>
      <Playmat label={`${playerName(player)}: play area`} faction={player.faction}>
        <PlayerBoard player={player} empire={empire} />
        <TablePieces gameId={gameId} player={player} players={players} own={isDesk} empire={empire} />
      </Playmat>
      <Advisor player={player} players={players} scouting={scouting} tips={tips} empire={empire} compare={compare} />
    </div>
  );
}

export default PlayerTab;
