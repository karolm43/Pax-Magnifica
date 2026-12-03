/*
 * The "Play" screen (RULES.md 44.5b): host a lobby, play against bots, or join a friend.
 *
 *   - left panel: who I am (name remembered on this computer), "Create a lobby", "Solo vs bots";
 *   - right: live list of lobbies in the LAN / ZeroTier network + "Join by address".
 *
 * On somebody else's server (I came through a link) there is nothing to host: the left panel
 * offers the way back to my own game instead. View switching stays in `StartScreen`.
 */
import { useId, useRef, useState, type FormEvent, type ReactNode } from "react";
import { SetupToolbar } from "@/domains/setup/SetupToolbar";
import { joinUrl, homeLobbiesUrl, normalizeAddress, readHome } from "./lobbyNavigation";
import { cleanName, MAX_PLAYER_NAME, usePlayerName } from "./playerName";
import { useLobbies, useLobbyActions, type LobbyListing } from "./useLobby";
import { useNetworkMe } from "./useNetworkMe";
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
  const { data, error: listError } = useLobbies(active);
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

  const lobbies = data?.lobbies ?? [];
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

          {lobbies.length === 0 ? (
            <EmptyList isGuest={isGuest} />
          ) : (
            <ul className={styles.list} aria-label="Lobbies">
              {lobbies.map((lobby) => (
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
