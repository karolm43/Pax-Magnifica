/*
 * Tożsamość aktora (RULES.md 44.1a) — JEDYNY punkt, w którym front mówi backendowi,
 * KTO wykonuje żądanie. Nagłówek `X-Actor-Id` trafia do każdego żądania backendu (`/bot…`).
 *
 * - Tryb lokalny (domyślny, jedno okno): brak miejsca → brak nagłówka → backend działa
 *   w trybie zaufanym, jak dotychczas (operator klika za wszystkich).
 * - Test „kilku graczy": otwórz grę z `?seat=p2` — okno działa jako gracz p2, a backend
 *   odrzuca (403) akcje, do których p2 nie jest uprawniony. Wybór pamiętany w sessionStorage
 *   (osobno dla każdej karty), `?seat=` (puste) go czyści.
 * - Gra sieciowa (RULES.md 44.2): link zaproszenia `?token=…` — token miejsca trafia do nagłówka
 *   `X-Seat-Token` (i do adresu WebSocketu). Tożsamość ustala wtedy backend z tokenu, a `seat`
 *   jest ignorowany. Token pamiętany w sessionStorage i usuwany z paska adresu (nie wycieknie
 *   przy udostępnianiu ekranu / zrzucie).
 *
 * Tables (online beta, T-0836): the current table id comes from the page URL query
 * `?table=<id>` (that is the one canonical place — a refresh lands back at the same
 * table; empty `?table=` clears it, exactly like `?seat=`/`?token=`). It is mirrored
 * in sessionStorage so in-page navigation keeps it, and `setCurrentTableId` writes it
 * back into the URL. Backend requests then carry `X-Table-Id: <id>` (backend header
 * name, `src/api/context.py`) and the WebSocket carries `?table=<id>`. Without a
 * table nothing changes: no header, no query param, and the seat token lives under
 * the original `custodian.token` key. With a table, each table's seat token lives
 * under its own `custodian.token.<table id>` key and is only ever sent while that
 * table is current — a token never leaks to another table. A `?token=` link WITHOUT
 * `?table=` always belongs to the no-table bucket (and drops any remembered table).
 * Tokens are mirrored in an in-memory per-bucket map, so tab-private storage failures
 * cannot carry one table's token to another. `subscribeIdentityChange` reports
 * current-table/token changes (the push socket reconnects on them).
 */

import { useSyncExternalStore } from "react";
import { sendAutoReport } from "@/domains/bug-report/autoReport";

export const ACTOR_HEADER = "X-Actor-Id";
export const SEAT_TOKEN_HEADER = "X-Seat-Token";
export const TABLE_HEADER = "X-Table-Id";
export const TABLE_PARAM = "table";
const STORAGE_KEY = "custodian.seat";
const TOKEN_KEY = "custodian.token";
const TABLE_STORAGE_KEY = "custodian.table";
const TABLE_OWNER_KEY = "custodian.tables.account";
const BACKEND_PREFIX = "/bot";

let actingSeat: string | null = null;
let seatToken: string | null = null;
let currentTableId: string | null = null;
/** Table this page load started with, until the backend has answered once whether it
 *  exists. Only this first check may recover from an unknown table (see
 *  `installActorIdentity`); it never decides where the player goes. */
let bootTableId: string | null = null;
/** Account id that owns the per-table seat tokens (in-memory mirror of `TABLE_OWNER_KEY`). */
let tableTokensOwner: number | null = null;

/** In-memory mirror of every bucket's token, keyed by bucket ("" = no table).
 *  sessionStorage is the persistent copy; this map is what keeps a table switch
 *  correct when storage throws (private mode): table A's token lives under A's
 *  bucket here and can never surface as table B's. */
const tokensByTable = new Map<string, string>();

type IdentityChangeListener = () => void;
const identityListeners = new Set<IdentityChangeListener>();

/** Subscribe to changes of the current table id or the current table's seat token
 *  (the push socket reconnects on these). Returns the unsubscribe function. */
export function subscribeIdentityChange(listener: IdentityChangeListener): () => void {
  identityListeners.add(listener);
  return () => {
    identityListeners.delete(listener);
  };
}

function notifyIdentityChange(previousTableId: string | null, previousToken: string | null): void {
  if (previousTableId === currentTableId && previousToken === seatToken) return;
  identityListeners.forEach((listener) => listener());
}

