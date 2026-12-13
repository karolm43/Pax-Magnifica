/*
 * The "Play" screen (RULES.md 44.5b): host a lobby, play against bots, or join a friend.
 *
 *   - left panel: who I am (name remembered on this computer), "Create a lobby", "Solo vs bots";
 *   - right: live list of lobbies in the LAN / ZeroTier network + "Join by address".
 *
 * On somebody else's server (I came through a link) there is nothing to host: the left panel
 * offers the way back to my own game instead. View switching stays in `StartScreen`.
 */
import { useEffect, useId, useMemo, useRef, useState, type FormEvent, type ReactNode } from "react";
import { SetupToolbar } from "@/domains/setup/SetupToolbar";
import {
  joinUrl,
  homeLobbiesUrl,
  normalizeAddress,
  readHome,
  readWatchEntry,
  stripStartEntry,
  watchUrl,
} from "./lobbyNavigation";
import { cleanName, MAX_PLAYER_NAME, usePlayerName } from "./playerName";
import { useLobbies, useLobbyActions, useSaves, type LobbyListing } from "./useLobby";
import {
  EMPTY_LOBBY_FILTERS,
  filterListings,
  filterSaves,
  LOBBY_TAG_LABELS,
  MAP_KIND_LABELS,
  partitionListings,
  tabCounts,
  type LobbyFilters,
  type LobbyTab,
} from "./lobbyFilters";
import { describeSave, formatSavePhase } from "./LobbyScreens";
import { useNetworkMe } from "./useNetworkMe";
import { useAppStore } from "@/state/appStore";
import { buttonClass } from "@/ds";
import styles from "./LobbyBrowser.module.css";

export type CreateLobbyRequest = {
  hostName: string;
  lobbyName: string;
  listed: boolean;
  /** Everyone but the host is a bot. */
  solo: boolean;
};

export interface LobbyBrowserProps {
  /** The screen is visible (the list is refreshed only then). */
  active: boolean;
  /** Why the player landed here (lobby closed, join refused…). */
  notice: string | null;
  onBack: () => void;
  onSettings: () => void;
  onCreate: (request: CreateLobbyRequest) => Promise<void>;
  onEnterLobby: () => void;
  onEnterGame: () => void;
}

const errorText = (e: unknown): string => (e instanceof Error ? e.message : String(e));

/** Corners of a flat-top hexagon, as an SVG `points` value. */
function hexPoints(cx: number, cy: number, r: number): string {
  return Array.from({ length: 6 }, (_, i) => {
    const a = (Math.PI / 3) * i;
    return `${(cx + r * Math.cos(a)).toFixed(2)},${(cy + r * Math.sin(a)).toFixed(2)}`;
  }).join(" ");
}

/** The table seen from above: one hex per seat around Mecatol (taken, open, bot, unused). */
function SeatRing({ lobby }: { lobby: LobbyListing }) {
  const open = Math.max(0, (lobby.capacity ?? lobby.players) - lobby.players);
  const total = Math.max(6, lobby.players + open + lobby.bots);
  return (
    <svg className={styles.ring} viewBox="0 0 72 72" aria-hidden>
      <polygon className={styles.ringCore} points={hexPoints(36, 36, 10)} />
      {Array.from({ length: total }, (_, i) => {
        const angle = -Math.PI / 2 + (2 * Math.PI * i) / total;
        const kind =
          i < lobby.players
            ? styles.ringTaken
            : i < lobby.players + open
              ? styles.ringOpen
              : i < lobby.players + open + lobby.bots
                ? styles.ringBot
                : styles.ringUnused;
        return (
          <polygon
            key={i}
            className={kind}
            points={hexPoints(36 + 24 * Math.cos(angle), 36 + 24 * Math.sin(angle), 8)}
          />
        );
      })}
    </svg>
  );
}

const STATUS_LABEL = { open: "Open", full: "Full", in_game: "In game" } as const;

function seatSummary(lobby: LobbyListing): string {
  const humans =
    lobby.capacity === null ? "Setting up" : `${lobby.players} / ${lobby.capacity} players`;
  if (lobby.bots === 0) return humans;
  return `${humans} · ${lobby.bots} ${lobby.bots === 1 ? "bot" : "bots"}`;
}

