/*
 * Admin tools (T-0839): invite links, accounts and tables. The lobby mounts this for
 * admin accounts only; the backend refuses everyone else anyway, and every refusal is
 * shown: on an action as the app's toast (`PhaseNoticePanel`), on a list in its place. A
 * 401/403 on an action also re-checks the session, so an expired one leads to `/login`
 * through the lobby.
 *
 * Secrets: once their request has ended, the raw invite token and a new password live
 * only in this component's state; `reset()` drops them from the mutation cache.
 */
import { useEffect, useRef, useState, type FormEvent, type MouseEvent, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useQueryClient } from "@tanstack/react-query";
import { Alert, Box, Button, Group, Modal, Paper, Stack, Text, TextInput, Title } from "@/ds";
import { FetchJsonError } from "@/api/fetchJson";
import { PhaseNoticePanel } from "@/domains/game-shell/components/PhaseNoticePanel";
import { inviteOrigins } from "@/domains/network/inviteOrigin";
import { useLobby } from "@/domains/network/useLobby";
import { useAppStore } from "@/state/appStore";
import {
  ACCOUNT_ME_KEY,
  useAccounts,
  useBlockAccount,
  useCreateInvite,
  useDeleteAccount,
  useInvites,
  useResetPassword,
  useRevokeInvite,
  useUnblockAccount,
  type AccountView,
  type InviteCreated,
  type InviteView,
} from "./accountApi";
import { useDeleteTable, useTables, type TableView } from "./tablesApi";

type Confirm = { title: string; body: string; label: string; action: () => void };

/** Drops the second click of a double click: a fast answer may already have turned
 *  "Block" into "Unblock", or moved the next row under the pointer. */
const single = (action: () => void) => (event: MouseEvent) => {
  if (event.detail < 2) action();
};

/** How often a created link asks again for this computer's addresses. */
const ADDRESS_RETRY_MS = 3000;

const formatTime = (epochSeconds: number) => new Date(epochSeconds * 1000).toLocaleString();

/** `inviteOrigins` replaces the page's origin only on a loopback page. */
const onLoopback = () =>
  inviteOrigins(["0.0.0.0"], window.location)[0] !== window.location.origin;

/** The backend keeps an unused invite "open" after its expiry; the link no longer works. */
function inviteStatus(invite: InviteView): string {
  return invite.status === "open" && invite.expires_at * 1000 <= Date.now()
    ? "expired"
    : invite.status;
}

function AdminList<T>({
  title,
  query,
  children,
}: {
  title: string;
  query: {
    data?: T[];
    error: Error | null;
    refetch: (options: { cancelRefetch: boolean }) => unknown;
  };
  children: (item: T) => ReactNode;
}) {
  return (
    <>
      <Title order={3}>{title}</Title>
      {query.error ? (
        <Alert color="red">
          {query.error.message}{" "}
          <Button
            variant="default"
            size="sm"
            onClick={() => void query.refetch({ cancelRefetch: false })}
          >
            Try again
          </Button>
        </Alert>
      ) : !query.data ? (
        <Text role="status">Loading…</Text>
      ) : query.data.length === 0 ? (
        <Text>Nothing here yet.</Text>
      ) : (
        query.data.map(children)
      )}
    </>
  );
}

function InviteLink({ origin, token }: { origin: string; token: string }) {
  const input = useRef<HTMLInputElement>(null);
  const setNotice = useAppStore((s) => s.setNotice);
  const link = `${origin}/invite/${token}`;
  const host = origin.replace(/^https?:\/\//, "");

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(link);
      setNotice("Invite link copied.", "info");
    } catch {
      // Plain-HTTP LAN pages have no clipboard: leave the link selected for Ctrl+C.
      input.current?.focus();
      input.current?.select();
      setNotice("Could not copy. The link is selected: press Ctrl+C.", "error");
    }
  };

  return (
    <Group gap="xs" align="flex-end" wrap="wrap">
      <TextInput ref={input} label={`Invite link (${host})`} readOnly value={link} flex={1} />
      <Button variant="default" onClick={() => void copy()}>
        Copy link ({host})
      </Button>
    </Group>
  );
}

/** On localhost the page's own address is useless to anyone else: the links need this
 *  computer's network addresses, so nothing can be copied before the lobby gave them. */
