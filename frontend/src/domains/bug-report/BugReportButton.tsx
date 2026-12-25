import { useCallback, useEffect, useRef, useState } from "react";
import { IconBug } from "@tabler/icons-react";
import { Button } from "@/ds";
import { AppModal } from "@/shared/ui/AppModal";
import { throwResponseError } from "@/api/fetchJson";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import hud from "@/shared/ui/hudChrome.module.css";
import { captureScreenshot } from "./captureScreenshot";
import { recentConsoleErrors } from "./consoleCapture";
import classes from "./BugReport.module.css";

/*
 * „Report bug": okno otwiera się OD RAZU, a zrzut ekranu robi się w tle (po pierwszym
 * malowaniu okna i zamknięciu menu). Gracz może pisać i wysłać bez czekania na obrazek;
 * nieudany zrzut nie blokuje zgłoszenia. Zrzut jest robiony z widoku sprzed okna — okno
 * zgłoszenia jest oznaczone `data-bug-report-window` i pomijane w `captureScreenshot`.
 * Wysyłka trafia na backend hosta (`POST /bug-report`) — także od gościa w grze sieciowej,
 * bo żądanie niesie jego token miejsca (opakowanie `fetch` z `installActorIdentity`).
 * Raport ląduje w `bug_reports/` na dysku hosta.
 */
const ENDPOINT = "/bot/bug-report";

type Status =
  | { kind: "idle" }
  | { kind: "sending" }
  | { kind: "sent"; reportId: string }
  | { kind: "error"; message: string };

type Shot =
  | { kind: "none" }
  | { kind: "working" }
  | { kind: "ready"; src: string }
  | { kind: "failed" };

/** Run after the browser had a chance to paint the opened window (and hide the menu). */
function afterPaint(run: () => void): () => void {
  let timer: number | undefined;
  const frame = window.requestAnimationFrame(() => {
    timer = window.setTimeout(run, 0);
  });
  return () => {
    window.cancelAnimationFrame(frame);
    if (timer !== undefined) window.clearTimeout(timer);
  };
}

export function BugReportButton() {
  const [opened, setOpened] = useState(false);
  const [shot, setShot] = useState<Shot>({ kind: "none" });
  const [includeShot, setIncludeShot] = useState(true);
  const [description, setDescription] = useState("");
  const [status, setStatus] = useState<Status>({ kind: "idle" });
  const runRef = useRef(0);
  const abortRef = useRef<AbortController | null>(null);
  const cancelScheduledRef = useRef<(() => void) | null>(null);

  const stopCapture = useCallback(() => {
    runRef.current += 1;
    abortRef.current?.abort();
    abortRef.current = null;
    cancelScheduledRef.current?.();
    cancelScheduledRef.current = null;
  }, []);

  useEffect(() => () => stopCapture(), [stopCapture]);

  const open = () => {
    stopCapture();
    const run = runRef.current;
    const controller = new AbortController();
    abortRef.current = controller;
    setOpened(true);
    setShot({ kind: "working" });
    setIncludeShot(true);
    setDescription("");
    setStatus({ kind: "idle" });
    cancelScheduledRef.current = afterPaint(() => {
      cancelScheduledRef.current = null;
      void (async () => {
        let src: string | null = null;
        try {
          src = await captureScreenshot({ signal: controller.signal, waitForWindow: true });
        } catch {
          src = null;
        }
        // Closed, reopened or sent meanwhile: leave no stale picture behind.
        if (runRef.current !== run) return;
        abortRef.current = null;
        setShot(src !== null ? { kind: "ready", src } : { kind: "failed" });
      })();
    });
  };

  const close = () => {
    stopCapture();
    setOpened(false);
    setShot({ kind: "none" });
  };

  const send = async () => {
    const readySrc = shot.kind === "ready" ? shot.src : null;
    setStatus({ kind: "sending" });
    try {
      const response = await fetch(ENDPOINT, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          description,
          screenshot: includeShot ? readySrc : null,
          client: {
            url: window.location.href,
            userAgent: navigator.userAgent,
            viewport: {
              width: window.innerWidth,
              height: window.innerHeight,
              dpr: window.devicePixelRatio,
            },
            consoleErrors: recentConsoleErrors(),
          },
        }),
      });
      if (!response.ok) await throwResponseError(response, "Could not send the report.");
      const body = (await response.json()) as { report_id: string };
      if (shot.kind === "working") {
        stopCapture();
        setShot({ kind: "none" });
      }
      setStatus({ kind: "sent", reportId: body.report_id });
    } catch (err) {
      setStatus({
        kind: "error",
        message: err instanceof Error ? err.message : "Could not send the report.",
      });
    }
  };

  const canSend =
    status.kind !== "sending" &&
    status.kind !== "sent" &&
    (description.trim().length > 0 || (includeShot && shot.kind === "ready"));
  const capturing = shot.kind === "working";

  return (
    <>
      <Button
        variant="default"
        size="xs"
        className={hud.hudButton}
        leftSection={<IconBug size={14} />}
        disabled={capturing}
        onClick={open}
        title="Report a bug (takes a screenshot of your view)"
        aria-label="Report bug"
        {...tutorialTarget(TUTORIAL_TARGETS.bugReport)}
        data-bug-report-ignore=""
      >
        <span className={hud.hudLabel}>{capturing ? "Capturing…" : "Bug"}</span>
      </Button>
      <AppModal
        opened={opened}
        onClose={close}
        title="Report a bug"
        size={640}
      >
        <div className={classes.body} data-bug-report-ignore="" data-bug-report-window="">
          {shot.kind === "ready" && (
            <label className={classes.shotRow}>
              <input
                type="checkbox"
                checked={includeShot}
                onChange={(e) => setIncludeShot(e.currentTarget.checked)}
              />
              <span>Attach this screenshot</span>
            </label>
          )}
          {shot.kind === "working" && (
            <p className={classes.note}>Making a screenshot of your view… you can describe the bug now.</p>
          )}
          {shot.kind === "failed" && (
            <p className={classes.note}>
              Could not capture a screenshot. Your description and the current game state will
              still be sent.
            </p>
          )}
          {shot.kind === "ready" && (
            <img
              className={classes.preview}
              src={shot.src}
              alt="Screenshot of your view"
              data-dimmed={!includeShot || undefined}
            />
          )}
          <textarea
            className={classes.textarea}
            aria-label="What went wrong?"
            placeholder="What happened? What did you expect? What did you click just before?"
            rows={5}
            value={description}
            onChange={(e) => setDescription(e.currentTarget.value)}
            disabled={status.kind === "sent"}
            autoFocus
          />
          <p className={classes.note}>
            The report (with the current game state) is saved on the host&apos;s computer.
          </p>
          {status.kind === "error" && <p className={classes.error}>{status.message}</p>}
          {status.kind === "sent" && (
            <p className={classes.sent} role="status">
              Report sent — thank you! ({status.reportId})
            </p>
          )}
          <div className={classes.actions}>
            <Button variant="default" size="sm" onClick={close}>
              {status.kind === "sent" ? "Close" : "Cancel"}
            </Button>
            {status.kind !== "sent" && (
              <Button
                size="sm"
                onClick={() => void send()}
                disabled={!canSend}
                loading={status.kind === "sending"}
              >
                Send report
              </Button>
            )}
          </div>
        </div>
      </AppModal>
    </>
  );
}
