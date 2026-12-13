/*
 * Menu główne Custodian Engine (ekran tytułowy na „/").
 *
 * Układ (T-0472, attempt 2): pełnoekranowy bohater „Incoming transmission" na
 * oryginalnej grafice menu (`main_menu.jpg` z StartScreen `.root`): portret frakcji
 * kotwiczony po LEWEJ (z głosem i cytatem w pages/home/Transmission, zanika w prawo),
 * a po PRAWEJ logo, pitch, nawigacja (duże pozycje z podpisem; główna akcja w złotym
 * gradiencie TI4) i rząd prawdziwych statystyk. Lewy górny róg: profil.
 * Pod bohaterem: kafelki „Learn", karta sagi (T-0479 — ostatnia partia jako okładka
 * kroniki z home/SagaCard; zastąpiła panel „Recent games") oraz sekcja DLC.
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
import { useLobbies, useSaves } from "@/domains/network/useLobby";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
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
 * Profile in the top right corner: the name remembered on this computer. Accounts (sign in,
 * game history, statistics) are the next stage, so the button is disabled with a reason.
 */
function ProfileChip({ isGuest }: { isGuest: boolean }) {
  const name = cleanName(usePlayerName((s) => s.name));
  return (
    <div className={styles.profile}>
      <span className={styles.avatar} aria-hidden>
        {(name || "Guest").charAt(0).toUpperCase()}
      </span>
      <span className={styles.profileText}>
        <span className={styles.profileName}>{name || "Guest"}</span>
        <span className={styles.profileSub}>{isGuest ? "Visiting a friend" : "Local profile"}</span>
      </span>
      <button
        type="button"
        className={styles.signIn}
        disabled
        title="Accounts are coming soon: profile, game history and statistics."
      >
        Sign in
      </button>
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
  // Factions for the transmission hero + the stats row (cached query from StartScreen).
  const { data: factions, isLoading: factionsLoading } = useFactions();
  // Network lobbies for the stats row — only scanned in network mode, only
  // shown once the scan actually returned a number.
  const { data: lobbiesData } = useLobbies(me?.network === true);
  const current = saves?.saves.find((s) => s.current && !s.broken && s.players.length > 0);
  const lobbyOpen = me?.network === true;
  const seated = isGuest && me?.player_id != null;
  const inLobby = isGuest && !seated && me?.authenticated === true;
  const home = isGuest ? readHome() : null;

  // Stats row under the hero actions: real numbers only (never placeholders).
  const stats: { value: number; label: string }[] = [];
  if (factions && factions.length > 0) {
    stats.push({ value: factions.length, label: "playable factions" });
  }
  if (lobbiesData) {
    stats.push({ value: lobbiesData.lobbies.length, label: "lobbies on the network" });
  }
  if (!isGuest && saves) {
    stats.push({ value: saves.saves.length, label: "saved games" });
  }

  return (
    <div className={styles.layout}>
      {/* Hero: the faction transmission broadcast, with title/nav/stats over it. */}
      <section className={styles.hero}>
        <Transmission factions={factions} ready={!factionsLoading} />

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

          {stats.length > 0 && (
            <ul className={styles.stats} aria-label="Game at a glance">
              {stats.map((stat) => (
                <li key={stat.label} className={styles.stat}>
                  <span className={styles.statValue}>{stat.value}</span>{" "}
                  <span className={styles.statLabel}>{stat.label}</span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <ProfileChip isGuest={isGuest} />
      </section>

      {/* Below the hero: Learn tiles, the saga cover (T-0479, replacing the old
          Recent games panel) and the Expansions (DLC) switch. */}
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

        {/* Expansions (DLC): the PAX 1.0 tile sets the default for new games (T-0081). */}
        <section className={styles.dlc} aria-label="Expansions (DLC)">
          <h2 className={styles.dlcTitle}>Expansions (DLC)</h2>
          <PaxDlcTile
            enabled={paxDefault}
            onChange={(on) => updateSettings({ paxDefault: on })}
            description="On by default for every new game you host."
          />
        </section>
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
