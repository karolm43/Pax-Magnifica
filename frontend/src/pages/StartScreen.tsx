import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { Box, Button } from "@/ds";
import { useFactions } from "@/api/useNewGame";
import SetupWizard from "@/domains/setup/SetupWizard";
import { SettingsModal } from "@/domains/settings/components/SettingsModal";
import { usePageThemeClass } from "@/hooks/usePageThemeClass";
import styles from "./StartScreen.module.css";
import MainMenu from "./MainMenu";
import { useSetupStore } from "@/domains/setup/useSetupStore";
import LobbyBrowser, { type CreateLobbyRequest } from "@/domains/network/LobbyBrowser";
import {
  homeLobbiesUrl,
  readHome,
  readStartEntry,
  rememberHome,
  stripStartEntry,
} from "@/domains/network/lobbyNavigation";
import { cleanName, usePlayerName } from "@/domains/network/playerName";
import { LobbyCreator } from "@/domains/setup/creator/LobbyCreator";
import type { CreatorValue } from "@/domains/setup/creator/creatorModel";
import type { MiltyProposal } from "@/domains/setup/creator/miltySettings";
import {
  commitCreatorSettings,
  createMiltyPrepareState,
  discardPreparedMilty,
  runMiltyAccept,
  runMiltyPrepare,
  type MiltyPrepareState,
} from "@/domains/setup/creator/miltyAccept";
import { putInitialDraft } from "@/domains/network/setupSync";
import { useLobby, useLobbyActions } from "@/domains/network/useLobby";
import { NETWORK_ME_KEY, useNetworkMe } from "@/domains/network/useNetworkMe";
import { MenuMusic } from "@/shared/audio/MenuMusic";
import { HowToPlayModal, useTutorialStore } from "@/domains/tutorial";
import { useTrainingGameStore } from "@/domains/setup/trainingGameStore";

/**
 * Pełnoekranowy ekran rozruchu — pokazywany, dopóki ładujemy dane gry (frakcje)
 * z backendu, oraz gdy ładowanie się nie powiedzie. Trzyma ten sam ciemny klimat
 * co menu (to samo tło, mocno przyciemnione), logo i animowany pasek postępu —
 * żeby start aplikacji wyglądał jak rozruch prawdziwej gry, nie jak pusty ekran
 * z kręciołkiem.
 */
