/*
 * Finished games in the lobby (T-0841, backend `src/api/routers/records.py`): read only, the
 * server writes a record when a table's game ends. A seat a bot finished already arrives as
 * "bot (for <nick>)".
 */
import { useQuery } from "@tanstack/react-query";
import { Alert, Button, Text } from "@/ds";
import { useFactions } from "@/api/useNewGame";
import { accountCall } from "./accountApi";
import styles from "./HistoryPanel.module.css";

/** Wire shape of `GameRecordView`. */
export type GameRecord = {
  id: number;
  table_name: string;
  visibility: string;
  ended_at: number;
  rounds: number;
  players: {
    name: string;
    faction: string | null;
    /** `null` = eliminated. */
    victory_points: number | null;
    place: number;
    winner: boolean;
  }[];
};

/** A game ends rarely: no need for the lobby's fast table poll. */
const HISTORY_REFRESH_MS = 30_000;

export function HistoryPanel() {
  const { data, isError, refetch } = useQuery<GameRecord[]>({
    queryKey: ["gameRecords"],
    refetchInterval: HISTORY_REFRESH_MS,
    queryFn: () => accountCall<GameRecord[]>("/bot/lobby-hub/history", "GET"),
  });
  const { data: factions } = useFactions();
  const factionName = (id: string) => factions?.find((f) => f.id === id)?.name ?? id;

  return (
    <section aria-label="Finished games" className={styles.history}>
      <h2 className={styles.title}>Finished games</h2>
      {data ? (
        data.length === 0 ? (
          <Text>No finished games yet.</Text>
        ) : (
          <div className={styles.games}>
            {data.map((game) => (
              <article key={game.id} className={styles.game} aria-label={game.table_name}>
                <div>
                  <h3 className={styles.name}>{game.table_name}</h3>
                  <p className={styles.when}>
                    {new Date(game.ended_at * 1000).toLocaleString()}, {game.rounds}{" "}
                    {game.rounds === 1 ? "round" : "rounds"}
                  </p>
                </div>
                <ul className={styles.seats}>
                  {game.players.map((player, index) => {
                    const line = [
                      `${player.place}. ${player.name}`,
                      player.faction && factionName(player.faction),
                      player.victory_points === null
                        ? "eliminated"
                        : `${player.victory_points} VP`,
                      player.winner && "Winner",
                    ]
                      .filter(Boolean)
                      .join(" · ");
                    return <li key={index}>{player.winner ? <strong>{line}</strong> : line}</li>;
                  })}
                </ul>
              </article>
            ))}
          </div>
        )
      ) : isError ? (
        <Alert color="red" role="alert">
          Could not load the finished games.{" "}
          <Button type="button" variant="default" size="sm" onClick={() => void refetch()}>
            Try again
          </Button>
        </Alert>
      ) : (
        <Text role="status">Loading finished games…</Text>
      )}
    </section>
  );
}
