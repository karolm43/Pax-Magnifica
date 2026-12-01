import { useState } from "react";
import {
  TechnologyOverlay,
  type ResearchPayload,
} from "@/domains/technology/TechnologyOverlay";
import {
  afterFirstResearch,
  toResearchOptions,
  type ResearchOptions,
} from "@/domains/technology/techModel";
import { resolvePrimaryRgb } from "@/entities/lookup/colors";
import { playerName } from "../PlayerChip";
import type { PromptPlayer } from "../strategyPrompt";
import type { PrimaryViewProps, SecondaryViewProps } from "./types";

/*
 * Technology (RULES.md 49.2): primary - 1 technologia za darmo, potem opcjonalnie druga za
 * 6 zasobów; secondary - 1 technologia za żeton ze strategy pool i 4 zasoby (Brilliant Jol-Nar:
 * secondary jak primary). Cały wybór
 * odbywa się w pełnoekranowym oknie drzewa technologii (TechnologyOverlay).
 *
 * Both researches of the primary (and of Brilliant) are picked in ONE window: the first pick is
 * kept locally, the same window switches to the paid second research, and both go in one
 * request (`second` in the payload).
 */

function rgbOf(player: PromptPlayer | undefined): string {
  const rgb = player?.color ? resolvePrimaryRgb(player.color) : undefined;
  return rgb ? `${rgb.red} ${rgb.green} ${rgb.blue}` : "110 168 255";
}

/** One window, two researches: free first, then optionally a second for `second.cost`. */
function TwoResearchOverlay({
  options,
  label,
  player,
  busy,
  onBack,
  firstDeclineLabel,
  onFirstDecline,
  submit,
}: {
  options: ResearchOptions;
  label: string;
  player: PromptPlayer | undefined;
  busy: boolean;
  onBack?: () => void;
  firstDeclineLabel?: string;
  onFirstDecline?: () => void;
  submit: (payload: Record<string, unknown>) => void;
}) {
  const [first, setFirst] = useState<ResearchPayload | null>(null);
  const second = options.second;
  const common = {
    title: "Technology",
    playerRgb: rgbOf(player),
    playerName: player ? playerName(player) : "",
    faction: player?.faction,
    busy,
  };
  if (first == null || second == null) {
    return (
      <TechnologyOverlay
        {...common}
        stage="first"
        options={options}
        subtitle={`${label} · research 1 technology for free${
          second ? `, then a second for ${second.cost} resources (optional)` : ""
        }`}
        onBack={onBack}
        declineLabel={firstDeclineLabel}
        onDecline={onFirstDecline}
        onResearch={(payload) => (second ? setFirst(payload) : submit(payload))}
      />
    );
  }
  return (
    <TechnologyOverlay
      {...common}
      stage="second"
      options={afterFirstResearch(second, first.tech, first)}
      subtitle={`${label} · research a second technology for ${second.cost} resources (optional)`}
      onBack={() => setFirst(null)}
      declineLabel="Finish without a second"
      onDecline={() => submit({ ...first, second: { tech: null } })}
      onResearch={(payload) => submit({ ...first, second: payload })}
    />
  );
}

export function TechnologyPrimary({ prompt, owner, busy, submit }: PrimaryViewProps) {
  const options = toResearchOptions(prompt.options);
  if (prompt.step === "research_paid") {
    // Older flow (bots, or the first research declined): the paid step on its own.
    return (
      <TechnologyOverlay
        options={options}
        title="Technology"
        subtitle="Primary · research a second technology for 6 resources (optional)"
        playerRgb={rgbOf(owner)}
        playerName={owner ? playerName(owner) : ""}
        faction={owner?.faction}
        busy={busy}
        declineLabel="Finish without a second"
        onDecline={() => submit({ tech: null })}
        onResearch={(payload) => submit(payload)}
      />
    );
  }
  return (
    <TwoResearchOverlay
      options={options}
      label="Primary"
      player={owner}
      busy={busy}
      firstDeclineLabel="Don't research"
      onFirstDecline={() => submit({ tech: null, second: { tech: null } })}
      submit={submit}
    />
  );
}

export function TechnologySecondary({ prompt, responder, busy, submit, back }: SecondaryViewProps) {
  const options = toResearchOptions(prompt.options);
  if (options.asPrimary && options.second) {
    // Brilliant (RULES.md 62.3): primary zamiast secondary - darmowa technologia, potem
    // opcjonalnie druga za 6 zasobów; całość idzie jednym zgłoszeniem secondary.
    return (
      <TwoResearchOverlay
        options={options}
        label="Brilliant · primary instead of secondary"
        player={responder}
        busy={busy}
        onBack={back}
        submit={submit}
      />
    );
  }
  return (
    <TechnologyOverlay
      options={options}
      title="Technology"
      subtitle="Secondary · 1 strategy token + 4 resources"
      playerRgb={rgbOf(responder)}
      playerName={responder ? playerName(responder) : ""}
      faction={responder?.faction}
      busy={busy}
      onBack={back}
      onResearch={(payload) => submit(payload)}
    />
  );
}