/** sessionStorage key of a table's seat token (the plain key when there is no table). */
function tokenStorageKey(tableId: string | null): string {
  return tableId ? `${TOKEN_KEY}.${encodeURIComponent(tableId)}` : TOKEN_KEY;
}

function tokenBucket(tableId: string | null): string {
  return tableId ?? "";
}

function storedTokenFor(tableId: string | null): string | null {
  let stored: string | null = null;
  try {
    stored = sessionStorage.getItem(tokenStorageKey(tableId));
  } catch {
    stored = null;
  }
  if (stored !== null) {
    tokensByTable.set(tokenBucket(tableId), stored);
    return stored;
  }
  return tokensByTable.get(tokenBucket(tableId)) ?? null;
}

/** Odczytuje miejsce z `?seat=` (i zapamiętuje) albo z sessionStorage. */
export function readActingSeat(search: string = window.location.search): string | null {
  const fromUrl = new URLSearchParams(search).get("seat");
  try {
    if (fromUrl !== null) {
      const seat = fromUrl.trim();
      if (seat) sessionStorage.setItem(STORAGE_KEY, seat);
      else sessionStorage.removeItem(STORAGE_KEY);
      return seat || null;
    }
    return sessionStorage.getItem(STORAGE_KEY);
  } catch {
    return fromUrl?.trim() || null;
  }
}

/**
 * Current table id from `?table=` in the page URL (remembered in sessionStorage for
 * in-page navigation; empty `?table=` clears it). No `?table=` anywhere = local play.
 */
export function readCurrentTableId(search: string = window.location.search): string | null {
  const fromUrl = new URLSearchParams(search).get(TABLE_PARAM);
  try {
    if (fromUrl !== null) {
      const previousTableId = currentTableId;
      const previousToken = seatToken;
      const tableId = fromUrl.trim() || null;
      currentTableId = tableId;
      if (tableId) sessionStorage.setItem(TABLE_STORAGE_KEY, tableId);
      else sessionStorage.removeItem(TABLE_STORAGE_KEY);
      seatToken = storedTokenFor(tableId);
      notifyIdentityChange(previousTableId, previousToken);
      return tableId;
    }
    currentTableId = sessionStorage.getItem(TABLE_STORAGE_KEY)?.trim() || null;
    return currentTableId;
  } catch {
    if (fromUrl !== null) {
      currentTableId = fromUrl.trim() || null;
      return currentTableId;
    }
    return currentTableId;
  }
}

/** Table this tab is currently at (`null` = local play / no table selected). */
export function getCurrentTableId(): string | null {
  return currentTableId;
}

/** `getCurrentTableId` for components: re-renders when the table changes. */
export function useCurrentTableId(): string | null {
  return useSyncExternalStore(subscribeIdentityChange, getCurrentTableId);
}

/** Table named by the address bar itself: the player is arriving at that table.
 *  A table merely remembered by the tab (sessionStorage) is not an arrival. */
export function tableIdFromUrl(): string | null {
  return new URLSearchParams(window.location.search).get(TABLE_PARAM)?.trim() || null;
}

/**
 * The one place that builds a table URL (T-0837 attempt 4): a started game
 * goes to the game itself, a waiting table to its in-table lobby at the start
 * screen — always with `?table=` so a refresh lands at the same table. No
 * table id (local/LAN play) stays the plain route, exactly as before.
 */
export function tableDestination(
  tableId: string | null | undefined,
  started: boolean,
): string {
  const base = started ? "/game" : "/";
  const id = tableId?.trim();
  return id ? `${base}?${TABLE_PARAM}=${encodeURIComponent(id)}` : base;
}

/**
 * Switches this tab to a table (or back to no table): remembers it, writes
 * `?table=` into the address bar so a refresh lands at the same table, and loads
 * that table's own seat token (never another table's).
 */
export function setCurrentTableId(tableId: string | null): void {
  const previousTableId = currentTableId;
  const previousToken = seatToken;
  const next = tableId?.trim() || null;
  currentTableId = next;
  try {
    if (next) sessionStorage.setItem(TABLE_STORAGE_KEY, next);
    else sessionStorage.removeItem(TABLE_STORAGE_KEY);
  } catch {
    // no storage (private mode) — the URL and the in-memory id below still hold
  }
  seatToken = storedTokenFor(next);
  try {
    const url = new URL(window.location.href);
    if (next) url.searchParams.set(TABLE_PARAM, next);
    else url.searchParams.delete(TABLE_PARAM);
    window.history.replaceState(window.history.state, "", url.toString());
  } catch {
    // non-browser URL — in-memory state above is all there is
  }
  notifyIdentityChange(previousTableId, previousToken);
}

