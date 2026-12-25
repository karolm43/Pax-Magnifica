import { SegmentedControl, buttonClass } from "@/ds";
import type { PromiseTermsData } from "@/entities/data/types";
import { Stepper } from "@/shared/ui/Stepper/Stepper";
import { MAX_PROMISE_TEXT } from "./promiseText";
import styles from "./PromiseCard.module.css";

/** Ready-made texts (docs/plans/promises-and-deals.md 1.3); the player can edit them. */
const READY_TEXTS: [label: string, text: string][] = [
  ["Commodity refresh", "I will let you refresh your commodities the next time I play Trade."],
  ["A vote", "I will vote the way you ask on the next agenda."],
  ["No attack", "I will not attack you this round."],
  ["Commodities", "I will hand over my commodities to you this round."],
];

/** What one promise says: the text and the debt. Used by the promise form and by a proposal. */
export function PromiseFields({
  label = "Promise",
  value,
  onChange,
  disabled,
}: {
  label?: string;
  value: PromiseTermsData;
  onChange: (value: PromiseTermsData) => void;
  disabled?: boolean;
}) {
  return (
    <div className={styles.fields} role="group" aria-label={label}>
      <div className={styles.ready} role="group" aria-label="Ready-made texts">
        {READY_TEXTS.map(([name, text]) => (
          <button key={name} type="button" className={buttonClass("default", "xs")} disabled={disabled}
            onClick={() => onChange({ ...value, text })}>
            {name}
          </button>
        ))}
      </div>
      <textarea
        className={styles.textarea}
        aria-label={`${label} text`}
        placeholder="In your own words"
        rows={2}
        maxLength={MAX_PROMISE_TEXT}
        value={value.text}
        disabled={disabled}
        onChange={(event) => onChange({ ...value, text: event.target.value })}
      />
      <Stepper label="Owed trade goods" value={value.tg} max={20} showMax={false} disabled={disabled}
        onChange={(tg) => onChange({ ...value, tg })} />
      <Stepper label="Owed commodities" value={value.commodities} max={20} showMax={false} disabled={disabled}
        onChange={(commodities) => onChange({ ...value, commodities })} />
    </div>
  );
}

/** Public (default) or private, with one line on what the others see. */
export function PrivacyChoice({
  value,
  onChange,
  disabled,
}: {
  value: boolean;
  onChange: (isPrivate: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <div className={styles.fields}>
      <SegmentedControl
        aria-label="Who can read it"
        data={[{ value: "public", label: "Public" }, { value: "private", label: "Private" }]}
        value={value ? "private" : "public"}
        disabled={disabled}
        onChange={(next) => onChange(next === "private")}
      />
      <p className={styles.note}>
        {value ? "The others see only that you two have a private deal." : "Everyone at the table can read it."}
      </p>
    </div>
  );
}