function LobbyRow({ lobby, children }: { lobby: LobbyListing; children: ReactNode }) {
  return (
    <li
      className={`${styles.row} ${lobby.own ? styles.rowOwn : ""} ${
        lobby.status === "open" ? "" : styles.rowClosed
      }`}
      aria-label={lobby.name}
    >
      <SeatRing lobby={lobby} />
      <div className={styles.rowText}>
        <h3 className={styles.rowName}>{lobby.name}</h3>
        <p className={styles.rowMeta}>
          {lobby.host_name ? `Hosted by ${lobby.host_name} · ` : ""}
          {seatSummary(lobby)}
          {lobby.vps_to_win != null && <> · {lobby.vps_to_win} VP</>}
          {lobby.status === "in_game" && lobby.round != null && (
            <> · Round {lobby.round} · {formatSavePhase(lobby.phase ?? null)}</>
          )}
          {(lobby.tags ?? []).length > 0 && (
            <> · {(lobby.tags ?? []).map((t) => LOBBY_TAG_LABELS[t] ?? t).join(" · ")}</>
          )}
          {!!lobby.spectators && lobby.spectators > 0 && <> · {lobby.spectators} watching</>}
        </p>
      </div>
      <span className={`${styles.status} ${styles[`status_${lobby.status}`]}`}>
        {STATUS_LABEL[lobby.status]}
      </span>
      <div className={styles.rowActions}>{children}</div>
    </li>
  );
}

function EmptyList({ isGuest }: { isGuest: boolean }) {
  return (
    <div className={styles.empty}>
      <div className={styles.radar} aria-hidden>
        <span className={styles.radarSweep} />
      </div>
      <h3 className={styles.emptyTitle}>
        {isGuest ? "The host has no open lobby" : "No lobbies nearby"}
      </h3>
      <p className={styles.emptyText}>
        {isGuest
          ? "It will appear here as soon as they create one."
          : "Lobbies of friends in the same home network or ZeroTier appear here on their own. Create one, or join by address below."}
      </p>
    </div>
  );
}

