/*
 * Finished games in the lobby (T-0841, backend `src/api/routers/records.py`): read only, the
 * server writes a record when a table's game ends. A seat a bot finished already arrives as
 * "bot (for <nick>)".
 */
import { useQuery } from "@tanstack/react-query";
import { Alert, Button, Paper, Stack, Text, Title } from "@/ds";
import { useFactions } from "@/api/useNewGame";
import { accountCall } from "./accountApi";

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
    <section aria-label="Finished games">
      <Title order={2}>Finished games</Title>
      {data ? (
        data.length === 0 ? (
          <Text>No finished games yet.</Text>
        ) : (
          <Stack gap="sm">
            {data.map((game) => (
              <Paper key={game.id} component="article" aria-label={game.table_name}>
                <Text>
                  <strong>{game.table_name}</strong> ·{" "}
                  {new Date(game.ended_at * 1000).toLocaleString()} · {game.rounds}{" "}
                  {game.rounds === 1 ? "round" : "rounds"}
                </Text>
                <ul>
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
              </Paper>
            ))}
          </Stack>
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
