/**
 * Starting technology chooser with a choice (Winnu, Argent, TE/PAX chooser factions):
 * full technology cards (`TechCard` — same as clicking a `Tech` chip in the game), so the
 * player sees what each technology does; clicking a card picks/unpicks it. Picking past the
 * amount drops the oldest choice. Shared by the faction summary (lobby) and the in-game
 * setup window (R45 §45.4).
 */
import { Stack, Text } from "@/ds";
import { TechCard } from "@/domains/cards/components/TechCard/TechCard";
import { getTechData } from "@/entities/lookup/tech";
import styles from "./FactionSummary.module.css";

export type StartingTechChoiceProps = {
  /** Technology ids the faction offers (`starting_tech_options`). */
  options: string[];
  /** How many technologies the player chooses in total. */
  amount: number;
  value: string[];
  onChange: (techs: string[]) => void;
  /** Already resolved (nothing left to choose): cards shown, clicking them is a no-op. */
  disabled?: boolean;
};

export function StartingTechChoice({
  options,
  amount,
  value,
  onChange,
  disabled = false,
}: StartingTechChoiceProps) {
  const toggle = (alias: string) => {
    if (disabled) return;
    if (value.includes(alias)) {
      onChange(value.filter((t) => t !== alias));
      return;
    }
    const next = [...value, alias];
    onChange(next.length > amount ? next.slice(next.length - amount) : next);
  };
  return (
    <Stack gap={6}>
      <Text size="xs" c={value.length === amount ? "dimmed" : "red"}>
        {disabled
          ? `Chosen ${value.length} of ${amount}.`
          : `Choose ${amount} — chosen ${value.length} of ${amount}. Click a card to pick it.`}
      </Text>
      <div className={styles.techOptions}>
        {options.map((alias) => {
          const chosen = value.includes(alias);
          const name = getTechData(alias)?.name ?? alias;
          return (
            <button
              key={alias}
              type="button"
              aria-pressed={chosen}
              aria-label={`${chosen ? "Unpick" : "Pick"} ${name}`}
              className={`${styles.techOption} ${chosen ? styles.techOptionChosen : ""}`}
              disabled={disabled}
              onClick={() => toggle(alias)}
            >
              <TechCard techId={alias} fluid />
              {chosen && (
                <span className={styles.techOptionMark} aria-hidden>
                  ✓
                </span>
              )}
            </button>
          );
        })}
      </div>
    </Stack>
  );
}
