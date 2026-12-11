import { configDefaults } from "vitest/config";
import { createLogger, defineConfig, type Logger, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import { resolve } from "path";

const ReactCompilerConfig = {
  target: "19",
};

/*
 * Rollup's property-path tree-shaking spends ~5 minutes analysing react-dom's single-file
 * production bundle (89% of the build), only to keep nearly all of it. Including React whole
 * cuts the build to ~1 minute with byte-identical output.
 */
/*
 * Adres backendu dla proxy. Domyślnie gra użytkownika (:8000); testy E2E (Playwright) podają
 * CUSTODIAN_BACKEND=http://127.0.0.1:8100 i dostają osobny, świeży backend (scripts/e2e_server.py).
 */
const backend = process.env.CUSTODIAN_BACKEND ?? "http://127.0.0.1:8000";

/*
 * T-0340: silence expected WebSocket teardown noise in the dev console. When a browser
 * socket closes (tab close/refresh, HMR reload, backend restart) Vite's built-in proxy
 * handlers log full `ws proxy error:` / `ws proxy socket error:` stack traces for
 * ECONNABORTED / ECONNRESET / EPIPE. The WS is only a push notification (state lives in
 * the backend and is re-fetched on reconnect), so these are benign.
 *
 * This must filter at the logger level, not in the proxy `configure` hook: Vite installs
 * its own proxy `error` (and socket `error`) listeners that call `logger.error`, and an
 * extra user listener cannot suppress them (EventEmitter invokes every listener).
 * verified against Vite 7.3.7 (`server/middlewares/proxy.ts`): `opts.configure(proxy, opts)`
 * runs first, then Vite attaches its own logging listeners. Dropping only the three
 * teardown codes on ws-proxy messages keeps real failures (e.g. ECONNREFUSED when the
 * backend is down) visible.
 */
const PROXY_TEARDOWN_CODES = ["ECONNABORTED", "ECONNRESET", "EPIPE"] as const;
const baseLogger = createLogger();
const devLogger: Logger = {
  ...baseLogger,
  get hasWarned() {
    return baseLogger.hasWarned;
  },
  set hasWarned(value) {
    baseLogger.hasWarned = value;
  },
  error(msg, options) {
    if (/ws proxy (socket )?error/.test(msg)) {
      const err = options?.error;
      const code = (err as { code?: unknown } | undefined)?.code;
      const haystack = [
        msg,
        typeof code === "string" ? code : "",
        err?.message ?? "",
        err?.stack ?? "",
      ].join("\n");
      if (PROXY_TEARDOWN_CODES.some((teardownCode) => haystack.includes(teardownCode))) {
        return;
      }
    }
    baseLogger.error(msg, options);
  },
};

const includeReactWhole: Plugin = {
  name: "include-react-whole",
  enforce: "post",
  transform(code, id) {
    if (/node_modules\/(react|react-dom|scheduler)\//.test(id)) {
      return { code, map: null, moduleSideEffects: "no-treeshake" };
    }
  },
};

/*
 * React Compiler (Babel) TYLKO w buildzie produkcyjnym. W dev i w Vitest każdy z ~900 modułów
 * szedłby przez Babel — to najdroższa część pierwszego ładowania strony i testów. Kompilator
 * jedynie memoizuje (bez zmiany zachowania), więc dev bez niego działa tak samo, tylko bez
 * automatycznej memoizacji. Wymuszenie w dev: REACT_COMPILER=1 npm run dev.
 */
export default defineConfig(({ command }) => ({
  // T-0340: filter expected ws-proxy teardown stack traces (see devLogger above).
  customLogger: devLogger,
  plugins: [
    react(
      command === "build" || process.env.REACT_COMPILER === "1"
        ? { babel: { plugins: [["babel-plugin-react-compiler", ReactCompilerConfig]] } }
        : {},
    ),
    includeReactWhole,
  ],
  resolve: {
    alias: {
      "@": resolve(__dirname, "./src"),
    },
  },
  assetsInclude: ["**/*.woff", "**/*.woff2", "**/*.ttf", "**/*.otf"],
  server: {
    // Gra sieciowa (RULES.md 44.6): nasłuch na wszystkich interfejsach, żeby znajomi z ZeroTier/LAN
    // weszli na http://<IP-hosta>:5173. Bezpieczne: dopóki host nie otworzy lobby, backend
    // obsługuje WYŁĄCZNIE ten komputer (rozpoznaje go po X-Forwarded-For dopisanym przez proxy).
    host: true,
    // Rozgrzewka: zaraz po starcie serwera Vite kompiluje punkt wejścia i (przez pre-transform
    // importów) resztę drzewa modułów — pierwsze wejście w przeglądarce nie czeka na kompilację.
    warmup: {
      clientFiles: ["./src/main.tsx"],
    },
    proxy: {
      // Custodian Engine backend (FastAPI). "/bot/api/..." -> "/api/..." na :8000.
      "/bot": {
        target: backend,
        changeOrigin: true,
        // WebSocket /bot/ws -> /ws (push stanu w grze sieciowej, RULES.md 44.3).
        ws: true,
        // X-Forwarded-For z adresem klienta — backend odróżnia hosta od gości (RULES.md 44.6).
        xfwd: true,
        rewrite: (path) => path.replace(/^\/bot/, ""),
      },
      // Statyczne assety (grafiki kafelków/jednostek) serwowane przez backend.
      "/static": {
        target: backend,
        changeOrigin: true,
        xfwd: true,
      },
    },
  },
  // Konfiguracja testów (Vitest): środowisko jsdom dla komponentów React (RTL),
  // globalne API testowe (describe/it/expect) oraz plik setupu z matcherami jest-dom.
  test: {
    globals: true,
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    css: false,
    // Only `src/` holds test sources. Playwright and coverage write reports into the project
    // (`test-results/`, `playwright-report/`); a scratch copy left there must never be collected.
    exclude: [
      ...configDefaults.exclude,
      "test-results/**",
      "playwright-report/**",
      "blob-report/**",
      "coverage/**",
    ],
    // Zestaw testowy dopiero powstaje (zadania 8.4/11.x) — brak plików testowych
    // nie jest błędem na tym etapie infrastruktury.
    passWithNoTests: true,
  },
}));
