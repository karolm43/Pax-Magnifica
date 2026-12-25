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
import { Alert, Button, PageFrame, Text, TextInput } from "@/ds";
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
import styles from "./LobbyPage.module.css";

/** How often the lobby re-checks the account session (expiry -> `/login`). */
const SESSION_CHECK_MS = 30_000;

const STATE_LABEL: Record<string, string> = {
  waiting: "Waiting",
  playing: "Playing",
  finished: "Finished",
};

function joinVerb(table: TableView): string {
  if (table.state === "playing") return "Resume";
  return table.state === "finished" ? "Open" : "Join";
}

const joinLabel = (table: TableView) => `${joinVerb(table)} ${table.name}`;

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

  // The newest message stays in view, unless the player has scrolled up to read older ones.
  const chatList = useRef<HTMLUListElement>(null);
  const chatAtEnd = useRef(true);
  const lastMessage = chatQuery.data?.at(-1)?.seq;
  useEffect(() => {
    if (chatList.current && chatAtEnd.current) {
      chatList.current.scrollTop = chatList.current.scrollHeight;
    }
  }, [lastMessage]);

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

  const loading = joinTable.isPending;

  return (
    <PageFrame
      scene
      title="Lobby"
      back={null}
      actions={
        <>
          <span className={styles.signedIn}>Signed in as {account.nick}</span>
          {account.admin ? (
            <Button
              variant="default"
              aria-expanded={adminOpen}
              onClick={() => setAdminOpen((open) => !open)}
            >
              Admin
            </Button>
          ) : null}
          <Button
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
          </Button>
        </>
      }
    >
      <div className={styles.page}>
        <div className={styles.main}>
          {notice ? <Alert role="status">{notice}</Alert> : null}
          {actionError ? (
            <Alert color="red" role="alert">
              {actionError}
            </Alert>
          ) : null}

          {account.admin && adminOpen ? (
            <section aria-label="Admin" className={styles.panel}>
              <AdminPanel account={account} />
            </section>
          ) : null}

          {currentTable ? (
            <div className={styles.current}>
              <p>
                You are at the table {currentTable.name} ({currentTable.state}).
              </p>
              <Button
                variant="primary"
                size="lg"
                disabled={loading}
                // Joining is idempotent and its answer decides (member, spectator
                // after a kick, in-table lobby or game) - never a remembered token.
                onClick={() => enterTable(currentTable.table_id)}
              >
                Return to current table
              </Button>
            </div>
          ) : null}

          <section aria-label="Tables" className={`${styles.panel} ${styles.grow}`}>
            <h2 className={styles.title}>Tables</h2>
            {tablesQuery.isPending ? (
              <p role="status">Loading tables…</p>
            ) : tablesQuery.isError ? (
              <Alert color="red" role="alert">
                Could not load the tables.{" "}
                <Button variant="default" size="sm" onClick={() => void tablesQuery.refetch()}>
                  Try again
                </Button>
              </Alert>
            ) : tables.length === 0 ? (
              <div className={styles.empty}>
                <p className={styles.emptyTitle}>No tables yet</p>
                <p>Create the first one and invite your friends.</p>
              </div>
            ) : (
              <ul className={styles.tables}>
                {tables.map((table) => {
                  const iHostIt =
                    table.creator_account_id === account.id ||
                    table.host_account_id === account.id;
                  const seated = table.members.some((member) => member.account_id === account.id);
                  const players = table.members.length;
                  return (
                    <li
                      key={table.table_id}
                      className={styles.table}
                      data-state={table.closing ? "closing" : table.state}
                      data-mine={iHostIt || seated || undefined}
                    >
                      <span className={styles.state}>
                        {table.closing ? "Closing" : (STATE_LABEL[table.state] ?? table.state)}
                      </span>
                      <div className={styles.identity}>
                        <h3 className={styles.name}>{table.name}</h3>
                        <p className={styles.members}>
                          {players > 0
                            ? table.members.map((member) => member.name).join(", ")
                            : "Nobody is seated yet"}
                        </p>
                      </div>
                      <dl className={styles.facts}>
                        <div>
                          <dt>Players</dt>
                          <dd>{players}</dd>
                        </div>
                        <div>
                          <dt>Access</dt>
                          <dd>{table.visibility === "private" ? "Private" : "Public"}</dd>
                        </div>
                      </dl>
                      <span className={styles.mine}>
                        {iHostIt ? "You host it" : seated ? "Your table" : ""}
                      </span>
                      <Button
                        variant="default"
                        loading={loading}
                        disabled={loading || table.closing}
                        aria-label={joinLabel(table)}
                        onClick={() => enterTable(table.table_id)}
                      >
                        {joinVerb(table)}
                      </Button>
                      {table.visibility === "private" && iHostIt ? (
                        <form
                          className={styles.invite}
                          onSubmit={(event) => onInvite(event, table)}
                          noValidate
                        >
                          <TextInput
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
                          <Button
                            type="submit"
                            variant="default"
                            aria-label={`Invite to ${table.name}`}
                            loading={inviteToTable.isPending}
                            disabled={inviteToTable.isPending}
                          >
                            Invite
                          </Button>
                        </form>
                      ) : null}
                    </li>
                  );
                })}
              </ul>
            )}
          </section>

          <div className={styles.panel}>
            <HistoryPanel />
          </div>
        </div>

        <div className={styles.side}>
          <form className={styles.panel} onSubmit={onCreate} noValidate>
            <h2 className={styles.title}>Create a table</h2>
            <TextInput
              label="Table name"
              aria-label="Table name"
              value={tableName}
              placeholder="Leave empty for the default name"
              onChange={(event) => setTableName(event.currentTarget.value)}
            />
            <div className={styles.access} role="group" aria-label="Table visibility">
              {(["public", "private"] as const).map((access) => (
                <button
                  key={access}
                  type="button"
                  aria-pressed={visibility === access}
                  onClick={() => setVisibility(access)}
                >
                  {access === "public" ? "Public table" : "Private table"}
                </button>
              ))}
            </div>
            <Button
              type="submit"
              // At a table the one step forward is the way back to it.
              variant={currentTable ? "default" : "primary"}
              size="lg"
              loading={createTable.isPending || loading}
              disabled={createTable.isPending || loading}
            >
              Create table
            </Button>
          </form>

          <section aria-label="Players online" className={styles.panel}>
            <h2 className={styles.title}>Players online</h2>
            {online.length === 0 ? (
              <p>No one else is online right now.</p>
            ) : (
              <ul className={styles.online}>
                {online.map((entry) => (
                  <li key={entry.account_id}>{entry.nick}</li>
                ))}
              </ul>
            )}
          </section>

          <section aria-label="Lobby chat" className={`${styles.panel} ${styles.chat}`}>
            <h2 className={styles.title}>Lobby chat</h2>
            {messages.length === 0 ? (
              <p className={styles.messages}>No messages yet.</p>
            ) : (
              <ul
                className={styles.messages}
                ref={chatList}
                onScroll={({ currentTarget: list }) => {
                  chatAtEnd.current = list.scrollHeight - list.scrollTop - list.clientHeight < 24;
                }}
              >
                {messages.map((message) => (
                  <li key={message.seq}>
                    {message.sender}: {message.text}
                  </li>
                ))}
              </ul>
            )}
            <form className={styles.send} onSubmit={onSendChat} noValidate>
              <TextInput
                aria-label="Lobby chat message"
                placeholder="Message everyone in the lobby…"
                value={chatText}
                onChange={(event) => setChatText(event.currentTarget.value)}
              />
              <Button
                type="submit"
                variant="default"
                aria-label="Send message"
                loading={sendChat.isPending}
                disabled={sendChat.isPending || chatText.trim() === ""}
              >
                Send
              </Button>
            </form>
          </section>
        </div>
      </div>
    </PageFrame>
  );
}

export default LobbyPage;
