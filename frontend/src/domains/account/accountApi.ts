/*
 * Account session hooks (online beta, T-0836; backend `src/api/routers/accounts.py`).
 *
 * The account session is an httpOnly cookie — JS never reads it; every request just
 * sends cookies (`credentials: "include"`, same origin through the `/bot` prefix).
 * Errors reach the caller untouched: `fetchJson` throws `FetchJsonError` with the
 * backend detail as message and the HTTP status on `.status` (401 wrong login,
 * 403 blocked, 422 used invite / short password …). The one exception is
 * `useAccountMe`: a 401 there simply means "not logged in" and reads as `null`
 * (local play without an account hits exactly that), while any other status throws.
 *
 * Identity switches (login/register/logout, and table join/leave/delete via
 * `tablesApi`) drop every account- and table-scoped query cache through
 * `resetIdentityScopedQueries`: only the truly static catalog roots survive, so the
 * next account/table never sees the previous one's player data, history, chat,
 * tables or admin lists. Mounted queries are reset and refetch; inactive ones are removed.
 */
import {
  useMutation,
  useQuery,
  useQueryClient,
  type Query,
  type QueryClient,
} from "@tanstack/react-query";
import { claimTableSeatTokens, clearAllTableSeatTokens } from "@/api/actorIdentity";
import { fetchJson, FetchJsonError } from "@/api/fetchJson";
import { STATIC_QUERY_KEYS } from "@/domains/network/useBackendPush";

/** Wire shape of `AccountView` (`src/api/routers/accounts.py`). */
export type AccountView = {
  id: number;
  nick: string;
  admin: boolean;
  blocked: boolean;
};

/** Wire shape of `InviteView` — raw invite tokens are never listed. */
export type InviteView = {
  id: number;
  status: string;
  created_at: number;
  expires_at: number;
  created_by: number | null;
  used_at: number | null;
  used_by: number | null;
  revoked_at: number | null;
};

/** Wire shape of `InviteCreated`: the raw token appears only in this response. */
export type InviteCreated = {
  id: number;
  token: string;
  expires_at: number;
};

export const ACCOUNT_ME_KEY = ["account", "me"] as const;
export const INVITES_KEY = ["account", "invites"] as const;
export const ACCOUNTS_KEY = ["account", "accounts"] as const;

function jsonInit(method: string, body?: unknown): RequestInit {
  return {
    method,
    credentials: "include",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  };
}

/** The one JSON call for the account + tables hub APIs (shared with `tablesApi`). */
export function accountCall<T>(path: string, method: string, body?: unknown): Promise<T> {
  return fetchJson<T>(path, path, { init: jsonInit(method, body) });
}

function isAccountMeQuery(query: Query): boolean {
  return query.queryKey.length === 2 && query.queryKey[0] === "account" && query.queryKey[1] === "me";
}

/**
 * Really drops every account-/table-scoped cache entry after an identity or table
 * switch — the previous account/table's data must not stay visible on screen while
 * (or if) a refetch runs: inactive queries are removed outright, and mounted ones
 * are reset to their initial no-data state and refetch against the new
 * identity/table. All roots except the truly static catalog (`STATIC_QUERY_KEYS`:
 * factions, faction briefings, engine config, variant data, rules, map seats) are
 * affected — a reset beats even `staleTime: Infinity` player data.
 * `ACCOUNT_ME_KEY` is excluded from the predicate (also when this runs from inside
 * its own `queryFn` on a 401); when `accountMe` is given it is re-seeded instead
 * (the new account after login/register, `null` after logout / an unexpected 401),
 * and the per-table seat tokens + current table are dropped too — unless the switch
 * concerns the cached account itself or nothing was cached (a refresh at
 * `?table=X` followed by logging in again returns to X), or `forceDropTables` says
 * otherwise (logout always drops). With nothing cached the owner remembered next to
 * the tokens decides (`claimTableSeatTokens`): another account's tokens are dropped.
 * The plain no-table token always stays.
 */
