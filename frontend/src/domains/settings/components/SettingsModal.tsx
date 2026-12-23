import { useId, useState, useEffect, type ReactNode } from "react";
import { Button, MoreBelowAnchor, NumberInput, Range, Switch, SegmentedControl, Tabs } from "@/ds";
import frame from "@/ds/MenuModal.module.css";
import { useSettingsStore } from "@/state/appStore";
import { AppModal } from "@/shared/ui/AppModal";
import type { ControlTokenDisplayMode } from "@/entities/game/controlTokenDisplay";
import { CurrentGameClockControls } from "@/domains/clock/CurrentGameClockControls";
import { useTutorialStore } from "@/domains/tutorial/tutorialStore";
import {
  CurrentGameQuickJitter,
  CurrentGameQuickWindows,
  CurrentGameReactionWindow,
  CurrentGameStrategyReactionWindow,
} from "./CurrentGameReactionWindow";
import { AudioSettingsPanel } from "@/shared/audio/AudioSettingsPanel";
import { FACTION_FX_LEVELS, type FactionFxLevel } from "@/shared/motion/factionFx";
import { UI_SCALE_SLIDER_MAX, UI_SCALE_SLIDER_MIN, UI_SCALE_SLIDER_STEP, uiScaleFor, useWindowSize } from "@/state/uiScale";
import { resetAllWindowPositions } from "@/shared/layout/windowSlots";
import styles from "./SettingsModal.module.css";

/*
 * Ustawienia w pięciu zakładkach:
 *   - Game: to, co idzie do backendu przy tworzeniu NOWEJ partii (zegar, okna reakcji)
 *     + wiersze „Current game” dla trwającej partii (host);
 *   - Display: mapa i karty graczy (tylko ten komputer);
 *   - Sound: głośność;
 *   - Testing: przyspieszenia i gesty God-Mode omijające reguły.
 */

const percent = (value: number) => `${Math.round(value * 100)}%`;

type PlayerAreaToggleKey =
  | "showPlayerAreaCommandTokens"
  | "showPlayerAreaArmyStrength"
  | "showPlayerAreaUnitUpgrades"
  | "showPlayerAreaTotalSpend"
  | "showPlayerAreaReinforcements"
  | "showPlayerAreaFactionAbilities"
  | "showPlayerAreaNeighborship";

const PLAYER_AREA_TOGGLES: { key: PlayerAreaToggleKey; label: string; description: string }[] = [
  {
    key: "showPlayerAreaCommandTokens",
    label: "Command tokens",
    description: "Tactic, fleet and strategy pool counts.",
  },
  {
    key: "showPlayerAreaArmyStrength",
    label: "Army strength",
    description: "Space and ground strength summary with the player's rank at the table.",
  },
  {
    key: "showPlayerAreaUnitUpgrades",
    label: "Unit upgrades",
    description: "Mark units the player has already upgraded (II versions).",
  },
  {
    key: "showPlayerAreaTotalSpend",
    label: "Total resources and influence",
    description: "Add a column with the plain sum of all planets. The optimal split is always shown.",
  },
  {
    key: "showPlayerAreaReinforcements",
    label: "Faction tokens in reinforcements",
    description: "Sleeper, wormhole, breach and galvanize tokens the player can still place.",
  },
  {
    key: "showPlayerAreaFactionAbilities",
    label: "Faction abilities",
    description: "Faction abilities, faction technologies not yet researched and faction promissory notes.",
  },
  {
    key: "showPlayerAreaNeighborship",
    label: "Neighbours",
    description: "Icons of the factions this player is adjacent to (only neighbours can trade).",
  },
];

/** Liczba całkowita z pola liczbowego w zakresie; puste/niepoprawne → `fallback`. */
function clampInt(value: number | string, min: number, max: number, fallback: number) {
  const n = typeof value === "number" ? value : Number.parseInt(value, 10);
  if (!Number.isFinite(n)) return fallback;
  return Math.min(max, Math.max(min, Math.round(n)));
}

