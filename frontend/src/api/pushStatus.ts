import { useSyncExternalStore } from "react";

/** Polling interval of the web-data query while the push socket is not open. */
export const FALLBACK_POLL_MS = 2000;

export type PushStatus = "off" | "connecting" | "open" | "closed";

let status: PushStatus = "off";
const listeners = new Set<() => void>();

/** Written only by `useBackendPush`. */
export function setPushStatus(next: PushStatus): void {
  if (status === next) return;
  status = next;
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** Current state of the push socket; "off" until `useBackendPush` is enabled. */
export function usePushStatus(): PushStatus {
  return useSyncExternalStore(subscribe, () => status);
}

let lastLocalRefreshAt = 0;

/** Records that this tab just invalidated game queries after a local mutation. */
export function noteLocalRefresh(): void {
  lastLocalRefreshAt = performance.now();
}

export function getLastLocalRefreshAt(): number {
  return lastLocalRefreshAt;
}
