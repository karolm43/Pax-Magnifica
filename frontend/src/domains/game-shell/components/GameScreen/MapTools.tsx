import type { ReactNode } from "react";
import { IconLinkPlus } from "@tabler/icons-react";
import { HelpPopover } from "@/domains/tutorial/HelpPopover";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { useAppStore, useSettingsStore } from "@/state/appStore";
import { useGameData } from "@/state/useGameContext";
import { Tip } from "./Tip";
import styles from "./MapTools.module.css";

const SKIPS = ["green", "yellow", "red", "blue"];

/** Zoom and map lenses: one narrow rail in the free corner left of the board. */
export function MapTools({ onFit }: { onFit: () => void }) {
  const level = useAppStore((s) => s.zoomLevel);
  const zoomIn = useAppStore((s) => s.handleZoomIn);
  const zoomOut = useAppStore((s) => s.handleZoomOut);
  const zoomFull = useAppStore((s) => s.handleZoomFull);
  const fit = useAppStore((s) => s.zoomFitToScreen);
  const settings = useSettingsStore((s) => s.settings);
  const handlers = useSettingsStore((s) => s.handlers);
  const guns = !!useGameData()?.tilesWithPds?.size;
  const lens = (label: string, key: string, on: boolean, press: () => void, glyph: ReactNode) => (
    <button type="button" aria-pressed={on} aria-label={label} aria-keyshortcuts={key} onClick={press}>
      {glyph}<Tip>{label}<kbd>{key}</kbd></Tip>
    </button>
  );
  return (
    <div className={styles.tools} data-chrome data-hud-side="left" {...tutorialTarget(TUTORIAL_TARGETS.mapToolbar)}>
      <div role="group" aria-label="Board zoom">
        <button type="button" aria-label="Zoom in" onClick={zoomIn}>+<Tip>Zoom in</Tip></button>
        {/* The zoom now, and in one press back to full size. */}
        <button type="button" className={styles.fit} aria-label="Zoom to 100%" aria-pressed={!fit && level === 1} onClick={zoomFull}>
          {fit ? "100%" : `${Math.round(level * 100)}%`}<Tip>Full size (100%)</Tip>
        </button>
        <button type="button" className={styles.fit} aria-label="Fit the board" aria-pressed={fit} onClick={onFit}>
          Fit<Tip>Fit the board</Tip>
        </button>
        <button type="button" aria-label="Zoom out" onClick={zoomOut}>-<Tip>Zoom out</Tip></button>
      </div>
      <div role="toolbar" aria-label="Map lenses" {...tutorialTarget(TUTORIAL_TARGETS.mapLenses)}>
        {lens("Planet traits", "Y", settings.planetTypesMode, handlers.togglePlanetTypesMode, <img src={assetUrl("/planet_cards/pc_attribute_combo_CHI.webp")} alt="" />)}
        {lens("Tech skips", "T", settings.techSkipsMode, handlers.toggleTechSkipsMode,
          <span className={styles.skips}>{SKIPS.map((c) => <img key={c} src={`/${c}.png`} alt="" />)}</span>)}
        {lens("Attachments", "A", settings.attachmentsMode, handlers.toggleAttachmentsMode, <IconLinkPlus size={20} aria-hidden="true" />)}
        {guns && lens("Space Cannon range", "P", settings.showPDSLayer, handlers.togglePdsMode, <img src={assetUrl("/units/gry_pd.webp")} alt="" />)}
        {lens("Control overlays", "O", settings.overlaysEnabled, handlers.toggleOverlays,
          <svg viewBox="0 0 16 18" width="16" height="18" fill="currentColor" aria-hidden="true"><path d="M4 2H12L15 9 12 16H4L1 9Z" /></svg>)}
      </div>
      <HelpPopover help="mapLenses" position="right-start" className={styles.help} />
    </div>
  );
}
