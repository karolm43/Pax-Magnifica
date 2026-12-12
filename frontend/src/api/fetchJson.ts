import { parseErrorDetail } from "@/api/apiError";

type Fetcher = (url: string, init?: RequestInit) => Promise<Response>;

/**
 * A failed fetch whose message is player-facing. The HTTP status stays available
 * programmatically (`status`) for machine checks, never in the shown text.
 */
export class FetchJsonError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "FetchJsonError";
    this.status = status;
  }
}

/**
 * Fetches JSON, throwing the parsed server detail on a non-2xx response.
 * The `label` argument is kept for call-site compatibility but never shown.
 */
export async function fetchJson<T>(
  url: string,
  _label: string,
  { init, fetcher = fetch }: { init?: RequestInit; fetcher?: Fetcher } = {},
): Promise<T> {
  const response = await fetcher(url, init);
  if (!response.ok) {
    const body = await response.text().catch(() => "");
    throw new FetchJsonError(parseErrorDetail(body, response.status), response.status);
  }
  return response.json() as Promise<T>;
}

/** Throws the parsed server detail as the message, or `fallback` when the body is empty. */
export async function throwResponseError(
  response: Response,
  fallback: string,
): Promise<never> {
  const body = await response.text().catch(() => "");
  throw new FetchJsonError(body ? parseErrorDetail(body, response.status) : fallback, response.status);
}