/** Token miejsca z `?token=` (zapamiętany w karcie); `?token=` puste go czyści.
 *  A `?table=` in the same URL decides which table's bucket the token belongs to.
 *  A `?token=` WITHOUT `?table=` is a no-table (local/LAN lobby) link: it belongs to
 *  the plain bucket even when a table is remembered, and the page then acts without
 *  that table too (the remembered table is dropped). */
export function readSeatToken(search: string = window.location.search): string | null {
  const params = new URLSearchParams(search);
  if (params.has(TABLE_PARAM)) {
    readCurrentTableId(search);
  } else if (params.has("token")) {
    const previousTableId = currentTableId;
    const previousToken = seatToken;
    currentTableId = null;
    try {
      sessionStorage.removeItem(TABLE_STORAGE_KEY);
    } catch {
      // no storage — the in-memory table above is already dropped
    }
    seatToken = storedTokenFor(null);
    notifyIdentityChange(previousTableId, previousToken);
  }
  const fromUrl = params.get("token");
  try {
    if (fromUrl !== null) {
      const token = fromUrl.trim() || null;
      if (token) {
        sessionStorage.setItem(tokenStorageKey(currentTableId), token);
        tokensByTable.set(tokenBucket(currentTableId), token);
      } else {
        sessionStorage.removeItem(tokenStorageKey(currentTableId));
        tokensByTable.delete(tokenBucket(currentTableId));
      }
      seatToken = token;
      return seatToken;
    }
    seatToken = storedTokenFor(currentTableId);
    return seatToken;
  } catch {
    if (fromUrl !== null) {
      const token = fromUrl.trim() || null;
      if (token) tokensByTable.set(tokenBucket(currentTableId), token);
      else tokensByTable.delete(tokenBucket(currentTableId));
      seatToken = token;
      return seatToken;
    }
    seatToken = storedTokenFor(currentTableId);
    return seatToken;
  }
}

/**
 * Zapamiętuje token otrzymany w trakcie (dołączenie do lobby) i od razu go używa — bez
 * przeładowania strony (opakowanie `fetch` czyta bieżący token przy każdym żądaniu).
 * With a table the token is stored under that table's key only; `tableId` defaults
 * to the current table.
 */
export function storeSeatToken(token: string, tableId?: string | null): void {
  const target = tableId === undefined ? currentTableId : tableId?.trim() || null;
  try {
    sessionStorage.setItem(tokenStorageKey(target), token);
  } catch {
    // brak storage (tryb prywatny) — token żyje do zamknięcia karty
  }
  tokensByTable.set(tokenBucket(target), token);
  if (target === currentTableId && seatToken !== token) {
    const previousToken = seatToken;
    seatToken = token;
    notifyIdentityChange(currentTableId, previousToken);
  }
}

/** Forgets a table's token (or the current table's, by default; after leaving a
 *  lobby). Other tables' tokens are untouched. */
export function clearSeatToken(tableId?: string | null): void {
  const target = tableId === undefined ? currentTableId : tableId?.trim() || null;
  try {
    sessionStorage.removeItem(tokenStorageKey(target));
  } catch {
    // no storage (private mode) - the in-memory token below is all there was
  }
  tokensByTable.delete(tokenBucket(target));
  if (target === currentTableId && seatToken !== null) {
    const previousToken = seatToken;
    seatToken = null;
    notifyIdentityChange(currentTableId, previousToken);
  }
}

function readTableTokensOwner(): number | null {
  try {
    const stored = sessionStorage.getItem(TABLE_OWNER_KEY);
    if (stored !== null) return Number(stored);
  } catch {
    // no storage (private mode) — the in-memory owner below is all there is
  }
  return tableTokensOwner;
}

/** Records the logged-in account as the owner of this tab's per-table seat tokens.
 *  The owner outlives a reload like the tokens do, so another account's leftovers
 *  (its session expired, the page reloaded) are dropped here, current table included.
 *  Returns whether that happened. Tokens with no recorded owner are adopted. */
