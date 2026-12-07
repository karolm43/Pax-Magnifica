/**
 * /dev/units/wall (T-0171) - every unit preview of `/dev/units` stacked one below another, each
 * playing by itself, so a wrong animation is caught by scrolling instead of clicking through URLs.
 *
 * A row is one `UNIT_VIEWS` entry (per unit look and per phase, see `wallRows`) and renders the
 * very `UnitPreview` the single page renders - there is no second copy of any animation. Rows are
 * mounted only while they cross the viewport (`IntersectionObserver`, one row of margin), so ~50
 * battle previews never run at once; a row that leaves the screen is unmounted and its click
 * handlers/CSS animations go with it. A mounted row restarts from 0 on every loop (`nextMountKey`
 * remounts `UnitPreview`, exactly like the page's Replay chip): `SALVO_LOOP_MS` for a salvo and
 * `ENTRY_LOOP_MS` for an entrance, the latter sized to the longest one (the Prototype War Sun's
 * 10 s emergence), plus a short pause so the last frame is readable.
 *
 * Dev-only: the route lives in the `devRoutes` block of `main.tsx`; the shipped bundle has no
 * `/dev*` routes at all.
 */
import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { usePageThemeClass } from "@/hooks/usePageThemeClass";
import { DevBackLink } from "./DevBackLink";
import {
  EntryNonceContext,
  UnitPreview,
  UNIT_VIEWS,
  nextMountKey,
  type UnitPreviewParams,
  type UnitView,
} from "./DevUnitHardwarePage";

/** A battle canvas is 360 px tall (px, for the scale math; `PREVIEW_HEIGHT` is the CSS value). */
export const PREVIEW_HEIGHT_PX = 360;
/** One battle preview on the wall: the frame of a single battle and of each stacked comparison. */
export const PREVIEW_HEIGHT = `${PREVIEW_HEIGHT_PX}px`;
/**
 * The canvas the dev battle previews draw for (`BattleFleet`/`VolleyLayer` spread the fleets across
 * it). They used to get it from the viewport; a wall column states it, or the fixed overlay has no
 * intrinsic width and the whole battle collapses to the caption's width.
 */
export const PREVIEW_WIDTH = 1100;
/** Gap between the version columns of one row. */
export const PREVIEW_GAP = 24;
/** Height of an unmeasured, off-screen row: about one battle preview, until the row is measured. */
const MIN_ROW_PX = 360;

/** A salvo of `/dev/units` runs ~4 s (`fx-geometry` SALVO_MS); the pause makes the last frame read. */
export const SALVO_LOOP_MS = 4500;
/**
 * An entrance runs up to 11 s: the Prototype War Sun emerges at 3.4-8.2 s of a 10 s entrance (the
 * page docs say so), so a shorter loop would cut the longest one.
 */
export const ENTRY_LOOP_MS = 11500;

export type WallPhase = "salvo" | "entry";

/** One row: a view, one of its looks (or none), and one phase. Versions I/II share the row. */
export type WallRow = {
  /** Unique row id: `view-look-phase`. */
  key: string;
  view: UnitView;
  /** `?unit=` look, `null` when the view has no looks. The `all` stack is not a row of its own. */
  unitId: string | null;
  unitLabel: string | null;
  phase: WallPhase;
  /** Versions shown side by side in this row: I and II, or the page's default (II) alone. */
  versions: (1 | 2)[];
};

/**
 * The wall's rows: one per view, look and phase. A view with looks expands into one row per look
 * (the `all` stack is skipped - every look gets its own row instead), and a view that reads
 * `?entry=` gets a salvo row and an entrance row. Views without `?version=` show both versions in
 * one frame, so their row has a single column.
 */
