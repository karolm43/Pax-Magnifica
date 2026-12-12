import { useEffect, useMemo, useRef, useState, type CSSProperties, type KeyboardEvent } from "react";
import type { Tile } from "@/entities/game/types";
import { getPlanetData } from "@/entities/lookup/planets";
import { systemDisplayName } from "@/entities/lookup/systems";
import { useAppStore, isMapPickSelected } from "@/state/appStore";
import { buildPickTargets, nextPickTarget, type Direction } from "../../pickTargets";

/** Marks the layer so "focus first target" buttons can find it without prop drilling. */
const LAYER_ATTR = "data-pick-targets";

const ARROWS: Record<string, Direction> = {
  ArrowLeft: "left",
  ArrowRight: "right",
  ArrowUp: "up",
  ArrowDown: "down",
};

/** Visually hidden but focusable: the map itself shows the glow, this layer is the keyboard path. */
const HIDDEN: CSSProperties = {
  position: "fixed",
  width: 1,
  height: 1,
  margin: -1,
  padding: 0,
  overflow: "hidden",
  clip: "rect(0 0 0 0)",
  whiteSpace: "nowrap",
  border: 0,
};

/** Moves keyboard focus to the first pick target; false when no pick is active. */
export function focusFirstPickTarget(): boolean {
  const button = document.querySelector<HTMLButtonElement>(`[${LAYER_ATTR}] button[tabindex="0"]`);
  if (!button) return false;
  button.focus();
  return true;
}

/**
 * Keyboard path for map picks (audit H6). Picks stay map-only, but while one is active this
 * layer exposes every target as a real `<button aria-label="Pick ...">`: one tab stop (roving
 * tabindex), arrow keys walk to the nearest target in that direction, Enter/Space picks, and a
 * polite live region reads the focused target and its position in the list. Mouse behaviour on
 * the tiles is untouched.
 */
export function PickTargetsLayer({ tiles }: { tiles: Tile[] }) {
  const pick = useAppStore((s) => s.mapPick);
  const [activeKey, setActiveKey] = useState<string | null>(null);
  const [announce, setAnnounce] = useState("");
  const buttons = useRef(new Map<string, HTMLButtonElement>());

  const targets = useMemo(
    () =>
      pick && !pick.still
        ? buildPickTargets(pick, tiles, {
            systemName: (tile) => systemDisplayName(tile.systemId, tile.position),
            planetName: (id) => getPlanetData(id)?.name ?? id,
          })
        : [],
    [pick, tiles],
  );

  // A single id or a list (multi-select): focus the first selected target, if any.
  const selectedKey =
    targets.find((t) => isMapPickSelected(pick?.selected, t.target))?.key ?? null;
  const tabKey =
    (activeKey && targets.some((t) => t.key === activeKey) ? activeKey : null) ??
    selectedKey ??
    targets[0]?.key ??
    null;

  // Glow the tile that holds the focused target (the tile element is owned by MapTile).
  useEffect(() => {
    const current = targets.find((t) => t.key === activeKey);
    const el = current ? document.getElementById(`tile-${current.position}`) : null;
    if (!el) return;
    el.setAttribute("data-kb-focus", "");
    el.scrollIntoView?.({ block: "center", inline: "center", behavior: "smooth" });
    return () => el.removeAttribute("data-kb-focus");
  }, [activeKey, targets]);

  // The pick ended (picked, or the window closed): nothing stays announced or focused.
  useEffect(() => {
    if (!pick) {
      setActiveKey(null);
      setAnnounce("");
    }
  }, [pick]);

  if (!pick || targets.length === 0) return null;

  const focusTarget = (key: string) => {
    setActiveKey(key);
    buttons.current.get(key)?.focus();
  };

  const onFocus = (key: string) => {
    setActiveKey(key);
    const index = targets.findIndex((t) => t.key === key);
    setAnnounce(
      `${targets[index].label}. Target ${index + 1} of ${targets.length}. Arrow keys move, Enter picks.`,
    );
  };

  const onKeyDown = (event: KeyboardEvent<HTMLButtonElement>, key: string) => {
    const direction = ARROWS[event.key];
    if (!direction) return;
    event.preventDefault();
    const next = nextPickTarget(targets, key, direction);
    if (next) focusTarget(next.key);
  };

  return (
    <div {...{ [LAYER_ATTR]: "" }} role="group" aria-label="Map pick targets" style={HIDDEN}>
      {targets.map((t) => (
        <button
          key={t.key}
          type="button"
          ref={(el) => {
            if (el) buttons.current.set(t.key, el);
            else buttons.current.delete(t.key);
          }}
          tabIndex={t.key === tabKey ? 0 : -1}
          aria-label={`Pick ${t.label}`}
          onFocus={() => onFocus(t.key)}
          onKeyDown={(event) => onKeyDown(event, t.key)}
          onClick={() => pick.onPick(t.target, t.kind)}
        />
      ))}
      <div role="status" aria-live="polite">
        {announce}
      </div>
    </div>
  );
}