export function resetIdentityScopedQueries(
  queryClient: QueryClient,
  opts: { accountMe?: AccountView | null; forceDropTables?: boolean } = {},
): void {
  const predicate = (query: Query): boolean => {
    if (isAccountMeQuery(query)) return false;
    const root = query.queryKey[0];
    return typeof root !== "string" || !STATIC_QUERY_KEYS.has(root);
  };
  if ("accountMe" in opts) {
    const previous = queryClient.getQueryData<AccountView | null>(ACCOUNT_ME_KEY);
    const nextId = opts.accountMe?.id ?? null;
    if (opts.forceDropTables || (previous && previous.id !== nextId)) {
      clearAllTableSeatTokens();
    }
    if (nextId !== null) claimTableSeatTokens(nextId);
  }
  queryClient.removeQueries({
    predicate: (query) => predicate(query) && query.getObserversCount() === 0,
  });
  void queryClient.resetQueries({ predicate });
  if ("accountMe" in opts) queryClient.setQueryData(ACCOUNT_ME_KEY, opts.accountMe ?? null);
}

/** The logged-in account behind the session cookie; `null` when logged out (401).
 *  A 401 while a previous account is still cached (session expired, blocked, …)
 *  drops every identity-scoped cache too — once; a plain logged-out 401 (nothing
 *  cached) just reads as `null` and triggers no reset/refetch loop. */
export function useAccountMe(enabled = true) {
  const queryClient = useQueryClient();
  return useQuery<AccountView | null>({
    queryKey: ACCOUNT_ME_KEY,
    enabled,
    staleTime: 60_000,
    retry: false,
    queryFn: async ({ signal }) => {
      const cachedAtStart = queryClient.getQueryData<AccountView | null>(ACCOUNT_ME_KEY);
      try {
        const account = await accountCall<AccountView>("/bot/account/me", "GET");
        // A login/logout landed while this fetch was in flight (it cancels this
        // query): the late answer must change nothing.
        if (signal.aborted) return queryClient.getQueryData<AccountView | null>(ACCOUNT_ME_KEY) ?? null;
        // The cookie may belong to another account than this tab's table tokens
        // (login in a second tab): drop those and whatever was read with them.
        if (claimTableSeatTokens(account.id)) resetIdentityScopedQueries(queryClient);
        return account;
      } catch (error) {
        if (error instanceof FetchJsonError && error.status === 401) {
          // Reset only when this fetch is still the current one for the account
          // cached at its start — a late 401 must not wipe a newer login.
          const cachedNow = queryClient.getQueryData<AccountView | null>(ACCOUNT_ME_KEY);
          if (!signal.aborted && cachedAtStart && cachedNow?.id === cachedAtStart.id) {
            resetIdentityScopedQueries(queryClient, { accountMe: null });
          }
          return null;
        }
        throw error;
      }
    },
  });
}

/** Log in with nick + password; the backend sets the session cookie. On success every
 *  identity-scoped cache is dropped and the me cache is seeded with the new account. */
export function useLogin() {
  const queryClient = useQueryClient();
  return useMutation<AccountView, FetchJsonError, { nick: string; password: string }>({
    mutationFn: ({ nick, password }) =>
      accountCall<AccountView>("/bot/account/login", "POST", { nick, password }),
    onSuccess: (account) => {
      // Cancel any in-flight me GET first so its late answer cannot overwrite the seed.
      void queryClient.cancelQueries({ queryKey: ACCOUNT_ME_KEY });
      resetIdentityScopedQueries(queryClient, { accountMe: account });
    },
  });
}

/** Register through a single-use invite link; logs the new account in (same cache
 *  reset + me seeding as login). */
export function useRegister() {
  const queryClient = useQueryClient();
  return useMutation<
    AccountView,
    FetchJsonError,
    { inviteToken: string; nick: string; password: string }
  >({
    mutationFn: ({ inviteToken, nick, password }) =>
      accountCall<AccountView>("/bot/account/register", "POST", {
        invite_token: inviteToken,
        nick,
        password,
      }),
    onSuccess: (account) => {
      void queryClient.cancelQueries({ queryKey: ACCOUNT_ME_KEY });
      resetIdentityScopedQueries(queryClient, { accountMe: account });
    },
  });
}

