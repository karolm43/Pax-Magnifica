/*
 * Fonty tekstu i danych — IBM Plex Sans (UI) i IBM Plex Mono (liczby) z pakietów
 * @fontsource (dokładnie przypięte wersje w package.json). Bundlowane przez Vite
 * jako lokalne pliki .woff2 — ZERO żądań do Google Fonts / gstatic. Importujemy
 * tylko wagi z drabiny typograficznej (typography.css): Sans 400/500/600/700,
 * Mono 400/500/700. Podzbiory `latin` + `latin-ext` dają polskie znaki (ą, ę, ł…).
 */
import "@fontsource/ibm-plex-sans/latin-400.css";
import "@fontsource/ibm-plex-sans/latin-500.css";
import "@fontsource/ibm-plex-sans/latin-600.css";
import "@fontsource/ibm-plex-sans/latin-700.css";
import "@fontsource/ibm-plex-sans/latin-ext-400.css";
import "@fontsource/ibm-plex-sans/latin-ext-500.css";
import "@fontsource/ibm-plex-sans/latin-ext-600.css";
import "@fontsource/ibm-plex-sans/latin-ext-700.css";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "@fontsource/ibm-plex-mono/latin-500.css";
import "@fontsource/ibm-plex-mono/latin-700.css";
import "@fontsource/ibm-plex-mono/latin-ext-400.css";
import "@fontsource/ibm-plex-mono/latin-ext-500.css";
import "@fontsource/ibm-plex-mono/latin-ext-700.css";

import "./ds/tokens.css";
import "./ds/base.css";
import "./styles/fonts.css";
import "./styles/gradients.css";
import "./styles/theme.css";
import "./styles/overlays.css";
import "./styles/tiChrome.css";
import "./styles/mobile.css";
import "./styles/zIndexVariables.css";
import "./styles/cleanView.css";

