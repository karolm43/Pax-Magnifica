/**
 * "Voices" strip in the faction preview (T-0481; moved to `domains/setup/preview`
 * in T-0525): one play button per voice
 * category the faction actually has clips for (`battle`, `homedefense`,
 * `joke`, `special`, …), discovered from the audio manifest. Playback is
 * click-only through `sayVoice` (existing volume settings apply); the strip
 * renders nothing while the manifest loads or when the faction has no clips.
 */
import { useEffect, useState } from "react";
import { audioManifest } from "@/shared/audio/audioManifest";
import { hasVoice, loadVoices, sayVoice, voiceCategory } from "@/shared/audio/voices";
import styles from "./VoiceStrip.module.css";

/** Categories first, in the order a listener would look for them; the rest follow alphabetically. */
const CATEGORY_ORDER = ["special", "battle", "homedefense", "homeinvasion", "joke"];

/**
 * Button label: the category id as spaced words, capitalised — no invented
 * names for what a clip is. The manifest ids are joined lowercase words
 * (`homedefense`, `defenseoutnumbered`, `orbitaldrop`, SH-28), so known
 * compounds are split back into their words; an unknown id falls back to a
 * plain capitalisation.
 */
const CATEGORY_WORDS: Record<string, string> = {
  battle: "Battle",
  special: "Special",
  joke: "Joke",
  homedefense: "Home defense",
  homeinvasion: "Home invasion",
  defenseoutnumbered: "Defense outnumbered",
  offensesuperior: "Offense superior",
  orbitaldrop: "Orbital drop",
};

/** Greedy split on the words the voice bank uses, for ids not listed above. */
const SEGMENT_WORDS = [
  "outnumbered",
  "superior",
  "invasion",
  "defense",
  "offense",
  "orbital",
  "special",
  "battle",
  "home",
  "drop",
  "joke",
];

function categoryLabel(category: string): string {
  const known = CATEGORY_WORDS[category];
  if (known) return known;
  const words: string[] = [];
  let rest = category;
  while (rest.length > 0) {
    const word = SEGMENT_WORDS.find((candidate) => rest.startsWith(candidate));
    if (!word) break;
    words.push(word);
    rest = rest.slice(word.length);
  }
  const label = words.length > 0 && rest.length === 0 ? words.join(" ") : category;
  return label.charAt(0).toUpperCase() + label.slice(1);
}

function orderedCategories(categories: string[]): string[] {
  const known = CATEGORY_ORDER.filter((c) => categories.includes(c));
  const rest = categories.filter((c) => !CATEGORY_ORDER.includes(c)).sort();
  return [...known, ...rest];
}

export function VoiceStrip({ factionId }: { factionId: string }) {
  const [categories, setCategories] = useState<string[] | null>(null);

  useEffect(() => {
    let alive = true;
    // Load the bank so `sayVoice` can play, then read the same manifest to
    // enumerate this faction's categories (the bank itself is not exported).
    void Promise.resolve(loadVoices())
      .then(() => audioManifest())
      .then((manifest) => {
        if (!alive) return;
        const files = manifest.voices[factionId] ?? [];
        const found = [...new Set(files.map((file) => voiceCategory(file)))].filter((category) =>
          hasVoice(factionId, category),
        );
        setCategories(orderedCategories(found));
      })
      .catch(() => {
        if (alive) setCategories([]);
      });
    return () => {
      alive = false;
    };
  }, [factionId]);

  if (!categories || categories.length === 0) return null;

  return (
    <section aria-label="Voices" className={styles.strip}>
      <h2 className={styles.heading}>Voices</h2>
      <div className={styles.buttons}>
        {categories.map((category) => (
          <button
            key={category}
            type="button"
            className={styles.playButton}
            aria-label={`Play ${categoryLabel(category)} voice clip`}
            onClick={() => sayVoice(factionId, category)}
          >
            ▶ {categoryLabel(category)}
          </button>
        ))}
      </div>
    </section>
  );
}