export default function LobbyBrowser({
  active,
  notice,
  onBack,
  onSettings,
  onCreate,
  onEnterLobby,
  onEnterGame,
}: LobbyBrowserProps) {
  const { data: me } = useNetworkMe();
  const isGuest = me != null && !me.host;
  const { data, error: listError, refetch } = useLobbies(active);
  // Saved games feed the "Your games" tab (same source as the menu's recent games).
  const { data: savesData } = useSaves(active && !isGuest);
  const saves = savesData?.saves ?? [];
  const actions = useLobbyActions();
  const { name, setName } = usePlayerName();
  const nameRef = useRef<HTMLInputElement>(null);
  const nameErrorId = useId();

  const [lobbyName, setLobbyName] = useState("");
  const [listed, setListed] = useState(true);
  const [address, setAddress] = useState("");
  const [addressError, setAddressError] = useState<string | null>(null);
  const [nameMissing, setNameMissing] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<LobbyTab>("open");
  const [filters, setFilters] = useState<LobbyFilters>(EMPTY_LOBBY_FILTERS);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const setFilter = (patch: Partial<LobbyFilters>) => setFilters((f) => ({ ...f, ...patch }));

  const lobbies = data?.lobbies ?? [];
  const partition = useMemo(() => partitionListings(lobbies), [lobbies]);
  const counts = useMemo(() => tabCounts(lobbies, saves), [lobbies, saves]);
  const visibleListings =
    tab === "open"
      ? filterListings(partition.open, filters)
      : filterListings(partition.watch, filters);
  const visibleSaves = filterSaves(saves, filters.query);
  const own = lobbies.find((l) => l.own);
  // My lobby still waits for players: go back to it or close it before hosting / joining another.
  const hosting = !isGuest && own != null && own.status !== "in_game";
  const home = readHome();
  // A new lobby takes the seats away from everybody in the running game, so ask first.
  const interrupts = !isGuest && own?.status === "in_game" && own.players > 1;
  const [confirming, setConfirming] = useState<"create" | "solo" | null>(null);

  /** The player's name, or `null` after pointing at the empty field. */
  const requireName = (): string | null => {
    const clean = cleanName(name);
    setNameMissing(!clean);
    if (clean) return clean;
    nameRef.current?.focus();
    return null;
  };

  const run = async (key: string, task: () => Promise<void>) => {
    setBusy(key);
    setError(null);
    try {
      await task();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(null);
    }
  };

  // Arrived on this server through a friend's Watch button (`?watch=1&name=...`, attempt 2):
  // mint the spectator token HERE (same-origin), then enter the game read-only. One-shot:
  // the entry parameters are stripped so a refresh does not watch again.
  const [watchEntry] = useState(() => readWatchEntry(window.location.search));
  const watchHandled = useRef(false);
  useEffect(() => {
    if (!watchEntry.watch || watchHandled.current) return;
    watchHandled.current = true;
    stripStartEntry();
    const playerName = cleanName(watchEntry.name);
    if (!playerName) return;
    void actions
      .watch(playerName)
      .then(() => {
        useAppStore.getState().setSpectator(true);
        onEnterGame();
      })
      .catch((e: unknown) => setError(errorText(e)));
  }, [watchEntry, actions, onEnterGame]);

  const create = (solo: boolean, confirmed = false) => {
    const hostName = requireName();
    if (!hostName) return;
    if (interrupts && !confirmed) {
      setConfirming(solo ? "solo" : "create");
      return;
    }
    setConfirming(null);
    void run(solo ? "solo" : "create", () =>
      onCreate({
        hostName,
        lobbyName: cleanName(lobbyName) || `${hostName}'s lobby`,
        listed: listed && !solo,
        solo,
      }),
    );
  };

  const join = (lobby: LobbyListing) => {
    const playerName = requireName();
    if (!playerName) return;
    if (lobby.own) {
      void run(lobby.id, async () => {
        await actions.join(playerName);
        onEnterLobby();
      });
      return;
    }
    const origin = lobby.url ? normalizeAddress(lobby.url) : null;
    if (origin) window.location.assign(joinUrl(origin, playerName, window.location.origin));
  };

  /**
   * Watch a running game read-only (T-0475). On this server the spectator token is minted
   * here and stored like a member token; on a friend's server we navigate there with a
   * watch intent (`watchUrl`) and that page mints the token same-origin (attempt 2: a
   * cross-origin POST would be blocked by the backend's CORS policy).
   */
  const watch = (lobby: LobbyListing) => {
    const playerName = requireName();
    if (!playerName) return;
    const origin = lobby.url ? normalizeAddress(lobby.url) : null;
    if (origin) {
      window.location.assign(watchUrl(origin, playerName, window.location.origin));
      return;
    }
    void run(`watch-${lobby.id}`, async () => {
      await actions.watch(playerName);
      useAppStore.getState().setSpectator(true);
      onEnterGame();
    });
  };

  const loadSave = (name: string) =>
    void run(`load-${name}`, async () => {
      await actions.loadSave(name);
      onEnterGame();
    });

  const joinByAddress = (event: FormEvent) => {
    event.preventDefault();
    const origin = normalizeAddress(address);
    setAddressError(origin ? null : "Enter an address such as 10.147.17.5:8000.");
    if (!origin) return;
    const playerName = requireName();
    if (playerName) {
      window.location.assign(joinUrl(origin, playerName, window.location.origin));
    }
  };

  const rowActions = (lobby: LobbyListing): ReactNode => {
    const mine = lobby.own && (!isGuest || me?.authenticated === true);
    if (mine) {
      const started = lobby.status === "in_game";
      return (
        <>
          {!isGuest && !started && (
            <button
              type="button"
              className={buttonClass("default", "md")}
              disabled={busy !== null}
              onClick={() => void run("close", () => actions.close())}
            >
              Close
            </button>
          )}
          <button
            type="button"
            className={buttonClass("primary", "md")}
            onClick={started ? onEnterGame : onEnterLobby}
          >
            {started ? "Return to game" : "Return to lobby"}
          </button>
        </>
      );
    }
    if (lobby.status === "in_game") {
      return (
        <button
          type="button"
          className={buttonClass("default", "md")}
          disabled={busy !== null}
          aria-label={`Watch ${lobby.name}`}
          onClick={() => watch(lobby)}
        >
          {busy === `watch-${lobby.id}` ? "Opening…" : "Watch"}
        </button>
      );
    }
    return (
      <button
        type="button"
        className={buttonClass("default", "md")}
        disabled={lobby.status !== "open" || hosting || busy !== null}
        title={hosting ? "Close your own lobby first." : undefined}
        aria-label={`Join ${lobby.name}`}
        onClick={() => join(lobby)}
      >
        {busy === lobby.id ? "Joining…" : "Join"}
      </button>
    );
  };

  const saveRowActions = (save: (typeof saves)[number]): ReactNode => (
    <button
      type="button"
      className={buttonClass("default", "md")}
      disabled={save.broken || busy !== null}
      aria-label={`${save.current ? "Continue" : "Load"} ${save.name}`}
      onClick={() => loadSave(save.name)}
    >
      {busy === `load-${save.name}` ? "Loading…" : save.current ? "Continue" : "Load"}
    </button>
  );

  return (
    <div className={styles.stage}>
      <div className={styles.topBar}>
        <button type="button" className={styles.backButton} onClick={onBack}>
          ← Main menu
        </button>
        <h1 className={styles.title}>Play</h1>
        <SetupToolbar onSettings={onSettings} />
      </div>

      <div className={styles.content}>
        <aside className={styles.side} aria-label="New game">
          <section className={styles.section}>
            <label className={styles.field}>
              <span className={styles.fieldLabel}>Your name</span>
              <input
                ref={nameRef}
                className={`${styles.input} ${styles.nameInput} ${
                  nameMissing ? styles.inputError : ""
                }`}
                type="text"
                value={name}
                maxLength={MAX_PLAYER_NAME}
                autoComplete="nickname"
                placeholder="How friends will see you"
                aria-invalid={nameMissing}
                aria-describedby={nameMissing ? nameErrorId : undefined}
                onChange={(e) => {
                  setName(e.currentTarget.value);
                  setNameMissing(false);
                }}
              />
            </label>
            {nameMissing && (
              <p id={nameErrorId} className={styles.error} role="alert">
                Enter your name first.
              </p>
            )}
          </section>

          {isGuest ? (
            <section className={styles.section}>
              <h2 className={styles.sectionTitle}>Visiting a friend</h2>
              <p className={styles.hint}>
                This page comes from another player&apos;s computer. To host your own lobby, use
                your own copy of the game.
              </p>
              {home && (
                <button
                  type="button"
                  className={buttonClass("default", "md")}
                  onClick={() => window.location.assign(homeLobbiesUrl(home))}
                >
                  Back to my game
                </button>
              )}
            </section>
          ) : hosting ? (
            <section className={styles.section}>
              <h2 className={styles.sectionTitle}>Your lobby is open</h2>
              <p className={styles.hint}>
                Return to it from the list, or close it to create a new one or join a friend.
              </p>
            </section>
          ) : (
            <>
              <form
                className={styles.section}
                aria-label="Create a lobby"
                onSubmit={(e) => {
                  e.preventDefault();
                  create(false);
                }}
              >
                <h2 className={styles.sectionTitle}>Create a lobby</h2>
                <label className={styles.field}>
                  <span className={styles.fieldLabel}>Lobby name</span>
                  <input
                    className={styles.input}
                    type="text"
                    value={lobbyName}
                    maxLength={MAX_PLAYER_NAME}
                    placeholder={cleanName(name) ? `${cleanName(name)}'s lobby` : "Friday night game"}
                    onChange={(e) => setLobbyName(e.currentTarget.value)}
                  />
                </label>
                <div className={styles.segment} role="radiogroup" aria-label="Who can find it">
                  {[
                    { value: true, label: "Listed", text: "Friends see it in their list" },
                    { value: false, label: "Invite only", text: "Only with your link" },
                  ].map((option) => (
                    <button
                      key={option.label}
                      type="button"
                      role="radio"
                      aria-checked={listed === option.value}
                      aria-label={option.label}
                      className={`${styles.segmentItem} ${
                        listed === option.value ? styles.segmentItemOn : ""
                      }`}
                      onClick={() => setListed(option.value)}
                    >
                      <span className={styles.segmentLabel}>{option.label}</span>
                      <span className={styles.segmentText}>{option.text}</span>
                    </button>
                  ))}
                </div>
                <button type="submit" className={buttonClass("primary", "xl", styles.createButton)} disabled={busy !== null}>
                  {busy === "create" ? "Opening…" : "Create lobby"}
                </button>
              </form>

              <section className={styles.section}>
                <h2 className={styles.sectionTitle}>On your own</h2>
                <button
                  type="button"
                  className={styles.soloButton}
                  aria-label="Solo vs bots"
                  disabled={busy !== null}
                  onClick={() => create(true)}
                >
                  <span className={styles.soloLabel}>Solo vs bots</span>
                  <span className={styles.soloText}>You against computer opponents</span>
                </button>
              </section>

              {confirming && interrupts && (
                <section className={styles.confirm} role="alert">
                  <p className={styles.confirmText}>
                    Your friends are still in the running game. A new one disconnects them, and they
                    will need new invite links to come back.
                  </p>
                  <div className={styles.confirmActions}>
                    <button
                      type="button"
                      className={buttonClass("default", "md")}
                      onClick={() => setConfirming(null)}
                    >
                      Keep the game
                    </button>
                    <button
                      type="button"
                      className={buttonClass("danger", "md")}
                      onClick={() => create(confirming === "solo", true)}
                    >
                      Disconnect and start new
                    </button>
                  </div>
                </section>
              )}
            </>
          )}
        </aside>

        <main className={styles.main}>
          <header className={styles.listHead}>
            <h2 className={styles.listTitle}>{isGuest ? "This game" : "Lobbies"}</h2>
            <span className={styles.scan}>
              <span className={styles.scanDot} aria-hidden />
              {isGuest ? "Connected to the host" : "Searching your network"}
            </span>
          </header>

          <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 8 }}>
            <div
              className={styles.segment}
              style={{ gridTemplateColumns: "repeat(3, auto)" }}
              role="tablist"
              aria-label="Lobby browser tabs"
            >
              {(
                [
                  { value: "open", label: "Open lobbies" },
                  { value: "yours", label: "Your games" },
                  { value: "watch", label: "Watch" },
                ] as const
              ).map((t) => (
                <button
                  key={t.value}
                  type="button"
                  role="tab"
                  aria-selected={tab === t.value}
                  className={`${styles.segmentItem} ${tab === t.value ? styles.segmentItemOn : ""}`}
                  onClick={() => setTab(t.value)}
                >
                  <span className={styles.segmentLabel}>
                    {t.label} {counts[t.value]}
                  </span>
                </button>
              ))}
            </div>
            <input
              className={styles.input}
              style={{ flex: "1 1 180px", width: "auto" }}
              type="search"
              aria-label="Search lobbies"
              placeholder="Search lobby or host"
              value={filters.query}
              onChange={(e) => setFilter({ query: e.currentTarget.value })}
            />
            <button
              type="button"
              className={buttonClass("default", "md")}
              aria-expanded={filtersOpen}
              aria-haspopup="true"
              onClick={() => setFiltersOpen((open) => !open)}
            >
              Filters
            </button>
            <button
              type="button"
              className={buttonClass("default", "md")}
              onClick={() => void refetch()}
            >
              Refresh
            </button>
          </div>

          {filtersOpen && (
            <div
              role="group"
              aria-label="Filters"
              style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 12 }}
            >
              <label>
                <input
                  type="checkbox"
                  checked={filters.freeSeats}
                  onChange={(e) => setFilter({ freeSeats: e.currentTarget.checked })}
                />{" "}
                Free seats only
              </label>
              <label>
                VP target{" "}
                <select
                  aria-label="VP target"
                  value={filters.vps ?? ""}
                  onChange={(e) =>
                    setFilter({ vps: e.currentTarget.value ? Number(e.currentTarget.value) : null })
                  }
                >
                  <option value="">Any</option>
                  {[10, 12, 14].map((vp) => (
                    <option key={vp} value={vp}>
                      {vp} VP
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Map kind{" "}
                <select
                  aria-label="Map kind"
                  value={filters.mapKind ?? ""}
                  onChange={(e) => setFilter({ mapKind: e.currentTarget.value || null })}
                >
                  <option value="">Any map</option>
                  {Object.entries(MAP_KIND_LABELS).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>
              {Object.entries(LOBBY_TAG_LABELS).map(([value, label]) => (
                <label key={value}>
                  <input
                    type="checkbox"
                    checked={filters.tags.includes(value)}
                    onChange={(e) =>
                      setFilter({
                        tags: e.currentTarget.checked
                          ? [...filters.tags, value]
                          : filters.tags.filter((t) => t !== value),
                      })
                    }
                  />{" "}
                  {label}
                </label>
              ))}
              <button
                type="button"
                className={buttonClass("default", "md")}
                onClick={() => setFilters(EMPTY_LOBBY_FILTERS)}
              >
                Clear filters
              </button>
            </div>
          )}

          {(error ?? notice) && (
            <p className={styles.notice} role="alert">
              {error ?? notice}
            </p>
          )}
          {listError && (
            <p className={styles.notice} role="alert">
              Could not refresh the list. Check that the game server is still running.
            </p>
          )}

          {tab === "yours" ? (
            visibleSaves.length === 0 ? (
              <div className={styles.empty}>
                <h3 className={styles.emptyTitle}>
                  {saves.length === 0 ? "No saved games yet" : "No saved games match"}
                </h3>
                <p className={styles.emptyText}>
                  {saves.length === 0
                    ? "Games saved on this computer will appear here."
                    : "Try a different search."}
                </p>
              </div>
            ) : (
              <ul className={styles.list} aria-label="Saved games">
                {visibleSaves.map((save) => (
                  <li key={save.name} className={styles.row} aria-label={save.name}>
                    <div className={styles.rowText}>
                      <h3 className={styles.rowName}>
                        {save.players.length > 0 ? save.players.join(", ") : "Empty game"}
                        {save.current ? " (current)" : ""}
                      </h3>
                      <p className={styles.rowMeta}>
                        {describeSave(save)} · {new Date(save.modified * 1000).toLocaleString()}
                      </p>
                    </div>
                    <div className={styles.rowActions}>{saveRowActions(save)}</div>
                  </li>
                ))}
              </ul>
            )
          ) : lobbies.length === 0 ? (
            <EmptyList isGuest={isGuest} />
          ) : visibleListings.length === 0 ? (
            <div className={styles.empty}>
              <h3 className={styles.emptyTitle}>No lobbies match</h3>
              <p className={styles.emptyText}>Try a different search or clear the filters.</p>
            </div>
          ) : (
            <ul className={styles.list} aria-label="Lobbies">
              {visibleListings.map((lobby) => (
                <LobbyRow key={lobby.id} lobby={lobby}>
                  {rowActions(lobby)}
                </LobbyRow>
              ))}
            </ul>
          )}

          {!isGuest && (
            <form className={styles.address} aria-label="Join by address" onSubmit={joinByAddress}>
              <label className={styles.addressField}>
                <span className={styles.fieldLabel}>Join by address</span>
                <input
                  className={`${styles.input} ${addressError ? styles.inputError : ""}`}
                  type="text"
                  value={address}
                  spellCheck={false}
                  placeholder="Link or address from the host, e.g. 10.147.17.5:8000"
                  aria-invalid={addressError !== null}
                  onChange={(e) => {
                    setAddress(e.currentTarget.value);
                    setAddressError(null);
                  }}
                />
              </label>
              <button
                type="submit"
                className={buttonClass("default", "md")}
                disabled={!address.trim() || hosting}
                title={hosting ? "Close your own lobby first." : undefined}
              >
                Connect
              </button>
              {addressError && (
                <p className={`${styles.error} ${styles.addressError}`} role="alert">
                  {addressError}
                </p>
              )}
            </form>
          )}
        </main>
      </div>
    </div>
  );
}
