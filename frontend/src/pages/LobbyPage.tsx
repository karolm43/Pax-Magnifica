/*
 * The lobby (T-0837): after login, the table list with create / join / resume,
 * an invite box on private tables the player hosts, the players-online list
 * and the lobby chat — all on the T-0836 hooks. Choosing a table joins it
 * (join stores the seat token and makes the table current in the URL) and
 * opens the existing in-table lobby at `/`; an account alone never opens the
 * socket or counts as joined — only a successful join navigates away.
 *
 * A refresh lands back here (the account cookie persists, `?table=` keeps the
 * current table) with a "return to your table" shortcut. The session is
 * re-checked periodically: when it expires, `/account/me` answers 401 and
 * this page sends the player to `/login` — the login page sends account
 * holders back here, so the two never loop.
 */
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { Alert, Box, Button, Paper, Stack, Text, TextInput, Title } from "@/ds";
import { getCurrentTableId, tableDestination } from "@/api/actorIdentity";
import { useAccountMe, useLogout } from "@/domains/account/accountApi";
import { AdminPanel } from "@/domains/account/AdminPanel";
import { HistoryPanel } from "@/domains/account/HistoryPanel";
import {
  useCreateTable,
  useInviteToTable,
  useJoinTable,
  useLobbyChat,
  useOnlineAccounts,
  useSendLobbyChat,
  useTables,
  type TableView,
} from "@/domains/account/tablesApi";

/** How often the lobby re-checks the account session (expiry -> `/login`). */
const SESSION_CHECK_MS = 30_000;

function joinLabel(table: TableView): string {
  if (table.state === "playing") return `Resume ${table.name}`;
  if (table.state === "finished") return `Open ${table.name}`;
  return `Join ${table.name}`;
}

