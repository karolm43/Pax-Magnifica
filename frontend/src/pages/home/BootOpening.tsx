import { useCallback, useEffect, useState, type CSSProperties, type ReactNode } from "react";
import { Button, buttonClass } from "@/ds";
import { useReducedMotion } from "@/shared/motion/motionPolicy";
import styles from "./BootOpening.module.css";

// Trailer L1/L2 (trailer/openingCards.mjs). A reload starts a new screening,
// but route changes, including a trip through the library, do not.
const credits = {
  adeptus: ["A project by", "STUDIO ADEPTUS RETARDES"],
  jugo: ["Co-Founded By", "SKN JUGOSŁAWIA"],
};
let played = false;
type Scene = keyof typeof credits | "loader";

function useOpeningFonts(active: boolean) {
  const [face, setFace] = useState<"pending" | "brand" | "system">("pending");
  useEffect(() => {
    if (!active || !document.fonts) return;
    let settled = false;
    function finish(result: "brand" | "system") {
      if (!settled) setFace(result);
      settled = true;
    }
    // Explicit requests: fonts.ready alone can resolve before first layout.
    // Lock in system faces on timeout so late downloads cannot change the shot.
    const timer = window.setTimeout(() => finish("system"), 500);
    Promise.all(["Ambroise Firmin", "Handel Gothic", "Slider"].map(
      (name) => document.fonts.load(`700 24px "${name}"`),
    )).then(() => finish("brand"), () => finish("system"));
    return () => {
      settled = true;
      window.clearTimeout(timer);
    };
  }, [active]);
  return document.fonts ? face : "system";
}

type Props = {
  ready: boolean;
  error: boolean;
  onRetry: () => void;
  children: ReactNode;
};

export default function BootOpening({ ready, error, onRetry, children }: Props) {
  const [returning] = useState(() => played);
  const [scene, setScene] = useState<Scene>(returning ? "loader" : "adeptus");
  const [elapsed, setElapsed] = useState(returning);
  const [gone, setGone] = useState(returning && ready);
  const reduced = useReducedMotion();
  const face = useOpeningFonts(!gone);
  const leaving = ready && elapsed;
  const fade = reduced ? 120 : 400;
  const duration = reduced ? 1550 : 2100;
  const canSkip = !elapsed && !(scene === "loader" && error);

  useEffect(() => {
    played = true;
  }, []);

  useEffect(() => {
    if (elapsed || face === "pending") return;
    const timer = window.setTimeout(() => {
      if (scene === "loader") setElapsed(true);
      else setScene(scene === "adeptus" ? "jugo" : "loader");
    }, scene === "loader" ? 800 : duration);
    return () => window.clearTimeout(timer);
  }, [duration, elapsed, face, scene]);

  useEffect(() => {
    if (!leaving || gone) return;
    const timer = window.setTimeout(() => setGone(true), fade);
    return () => window.clearTimeout(timer);
  }, [fade, gone, leaving]);

  const skip = useCallback(() => {
    if (!ready) setScene("loader");
    setElapsed(true);
  }, [ready]);

  useEffect(() => {
    if (!canSkip) return;
    function keydown(event: KeyboardEvent) {
      if (event.key !== "Escape" && event.key !== " ") return;
      event.preventDefault();
      skip();
    }
    window.addEventListener("keydown", keydown);
    return () => window.removeEventListener("keydown", keydown);
  }, [canSkip, skip]);

  // Keep the same overlay mounted while the menu paints underneath it.
  return (
    <>
      {leaving && children}
      {!gone && (
        <div
          className={styles.stage}
          data-face={face}
          data-reduced={reduced}
          data-leaving={leaving}
          style={{ "--shot": `${duration}ms`, "--fade": `${fade}ms` } as CSSProperties}
          onClick={canSkip ? skip : undefined}
        >
          {scene !== "loader" ? (
            <section key={scene} className={styles.card}>
              <img
                className={styles[scene]}
                src={`/brand/${scene}.webp`}
                alt=""
                onError={(event) => { event.currentTarget.hidden = true; }}
              />
              <div className={styles.credit}>
                <span>{credits[scene][0]}</span>
                <h1>{credits[scene][1]}</h1>
              </div>
            </section>
          ) : (
            <section className={styles.loader}>
              <h1>Custodian Engine</h1>
              <div className={styles.rule} aria-hidden><i /></div>
              {error ? (
                <div role="alert">
                  Failed to load game data. Check that the backend is running
                  (port 8000) and try again.
                  <div className={styles.retry}>
                    <Button variant="default" onClick={onRetry}>Try again</Button>
                  </div>
                </div>
              ) : (
                <div role="progressbar" aria-label="Loading game assets">
                  Loading game assets…
                </div>
              )}
            </section>
          )}
          {canSkip && <button className={buttonClass("default", "md", styles.skip)} type="button">Skip</button>}
        </div>
      )}
    </>
  );
}
