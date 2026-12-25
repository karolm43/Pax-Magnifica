/*
 * Menu główne Custodian Engine (ekran tytułowy na „/").
 *
 * Układ (T-0472, attempt 2): pełnoekranowy bohater „Incoming transmission" na
 * oryginalnej grafice menu (`main_menu.jpg` z StartScreen `.root`): portret frakcji
 * kotwiczony po LEWEJ (z głosem i cytatem w pages/home/Transmission, zanika w prawo),
 * a po PRAWEJ logo, pitch, nawigacja (duże pozycje z podpisem; główna akcja w złotym
 * gradiencie TI4). Lewy górny róg: profil.
 * Between the logo and the nav: the compact PAX expansion strip (T-0744, above the fold).
 * Pod bohaterem: kafelki „Learn" i karta sagi (T-0479 — ostatnia partia jako okładka
 * kroniki z home/SagaCard; zastąpiła panel „Recent games").
 * Stopka: status serwera (lokalny / lobby).
 *
 * A guest on another player's server gets the SAME menu (RULES.md 44.5b) without the host-only
 * entries (Continue, Load game, saves), plus the way back to their lobby, game or own copy.
 * Logika przycisków (otwarcie lobby, okna) zostaje w `StartScreen` — tu tylko widok.
 */
import { useId } from "react";
import { useNavigate } from "react-router-dom";
import { useFactions } from "@/api/useNewGame";
import { describeSave, LoadGameModal } from "@/domains/network/LobbyScreens";
import { homeLobbiesUrl, readHome } from "@/domains/network/lobbyNavigation";
import { cleanName, usePlayerName } from "@/domains/network/playerName";
import { useSaves } from "@/domains/network/useLobby";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { useAccountMe, useLogout } from "@/domains/account/accountApi";
import { hasUnseenWhatsNew } from "@/content/whatsNew";
import { useSettingsStore } from "@/state/appStore";
import { PaxDlcTile } from "@/shared/ui/PaxDlcTile";
import LearnTiles from "./home/LearnTiles";
import SagaCard from "./home/SagaCard";
import Transmission from "./home/Transmission";
import { useLastSaga } from "./home/useLastSaga";
import startStyles from "./StartScreen.module.css";
import styles from "./MainMenu.module.css";

export interface MainMenuProps {
  isGuest: boolean;
  /** Opens the lobby browser (create a lobby, join, solo). */
  onPlay: () => void;
  /** Starts a small game against bots with the guide on (T-0047). */
  onTraining: () => void;
  /** Guest who already joined: back into the lobby room. */
  onReturnToLobby: () => void;
  onLoad: () => void;
  onSettings: () => void;
  onGuide: () => void;
  onRules: () => void;
  /** Biblioteka komponentów: frakcje, talie, technologie, jednostki (bez partii). */
  onComponents: () => void;
  /** The `/news` page (T-0480); when omitted the menu navigates to the route itself. */
  onNews?: () => void;
  /** „Continue" — bieżąca partia jest już wczytana w backendzie, więc tylko wejście do gry. */
  onContinue: () => void;
  loadOpen: boolean;
  onLoadClose: () => void;
}

/**
 * Pozycja nawigacji: duża etykieta + podpis. Nazwa dostępna = SAMA etykieta
 * (`aria-label`), podpis idzie przez `aria-describedby` — lokatory `getByRole(name)`
 * w testach E2E zostają proste („Play", „Load game"…).
 */
function NavItem({
  label,
  caption,
  onClick,
  primary = false,
  disabled = false,
  badge,
}: {
  label: string;
  caption: string;
  onClick?: () => void;
  primary?: boolean;
  disabled?: boolean;
  badge?: string;
}) {
  const captionId = useId();
  return (
    <button
      type="button"
      className={`${styles.navItem} ${primary ? styles.navItemPrimary : ""}`}
      aria-label={label}
      aria-describedby={captionId}
      disabled={disabled}
      onClick={onClick}
    >
      <span className={styles.navLabel}>
        {label}
        {badge && <span className={styles.badge}>{badge}</span>}
      </span>
      <span id={captionId} className={styles.navCaption}>
        {caption}
      </span>
    </button>
  );
}