function LoopbackInviteLinks({ token }: { token: string }) {
  const [searching, setSearching] = useState(true);
  const { data, errorUpdateCount, refetch } = useLobby(searching);
  const addresses = data?.addresses ?? [];
  if (searching && addresses.length > 0) setSearching(false);

  // `useLobby` alone repeats only for an open lobby, not after an error or an empty answer.
  useEffect(() => {
    if (!searching) return;
    const timer = window.setInterval(
      () => void refetch({ cancelRefetch: false }),
      ADDRESS_RETRY_MS,
    );
    return () => window.clearInterval(timer);
  }, [searching, refetch]);

  return (
    <>
      {addresses.length > 0 ? (
        inviteOrigins(addresses, window.location).map((origin) => (
          <InviteLink key={origin} origin={origin} token={token} />
        ))
      ) : data || errorUpdateCount > 0 ? (
        <Alert color="red">
          {data
            ? "This computer has no network address, so there is no link to send yet."
            : "Could not read this computer's network addresses, so there is no link to send yet."}{" "}
          The invite is kept: its link appears here as soon as an address is known.
        </Alert>
      ) : (
        <Text role="status">Looking up this computer's network addresses…</Text>
      )}
      <Text size="sm">
        These links work only in your home network or ZeroTier. For a friend on the internet, open
        the lobby at your public address and create the link there.
      </Text>
    </>
  );
}