function BootScreen({
  state,
  onRetry,
  leaving = false,
}: {
  state: "loading" | "error";
  onRetry?: () => void;
  /** Faza wyjścia: ekran płynnie się wygasza (nad gotowym już menu). */
  leaving?: boolean;
}) {
  const themeClassName = usePageThemeClass();
  return (
    <div
      className={`${themeClassName} ${styles.boot} ${
        leaving ? styles.bootLeaving : ""
      }`}
    >
      <div className={styles.bootInner}>
        <div className={styles.menuTitleWrap}>
          <h1 className={`${styles.menuTitle} ${styles.bootTitle}`}>
            Custodian Engine
          </h1>
          <span className={styles.titleRule} aria-hidden />
        </div>

        {state === "loading" ? (
          <div className={styles.bootStatus}>
            <div
              className={styles.progressTrack}
              role="progressbar"
              aria-label="Loading game assets"
            >
              <span className={styles.progressBar} />
            </div>
            <p className={styles.bootLabel}>Loading game assets…</p>
          </div>
        ) : (
          <div className={styles.bootStatus}>
            <p className={styles.bootError}>
              Failed to load game data. Check that the backend is running
              (port 8000) and try again.
            </p>
            {onRetry && (
              <Button variant="default" onClick={onRetry}>
                Try again
              </Button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

/** Start screens from the title to the table; a later one waits "ahead" of the camera. */
const VIEWS = ["menu", "lobbies", "creator", "setup"] as const;
type View = (typeof VIEWS)[number];

/** Just after the "warp jump" (StartScreen.module.css), so loading does not stutter it. */
const TABLE_PRELOAD_MS = 1200;

/**
 * Start screen of Custodian Engine: main menu -> Play (lobby browser) -> lobby and setup wizard.
 * Everybody begins in the main menu, also a friend who opened the host's link (RULES.md 44.5b).
 *
 * The new game itself (slots, validation, `/game/new`) lives in `SetupWizard` / `useSetupStore`.
 * This screen owns the boot, the view changes and entering / leaving a lobby.
 */
export default function StartScreen() {
  const themeClassName = usePageThemeClass();
  const navigate = useNavigate();
  const openGuide = useTutorialStore((s) => s.openGuide);
  // Ładowanie frakcji trzymamy TUTAJ, by pokazać ekran rozruchu, zanim wejdziemy
  // w menu/kreator. `SetupWizard` korzysta z tego samego zapytania (react-query
  // cache), więc nie ma podwójnego pobrania.
  const { data: factionList, isLoading, isError, refetch } = useFactions();

  // Minimalny czas pokazania ekranu rozruchu. Lokalny backend odpowiada niemal
  // natychmiast, więc bez tego BootScreen tylko by „mignął". Dzięki temu rozruch
  // jest widoczny i płynnie znika, zamiast przeskakiwać od razu do menu.
  const MIN_BOOT_MS = 1100;
  // Czas wygaszania rozruchu — musi odpowiadać `--ds-dur-slow` z transition w CSS
  // (fallback 0.45s), żeby odmontować dopiero po zakończeniu fade-outu.
  const BOOT_FADE_MS = 450;
  const [bootMinElapsed, setBootMinElapsed] = useState(false);
  useEffect(() => {
    const t = window.setTimeout(() => setBootMinElapsed(true), MIN_BOOT_MS);
    return () => window.clearTimeout(t);
  }, []);

  // Rozruch znika PŁYNNIE, nie przeskokiem: gdy dane są gotowe i minął minimalny
  // czas, renderujemy menu, a BootScreen trzymamy jeszcze jako wygaszaną nakładkę
  // na wierzchu, po czym go odmontowujemy.
  const bootDataReady = !isLoading && !isError && bootMinElapsed;
  const [bootGone, setBootGone] = useState(false);
  useEffect(() => {
    if (!bootDataReady || bootGone) return;
    const t = window.setTimeout(() => setBootGone(true), BOOT_FADE_MS);
    return () => window.clearTimeout(t);
  }, [bootDataReady, bootGone]);

  // All views stay mounted on top of each other; moving forward plays the "warp jump".
  const [entry] = useState(() => readStartEntry(window.location.search));
  const [view, setView] = useState<View>(entry.join || entry.lobbies ? "lobbies" : "menu");
  const [warp, setWarp] = useState(0);
  const go = (next: View) => {
    if (VIEWS.indexOf(next) > VIEWS.indexOf(view)) setWarp((n) => n + 1);
    setView(next);
  };
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [loadOpen, setLoadOpen] = useState(false);

  // Host = the computer running the server; guest = a visitor on somebody else's server.
  const queryClient = useQueryClient();
  const { data: me } = useNetworkMe();
  const isGuest = me != null && !me.host;
  const joined = isGuest && me.authenticated;
  const lobbyActions = useLobbyActions();
  /** Why the player is back in the lobby browser (shown above the list). */
  const [notice, setNotice] = useState<string | null>(null);

  // "Create lobby" / "Solo vs bots" in the browser opens the creator (T-0533):
  // reset the setup store, name the host's slot, preselect Random (solo also
  // applies the bots preset) — nothing opens on the server yet.
  const [pendingCreate, setPendingCreate] = useState<CreateLobbyRequest | null>(null);
  const [creatorBusy, setCreatorBusy] = useState(false);
  const openCreator = (request: CreateLobbyRequest) => {
    const setup = useSetupStore.getState();
    setup.reset();
    setup.updateSlot(0, { name: request.hostName });
    if (request.solo) setup.applyControlPreset("BOT");
    setPendingCreate(request);
    setNotice(null);
    go("creator");
  };

  // Once-only guard for the creator's open/accept sequence (T-0535): a double
  // click or a StrictMode double event must not open two lobbies in a row.
  const creatorOpenInFlight = useRef(false);

  // T-0599: the prepared (unlisted) Milty lobby's lifecycle for the preview.
  // Back/cancel discards it (awaiting an in-flight prepare first, attempt 2);
  // a successful accept owns the lobby instead.
  const miltyPrep = useRef<MiltyPrepareState | null>(null);
  if (!miltyPrep.current) miltyPrep.current = createMiltyPrepareState();
  const miltyPrepState = miltyPrep.current;

  const openLobbyOptions = (value: CreatorValue, hostName: string) => ({
    reset: true,
    name: cleanName(value.lobbyName) || `${hostName}'s lobby`,
    host_name: hostName,
    listed: value.listed,
  });

  // The creator's "Open lobby": commit its settings to the store, open the
  // lobby, send the first draft PUT with them, then enter the lobby room.
  const openLobbyFromCreator = async (value: CreatorValue) => {
    const pending = pendingCreate;
    if (!pending || creatorOpenInFlight.current) return;
    creatorOpenInFlight.current = true;
    commitCreatorSettings(value);
    useSetupStore.getState().updateSlot(0, { name: pending.hostName });
    setCreatorBusy(true);
    try {
      await lobbyActions.open(openLobbyOptions(value, pending.hostName));
      try {
        await putInitialDraft(queryClient);
      } catch {
        // The lobby sync retries the first PUT when the room mounts.
      }
    } finally {
      setCreatorBusy(false);
      creatorOpenInFlight.current = false;
    }
    setPendingCreate(null);
    go("setup");
  };

  // Milty prepare (T-0599): before the FIRST generate, open the new lobby
  // unlisted with a reset and PUT the Milty draft (`miltySettings` stored and
  // authoritative). This wipes any leftover earlier lobby's draft on the
  // server, so "Generate draft" can never be refused by it. The proposal
  // itself stays host-only until accept.
  const prepareMiltyFromCreator = async (value: CreatorValue) => {
    const pending = pendingCreate;
    if (!pending) return;
    const run = runMiltyPrepare(
      {
        open: lobbyActions.open,
        close: lobbyActions.close,
        putInitialDraft: () => putInitialDraft(queryClient),
      },
      value,
      pending.hostName,
    );
    // Track the in-flight prepare so a concurrent discard awaits it (and
    // then closes the lobby it opened) instead of orphaning it.
    miltyPrepState.preparing = run;
    try {
      await run;
      miltyPrepState.opened = true;
    } finally {
      if (miltyPrepState.preparing === run) miltyPrepState.preparing = null;
    }
  };

  // "Back to the creator" / creator cancel (T-0599): close the prepared
  // lobby so no half-open (and never a listed) lobby is left behind.
  const discardMiltyPreview = () => discardPreparedMilty(lobbyActions.close, miltyPrepState);

  const cancelCreator = async () => {
    await discardMiltyPreview();
    setPendingCreate(null);
    go("lobbies");
  };

  // Milty (T-0535): accepting the host preview runs the sequence in
  // `miltyAccept.ts` — commit settings, open the lobby invite-only, PUT the
  // draft (storing `miltySettings`), accept the slices/factions, and only
  // then flip `listed` to the creator's choice. On failure the lobby is
  // closed again and the error stays in the preview.
  const acceptMiltyFromCreator = async (value: CreatorValue, proposal: MiltyProposal) => {
    const pending = pendingCreate;
    if (!pending || creatorOpenInFlight.current) return;
    creatorOpenInFlight.current = true;
    setCreatorBusy(true);
    try {
      await runMiltyAccept(
        {
          open: lobbyActions.open,
          close: lobbyActions.close,
          putInitialDraft: () => putInitialDraft(queryClient),
          accept: lobbyActions.miltyAccept,
        },
        value,
        proposal,
        pending.hostName,
      );
      // The accepted lobby is live now: it is no longer a discardable preview.
      miltyPrepState.opened = false;
    } catch (e) {
      // runMiltyAccept already closed the lobby; nothing is left to discard.
      miltyPrepState.opened = false;
      throw e;
    } finally {
      setCreatorBusy(false);
      creatorOpenInFlight.current = false;
    }
    setPendingCreate(null);
    go("setup");
  };

  // The cached identity may be older than the seat (the host started while I was in the menu);
  // with it the board would treat me as a spectator for up to a minute.
  const enterGame = async () => {
    await queryClient.invalidateQueries({ queryKey: NETWORK_ME_KEY });
    navigate("/game");
  };

  const leaveLobby = () => {
    setNotice(null);
    setView("lobbies");
    if (!isGuest) {
      void lobbyActions.close().catch(() => undefined);
      return;
    }
    const home = readHome();
    void lobbyActions
      .leave()
      .catch(() => undefined)
      .then(() => {
        if (home) window.location.assign(homeLobbiesUrl(home));
      });
  };

  // Came from a lobby list on another computer: join this server's lobby by the name sent along.
  useEffect(() => {
    if (entry.home) rememberHome(entry.home);
    if (cleanName(entry.name)) usePlayerName.getState().setName(cleanName(entry.name));
    stripStartEntry();
  }, [entry]);
  const entryHandled = useRef(false);
  useEffect(() => {
    if (!entry.join || !me || entryHandled.current) return;
    entryHandled.current = true;
    if (me.host) return; // my own server - the list offers "Return to lobby"
    if (me.authenticated) {
      setView("setup");
      return;
    }
    if (!me.network) {
      setNotice("That lobby has just been closed.");
      return;
    }
    lobbyActions
      .join(cleanName(entry.name))
      .then(() => {
        setWarp((n) => n + 1);
        setView("setup");
      })
      .catch((e: unknown) => setNotice(e instanceof Error ? e.message : String(e)));
    // One-time entry: `entryHandled` keeps later renders out.
  }, [entry, me, lobbyActions]);

  // A guest in the lobby: the host closed it, removed them or went offline -> back to the list.
  const lobby = useLobby(joined);
  const lostSeat = joined && lobby.data != null && lobby.data.you == null;
  const lostLobby = joined && lobby.failureCount > 0;
  useEffect(() => {
    if (lostSeat || lostLobby) void queryClient.invalidateQueries({ queryKey: NETWORK_ME_KEY });
  }, [lostSeat, lostLobby, queryClient]);
  const wasJoined = useRef(false);
  useEffect(() => {
    if (wasJoined.current && !joined && view === "setup") {
      setNotice("You are no longer in that lobby: the host closed it or removed you.");
      setView("lobbies");
    }
    wasJoined.current = joined;
  }, [joined, view]);
  useEffect(() => {
    if (!joined || !lobby.isError || view !== "setup") return;
    setNotice("The connection to the host was lost.");
    setView("lobbies");
  }, [joined, lobby.isError, view]);

  // The table (map, panels, 3D dice) is a separate lazy chunk and the route changes only once it
  // has loaded. Fetch it while the players are still in the lobby, after the view transition, so
  // the intro leads straight into the game. A failed preload is harmless: the route retries.
  useEffect(() => {
    if (view !== "setup") return;
    const timer = window.setTimeout(() => {
      void import("./GameMapPage").catch(() => undefined);
    }, TABLE_PRELOAD_MS);
    return () => window.clearTimeout(timer);
  }, [view]);

  // Dopóki ładujemy frakcje (lub gdy się nie powiodło) — pełnoekranowy rozruch,
  // zamiast migać pustym menu bez danych. Boot utrzymujemy też przez minimalne
  // okno czasu, żeby przy błyskawicznym backendzie nie „mignął".
  if (isError) return <BootScreen state="error" onRetry={() => void refetch()} />;
  if (!bootDataReady) return <BootScreen state="loading" />;

  const screenClass = (screen: View) => {
    if (screen === view) return styles.screenActive;
    return VIEWS.indexOf(screen) < VIEWS.indexOf(view) ? styles.screenPassed : styles.screenAhead;
  };

  return (
    <Box className={`${themeClassName} ${styles.root}`}>
      {/* Motyw menu (`assets/music/main theme.*`) — menu, lobby i kreator (frakcje, kolory). */}
      <MenuMusic />
      {/*
       * Nakładka wygaszanego rozruchu NAD menu: menu jest już w pełni zmontowane,
       * a boot płynnie znika (opacity), więc przejście jest smooth — bez przeskoku.
       * Po zakończeniu fade-outu (`bootGone`) nakładka znika z drzewa.
       */}
      {!bootGone && (
        <div className={styles.bootOverlay}>
          <BootScreen state="loading" leaving />
        </div>
      )}
      <div className={styles.deck}>
        {/* ── Title screen (main menu) ───────────────────────────────────── */}
        <div
          className={`${styles.menuScreen} ${styles.screen} ${screenClass("menu")}`}
          aria-hidden={view !== "menu"}
          inert={view !== "menu"}
        >
          <MainMenu
            isGuest={isGuest}
            onPlay={() => go("lobbies")}
            onTraining={() => void useTrainingGameStore.getState().request()}
            onReturnToLobby={() => go("setup")}
            onContinue={() => void enterGame()}
            onLoad={() => setLoadOpen(true)}
            onSettings={() => setSettingsOpen(true)}
            onGuide={() => openGuide()}
            onRules={() => navigate("/rules")}
            onComponents={() => navigate("/library")}
            onNews={() => navigate("/news")}
            loadOpen={loadOpen}
            onLoadClose={() => setLoadOpen(false)}
          />
        </div>

        {/* ── Play: create a lobby / lobby list ──────────────────────────── */}
        <div
          className={`${styles.menuScreen} ${styles.screen} ${screenClass("lobbies")}`}
          aria-hidden={view !== "lobbies"}
          inert={view !== "lobbies"}
        >
          <LobbyBrowser
            active={view === "lobbies"}
            notice={notice}
            onBack={() => {
              setNotice(null);
              go("menu");
            }}
            onSettings={() => setSettingsOpen(true)}
            onCreate={openCreator}
            onEnterLobby={() => {
              setNotice(null);
              go("setup");
            }}
            onEnterGame={() => void enterGame()}
          />
        </div>

        {/* ── Lobby creator: every game setting, before the lobby (T-0533) ── */}
        <div
          className={`${styles.setupScreen} ${styles.screen} ${screenClass("creator")}`}
          aria-hidden={view !== "creator"}
          inert={view !== "creator"}
        >
          {pendingCreate && (
            <LobbyCreator
              mode="create"
              factions={factionList ?? []}
              busy={creatorBusy}
              initial={{
                lobbyName: pendingCreate.lobbyName,
                listed: pendingCreate.listed,
              }}
              onCancel={() => void cancelCreator()}
              onSubmit={openLobbyFromCreator}
              onGenerateMilty={(request) => lobbyActions.miltyGenerate(request)}
              onAcceptMilty={acceptMiltyFromCreator}
              onPrepareMilty={prepareMiltyFromCreator}
              onDiscardMiltyPreview={discardMiltyPreview}
            />
          )}
        </div>

        {/* ── Lobby and new game setup (Setup_Wizard) ────────────────────── */}
        <div
          className={`${styles.setupScreen} ${styles.setupScreenStage} ${styles.screen} ${screenClass("setup")}`}
          aria-hidden={view !== "setup"}
          inert={view !== "setup"}
        >
          {/*
           * Cały kreator (kroki, walidacja, wysyłka /game/new i nawigacja do /game)
           * żyje w `SetupWizard`. Każdy krok to pełnoekranowa scena z własnym paskiem
           * górnym; „Wstecz" na pierwszym kroku = wyjście z lobby (`onExit`).
           */}
          <SetupWizard
            live={view === "setup"}
            onExit={leaveLobby}
            onSettings={() => setSettingsOpen(true)}
          />
        </div>
      </div>

      {warp > 0 && <div key={warp} className={styles.warp} aria-hidden />}

      {/* Ustawienia — ten sam panel co w grze (`SettingsModal`), żeby np. tryb
          administratora (szybkie testy) dało się włączyć JESZCZE przed startem gry,
          zanim pojawi się intro. Stan jest współdzielony przez `useSettingsStore`. */}
      <HowToPlayModal />
      <SettingsModal
        opened={settingsOpen}
        onClose={() => setSettingsOpen(false)}
      />
    </Box>
  );
}