/**
 * Profile in the top left corner. Local/LAN mode keeps the remembered local
 * name and the disabled "Sign in" exactly as before (and asks the server for
 * no account). In public mode the chip shows the account nick with a working
 * logout, or an enabled "Sign in" that opens `/login`.
 */
function ProfileChip({ isGuest, publicMode }: { isGuest: boolean; publicMode: boolean }) {
  const navigate = useNavigate();
  const localName = cleanName(usePlayerName((s) => s.name));
  const accountQuery = useAccountMe(publicMode);
  const logout = useLogout();
  const account = publicMode ? (accountQuery.data ?? null) : null;
  const name = account?.nick ?? localName;
  return (
    <div className={styles.profile}>
      <span className={styles.avatar} aria-hidden>
        {(name || "Guest").charAt(0).toUpperCase()}
      </span>
      <span className={styles.profileText}>
        <span className={styles.profileName}>{name || "Guest"}</span>
        <span className={styles.profileSub}>
          {account
            ? "Signed in"
            : isGuest
              ? "Visiting a friend"
              : "Local profile"}
        </span>
      </span>
      {account ? (
        <button
          type="button"
          className={styles.signIn}
          disabled={logout.isPending}
          onClick={() =>
            logout.mutate(undefined, {
              onSuccess: () => navigate("/login", { replace: true }),
            })
          }
        >
          Log out
        </button>
      ) : publicMode ? (
        <button
          type="button"
          className={styles.signIn}
          onClick={() => navigate("/login")}
        >
          Sign in
        </button>
      ) : (
        <button
          type="button"
          className={styles.signIn}
          disabled
          title="Accounts are coming soon: profile, game history and statistics."
        >
          Sign in
        </button>
      )}
    </div>
  );
}