export function claimTableSeatTokens(accountId: number): boolean {
  const owner = readTableTokensOwner();
  const foreign = owner !== null && owner !== accountId;
  if (foreign) clearAllTableSeatTokens();
  tableTokensOwner = accountId;
  try {
    sessionStorage.setItem(TABLE_OWNER_KEY, String(accountId));
  } catch {
    // no storage (private mode) — the in-memory owner above holds until a reload
  }
  return foreign;
}

/** Logout hygiene: forgets every `custodian.token.<table>` bucket of this tab, their
 *  owner, and the current table (`?table=` and the remembered table go with it). The
 *  plain `custodian.token` (local/LAN play) is NOT touched. */
export function clearAllTableSeatTokens(): void {
  tableTokensOwner = null;
  try {
    sessionStorage.removeItem(TABLE_OWNER_KEY);
    const keys: string[] = [];
    for (let i = 0; i < sessionStorage.length; i += 1) {
      const key = sessionStorage.key(i);
      if (key?.startsWith(`${TOKEN_KEY}.`)) keys.push(key);
    }
    keys.forEach((key) => sessionStorage.removeItem(key));
  } catch {
    // no storage — the in-memory buckets below are cleared regardless
  }
  for (const bucket of [...tokensByTable.keys()]) {
    if (bucket !== "") tokensByTable.delete(bucket);
  }
  setCurrentTableId(null);
}

/** Usuwa `token` z paska adresu (bez przeładowania). */
function stripTokenFromUrl(): void {
  const url = new URL(window.location.href);
  if (!url.searchParams.has("token")) return;
  url.searchParams.delete("token");
  window.history.replaceState(window.history.state, "", url.toString());
}

/** Token miejsca tej karty (`null` = brak, np. tryb lokalny). With an explicit table
 *  id, that table's token (`null` = the no-table bucket). */
export function getSeatToken(tableId?: string | null): string | null {
  if (tableId === undefined) return seatToken;
  const target = tableId?.trim() || null;
  return target === currentTableId ? seatToken : storedTokenFor(target);
}

/** Gracz, jako który działa to okno (`null` = tryb lokalny, bez kontroli tożsamości). */
export function getActingSeat(): string | null {
  return actingSeat;
}

function isBackendUrl(input: RequestInfo | URL): boolean {
  const raw = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
  if (raw.startsWith(BACKEND_PREFIX)) return true;
  try {
    const url = new URL(raw, window.location.origin);
    return url.origin === window.location.origin && url.pathname.startsWith(BACKEND_PREFIX);
  } catch {
    return false;
  }
}

/** Dokłada nagłówki tożsamości do żądania backendu; pozostałe (CDN, assety) bez zmian.
 *  `X-Table-Id` rides along only with an explicit table id. Cookies need no override:
 *  every backend request is same-origin, which already sends them. */
export function withActorHeader(
  input: RequestInfo | URL,
  init: RequestInit | undefined,
  seat: string | null,
  token: string | null = null,
  tableId: string | null = null,
): RequestInit | undefined {
  if ((!seat && !token && !tableId) || !isBackendUrl(input)) return init;
  const headers = new Headers(init?.headers ?? (input instanceof Request ? input.headers : undefined));
  if (seat) headers.set(ACTOR_HEADER, seat);
  if (token) headers.set(SEAT_TOKEN_HEADER, token);
  if (tableId) headers.set(TABLE_HEADER, tableId);
  return { ...init, headers };
}

function requestUrlOf(input: RequestInfo | URL): string {
  if (typeof input === "string") return input;
  if (input instanceof URL) return input.href;
  return input.url;
}

function requestMethodOf(input: RequestInfo | URL, init?: RequestInit): string {
  if (init?.method) return init.method.toUpperCase();
  if (typeof Request !== "undefined" && input instanceof Request) return input.method.toUpperCase();
  return "GET";
}

function requestPath(url: string): string {
  try {
    return new URL(url, window.location.origin).pathname;
  } catch {
    return url;
  }
}

function isBugReportPath(path: string): boolean {
  return path === "/bug-report" || path === "/bot/bug-report";
}

/** The reads that tell whether a table exists (other GETs ignore the table or need a seat). */
const TABLE_PROBE_PATHS = new Set(["/bot/network/me", "/bot/lobby"]);