export function AdminPanel({ account }: { account: AccountView }) {
  const queryClient = useQueryClient();
  const setNotice = useAppStore((s) => s.setNotice);

  const invites = useInvites();
  const accounts = useAccounts();
  const tables = useTables();

  const createInvite = useCreateInvite();
  const revokeInvite = useRevokeInvite();
  const blockAccount = useBlockAccount();
  const unblockAccount = useUnblockAccount();
  const resetPassword = useResetPassword();
  const deleteAccount = useDeleteAccount();
  const deleteTable = useDeleteTable();

  const [created, setCreated] = useState<InviteCreated | null>(null);
  const [resetId, setResetId] = useState<number | null>(null);
  const [password, setPassword] = useState("");
  const [newPassword, setNewPassword] = useState<{ nick: string; password: string } | null>(null);
  const [confirm, setConfirm] = useState<Confirm | null>(null);

  // One admin request at a time. The ref stops a second click before the re-render.
  const inFlight = useRef(false);
  const [busy, setBusy] = useState(false);

  const recheckSession = () => void queryClient.invalidateQueries({ queryKey: ACCOUNT_ME_KEY });

  const run = async (request: () => Promise<unknown>) => {
    if (inFlight.current) return;
    inFlight.current = true;
    setBusy(true);
    setNewPassword(null);
    try {
      await request();
    } catch (error) {
      setNotice(error instanceof Error ? error.message : String(error), "error");
      if (error instanceof FetchJsonError && [401, 403].includes(error.status)) recheckSession();
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  };

  const onCreateInvite = () =>
    run(async () => {
      setCreated(await createInvite.mutateAsync());
      createInvite.reset();
    });

  const onRevoke = (invite: InviteView) =>
    run(async () => {
      await revokeInvite.mutateAsync(invite.id);
      // A dead link must not stay on screen ready to copy.
      setCreated((current) => (current?.id === invite.id ? null : current));
    });

  const onResetPassword = (event: FormEvent, target: AccountView) => {
    event.preventDefault();
    if (!password) return;
    void run(async () => {
      try {
        await resetPassword.mutateAsync({ accountId: target.id, password });
      } finally {
        resetPassword.reset();
      }
      setResetId(null);
      setPassword("");
      setNewPassword({ nick: target.nick, password });
      // The reset revoked every session of that account, this one included.
      if (target.id === account.id) recheckSession();
    });
  };

  // Always asks: the list is up to one poll old, so a "waiting" table may be playing by now.
  const onCloseTable = (table: TableView) =>
    setConfirm({
      title: `Close ${table.name}?`,
      body:
        table.state === "playing"
          ? "A game is running at this table. It stops for everyone."
          : "No game was running here a moment ago. If one has started since, it stops for everyone.",
      label: "Close the table",
      action: () =>
        void run(async () => {
          await deleteTable.mutateAsync(table.table_id);
          setNotice(`Table ${table.name} closed.`, "info");
        }),
    });

  const onDeleteAccount = (target: AccountView) =>
    setConfirm({
      title: `Delete ${target.nick}?`,
      body: "The account is gone for good and is signed out at once.",
      label: "Delete the account",
      action: () =>
        void run(async () => {
          await deleteAccount.mutateAsync(target.id);
          setNotice(`Account ${target.nick} deleted.`, "info");
        }),
    });

  return (
    <Stack gap="sm">
      <Title order={2}>Admin</Title>

      <Box>
        <Button
          disabled={busy}
          onClick={single(() => void onCreateInvite())}
        >
          Create invite link
        </Button>
      </Box>
      {created ? (
        <>
          {onLoopback() ? (
            <LoopbackInviteLinks key={created.id} token={created.token} />
          ) : (
            <InviteLink origin={window.location.origin} token={created.token} />
          )}
          <Text size="sm">
            Works once, until {formatTime(created.expires_at)}. The link is shown only now.
          </Text>
        </>
      ) : null}

      <AdminList title="Invites" query={invites}>
        {(invite) => {
          const status = inviteStatus(invite);
          return (
            <Paper key={invite.id}>
              <Group justify="space-between" wrap="wrap">
                <Text>
                  {`Invite #${invite.id} · ${status} · expires ${formatTime(invite.expires_at)}`}
                </Text>
                {status === "open" ? (
                  <Button
                    variant="default"
                    disabled={busy}
                    onClick={single(() => void onRevoke(invite))}
                  >
                    Revoke invite #{invite.id}
                  </Button>
                ) : null}
              </Group>
            </Paper>
          );
        }}
      </AdminList>

      {newPassword ? (
        <Alert role="status" withCloseButton onClose={() => setNewPassword(null)}>
          {`New password for ${newPassword.nick}: ${newPassword.password} (shown only now)`}
        </Alert>
      ) : null}
      <AdminList title="Accounts" query={accounts}>
        {(target) => (
          <Paper key={target.id}>
            <Group justify="space-between" wrap="wrap">
              <Text>
                {target.nick}
                {target.admin ? " · admin" : ""}
                {target.blocked ? " · blocked" : ""}
              </Text>
              <Group gap="xs" wrap="wrap">
                <Button
                  variant="default"
                  disabled={busy}
                  onClick={single(
                    () =>
                      void run(() =>
                        (target.blocked ? unblockAccount : blockAccount).mutateAsync(target.id),
                      ),
                  )}
                >
                  {target.blocked ? "Unblock" : "Block"} {target.nick}
                </Button>
                <Button
                  variant="default"
                  disabled={busy}
                  aria-expanded={resetId === target.id}
                  onClick={() => {
                    setResetId(resetId === target.id ? null : target.id);
                    setPassword("");
                    setNewPassword(null);
                  }}
                >
                  Reset password for {target.nick}
                </Button>
                <Button
                  variant="danger"
                  disabled={busy}
                  onClick={single(() => onDeleteAccount(target))}
                >
                  Delete {target.nick}
                </Button>
              </Group>
            </Group>
            {resetId === target.id ? (
              <form onSubmit={(event) => onResetPassword(event, target)} noValidate>
                <Group gap="xs" align="flex-end" wrap="wrap">
                  {/* Plain text: the admin has to pass it on, and a password field would
                      make the browser offer to save it. */}
                  <TextInput
                    label={`New password for ${target.nick}`}
                    autoComplete="off"
                    value={password}
                    onChange={(event) => setPassword(event.currentTarget.value)}
                  />
                  <Button type="submit" disabled={busy || password === ""}>
                    Set password
                  </Button>
                </Group>
              </form>
            ) : null}
          </Paper>
        )}
      </AdminList>

      <AdminList title="All tables" query={tables}>
        {(table) => (
          <Paper key={table.table_id}>
            <Group justify="space-between" wrap="wrap">
              <Text>
                {`${table.name} · ${table.visibility} · ${table.closing ? "closing" : table.state}`}
              </Text>
              <Button
                variant="danger"
                disabled={busy}
                onClick={single(() => onCloseTable(table))}
              >
                Close {table.name}
              </Button>
            </Group>
          </Paper>
        )}
      </AdminList>

      {confirm ? (
        <Modal
          opened
          onClose={() => setConfirm(null)}
          title={confirm.title}
          footer={
            <Group justify="flex-end" gap="xs">
              <Button variant="default" onClick={() => setConfirm(null)}>
                Cancel
              </Button>
              <Button
                variant="danger"
                onClick={() => {
                  // Closed first: the server's answer must not appear behind the dialog.
                  setConfirm(null);
                  confirm.action();
                }}
              >
                {confirm.label}
              </Button>
            </Group>
          }
        >
          <Text>{confirm.body}</Text>
        </Modal>
      ) : null}

      {createPortal(
        <div
          style={{
            position: "fixed",
            top: 16,
            left: 16,
            right: 16,
            zIndex: "var(--z-toast, 3100)",
            pointerEvents: "none",
          }}
        >
          <PhaseNoticePanel />
        </div>,
        document.body,
      )}
    </Stack>
  );
}