export default function MainMenu({
  isGuest,
  onPlay,
  onTraining,
  onReturnToLobby,
  onLoad,
  onSettings,
  onGuide,
  onRules,
  onComponents,
  onNews,
  onContinue,
  loadOpen,
  onLoadClose,
}: MainMenuProps) {
  const navigate = useNavigate();
  const { data: me } = useNetworkMe();
  // PAX 1.0 default for new games (this computer): the one DLC switch in the menu.
  const paxDefault = useSettingsStore((state) => state.settings.paxDefault);
  const updateSettings = useSettingsStore((state) => state.handlers.updateSettings);
  // Zapisy widzi tylko host / tryb lokalny (`/saves` = HostOnly).
  const { data: saves } = useSaves(!isGuest);
  // Ostatnia partia jako okładka sagi (T-0479): ten sam warunek gościa co zapisy —
  // gość na cudzym serwerze nie dostaje karty ani zaproszenia do sagi na cudzych zapisach.
  const sagaResult = useLastSaga({ enabled: !isGuest });
  // Factions for the transmission hero (cached query from StartScreen).
  const { data: factions, isLoading: factionsLoading } = useFactions();
  const current = saves?.saves.find((s) => s.current && !s.broken && s.players.length > 0);
  const lobbyOpen = me?.lobby_open === true;
  const seated = isGuest && me?.player_id != null;
  const inLobby = isGuest && !seated && me?.authenticated === true;
  const home = isGuest ? readHome() : null;

  return (
    <div className={styles.layout}>
      {/* Hero: the faction transmission broadcast, with title/nav over it. */}
      <section className={styles.hero}>
        <Transmission factions={factions} ready={!factionsLoading} pax={paxDefault} />

        <div className={styles.menuColumn}>
          <div className={styles.brand}>
            <h1 className={`${startStyles.menuTitle} ${styles.logo}`}>
              Custodian Engine
            </h1>
            <span className={styles.logoRule} aria-hidden />
            <p className={styles.tagline}>Twilight Imperium 4, web edition</p>
            <p className={styles.pitch}>
              Command a faction, bargain with rivals, and take Mecatol Rex — with friends
              online, or against the bots.
            </p>

            {/* Expansions (DLC), T-0744: the one PAX switch closes the brand block, above the
                nav, so every viewport shows that the expansion exists, its state and the switch
                without scrolling. It sets the default for new games (T-0743). */}
            <section className={styles.dlc} aria-label="Expansions (DLC)">
              <PaxDlcTile
                compact
                enabled={paxDefault}
                onChange={(on) => updateSettings({ paxDefault: on })}
                description="Pact of Amended eXpansions is a fan-made expansion for Twilight Imperium 4. It adds new factions, units, and mechanics to the game, as well as a rebalance of the base game."
              />
            </section>
          </div>

          <nav className={styles.nav} aria-label="Main menu">
            {current && (
              <NavItem
                label="Continue"
                caption={`${describeSave(current)} · ${current.players.join(", ")}`}
                primary
                onClick={onContinue}
              />
            )}
            {seated && (
              <NavItem
                label="Return to game"
                caption="Your seat at the table is waiting"
                primary
                onClick={onContinue}
              />
            )}
            {inLobby && (
              <NavItem
                label="Return to lobby"
                caption={`You are in the lobby as ${me?.name ?? "a player"}`}
                primary
                onClick={onReturnToLobby}
              />
            )}
            <NavItem
              label="Play"
              caption="Create a lobby, join friends, or face the bots"
              primary={!current && !seated && !inLobby}
              onClick={onPlay}
            />
            {me?.public === true && me.account === true && (
              <NavItem
                label="Lobby"
                caption="Tables, players online and the lobby chat"
                onClick={() => navigate("/lobby")}
              />
            )}
            {!isGuest && (
              <NavItem
                label="Training game"
                caption="Learn by playing a small game against bots"
                onClick={onTraining}
              />
            )}
            {!isGuest && (
              <NavItem label="Load game" caption="Resume a saved game" onClick={onLoad} />
            )}
            {home && (
              <NavItem
                label="Back to my game"
                caption="Leave this server and open your own copy"
                onClick={() => window.location.assign(homeLobbiesUrl(home))}
              />
            )}
            <NavItem
              label="Game history"
              caption="Your past games and statistics (requires an account)"
              badge="Soon"
              disabled
            />
            <span className={styles.navDivider} aria-hidden />
            <NavItem label="How to play" caption="Interactive guide to the game" onClick={onGuide} />
            <NavItem label="Rules" caption="Living Rules Reference and rulings" onClick={onRules} />
            <NavItem
              label="Components"
              caption="Every faction, deck, technology and unit"
              onClick={onComponents}
            />
            {/* No Faction Codex entry here: the Learn tile below the hero links /codex. */}
            <NavItem
              label="What's new"
              caption="News and recent changes"
              badge={hasUnseenWhatsNew() ? "New" : undefined}
              onClick={onNews ?? (() => navigate("/news"))}
            />
            <NavItem
              label="Settings"
              caption="Game rules, clocks, map display and sound"
              onClick={onSettings}
            />
          </nav>

        </div>

        <ProfileChip isGuest={isGuest} publicMode={me?.public === true} />
      </section>

      {/* Below the hero: Learn tiles and the saga cover (T-0479, replacing the old
          Recent games panel). The Expansions (DLC) switch moved into the hero (T-0744). */}
      <div className={styles.below}>
        <LearnTiles />

        {!isGuest && (
          <SagaCard
            result={sagaResult}
            factions={factions}
            onPlay={onPlay}
            onTraining={onTraining}
            onAllSaves={onLoad}
          />
        )}
      </div>

      <footer className={styles.footer}>
        <span className={styles.status}>
          <span
            className={`${styles.statusDot} ${lobbyOpen ? styles.statusDotLive : ""}`}
            aria-hidden
          />
          {isGuest ? "Connected to host" : lobbyOpen ? "Network lobby open" : "Local server"}
        </span>
        <span className={styles.footerNote}>Unofficial fan project · not affiliated with Fantasy Flight Games</span>
      </footer>

      <LoadGameModal opened={loadOpen} onClose={onLoadClose} />
    </div>
  );
}