/**
 * `true` when the backend answered "this table does not exist": a 404 with
 * the unknown-table detail (`UNKNOWN_TABLE_DETAIL` in `src/api/context.py`),
 * or a 401 to a table probe (the public anonymous dead-table answer,
 * `src/api/app.py` — its detail is the generic join-first refusal, so the
 * probe path is what identifies it).
 */
async function isUnknownTableAnswer(response: Response): Promise<boolean> {
  if (response.status === 401) return true;
  if (response.status !== 404) return false;
  try {
    const body = (await response.clone().json()) as { detail?: unknown };
    return body.detail === "Unknown table.";
  } catch {
    return false;
  }
}

/** Instaluje opakowanie `fetch` (raz, przy starcie aplikacji w `main.tsx` na poziomie modułu;
 *  zawsze — token może dojść później). Called exactly once: module scope in `main.tsx`
 *  is outside React, so StrictMode double-mounting never repeats it. */
export function installActorIdentity(): void {
  actingSeat = readActingSeat();
  currentTableId = readCurrentTableId();
  seatToken = readSeatToken();
  bootTableId = currentTableId;
  stripTokenFromUrl();
  const original = window.fetch.bind(window);
  window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const effectiveInit = withActorHeader(input, init, actingSeat, seatToken, currentTableId);
    // Read before the answer: the probes sent together at boot are each settled below.
    const probedTableId =
      bootTableId !== null &&
      new Headers(effectiveInit?.headers).get(TABLE_HEADER) === bootTableId &&
      requestMethodOf(input, init) === "GET" &&
      TABLE_PROBE_PATHS.has(requestPath(requestUrlOf(input)))
        ? bootTableId
        : null;
    let response = await original(input, effectiveInit);
    // Unknown-table recovery, for the table this page load started with only: a
    // stale link or tab would otherwise get no `/network/me` at all and stick.
    // The table is dropped if it is still the current one, and the probe is asked
    // again as whoever the tab is by now. The first answer either way ends this: a
    // table deleted later is the lobby screen's business. A network error throws
    // above and a 5xx is no answer, so a restarting backend keeps it.
    if (probedTableId !== null) {
      if (response.ok) {
        bootTableId = null;
      } else if (await isUnknownTableAnswer(response)) {
        bootTableId = null;
        if (currentTableId === probedTableId) setCurrentTableId(null);
        clearSeatToken(probedTableId);
        response = await original(
          input,
          withActorHeader(input, init, actingSeat, seatToken, currentTableId),
        );
      }
    }
    if (response.status >= 500 && response.status < 600) {
      const path = requestPath(requestUrlOf(input));
      // The bug-report POST itself is never reported: no report loop.
      if (!isBugReportPath(path)) {
        const method = requestMethodOf(input, init);
        void sendAutoReport("server-5xx", `${method} ${path} ${response.status}`);
      }
    }
    if (response.status === 403 && isBackendUrl(input)) notifyForbidden(response);
    if (
      response.status === 401 &&
      isBackendUrl(input) &&
      // The answer to the question this event asks: no loop.
      requestPath(requestUrlOf(input)) !== "/bot/network/me"
    ) {
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    }
    return response;
  };
}

/** Zdarzenie okna: backend odmówił (403 — „nie twój ruch" / nie host). Słucha `NetworkPanel`. */
export const FORBIDDEN_EVENT = "custodian:forbidden";

/** Window event: the seat link or the login no longer counts (401). `NetworkPanel` asks again who this is. */
export const UNAUTHORIZED_EVENT = "custodian:unauthorized";

function notifyForbidden(response: Response): void {
  void response
    .clone()
    .json()
    .then((body: { detail?: unknown }) =>
      typeof body.detail === "string" ? body.detail : "Not allowed.",
    )
    .catch(() => "Not allowed.")
    .then((detail) => window.dispatchEvent(new CustomEvent(FORBIDDEN_EVENT, { detail })));
}

/** Adres WebSocketu backendu (przez proxy `/bot`), z tokenem miejsca w sieci i — gdy
 *  wybrany jest stół — `?table=<id>` (backend czyta go z query, `TABLE_QUERY`). */
export function backendSocketUrl(): string {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  const params = new URLSearchParams();
  if (seatToken) params.set("token", seatToken);
  if (currentTableId) params.set(TABLE_PARAM, currentTableId);
  const query = params.toString();
  return `${proto}//${window.location.host}${BACKEND_PREFIX}/ws${query ? `?${query}` : ""}`;
}