export function wallRows(views: UnitView[] = UNIT_VIEWS): WallRow[] {
  const rows: WallRow[] = [];
  for (const view of views) {
    const looks: { id: string; label: string }[] =
      view.units?.filter((unit) => unit.id !== "all") ?? [];
    const phases: WallPhase[] = view.entry ? ["salvo", "entry"] : ["salvo"];
    for (const look of looks.length > 0 ? looks : [null]) {
      for (const phase of phases) {
        rows.push({
          key: `${view.id}-${look?.id ?? "one"}-${phase}`,
          view,
          unitId: look?.id ?? null,
          unitLabel: look?.label ?? null,
          phase,
          versions: view.version ? [1, 2] : [2],
        });
      }
    }
  }
  return rows;
}

/** The label of a row: view, look, phase. Also its accessible name. */
export function wallRowLabel(row: WallRow): string {
  return [
    row.view.label,
    row.unitLabel,
    row.phase === "entry" ? "entrance" : "salvo",
  ]
    .filter(Boolean)
    .join(" - ");
}

/** The existing single-preview URL of one row (one version), the "open alone" link. */
export function aloneHref(row: WallRow, version: 1 | 2): string {
  const params = new URLSearchParams({ view: row.view.id });
  if (row.view.version) params.set("version", String(version));
  if (row.unitId) params.set("unit", row.unitId);
  if (row.phase === "entry") params.set("entry", "1");
  return `/dev/units?${params.toString()}`;
}

const versionRoman = (version: 1 | 2) => (version === 1 ? "I" : "II");

/**
 * Width of one version column in a row of `columns`, from the row's measured width. Without a
 * measurement (first frame, jsdom) a column keeps the natural canvas width.
 */
export function wallColumnWidth(available: number, columns: number): number {
  if (!(available > 0)) return PREVIEW_WIDTH;
  const gaps = PREVIEW_GAP * Math.max(0, columns - 1);
  return Math.max(1, Math.floor((available - gaps) / columns));
}

/** The scale that fits a natural `naturalWidth` canvas into a column. Never upscales. */
export function wallScale(columnWidth: number, naturalWidth: number): number {
  if (!(naturalWidth > 0)) return 1;
  return Math.min(1, columnWidth / naturalWidth);
}

/** Every `/dev/units` query param of one row at one version, as `UnitPreview` reads them. */
function previewParams(row: WallRow, version: 1 | 2): UnitPreviewParams {
  return {
    viewId: row.view.id,
    version,
    entry: row.phase === "entry",
    side: "left",
    zoom: 1,
    unitParam: row.unitId ?? "all",
    afb: false,
  };
}

/**
 * One mounted preview that replays itself: a fresh nonce every `loopMs` remounts `UnitPreview`
 * with arrival keys this tab has never seen, so the entrance and the salvo start from 0 again
 * (the page's Replay chip does the same by hand).
 */
function LoopedPreview({ params, loopMs }: { params: UnitPreviewParams; loopMs: number }) {
  const [nonce, setNonce] = useState(nextMountKey);
  useEffect(() => {
    const timer = window.setInterval(() => setNonce(nextMountKey()), loopMs);
    return () => window.clearInterval(timer);
  }, [loopMs]);
  return (
    <div data-loop-nonce={nonce}>
      <EntryNonceContext.Provider value={nonce}>
        <Fragment key={nonce}>
          <UnitPreview params={params} height={PREVIEW_HEIGHT} stackHeight={PREVIEW_HEIGHT} />
        </Fragment>
      </EntryNonceContext.Provider>
    </div>
  );
}

/**
 * One version column of a row. The preview renders at its natural layout (1100 x 360 for a battle;
 * the map panels are wider) and a CSS `scale` shrinks it to the column, so version I and II both fit
 * the viewport without horizontal scrolling. The box around it reserves the scaled height, because a
 * transform leaves layout untouched. The transform is also what contains a fixed battle overlay.
 */