import React from "react";
import ReactDOM from "react-dom/client";
import { createBrowserRouter, Outlet, RouterProvider } from "react-router-dom";
import { MutationCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import StartScreen from "./pages/StartScreen";
import { isMobileDevice } from "./utils/isTouchDevice";
import { getPortalRoot } from "./ds";
import { playUi } from "./shared/audio/uiSounds";
import { installActorIdentity } from "./api/actorIdentity";
import { useSettingsStore } from "./state/appStore";
import { applyUiScale, computeAutoScale, effectiveScale, useUiScale } from "./state/uiScale";
import { installConsoleCapture } from "./domains/bug-report/consoleCapture";
import { WindowErrorBoundary } from "./shared/ui/WindowErrorBoundary";
import { PublicModeGuard } from "./domains/account/PublicModeGuard";

// Tożsamość aktora (RULES.md 44.1a): `?seat=<player_id>` → nagłówek X-Actor-Id do backendu.
installActorIdentity();
// Bufor ostatnich błędów konsoli do zgłoszeń „Report bug".
installConsoleCapture();

// Odrzucona akcja (np. nielegalny ruch -> HTTP 422) daje krótki dźwięk „error”.
const queryClient = new QueryClient({
  mutationCache: new MutationCache({ onError: () => playUi("error") }),
});

/*
 * Custodian Engine: jedna lokalna gra. Root ("/") to ekran startowy (wybór
 * graczy, frakcji, map stringa → utworzenie gry). Widok planszy jest pod
 * "/game" (gameId stały "local" — backend trzyma pojedynczy stan).
 */
// Developer galleries exist only while Vite serves the app; the shipped bundle has no such routes.
const devRoutes = import.meta.env.DEV
  ? [
      {
        // One menu of every animation preview (T-0157): no query parameters to remember.
        path: "/dev",
        lazy: () =>
          import("./pages/DevIndexPage").then((m) => ({ Component: m.DevIndexPage })),
      },
      {
        path: "/dev/ui",
        lazy: () =>
          import("./pages/DevUiPage").then((m) => ({ Component: m.DevUiPage })),
      },
      {
        path: "/dev/fx",
        lazy: () =>
          import("./pages/DevFxPage").then((m) => ({ Component: m.DevFxPage })),
      },
      {
        // Every unit preview on one page, each mounted only while on screen (T-0171).
        path: "/dev/units/wall",
        lazy: () =>
          import("./pages/DevUnitWallPage").then((m) => ({ Component: m.DevUnitWallPage })),
      },
      {
        path: "/dev/units",
        lazy: () =>
          import("./pages/DevUnitHardwarePage").then((m) => ({
            Component: m.DevUnitHardwarePage,
          })),
      },
      {
        // Battle-window rolls and key-moment scenes that /dev/fx cannot show (T-0147).
        path: "/dev/scene-fx",
        lazy: () =>
          import("./pages/DevSceneFxPage").then((m) => ({ Component: m.DevSceneFxPage })),
      },
      {
        // Every window slot at its default place at once, with the banner and rail states (T-0739).
        path: "/dev/slots",
        lazy: () =>
          import("./pages/DevSlotsPage").then((m) => ({ Component: m.DevSlotsPage })),
      },
      {
        // Every sound in the game, with live UI recipe sliders and Copy recipe (T-0846).
        path: "/dev/sounds",
        lazy: () =>
          import("./pages/DevSoundsPage").then((m) => ({ Component: m.DevSoundsPage })),
      },
    ]
  : [];

const router = createBrowserRouter([
  {
    path: "/",
    // Public mode (T-0837): an account-less visitor lands on /login; local
    // mode renders the menu exactly as before (the guard asks nothing).
    element: (
      <PublicModeGuard>
        <StartScreen />
      </PublicModeGuard>
    ),
  },
  {
    path: "/login",
    lazy: () => import("./pages/LoginPage").then((m) => ({ Component: m.LoginPage })),
  },
  {
    path: "/invite/:token",
    lazy: () => import("./pages/InvitePage").then((m) => ({ Component: m.InvitePage })),
  },
  {
    // The lobby checks the account itself (in every mode) and sends
    // account-less visitors to /login.
    path: "/lobby",
    lazy: () => import("./pages/LobbyPage").then((m) => ({ Component: m.LobbyPage })),
  },
  ...devRoutes,
  {
    // Game routes sit under the public-mode gate (T-0837 attempt 2). Note:
    // React Router still loads the lazy chunk before rendering this parent,
    // so an anonymous public visitor may download the game chunk before the
    // redirect — the gate only guarantees they never see or join it (the
    // socket opens in the child, which the gate unmounts once it redirects).
    element: (
      <PublicModeGuard>
        <Outlet />
      </PublicModeGuard>
    ),
    children: [
      {
        // The whole table (map, panels, 3D dice, card data) loads only once a game is opened.
        path: "/game",
        lazy: () => import("./pages/GameMapPage").then((m) => ({ Component: m.default })),
      },
      {
        path: "/game/:mapid",
        lazy: () => import("./pages/GameMapPage").then((m) => ({ Component: m.default })),
      },
      {
        path: "/system/:systemId",
        lazy: () =>
          import("./domains/map/components/SystemTilePage/SystemTilePage").then(
            (m) => ({ Component: m.SystemTilePage }),
          ),
      },
    ],
  },
  {
    path: "/rules",
    lazy: () =>
      import("./domains/rules/RulesBrowserPage").then((m) => ({
        Component: m.RulesBrowserPage,
      })),
  },
  {
    path: "/rules/:slug",
    lazy: () =>
      import("./domains/rules/RulesBrowserPage").then((m) => ({
        Component: m.RulesBrowserPage,
      })),
  },
  {
    // Public reference pages (T-0480): shareable addresses for the faction
    // codex, the component encyclopedia, the round guide and news.
    path: "/codex",
    lazy: () =>
      import("./pages/public/CodexPage").then((m) => ({ Component: m.CodexPage })),
  },
  {
    path: "/codex/:faction",
    lazy: () =>
      import("./pages/public/CodexPage").then((m) => ({ Component: m.CodexPage })),
  },
  {
    path: "/library",
    lazy: () =>
      import("./pages/public/LibraryPage").then((m) => ({ Component: m.LibraryPage })),
  },
  {
    path: "/library/:section",
    lazy: () =>
      import("./pages/public/LibraryPage").then((m) => ({ Component: m.LibraryPage })),
  },
  {
    path: "/library/:section/:id",
    lazy: () =>
      import("./pages/public/LibraryPage").then((m) => ({ Component: m.LibraryPage })),
  },
  {
    path: "/round",
    lazy: () =>
      import("./pages/public/RoundPage").then((m) => ({ Component: m.RoundPage })),
  },
  {
    path: "/news",
    lazy: () =>
      import("./pages/public/NewsPage").then((m) => ({ Component: m.NewsPage })),
  },
]);

document.body.classList.toggle("mobile", isMobileDevice());

/*
 * UI scale + layout breakpoint attributes (T-0703, T-0714): apply the initial
 * effective scale onto <html> before React mounts, so the first paint has the
 * zoom, the --ui-scale token and the layout-size attributes (no flash).
 */
applyUiScale(
  effectiveScale(
    computeAutoScale(window.innerWidth, window.innerHeight),
    useSettingsStore.getState().settings.uiScale,
  ),
);

/*
 * Every overlay portals into this one node (see ds/overlays.tsx), so closed
 * popovers and tooltips never leave a trail of empty divs on <body>.
 */
getPortalRoot();

/*
 * A note for anyone who opens the console. This audience is unusually likely to
 * read the source, so the easter egg is a genuinely useful signpost rather than a
 * joke or a recruiting pitch — the reward for curiosity is knowing where to look.
 */
function printConsoleSignature() {
  console.log(
    "%cCUSTODIAN ENGINE%c  Twilight Imperium 4 table companion",
    "font-weight:700;letter-spacing:0.12em;color:#e2e8f0;background:#0b0b0c;padding:3px 7px;border-radius:2px",
    "color:#868e96"
  );
}

if (import.meta.env.DEV) {
  printConsoleSignature();
}

const root = ReactDOM.createRoot(
  document.getElementById("root") as HTMLElement,
);
/*
 * UI scale (T-0703): CSS `zoom` on <html> - automatic window factor x the Settings
 * slider. Mounted once at the router root so the main menu, lobby and game all scale.
 */
function UiScaleRoot() {
  const slider = useSettingsStore((state) => state.settings.uiScale);
  useUiScale(slider);
  return (
    <WindowErrorBoundary name="app">
      <RouterProvider router={router} />
    </WindowErrorBoundary>
  );
}

const app = (
  <QueryClientProvider client={queryClient}>
    <UiScaleRoot />
  </QueryClientProvider>
);
// StrictMode stays on by default: it is the only dev check for impure renders and
// effect-cleanup bugs, which the React Compiler relies on. T-0343 attempt 1 removed
// it on a single compiler-only sample (597 ms vs 421 ms median without); attempt 2
// re-measured 5 runs per arm (numbers in the ticket). VITE_STRICT_MODE=0 opts out in
// dev if the user wants the faster render; production is unaffected either way.
root.render(
  import.meta.env.VITE_STRICT_MODE === "0" ? app : <React.StrictMode>{app}</React.StrictMode>,
);
