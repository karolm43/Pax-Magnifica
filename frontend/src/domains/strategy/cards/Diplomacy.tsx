import { useState } from "react";
import { IconArrowLeft, IconCheck, IconTarget } from "@tabler/icons-react";
import { useMapPick } from "../mapPick";
import { Button } from "@/ds";
import { getPlanetData } from "@/entities/lookup/planets";
import { ConfirmButton, Hint, PromptShell, Section } from "../PromptParts";
import styles from "../StrategyPrompt.module.css";
import { num, strList } from "../strategyPrompt";
import type { PrimaryViewProps, SecondaryViewProps } from "./types";

/*
 * Diplomacy (RULES.md 30.8): primary - pick a system (not Mecatol) with your own planet,
 * others place a token there, then ready up to the limit of planets; secondary - ready up
 * to the limit. The planets to ready are picked BY CLICKING THE MAP (T-0442), not from a
 * card list.
 */

/**
 * Pick up to `limit` exhausted planets to ready: clicking a planet on the map selects /
 * deselects it, chosen planets show as small chips (a chip click also deselects). The
 * limit is enforced here; legality (ownership, exhaustion) is still validated by the
 * backend.
 */
function ReadyPlanets({
  planets,
  limit,
  chosen,
  onToggle,
  busy,
  hue,
}: {
  planets: string[];
  limit: number;
  chosen: string[];
  onToggle: (id: string) => void;
  busy: boolean;
  hue: string;
}) {
  useMapPick("planet", planets, onToggle, { hue, selected: chosen, enabled: !busy });
  if (planets.length === 0) {
    return <span className={styles.empty}>You have no exhausted planets.</span>;
  }
  return (
    <Section title={`Ready ${chosen.length} of ${limit}`}>
      {chosen.length === 0 ? (
        <Hint>
          <IconTarget size={14} aria-hidden="true" /> <b>Click a highlighted planet</b> on the
          map to ready it.
        </Hint>
      ) : (
        <div className={styles.chips} role="group" aria-label="Chosen planets">
          {chosen.map((id) => (
            <button
              key={id}
              type="button"
              className={styles.chip}
              data-on
              aria-pressed
              disabled={busy}
              onClick={() => onToggle(id)}
            >
              {getPlanetData(id)?.name ?? id}
            </button>
          ))}
        </div>
      )}
    </Section>
  );
}

/** Pick up to `limit` planets: a second click deselects, a click beyond the limit adds nothing. */
function useToggle(limit: number): [string[], (id: string) => void] {
  const [chosen, setChosen] = useState<string[]>([]);
  return [
    chosen,
    (id) =>
      setChosen((cur) =>
        cur.includes(id)
          ? cur.filter((x) => x !== id)
          : cur.length < limit
            ? [...cur, id]
            : cur,
      ),
  ];
}

export function DiplomacyPrimary({ prompt, shell, busy, submit }: PrimaryViewProps) {
  const limit = num(prompt.options.limit);
  const [planets, toggle] = useToggle(limit);

  if (prompt.step === "ready_planets") {
    return (
      <PromptShell
        hue={shell.hue}
        initiative={shell.initiative}
        title={shell.title}
        badge="Primary"
        subtitle={`Ready up to ${limit} planets`}
        footer={
          <ConfirmButton
            disabled={busy}
            icon={<IconCheck size={16} />}
            onClick={() => submit({ planets })}
          >
            {planets.length === 0 ? "Ready nothing" : `Ready ${planets.length} of ${limit}`}
          </ConfirmButton>
        }
      >
        <Hint>
          Command tokens are placed. Now <b>ready up to {limit}</b> of your exhausted planets
          by clicking them on the map.
        </Hint>
        <ReadyPlanets
          planets={strList(prompt.options.exhausted)}
          limit={limit}
          chosen={planets}
          onToggle={toggle}
          busy={busy}
          hue={shell.hue}
        />
      </PromptShell>
    );
  }

  return <ChooseSystem prompt={prompt} shell={shell} busy={busy} submit={submit} />;
}

/** Krok wyboru systemu: legalne systemy świecą na mapie, klik wybiera (dok u góry ekranu). */
function ChooseSystem({
  prompt,
  shell,
  busy,
  submit,
}: Pick<PrimaryViewProps, "prompt" | "shell" | "busy" | "submit">) {
  const [system, setSystem] = useState<string | null>(null);
  const systems = (prompt.options.systems ?? {}) as Record<string, string[]>;
  const positions = Object.keys(systems);
  // Ponowny klik w wybrany system odznacza go.
  useMapPick("system", positions, (p) => setSystem((cur) => (cur === p ? null : p)), {
    hue: shell.hue,
    selected: system,
    enabled: !busy,
  });
  const names = system
    ? systems[system].map((id) => getPlanetData(id)?.name ?? id).join(" · ")
    : null;
  return (
    <PromptShell
      hue={shell.hue}
      initiative={shell.initiative}
      title={shell.title}
      badge="Primary"
      subtitle="Choose a system on the map"
      footer={
        <ConfirmButton
          disabled={busy || (positions.length > 0 && system == null)}
          icon={<IconCheck size={16} />}
          onClick={() => submit({ system })}
        >
          {positions.length === 0
            ? "Continue (no valid system)"
            : names
              ? `Place command tokens in ${names}`
              : "Click a highlighted system"}
        </ConfirmButton>
      }
    >
      {positions.length === 0 ? (
        <Hint>
          You control no planet outside Mecatol Rex - nobody places a command token.
        </Hint>
      ) : (
        <Hint>
          <IconTarget size={14} aria-hidden="true" /> <b>Click a highlighted system</b> on the
          map (not Mecatol Rex, with a planet you control). Every other player places a command
          token there from their reinforcements, so they cannot activate it.
        </Hint>
      )}
    </PromptShell>
  );
}

export function DiplomacySecondary({ prompt, shell, busy, submit, back }: SecondaryViewProps) {
  const limit = num(prompt.options.limit);
  const [planets, toggle] = useToggle(limit);
  return (
    <PromptShell
      hue={shell.hue}
      initiative={shell.initiative}
      title={shell.title}
      badge="Secondary"
      subtitle={`Ready up to ${limit} planets`}
      footer={
        <>
          <Button variant="default" disabled={busy} leftSection={<IconArrowLeft size={16} />} onClick={back}>
            Back
          </Button>
          <ConfirmButton
            disabled={busy}
            icon={<IconCheck size={16} />}
            onClick={() => submit({ planets })}
          >
            {planets.length === 0
              ? "Follow (ready nothing)"
              : `Ready ${planets.length} of ${limit} and follow`}
          </ConfirmButton>
        </>
      }
    >
      <Hint>
        Spend <b>1 token from your strategy pool</b> to ready up to {limit} of your exhausted
        planets by clicking them on the map.
      </Hint>
      <ReadyPlanets
        planets={strList(prompt.options.exhausted)}
        limit={limit}
        chosen={planets}
        onToggle={toggle}
        busy={busy}
        hue={shell.hue}
      />
    </PromptShell>
  );
}
