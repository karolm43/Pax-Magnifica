import { ToggleChip } from "@/ds";

/**
 * Payment toggle (a chip, like every on/off choice in decision windows) "spend commodities as trade goods" (Xander Alexin Victori III, RULES.md 62.25):
 * one component for every payment window. Never preselected; hidden when the engine says there is
 * nothing to lend (`available` = 0). Xander is exhausted only if commodities are really spent.
 */
export function CommoditiesSwitch({
  available,
  checked,
  onChange,
  disabled,
}: {
  available: number;
  checked: boolean;
  onChange: (next: boolean) => void;
  disabled?: boolean;
}) {
  if (available <= 0) return null;
  return (
    <ToggleChip
      size="xs"
      checked={checked}
      onChange={(event) => onChange(event.currentTarget.checked)}
      disabled={disabled}
      label={`Xander Alexin Victori III: spend up to ${available} commodities as trade goods (after your trade goods)`}
    />
  );
}
