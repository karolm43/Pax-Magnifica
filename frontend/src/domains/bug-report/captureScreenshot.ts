import { toPng } from "html-to-image";

/*
 * Zrzut tego, co gracz widzi — render DOM-u do PNG w przeglądarce (html-to-image). Grafiki
 * idą z tego samego originu (`/static`), więc canvas nie jest „skażony" CORS-em. Elementy
 * z `data-bug-report-ignore` (sam przycisk zgłoszenia, toast) są pomijane.
 *
 * T-0922: zrzut robi się już po otwarciu okna, więc cały portal okna zgłoszenia
 * (`data-bug-report-window`) jest wycięty razem z tłem; ukryte (np. zamknięte menu) są
 * pomijane. Skala ograniczona do 1 (na HiDPI plik jest mniejszy, podgląd w raporcie i tak ma
 * 260 px). Jeden zrzut naraz: kolejny czeka na koniec poprzedniego i robi świeży; zgłoszony
 * wcześniej sygnał anulowania oznacza, że czekający zrzut wcale nie startuje. Zrzut, który
 * nie kończy się w ciągu 60 s, liczy się jako nieudany (`null`). Sceny WebGL bez
 * `preserveDrawingBuffer` (kostki 3D) mogą wyjść puste — reszta widoku jest kompletna.
 */
const MAX_PIXEL_RATIO = 1;
const CAPTURE_TIMEOUT_MS = 60_000;

export type CaptureOptions = {
  signal?: AbortSignal;
  /** The report window is open (or opening): wait until its marker is mounted. */
  waitForWindow?: boolean;
};

let queueTail: Promise<void> = Promise.resolve();

/**
 * The whole portal subtree of the report window (backdrop + frame + body): skip it so the
 * picture shows the board behind the window, not the window or its dimmed backdrop.
 */
function reportWindowRoots(): Element[] {
  const marker = document.querySelector("[data-bug-report-window]");
  if (!marker) return [];
  const roots = new Set<Element>();
  const popup = marker.closest("[data-ds-window]");
  if (popup) roots.add(popup);
  // Climb to the portal container's direct child (Base UI portal node / body child). That
  // carries the dialog backdrop as a sibling of the popup wrapper.
  let el: Element = marker;
  while (el.parentElement && el.parentElement !== document.body && el.parentElement.id !== "ds-portal-root") {
    el = el.parentElement;
  }
  roots.add(el);
  return [...roots];
}

function waitForReportWindow(signal?: AbortSignal): Promise<void> {
  if (document.querySelector("[data-bug-report-window]") || signal?.aborted) return Promise.resolve();
  return new Promise((resolve) => {
    let observer: MutationObserver | null = null;
    const done = () => {
      observer?.disconnect();
      signal?.removeEventListener("abort", done);
      resolve();
    };
    observer = new MutationObserver(() => {
      if (document.querySelector("[data-bug-report-window]")) done();
    });
    observer.observe(document.body, { childList: true, subtree: true });
    signal?.addEventListener("abort", done, { once: true });
  });
}

function keepNode(node: Node, ignoredRoots: readonly Element[]): boolean {
  if (!(node instanceof Element)) return true;
  const element = node as HTMLElement;
  if (element.dataset?.bugReportIgnore !== undefined) return false;
  if (ignoredRoots.includes(element)) return false;
  if (element.hidden === true) return false;
  return true;
}

async function runCapture(options: CaptureOptions): Promise<string | null> {
  const { signal, waitForWindow } = options;
  try {
    if (waitForWindow) {
      await waitForReportWindow(signal);
      if (signal?.aborted) return null;
    }
    const ignored = reportWindowRoots();
    return await toPng(document.body, {
      width: window.innerWidth,
      height: window.innerHeight,
      pixelRatio: Math.min(window.devicePixelRatio || 1, MAX_PIXEL_RATIO),
      backgroundColor: getComputedStyle(document.body).backgroundColor || "#000",
      cacheBust: false,
      filter: (node) => keepNode(node, ignored),
    });
  } catch (err) {
    // Brak zrzutu nie blokuje zgłoszenia — opis i stan gry i tak trafią do hosta.
    console.warn("[bug-report] screenshot failed", err);
    return null;
  }
}

function withTimeout(task: Promise<string | null>): Promise<string | null> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const timeout = new Promise<null>((resolve) => {
    timer = setTimeout(() => {
      console.warn("[bug-report] screenshot timed out");
      resolve(null);
    }, CAPTURE_TIMEOUT_MS);
  });
  return Promise.race([task, timeout]).finally(() => {
    if (timer !== undefined) clearTimeout(timer);
  });
}

export function captureScreenshot(options: CaptureOptions = {}): Promise<string | null> {
  const { signal } = options;
  if (signal?.aborted) return Promise.resolve(null);
  const turn = queueTail.then(() => {
    if (signal?.aborted) return null;
    return withTimeout(runCapture(options));
  });
  queueTail = turn.then(() => undefined, () => undefined);
  return turn;
}