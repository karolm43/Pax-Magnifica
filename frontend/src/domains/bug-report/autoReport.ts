/*
 * Automatic bug reports (T-0746): the client files a report by itself when a
 * window crashes (React render error) or a request ends with a server 5xx.
 *
 * The payload has the same shape as the manual "Report bug" button
 * (`BugReportButton.tsx`), plus `client.auto = true` and `client.kind` so the
 * backend can tag automatic reports (T-0745/T-0747).
 *
 * Throttled per page load: one report per signature (kind + detail + route) and
 * at most MAX_REPORTS_PER_LOAD reports in total. The function never throws and
 * never reports its own POST (the fetch wrapper excludes /bug-report).
 */
import { captureScreenshot } from "./captureScreenshot";
import { recentConsoleErrors } from "./consoleCapture";

export type AutoReportKind = "server-5xx" | "ui-crash";

const ENDPOINT = "/bot/bug-report";
const MAX_REPORTS_PER_LOAD = 5;
const TOAST_TEXT = "Bug report saved";
const TOAST_MS = 5000;

const seenSignatures = new Set<string>();
let reportCount = 0;
let toastTimer: number | null = null;

function currentRoute(): string {
  if (typeof window === "undefined") return "";
  return window.location?.pathname || "";
}

function signature(kind: string, detail: string): string {
  return `${kind}|${detail}|${currentRoute()}`;
}

/** A short toast on the existing --z-toast layer; no new stacking layer. */
function showSavedToast(): void {
  if (typeof document === "undefined") return;
  if (toastTimer !== null) window.clearTimeout(toastTimer);
  document.querySelector("[data-bug-report-toast]")?.remove();
  const toast = document.createElement("div");
  toast.dataset.bugReportToast = "";
  toast.dataset.bugReportIgnore = "";
  toast.setAttribute("role", "status");
  toast.setAttribute("aria-live", "polite");
  toast.textContent = TOAST_TEXT;
  Object.assign(toast.style, {
    position: "fixed",
    top: "16px",
    left: "50%",
    transform: "translateX(-50%)",
    zIndex: "var(--z-toast)",
    padding: "8px 14px",
    border: "1px solid var(--ds-h22)",
    borderRadius: "var(--ds-radius-overlay, 8px)",
    background: "var(--ds-ground-2)",
    color: "var(--ds-ink-hi)",
    fontSize: "var(--ds-fz-sm)",
    boxShadow: "var(--ds-shadow-md)",
    pointerEvents: "none",
  });
  document.body.appendChild(toast);
  const timer = window.setTimeout(() => {
    // Only this toast's own timer may remove it; never a newer toast's.
    if (document.querySelector("[data-bug-report-toast]") === toast) toast.remove();
    if (toastTimer === timer) toastTimer = null;
  }, TOAST_MS);
  toastTimer = timer;
}

function buildPayload(
  kind: AutoReportKind,
  detail: string,
  screenshot: string | null,
): Record<string, unknown> {
  return {
    description: `auto: ${kind} - ${detail}`,
    screenshot,
    client: {
      url: window.location.href,
      userAgent: navigator.userAgent,
      viewport: {
        width: window.innerWidth,
        height: window.innerHeight,
        dpr: window.devicePixelRatio,
      },
      consoleErrors: recentConsoleErrors(),
      auto: true,
      kind,
    },
  };
}

/**
 * Sends one automatic bug report. Safe to call twice for the same failure
 * (StrictMode double mount, repeated 5xx): only the first call reports.
 * Resolves after the attempt; it never throws.
 */
export async function sendAutoReport(kind: AutoReportKind, detail: string): Promise<void> {
  try {
    if (typeof window === "undefined" || typeof document === "undefined") return;
    const sig = signature(kind, detail);
    if (seenSignatures.has(sig) || reportCount >= MAX_REPORTS_PER_LOAD) return;
    // Mark before any await so concurrent calls for the same signature
    // (StrictMode mounting twice) never send two reports.
    seenSignatures.add(sig);
    reportCount += 1;
    const screenshot = await captureScreenshot().catch(() => null);
    const payload = buildPayload(kind, detail, screenshot);
    const response = await fetch(ENDPOINT, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (response.ok) showSavedToast();
  } catch {
    // A failed auto report must never break the app.
  }
}

/** Test hook: forget signatures and the per-load counter. */
export function resetAutoReportState(): void {
  seenSignatures.clear();
  reportCount = 0;
  if (toastTimer !== null) {
    window.clearTimeout(toastTimer);
    toastTimer = null;
  }
}