/** Log out: revokes the session and clears the cookie server-side; forgets every
 *  per-table seat token bucket and the current table of this tab (the plain
 *  no-table token stays for local/LAN play), and drops all identity-scoped caches. */
export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation<{ ok: boolean }, FetchJsonError, void>({
    mutationFn: () => accountCall<{ ok: boolean }>("/bot/account/logout", "POST", {}),
    onSuccess: () => {
      void queryClient.cancelQueries({ queryKey: ACCOUNT_ME_KEY });
      resetIdentityScopedQueries(queryClient, { accountMe: null, forceDropTables: true });
    },
  });
}

// --- Admin tools (admin account only; the backend answers 403 otherwise) ---------

/** All invite links by status (raw tokens never included). */
export function useInvites(enabled = true) {
  return useQuery<InviteView[]>({
    queryKey: INVITES_KEY,
    enabled,
    queryFn: () => accountCall<InviteView[]>("/bot/admin/invites", "GET"),
  });
}

// The hooks that change a list end only after its refresh, so a stale row cannot be
// pressed again. `invalidateQueries` never rejects: a failed refresh shows on the list.

/** Create a single-use invite link; the raw token comes back only here. `gcTime: 0`:
 *  `reset()` (or unmounting) drops it from the mutation cache at once. */
export function useCreateInvite() {
  const queryClient = useQueryClient();
  return useMutation<InviteCreated, FetchJsonError, void>({
    gcTime: 0,
    mutationFn: () => accountCall<InviteCreated>("/bot/admin/invites", "POST", {}),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: INVITES_KEY }),
  });
}

/** Revoke an unused invite link. */
export function useRevokeInvite() {
  const queryClient = useQueryClient();
  return useMutation<InviteView, FetchJsonError, number>({
    mutationFn: (inviteId) =>
      accountCall<InviteView>(`/bot/admin/invites/${inviteId}`, "DELETE"),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: INVITES_KEY }),
  });
}

/** All accounts (admin tooling; never includes password hashes). */
export function useAccounts(enabled = true) {
  return useQuery<AccountView[]>({
    queryKey: ACCOUNTS_KEY,
    enabled,
    queryFn: () => accountCall<AccountView[]>("/bot/admin/accounts", "GET"),
  });
}

function useAccountAction<T>(path: (accountId: number) => string) {
  const queryClient = useQueryClient();
  return useMutation<T, FetchJsonError, number>({
    mutationFn: (accountId) => accountCall<T>(path(accountId), "POST", {}),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ACCOUNTS_KEY }),
  });
}

/** Block an account; its sessions die at once. */
export function useBlockAccount() {
  return useAccountAction<AccountView>((id) => `/bot/admin/accounts/${id}/block`);
}

/** Undo a block. */
export function useUnblockAccount() {
  return useAccountAction<AccountView>((id) => `/bot/admin/accounts/${id}/unblock`);
}

/** Set a new password for someone who forgot theirs; old sessions are revoked. No list
 *  shows any of that, so nothing is refreshed. `gcTime: 0` as in `useCreateInvite`. */
export function useResetPassword() {
  return useMutation<{ ok: boolean }, FetchJsonError, { accountId: number; password: string }>({
    gcTime: 0,
    mutationFn: ({ accountId, password }) =>
      accountCall<{ ok: boolean }>(`/bot/admin/accounts/${accountId}/reset-password`, "POST", {
        password,
      }),
  });
}

/** Delete an account; its sessions die with it. */
export function useDeleteAccount() {
  const queryClient = useQueryClient();
  return useMutation<{ ok: boolean }, FetchJsonError, number>({
    mutationFn: (accountId) => accountCall<{ ok: boolean }>(`/bot/admin/accounts/${accountId}`, "DELETE"),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ACCOUNTS_KEY }),
  });
}
