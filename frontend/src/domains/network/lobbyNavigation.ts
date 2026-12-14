/*
 * Moving between my own game and a friend's lobby (RULES.md 44.5b).
 *
 * Every computer runs its own server, so joining somebody's lobby means opening THEIR address:
 * `?join=1&name=<me>&home=<my game>`. The host's start page joins by that name right away, and
 * `home` brings the player back to their own game after leaving. A plain invite link has none of
 * these parameters and opens the main menu.
 */

const HOME_KEY = "custodian.home";
const LOOPBACK = new Set(["localhost", "127.0.0.1", "[::1]"]);

export type StartEntry = {
  /** Came from a lobby list: join this server's lobby right away. */
  join: boolean;
  name: string;
  home: string | null;
  /** Came back from somebody's lobby: open the lobby list, not the title screen. */
  lobbies: boolean;
};

/** Only this computer's own game may be a "home": a crafted link must not send players elsewhere. */
export function safeHome(raw: string | null): string | null {
  if (!raw) return null;
  try {
    const url = new URL(raw);
    const web = url.protocol === "http:" || url.protocol === "https:";
    return web && LOOPBACK.has(url.hostname) ? url.origin : null;
  } catch {
    return null;
  }
}

export function readStartEntry(search: string): StartEntry {
  const params = new URLSearchParams(search);
  return {
    join: params.get("join") === "1",
    name: params.get("name") ?? "",
    home: safeHome(params.get("home")),
    lobbies: params.get("lobbies") === "1",
  };
}

/** Removes the one-time entry parameters, so a refresh opens the main menu. */
export function stripStartEntry(): void {
  const url = new URL(window.location.href);
  const keys = ["join", "name", "home", "lobbies", "watch"];
  if (!keys.some((key) => url.searchParams.has(key))) return;
  for (const key of keys) url.searchParams.delete(key);
  window.history.replaceState(window.history.state, "", url.toString());
}

export function rememberHome(home: string): void {
  try {
    sessionStorage.setItem(HOME_KEY, home);
  } catch {
    // no storage - "Back to my game" is simply not offered
  }
}

/** My own game's address, when this tab is a visit on somebody else's server. */
export function readHome(): string | null {
  try {
    return safeHome(sessionStorage.getItem(HOME_KEY));
  } catch {
    return null;
  }
}

export function joinUrl(origin: string, name: string, home: string): string {
  return `${origin}/?${new URLSearchParams({ join: "1", name, home }).toString()}`;
}

/**
 * Watch intent for another server (T-0475 attempt 2): like `joinUrl`, but the host page is
 * asked to mint a spectator token itself (`?watch=1&name=...`) instead of this origin
 * POSTing cross-origin (the backend's CORS allows only the local dev origin).
 */
export function watchUrl(origin: string, name: string, home: string): string {
  return `${origin}/?${new URLSearchParams({ watch: "1", name, home }).toString()}`;
}

export type WatchEntry = { watch: boolean; name: string; home: string | null };

/** What opening a watch link may do with the token this tab already holds (T-0512). */
export type WatchTokenDecision = "new-watch" | "reuse-watch" | "keep-seat";

/**
 * A seated player who opens a `?watch=1` link must stay seated: the watch token
 * never replaces an existing seat/member token for this server. Only an
 * existing SPECTATOR token is reused (sent back, so the server returns that
 * same watcher); no token (or a token this server does not know) watches fresh.
 */
export function watchTokenDecision(
  existingToken: string | null,
  me: { authenticated?: boolean; spectator?: boolean } | null,
): WatchTokenDecision {
  if (!existingToken) return "new-watch";
  if (me?.spectator) return "reuse-watch";
  if (me?.authenticated) return "keep-seat";
  // Explicit `authenticated: false` = this server does not know the token
  // (stale/foreign) — watching fresh is safe. No answer at all fails closed.
  if (me !== null && me.authenticated === false) return "new-watch";
  return "keep-seat";
}

/** A `?watch=1` arrival on this server: watch the running game under `name`, no seat. */
export function readWatchEntry(search: string): WatchEntry {
  const params = new URLSearchParams(search);
  return {
    watch: params.get("watch") === "1",
    name: params.get("name") ?? "",
    home: safeHome(params.get("home")),
  };
}

export const homeLobbiesUrl = (home: string): string => `${home}/?lobbies=1`;

/**
 * "10.147.17.5", "10.147.17.5:8000" or a whole invite link -> origin; `null` = not an address.
 * Without a port we assume the port of this game (friends usually run the same build).
 */
export function normalizeAddress(
  raw: string,
  location: { protocol: string; port: string } = window.location,
): string | null {
  const text = raw.trim();
  if (!text || /\s/.test(text)) return null;
  const hasScheme = /^[a-z][a-z0-9+.-]*:\/\//i.test(text);
  try {
    const url = new URL(hasScheme ? text : `${location.protocol}//${text}`);
    if ((url.protocol !== "http:" && url.protocol !== "https:") || !url.hostname) return null;
    if (url.username || url.password) return null;
    if (!url.port && !hasScheme && location.port) url.port = location.port;
    return url.origin;
  } catch {
    return null;
  }
}