type SettingsModalProps = {
  opened: boolean;
  onClose: () => void;
  /** Bieżąca gra (w grze) — odblokowuje sterowanie zegarem trwającej partii. */
  gameId?: string;
};

function SettingGroup({ label, children }: { label: string; children: ReactNode }) {
  return (
    <section className={styles.group}>
      <span className={styles.groupLabel}>{label}</span>
      {children}
    </section>
  );
}

/** Label and description on the left, the control on the right. */
function SettingRow({
  label,
  description,
  htmlFor,
  children,
}: {
  label: string;
  description?: ReactNode;
  htmlFor?: string;
  children: ReactNode;
}) {
  return (
    <div className={styles.row}>
      <label className={styles.label} htmlFor={htmlFor}>
        {label}
      </label>
      {description && <span className={styles.description}>{description}</span>}
      <span className={styles.control}>{children}</span>
    </div>
  );
}

function SwitchRow({
  label,
  description,
  checked,
  onToggle,
}: {
  label: string;
  description: string;
  checked: boolean;
  onToggle: (checked: boolean) => void;
}) {
  const id = useId();
  return (
    <SettingRow label={label} description={description} htmlFor={id}>
      <Switch
        id={id}
        checked={checked}
        onChange={(event) => onToggle(event.currentTarget.checked)}
        size="sm"
        aria-label={label}
      />
    </SettingRow>
  );
}