export function LobbyPage() {
  const navigate = useNavigate();
  const accountQuery = useAccountMe();
  const account = accountQuery.data ?? null;
  const logout = useLogout();
  const tablesQuery = useTables(account != null);
  const onlineQuery = useOnlineAccounts(account != null);
  const chatQuery = useLobbyChat(account != null);
  const createTable = useCreateTable();
  const joinTable = useJoinTable();
  const inviteToTable = useInviteToTable();
  const sendChat = useSendLobbyChat();

  const [tableName, setTableName] = useState("");
  const [visibility, setVisibility] = useState<"public" | "private">("public");
  const [chatText, setChatText] = useState("");
  const [inviteeByTable, setInviteeByTable] = useState<Record<string, string>>({});
  const [actionError, setActionError] = useState<string | null>(null);
  const [adminOpen, setAdminOpen] = useState(false);
  const [currentTableId] = useState(() => getCurrentTableId());
  // Why the player is back here (a closed table, `StartScreen`); told once, not again on a
  // reload or browser Back.
  const location = useLocation();
  const [notice] = useState(
    () => (location.state as { notice?: string } | null)?.notice ?? null,
  );
  const forgetNotice = account != null && location.state != null;
  useEffect(() => {
    if (forgetNotice) navigate(location, { replace: true, state: null });
  }, [forgetNotice, location, navigate]);
  // One in-flight create/join at a time: a double click sends one request.
  const busy = useRef(false);
  const inviteInFlight = useRef(false);
  const chatInFlight = useRef(false);

  const refetchAccount = accountQuery.refetch;
  useEffect(() => {
    const timer = window.setInterval(() => void refetchAccount(), SESSION_CHECK_MS);
    return () => window.clearInterval(timer);
  }, [refetchAccount]);

  if (accountQuery.isPending) {
    return <Text role="status">Loading lobby…</Text>;
  }
  if (account == null) {
    return <Navigate to="/login" replace />;
  }

  const fail = (error: unknown) => {
    busy.current = false;
    setActionError(error instanceof Error ? error.message : String(error));
  };

  const enterTable = (tableId: string) => {
    if (busy.current || joinTable.isPending) return;
    busy.current = true;
    setActionError(null);
    joinTable.mutate(tableId, {
      // The join answer decides the destination (attempt 3): before the
      // start `player_id` is null and the in-table lobby at `/?table=` is
      // right; a running game answers a seat (`player_id`, member) or
      // `spectator: true` (new account) — both go straight to the game.
      onSuccess: (joined) => {
        navigate(
          tableDestination(
            joined.table_id,
            joined.spectator || joined.player_id != null,
          ),
        );
      },
      onError: fail,
    });
  };

  const onCreate = (event: FormEvent) => {
    event.preventDefault();
    if (busy.current || createTable.isPending) return;
    busy.current = true;
    setActionError(null);
    createTable.mutate(
      { name: tableName.trim() || null, visibility },
      {
        // The creator hosts but takes no seat at create time — join at once,
        // which is what opens the in-table lobby.
        onSuccess: (table) => {
          busy.current = false;
          enterTable(table.table_id);
        },
        onError: fail,
      },
    );
  };

  const onInvite = (event: FormEvent, table: TableView) => {
    event.preventDefault();
    const nick = (inviteeByTable[table.table_id] ?? "").trim();
    if (!nick || inviteInFlight.current || inviteToTable.isPending) return;
    inviteInFlight.current = true;
    setActionError(null);
    inviteToTable.mutate(
      { tableId: table.table_id, nick },
      {
        onSuccess: () =>
          setInviteeByTable((current) => ({ ...current, [table.table_id]: "" })),
        onError: fail,
        onSettled: () => {
          inviteInFlight.current = false;
        },
      },
    );
  };

  const onSendChat = (event: FormEvent) => {
    event.preventDefault();
    const text = chatText.trim();
    if (!text || chatInFlight.current || sendChat.isPending) return;
    chatInFlight.current = true;
    setActionError(null);
    sendChat.mutate(text, {
      onSuccess: () => setChatText(""),
      onError: fail,
      onSettled: () => {
        chatInFlight.current = false;
      },
    });
  };

  const tables = tablesQuery.data ?? [];
  const currentTable = tables.find((table) => table.table_id === currentTableId) ?? null;
  const online = onlineQuery.data ?? [];
  const messages = chatQuery.data ?? [];

  return (
    <Box component="main" maw={900} mx="auto" p="lg">
      <Stack gap="lg">
        <Stack gap="xs">
          <Title order={1}>Lobby</Title>
          <Text>
            Signed in as {account.nick}
          </Text>
          <Box>
            <Button
              type="button"
              variant="default"
              loading={logout.isPending}
              disabled={logout.isPending}
              onClick={() =>
                logout.mutate(undefined, {
                  onSuccess: () => navigate("/login", { replace: true }),
                })
              }
            >
              Log out
            </Button>{" "}
            {account.admin ? (
              <Button
                type="button"
                variant="default"
                aria-expanded={adminOpen}
                onClick={() => setAdminOpen((open) => !open)}
              >
                Admin
              </Button>
            ) : null}
          </Box>
        </Stack>

        {account.admin && adminOpen ? (
          <section aria-label="Admin">
            <AdminPanel account={account} />
          </section>
        ) : null}

        {currentTable ? (
          <Paper>
            <Stack gap="sm">
              <Text>
                You are at the table {currentTable.name} ({currentTable.state}).
              </Text>
              <Box>
                <Button
                  type="button"
                  variant="primary"
                  disabled={joinTable.isPending}
                  // Joining is idempotent and its answer decides (member, spectator
                  // after a kick, in-table lobby or game) - never a remembered token.
                  onClick={() => enterTable(currentTable.table_id)}
                >
                  Return to current table
                </Button>
              </Box>
            </Stack>
          </Paper>
        ) : null}

        {notice ? <Alert role="status">{notice}</Alert> : null}

        {actionError ? (
          <Alert color="red" role="alert">
            {actionError}
          </Alert>
        ) : null}

        <Paper>
          <Stack gap="sm">
            <Title order={2}>Create a table</Title>
            <form onSubmit={onCreate} noValidate>
              <Stack gap="sm">
                <TextInput
                  label="Table name"
                  aria-label="Table name"
                  value={tableName}
                  placeholder="Leave empty for the default name"
                  onChange={(event) => setTableName(event.currentTarget.value)}
                />
                <Box aria-label="Table visibility">
                  <Button
                    type="button"
                    variant={visibility === "public" ? "primary" : "default"}
                    aria-pressed={visibility === "public"}
                    onClick={() => setVisibility("public")}
                  >
                    Public table
                  </Button>{" "}
                  <Button
                    type="button"
                    variant={visibility === "private" ? "primary" : "default"}
                    aria-pressed={visibility === "private"}
                    onClick={() => setVisibility("private")}
                  >
                    Private table
                  </Button>
                </Box>
                <Box>
                  <Button
                    type="submit"
                    variant="primary"
                    loading={createTable.isPending || joinTable.isPending}
                    disabled={createTable.isPending || joinTable.isPending}
                  >
                    Create table
                  </Button>
                </Box>
              </Stack>
            </form>
          </Stack>
        </Paper>

        <section aria-label="Tables">
          <Title order={2}>Tables</Title>
          {tablesQuery.isPending ? (
            <Text role="status">Loading tables…</Text>
          ) : tablesQuery.isError ? (
            <Alert color="red" role="alert">
              Could not load the tables.{" "}
              <Button
                type="button"
                variant="default"
                size="sm"
                onClick={() => void tablesQuery.refetch()}
              >
                Try again
              </Button>
            </Alert>
          ) : tables.length === 0 ? (
            <Text>No tables yet. Create the first one above.</Text>
          ) : (
            <Stack gap="sm">
              {tables.map((table) => {
                const iHostIt =
                  table.creator_account_id === account.id ||
                  table.host_account_id === account.id;
                return (
                  <Paper key={table.table_id}>
                    <Stack gap="xs">
                      <Text>
                        <strong>{table.name}</strong> · {table.visibility} · {table.state}
                        {table.members.length > 0
                          ? ` · ${table.members.map((member) => member.name).join(", ")}`
                          : ""}
                      </Text>
                      <Box>
                        <Button
                          type="button"
                          variant="default"
                          loading={joinTable.isPending}
                          disabled={joinTable.isPending || table.closing}
                          onClick={() => enterTable(table.table_id)}
                        >
                          {joinLabel(table)}
                        </Button>
                      </Box>
                      {table.visibility === "private" && iHostIt ? (
                        <form onSubmit={(event) => onInvite(event, table)} noValidate>
                          <Stack gap="xs">
                            <TextInput
                              label={`Invite to ${table.name}`}
                              aria-label={`Invite to ${table.name} by nick`}
                              value={inviteeByTable[table.table_id] ?? ""}
                              placeholder="Nick to invite"
                              onChange={(event) => {
                                const nick = event.currentTarget.value;
                                setInviteeByTable((current) => ({
                                  ...current,
                                  [table.table_id]: nick,
                                }));
                              }}
                            />
                            <Box>
                              <Button
                                type="submit"
                                variant="default"
                                loading={inviteToTable.isPending}
                                disabled={inviteToTable.isPending}
                              >
                                Invite to {table.name}
                              </Button>
                            </Box>
                          </Stack>
                        </form>
                      ) : null}
                    </Stack>
                  </Paper>
                );
              })}
            </Stack>
          )}
        </section>

        <HistoryPanel />

        <section aria-label="Players online">
          <Title order={2}>Players online</Title>
          {online.length === 0 ? (
            <Text>No one else is online right now.</Text>
          ) : (
            <ul>
              {online.map((entry) => (
                <li key={entry.account_id}>{entry.nick}</li>
              ))}
            </ul>
          )}
        </section>

        <section aria-label="Lobby chat">
          <Title order={2}>Lobby chat</Title>
          {messages.length === 0 ? (
            <Text>No messages yet.</Text>
          ) : (
            <ul>
              {messages.map((message) => (
                <li key={message.seq}>
                  {message.sender}: {message.text}
                </li>
              ))}
            </ul>
          )}
          <form onSubmit={onSendChat} noValidate>
            <Stack gap="sm">
              <TextInput
                label="Message"
                aria-label="Lobby chat message"
                value={chatText}
                onChange={(event) => setChatText(event.currentTarget.value)}
              />
              <Box>
                <Button
                  type="submit"
                  variant="primary"
                  loading={sendChat.isPending}
                  disabled={sendChat.isPending || chatText.trim() === ""}
                >
                  Send message
                </Button>
              </Box>
            </Stack>
          </form>
        </section>
      </Stack>
    </Box>
  );
}

export default LobbyPage;
