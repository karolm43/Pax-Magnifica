/*
 * Card lab (T-0281 backend, T-0282 UI): saves frozen at the moment a component becomes usable.
 *
 * `GET /lab` lists them per component key `"<category>:<id>"`; `POST /lab/load` puts the running
 * server's game exactly at that moment and answers with the seat that must act and the content
 * set of the loaded state (the game screen reads both from `web-data`, nothing to switch here).
 *
 * The routes live behind the dev proxy (`/bot`, `vite.config.ts`). Loading replaces the whole
 * game file: host only, and refused (409) in a network game - both reported as the server's
 * message.
 */
import { parseErrorDetail } from "@/api/apiError";
import { fetchJson, throwResponseError } from "@/api/fetchJson";

const BOT_ROOT = "/bot";

/** One saved game of a component: its scenario and who must act. */
export type LabEntry = {
  file: string;
  test: string;
  seat: string | null;
  content: string | null;
  name: string;
};

/** The lab index: component key -> its saved games (`{}` when no lab was built). */
export type LabIndex = Record<string, LabEntry[]>;

/** What `POST /lab/load` answers: the seat to play from and the state's content set. */
export type LabLoaded = {
  seat: string | null;
  content: string | null;
};

/** The lab index as the server has it; an empty object means no lab was built. */
export function fetchLabIndex(): Promise<LabIndex> {
  return fetchJson<LabIndex>(`${BOT_ROOT}/lab`, "lab index");
}

/**
 * Loads that component's save on the server (the game then stands where the card is usable).
 *
 * `index` picks among the saves of one component (a PAX and an official scenario, say).
 * Throws with the server's own message: 404 (no such save), 409 (network game), 403 (not host).
 */
export async function loadLab(componentKey: string, index = 0): Promise<LabLoaded> {
  const response = await fetch(`${BOT_ROOT}/lab/load`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ component_key: componentKey, index }),
  });
  if (!response.ok) {
    // Non-empty bodies are parsed by `throwResponseError`; an empty body falls back to
    // the central parser's status sentence — never the raw status/statusText.
    await throwResponseError(response, parseErrorDetail("", response.status));
  }
  return (await response.json()) as LabLoaded;
}

/**
 * The table URL for a lab load.
 *
 * The shell reads `?seat=` once, at boot (`api/actorIdentity.ts`), and sends it as `X-Actor-Id`
 * on every backend request. A client-side route change would keep the previous seat, so opening
 * the game goes through a full page load with the seat in the URL. An empty seat clears a seat
 * remembered from an earlier session (plain trusted, host mode).
 */
export function labGameUrl(seat: string | null): string {
  return `/game?seat=${encodeURIComponent(seat ?? "")}`;
}

/** Opens the table as `seat` (tests inject `navigate`; the app reloads the document). */
export function openLabGame(
  seat: string | null,
  navigate: (url: string) => void = (url) => window.location.assign(url),
): void {
  navigate(labGameUrl(seat));
}