export function SettingsModal({ opened, onClose, gameId }: SettingsModalProps) {
  const settings = useSettingsStore((state) => state.settings);
  const handlers = useSettingsStore((state) => state.handlers);
  const tipsDisabled = useTutorialStore((state) => state.tipsDisabled);
  const setTipsEnabled = useTutorialStore((state) => state.setTipsEnabled);
  const uiScaleId = useId();
  // What this window gives (it follows a resize); the stored choice may be higher.
  const uiScale = uiScaleFor(settings.uiScale, useWindowSize());
  // T-0739: a short polite confirmation after the reset button (cleared by its own timer).
  const [windowsReset, setWindowsReset] = useState(false);
  useEffect(() => {
    if (!windowsReset) return;
    const timer = window.setTimeout(() => setWindowsReset(false), 2500);
    return () => window.clearTimeout(timer);
  }, [windowsReset]);

  return (
    <AppModal opened={opened} onClose={onClose} title="Settings" size={700} padding={0}
      classNames={{ content: styles.window, header: frame.header, body: frame.body }}>
      <Tabs defaultValue="game" className={styles.tabs}>
        <Tabs.List className={styles.tabList}>
          <Tabs.Tab value="game" className={styles.tab}>
            Game
          </Tabs.Tab>
          <Tabs.Tab value="display" className={styles.tab}>
            Display
          </Tabs.Tab>
          <Tabs.Tab value="sound" className={styles.tab}>
            Sound
          </Tabs.Tab>
          <Tabs.Tab value="testing" className={styles.tab}>
            Testing
          </Tabs.Tab>
        </Tabs.List>

        <Tabs.Panel value="game" className={styles.panel}>
          <p className={styles.intro}>
            Applies to new games. A game in progress keeps its original setup, except for the
            Current game options below (host only).
          </p>

          <SettingGroup label="Chess clock">
            <SwitchRow
              label="Player clocks"
              description="Each player gets a time bank. Only the player who has to decide right now (their turn, a vote, a reaction) spends it."
              checked={settings.chessClockEnabled}
              onToggle={(checked) =>
                handlers.updateSettings({ chessClockEnabled: checked })
              }
            />
            <SettingRow
              label="Time per player (minutes)"
              description="Time bank for the whole game."
            >
              <NumberInput
                aria-label="Time per player in minutes"
                w={120}
                min={1}
                max={1440}
                disabled={!settings.chessClockEnabled}
                value={settings.chessClockMinutes}
                onChange={(value) =>
                  handlers.updateSettings({
                    chessClockMinutes: clampInt(value, 1, 1440, 120),
                  })
                }
              />
            </SettingRow>
            <SettingRow
              label="Bonus per turn (seconds)"
              description="Added to the bank whenever the player ends a turn, like a chess increment. 0 = no bonus."
            >
              <NumberInput
                aria-label="Bonus per turn in seconds"
                w={120}
                min={0}
                max={3600}
                step={5}
                disabled={!settings.chessClockEnabled}
                value={settings.chessClockIncrementSeconds}
                onChange={(value) =>
                  handlers.updateSettings({
                    chessClockIncrementSeconds: clampInt(value, 0, 3600, 0),
                  })
                }
              />
            </SettingRow>
            {gameId && (
              <SettingRow
                label="Current game"
                description="Start or restart the clock in this game with the values above. Every player gets a full bank from now."
              >
                <CurrentGameClockControls
                  gameId={gameId}
                  minutes={settings.chessClockMinutes}
                  incrementSeconds={settings.chessClockIncrementSeconds}
                />
              </SettingRow>
            )}
          </SettingGroup>

          <SettingGroup label="Reaction windows">
            <SettingRow
              label="Window length (seconds)"
              description="How long players have to react (Sabotage, agenda riders, Salvage). Every window runs the full timer so waiting never reveals who holds a card. Players with no legal card pass automatically."
            >
              <NumberInput
                aria-label="Reaction window length in seconds"
                w={120}
                min={2}
                max={60}
                value={settings.reactionWindowSeconds}
                onChange={(value) =>
                  handlers.updateSettings({
                    reactionWindowSeconds: clampInt(value, 2, 60, 10),
                  })
                }
              />
            </SettingRow>
            {gameId && (
              <SettingRow
                label="Current game"
                description="Use this length in this game, starting with the next reaction window."
              >
                <CurrentGameReactionWindow
                  gameId={gameId}
                  seconds={settings.reactionWindowSeconds}
                />
              </SettingRow>
            )}
            {gameId && (
              <SettingRow
                label="Strategy-card pause (seconds)"
                description="A shorter, separate pause after a player announces a strategy card, so Coup d'Etat can still be played. Other reaction windows keep the length above."
              >
                <CurrentGameStrategyReactionWindow gameId={gameId} />
              </SettingRow>
            )}
            {gameId && (
              <SettingRow
                label="Quick windows"
                description="Close a window as soon as everyone passes. With a bluff range set, the window closes after a random delay so an early end does not reveal an empty hand. On by default for new games."
              >
                <CurrentGameQuickWindows gameId={gameId} />
              </SettingRow>
            )}
            {gameId && (
              <SettingRow
                label="Bluff range"
                description="When Quick windows are on, each automatic pass triggers at a random delay between 25% and 100% of this value, so the window never closes instantly."
              >
                <CurrentGameQuickJitter gameId={gameId} />
              </SettingRow>
            )}
          </SettingGroup>
          <MoreBelowAnchor className={frame.cue} />
        </Tabs.Panel>

        <Tabs.Panel value="display" className={styles.panel}>
          <SettingGroup label="Interface">
            <SettingRow
              label="UI scale"
              description="Adjust the automatic scale for this window. Saved in this browser only."
              htmlFor={uiScaleId}
            >
              <span className={styles.scale}>
                <Range
                  id={uiScaleId}
                  min={UI_SCALE_SLIDER_MIN}
                  max={uiScale.max}
                  step={UI_SCALE_SLIDER_STEP}
                  value={uiScale.slider}
                  aria-label="UI scale"
                  aria-valuetext={percent(uiScale.slider)}
                  onChange={(event) =>
                    handlers.updateSettings({ uiScale: Number(event.currentTarget.value) })
                  }
                />
                <span className={styles.multiplier}>
                  {percent(uiScale.slider)}
                </span>
                <Button
                  size="xs"
                  disabled={settings.uiScale === 1}
                  onClick={() => handlers.updateSettings({ uiScale: 1 })}
                >
                  Reset
                </Button>
                <span className={styles.scaleSummary} aria-live="polite">
                  Auto {percent(uiScale.auto)} · Effective {percent(uiScale.effective)}
                </span>
                {uiScale.max < UI_SCALE_SLIDER_MAX && (
                  <span className={styles.scaleSummary}>
                    {settings.uiScale > uiScale.max
                      ? `This window fits ${percent(uiScale.max)}; ${percent(settings.uiScale)} is kept.`
                      : `This window fits at most ${percent(uiScale.max)}.`}
                  </span>
                )}
              </span>
            </SettingRow>
            <SettingRow
              label="Window positions"
              description="Put every window back in its default place. Saved in this browser only."
            >
              <span className={styles.windowReset}>
                <Button
                  size="xs"
                  onClick={() => {
                    resetAllWindowPositions();
                    setWindowsReset(true);
                  }}
                >
                  Reset window positions
                </Button>
                <span className={styles.windowResetNotice} aria-live="polite">
                  {windowsReset ? "Windows reset" : ""}
                </span>
              </span>
            </SettingRow>
          </SettingGroup>

          <SettingGroup label="Map">
            <SwitchRow
              label="Controller colours"
              description="Tint each system in the colour of the player who controls it."
              checked={settings.overlaysEnabled}
              onToggle={() => handlers.toggleOverlays()}
            />
            <SettingRow
              label="Control tokens"
              description="When to draw control tokens on planets. Ambiguous = the planet is empty or holds ground forces of more than one player."
            >
              <SegmentedControl
                aria-label="Control tokens"
                value={settings.controlTokenDisplayMode}
                onChange={(value) =>
                  handlers.updateSettings({
                    controlTokenDisplayMode: value as ControlTokenDisplayMode,
                  })
                }
                data={[
                  { label: "Always", value: "always" },
                  { label: "If ambiguous", value: "ambiguous" },
                  { label: "If empty", value: "empty" },
                ]}
              />
            </SettingRow>
            <SwitchRow
              label="Dim exhausted planets"
              description="Exhausted planets are greyed out on the map."
              checked={settings.showExhaustedPlanets}
              onToggle={() => handlers.toggleShowExhaustedPlanets()}
            />
            <SwitchRow
              label="Seat on my side"
              description="Turn the board in 60° steps so your own seat sits at the screen edge chosen below, like sitting at a real table. Tiles, planet names and units stay upright. Only your browser is affected."
              checked={settings.rotateBoardToSeat}
              onToggle={(checked) =>
                handlers.updateSettings({ rotateBoardToSeat: checked })
              }
            />
            <SettingRow
              label="Seat side"
              description="Which screen edge your seat lands on while the board is turned."
            >
              <SegmentedControl
                aria-label="Seat side"
                disabled={!settings.rotateBoardToSeat}
                value={settings.seatRotationSide}
                onChange={(value) =>
                  handlers.updateSettings({
                    seatRotationSide: value === "bottom" ? "bottom" : "top",
                  })
                }
                data={[
                  { label: "Top", value: "top" },
                  { label: "Bottom", value: "bottom" },
                ]}
              />
            </SettingRow>
            <SwitchRow
              label="Colour-blind friendly colours"
              description="Swap player colours for an easy-to-tell set (blue, green, purple, yellow, red, pink, black, light grey) in seat order. Players beyond eight keep their own colours."
              checked={settings.accessibleColors}
              onToggle={() => handlers.toggleAccessibleColors()}
            />
          </SettingGroup>

          <SettingGroup label="Network game">
            <SwitchRow
              label="Show other players' hands"
              description="See where the others point on the map and which ships or command token they hold."
              checked={settings.showPlayerHands}
              onToggle={(checked) => handlers.updateSettings({ showPlayerHands: checked })}
            />
            <SwitchRow
              label="Show my hand to other players"
              description="Send your pointer over the map and the pieces you hold. Cards are never shown."
              checked={settings.showMyHand}
              onToggle={(checked) => handlers.updateSettings({ showMyHand: checked })}
            />
          </SettingGroup>

          <SettingGroup label="Animations">
            <SettingRow
              label="Faction animations"
              description="Board and combat effects of faction abilities, units and relics. Short plays the bigger ones as quick marks without dimming the board. Hero scenes always play in full."
            >
              <SegmentedControl
                aria-label="Faction animations"
                value={settings.factionFx}
                onChange={(value) =>
                  handlers.updateSettings({
                    factionFx: FACTION_FX_LEVELS.includes(value as FactionFxLevel)
                      ? (value as FactionFxLevel)
                      : "full",
                  })
                }
                data={[
                  { label: "Full", value: "full" },
                  { label: "Short", value: "short" },
                  { label: "Off", value: "off" },
                ]}
              />
            </SettingRow>
          </SettingGroup>

          <SettingGroup label="Player cards">
            {PLAYER_AREA_TOGGLES.map(({ key, label, description }) => (
              <SwitchRow
                key={key}
                label={label}
                description={description}
                checked={settings[key]}
                onToggle={(checked) => handlers.updateSettings({ [key]: checked })}
              />
            ))}
          </SettingGroup>

          <SettingGroup label="Tutorial">
            <SwitchRow
              label="Tutorial tips"
              description="The first-visit screen tour and the live 'First time' guides. Off is the same as Skip all; switch it back on here. Only this browser is affected."
              checked={!tipsDisabled}
              onToggle={setTipsEnabled}
            />
          </SettingGroup>
          <MoreBelowAnchor className={frame.cue} />
        </Tabs.Panel>

        <Tabs.Panel value="sound" className={styles.panel}>
          <SettingGroup label="Volume">
            <AudioSettingsPanel />
          </SettingGroup>
          <MoreBelowAnchor className={frame.cue} />
        </Tabs.Panel>

        <Tabs.Panel value="testing" className={styles.panel}>
          <p className={styles.intro}>
            For testing and fixing a game. God Mode options bypass the rules, so keep them off
            during normal play.
          </p>
          <SettingGroup label="Speed">
            <SwitchRow
              label="Fast mode"
              description="Skip the opening intro, the phase transition sweep and key-moment cinematics. Rules are unaffected."
              checked={settings.adminFastMode}
              onToggle={(checked) =>
                handlers.updateSettings({ adminFastMode: checked })
              }
            />
          </SettingGroup>
          <SettingGroup label="God Mode">
            <SwitchRow
              label="Free unit dragging"
              description="Drag units anywhere on the map. When off, units can only be dragged into the active system as a checked tactical move."
              checked={settings.freeUnitDrag}
              onToggle={(checked) =>
                handlers.updateSettings({ freeUnitDrag: checked })
              }
            />
            <SwitchRow
              label="Look inside decks"
              description="Clicking a face-down deck (action cards, agendas, exploration, objectives, relics) shows the cards in it. When off, a deck only shows how many cards are left; discard piles are always open."
              checked={settings.browseDecks}
              onToggle={(checked) =>
                handlers.updateSettings({ browseDecks: checked })
              }
            />
            <SwitchRow
              label="Skip buttons"
              description="Adds Skip phase to the turn panel (moves on, ignoring passes, open windows and strategy card picks) and Skip setup (random secret objectives) to the setup screen."
              checked={settings.skipPhases}
              onToggle={(checked) =>
                handlers.updateSettings({ skipPhases: checked })
              }
            />
          </SettingGroup>
          <MoreBelowAnchor className={frame.cue} />
        </Tabs.Panel>
      </Tabs>
    </AppModal>
  );
}