function VersionPreview({
  row,
  version,
  columnWidth,
}: {
  row: WallRow;
  version: 1 | 2;
  columnWidth: number;
}) {
  const label = wallRowLabel(row);
  const frameRef = useRef<HTMLDivElement | null>(null);
  // The natural canvas of the preview, before the scale: 1100 x 360 until the frame is measured.
  const [natural, setNatural] = useState({ width: PREVIEW_WIDTH, height: PREVIEW_HEIGHT_PX });

  useEffect(() => {
    const el = frameRef.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver((entries) => {
      const entry = entries[entries.length - 1];
      if (!entry) return;
      const width = Math.max(PREVIEW_WIDTH, Math.round(entry.contentRect.width));
      const height = Math.max(1, Math.round(entry.contentRect.height));
      setNatural((prev) => (prev.width === width && prev.height === height ? prev : { width, height }));
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const scale = wallScale(columnWidth, natural.width);
  return (
    <div data-wall-version={version} style={{ flex: `0 0 ${columnWidth}px`, width: columnWidth }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: 10, padding: "2px 0" }}>
        {row.view.version && (
          <span style={{ color: "#93a4bd", font: "12px system-ui" }}>Version {versionRoman(version)}</span>
        )}
        <Link
          to={aloneHref(row, version)}
          style={{ color: "#7fa7ff", font: "12px system-ui" }}
          aria-label={`${label}, version ${versionRoman(version)}, open alone`}
        >
          open alone
        </Link>
      </div>
      <div
        data-wall-frame-box={`${row.key}-${version}`}
        style={{
          position: "relative",
          width: "100%",
          height: natural.height * scale,
          overflow: "hidden",
        }}
      >
        {/* A transformed frame is the containing block of a fixed battle overlay, so a row's battle
            stays inside the row (and the page keeps scrolling) - T-0171. */}
        <div
          ref={frameRef}
          data-wall-frame={`${row.key}-${version}`}
          style={{
            position: "absolute",
            top: 0,
            left: 0,
            width: "max-content",
            minWidth: PREVIEW_WIDTH,
            transform: `scale(${scale})`,
            transformOrigin: "top left",
            overflow: "hidden",
            isolation: "isolate",
          }}
        >
          <LoopedPreview
            params={previewParams(row, version)}
            loopMs={row.phase === "entry" ? ENTRY_LOOP_MS : SALVO_LOOP_MS}
          />
        </div>
      </div>
    </div>
  );
}

/**
 * One row of the wall. The label is always in the DOM (so the list can be read and filtered while
 * nothing plays); the previews mount only while the row intersects the viewport. The last measured
 * height is kept as the off-screen placeholder, so mounting a row does not jump the scroll.
 */
function WallRowView({ row }: { row: WallRow }) {
  const label = wallRowLabel(row);
  const sectionRef = useRef<HTMLElement | null>(null);
  const contentRef = useRef<HTMLDivElement | null>(null);
  const [onScreen, setOnScreen] = useState(false);
  const [measured, setMeasured] = useState(0);
  const [available, setAvailable] = useState(0);

  useEffect(() => {
    const el = sectionRef.current;
    if (!el) return;
    if (typeof IntersectionObserver === "undefined") {
      setOnScreen(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        const entry = entries[entries.length - 1];
        if (entry) setOnScreen(entry.isIntersecting);
      },
      // One row of margin: the next row is mounted before it scrolls in.
      { rootMargin: "400px 0px" },
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const el = contentRef.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver((entries) => {
      const entry = entries[entries.length - 1];
      if (!entry) return;
      const width = Math.round(entry.contentRect.width);
      const height = Math.round(entry.contentRect.height);
      setAvailable((prev) => (prev === width ? prev : width));
      setMeasured((prev) => (prev === height ? prev : height));
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, [onScreen]);

  const columnWidth = wallColumnWidth(available, row.versions.length);

  return (
    <section
      ref={sectionRef}
      aria-label={label}
      data-wall-row={row.key}
      data-wall-phase={row.phase}
      style={{
        display: "flex",
        flexDirection: "column",
        gap: 6,
        padding: "10px 16px 18px",
        borderTop: "1px solid #1c2536",
      }}
    >
      <header style={{ display: "flex", alignItems: "baseline", gap: 10, flexWrap: "wrap" }}>
        <span style={{ color: "#e5e7eb", font: "600 14px system-ui" }}>{row.view.label}</span>
        {row.unitLabel && <span style={{ color: "#93a4bd", font: "13px system-ui" }}>{row.unitLabel}</span>}
        <span style={{ color: row.phase === "entry" ? "#f0b429" : "#5f7391", font: "13px system-ui" }}>
          {row.phase === "entry" ? "entrance" : "salvo"}
        </span>
      </header>
      {onScreen ? (
        <div
          ref={contentRef}
          data-wall-mounted={row.key}
          style={{ display: "flex", gap: PREVIEW_GAP, width: "100%", overflow: "hidden" }}
        >
          {row.versions.map((version) => (
            <VersionPreview key={version} row={row} version={version} columnWidth={columnWidth} />
          ))}
        </div>
      ) : (
        <div data-wall-placeholder={row.key} style={{ minHeight: measured || MIN_ROW_PX }} />
      )}
    </section>
  );
}

const PHASES: { id: "both" | WallPhase; label: string }[] = [
  { id: "both", label: "Both" },
  { id: "salvo", label: "Salvo" },
  { id: "entry", label: "Entrance" },
];

export function DevUnitWallPage() {
  const themeClass = usePageThemeClass();
  const rows = useMemo(() => wallRows(), []);
  const [phase, setPhase] = useState<"both" | WallPhase>("both");
  const [query, setQuery] = useState("");

  const shown = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return rows.filter(
      (row) =>
        (phase === "both" || row.phase === phase) &&
        (needle === "" || wallRowLabel(row).toLowerCase().includes(needle)),
    );
  }, [rows, phase, query]);

  return (
    <div className={themeClass} style={{ minHeight: "100vh", background: "#0b0f17" }}>
      <DevBackLink />
      <header style={{ padding: "24px 16px 12px", display: "flex", flexDirection: "column", gap: 10 }}>
        <h1 style={{ margin: 0, color: "#e5e7eb", font: "700 20px system-ui" }}>
          Every unit preview, playing by itself
        </h1>
        <p style={{ margin: 0, color: "#93a4bd", font: "13px system-ui" }}>
          Each row is the preview of <code>/dev/units</code>, mounted only while it is on screen and
          replayed on a loop. {rows.length} previews.
        </p>
        <div style={{ display: "flex", alignItems: "center", gap: 18, flexWrap: "wrap" }}>
          <fieldset style={{ border: 0, margin: 0, padding: 0, display: "flex", gap: 12 }}>
            <legend style={{ color: "#93a4bd", font: "12px system-ui", padding: 0 }}>Phase</legend>
            {PHASES.map((option) => (
              <label key={option.id} style={{ color: "#e5e7eb", font: "13px system-ui" }}>
                <input
                  type="radio"
                  name="wall-phase"
                  checked={phase === option.id}
                  onChange={() => setPhase(option.id)}
                />{" "}
                {option.label}
              </label>
            ))}
          </fieldset>
          <label style={{ color: "#e5e7eb", font: "13px system-ui", display: "flex", gap: 8 }}>
            Filter
            <input
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="label, unit, entrance"
              style={{ font: "13px system-ui", minWidth: 240 }}
            />
          </label>
          <span style={{ color: "#5f7391", font: "12px system-ui" }}>
            {shown.length} of {rows.length} rows
          </span>
        </div>
      </header>
      <main aria-label="Unit previews">
        {shown.length === 0 ? (
          <p style={{ padding: "16px", color: "#93a4bd", font: "13px system-ui" }}>
            No row matches the filter.
          </p>
        ) : (
          shown.map((row) => <WallRowView key={row.key} row={row} />)
        )}
      </main>
    </div>
  );
}
