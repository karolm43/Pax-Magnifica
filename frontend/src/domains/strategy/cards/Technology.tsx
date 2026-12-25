import { useState, type ReactNode } from "react";
import {
  TechnologyOverlay,
  type ResearchPayload,
} from "@/domains/technology/TechnologyOverlay";
import {
  ReplacedResearchOverlay,
  type ReplacedResearchPayload,
} from "@/domains/technology/ReplacedResearchOverlay";
import {
  afterFirstResearch,
  toResearchOptions,
  type ResearchOptions,
} from "@/domains/technology/techModel";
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
 *
 * A research replaced by gaining command tokens (Propagation, RULES.md 62.24; user decision
 * 2026-12-24) uses the small plain ReplacedResearchOverlay: no tree and no pick, just the
 * tokens really gained, the cost and payment.
 */

/**
 * One window, two researches (`Technology` primary and Brilliant): the first answer is kept
 * while the second stage is open; Back returns to the first with its picked planet(s) restored.
 * The two stage elements are passed in by the tree and replaced-research callers.
 */
function TwoStepOverlay<P extends object>({
  options,
  submit,
  first,
  second,
}: {
  options: ResearchOptions;
  submit: (payload: Record<string, unknown>) => void;
  first: (options: ResearchOptions, initial: P | null, onResearch: (payload: P) => void) => ReactNode;
  second: (
    options: ResearchOptions,
    first: P,
    onResearch: (payload: P) => void,
    onBack: () => void,
    onDecline: () => void,
  ) => ReactNode;
}) {
  const [firstAnswer, setFirstAnswer] = useState<P | null>(null);
  const [secondStage, setSecondStage] = useState(false);
  const secondOptions = options.second;
  if (secondStage && secondOptions && firstAnswer != null) {
    return second(
      secondOptions,
      firstAnswer,
      (payload) =>
        submit({ ...firstAnswer, second: payload } as Record<string, unknown>),
      () => setSecondStage(false),
      () => submit({ ...firstAnswer, second: { tech: null } }),
    );
  }
  return first(options, firstAnswer, (payload) => {
    if (!secondOptions) {
      submit(payload as Record<string, unknown>);
      return;
    }
    setFirstAnswer(payload);
    setSecondStage(true);
  });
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
  const common = {
    title: "Technology",
    playerName: player ? playerName(player) : "",
    faction: player?.faction,
    busy,
  };
  return (
    <TwoStepOverlay<ResearchPayload>
      options={options}
      submit={submit}
      first={(firstOptions, initial, onResearch) => (
        <TechnologyOverlay
          {...common}
          stage="first"
          options={firstOptions}
          initial={initial ?? undefined}
          subtitle={`${label} · research 1 technology for free${
            firstOptions.second
              ? `, then a second for ${firstOptions.second.cost} resources (optional)`
              : ""
          }`}
          onBack={onBack}
          declineLabel={firstDeclineLabel}
          onDecline={onFirstDecline}
          onResearch={onResearch}
        />
      )}
      second={(secondOptions, first, onResearch, back, decline) => (
        <TechnologyOverlay
          {...common}
          stage="second"
          options={afterFirstResearch(secondOptions, first.tech, first)}
          subtitle={`${label} · research a second technology for ${secondOptions.cost} resources (optional)`}
          onBack={back}
          declineLabel="Finish without a second"
          onDecline={decline}
          onResearch={onResearch}
        />
      )}
    />
  );
}

/** The replaced primary/Brilliant: free tokens first, then optionally tokens for 6 resources. */
function TwoReplacedOverlay({
  options,
  label,
  busy,
  onBack,
  firstDeclineLabel,
  onFirstDecline,
  submit,
}: {
  options: ResearchOptions;
  label: string;
  busy: boolean;
  onBack?: () => void;
  firstDeclineLabel?: string;
  onFirstDecline?: () => void;
  submit: (payload: Record<string, unknown>) => void;
}) {
  const common = {
    title: "Technology",
    busy,
  };
  return (
    <TwoStepOverlay<ReplacedResearchPayload>
      options={options}
      submit={submit}
      first={(firstOptions, initial, onResearch) => (
        <ReplacedResearchOverlay
          {...common}
          options={firstOptions}
          initial={initial ?? undefined}
          subtitle={`${label}${
            firstOptions.second?.replaced ? " · optional extra gain" : ""
          }`}
          onBack={onBack}
          declineLabel={firstDeclineLabel}
          onDecline={onFirstDecline}
          onResearch={onResearch}
        />
      )}
      second={(secondOptions, _first, onResearch, back, decline) => (
        <ReplacedResearchOverlay
          {...common}
          more
          options={secondOptions}
          subtitle={`${label} · second research`}
          onBack={back}
          declineLabel="Finish without it"
          onDecline={decline}
          onResearch={onResearch}
        />
      )}
    />
  );
}

export function TechnologyPrimary({ prompt, owner, busy, submit }: PrimaryViewProps) {
  const options = toResearchOptions(prompt.options);
  if (options.replaced) {
    if (prompt.step === "research_paid") {
      return (
        <ReplacedResearchOverlay
          options={options}
          more
          title="Technology"
          subtitle="Primary · second research"
          busy={busy}
          declineLabel="Finish without it"
          onDecline={() => submit({ tech: null })}
          onResearch={(payload) => submit(payload)}
        />
      );
    }
    return (
      <TwoReplacedOverlay
        options={options}
        label="Primary"
        busy={busy}
        firstDeclineLabel="Don't gain them"
        onFirstDecline={() => submit({ tech: null, second: { tech: null } })}
        submit={submit}
      />
    );
  }
  if (prompt.step === "research_paid") {
    // Older flow (bots, or the first research declined): the paid step on its own.
    return (
      <TechnologyOverlay
        options={options}
        title="Technology"
        subtitle="Primary · research a second technology for 6 resources (optional)"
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
  if (options.replaced) {
    if (options.asPrimary && options.second?.replaced) {
      // Brilliant (RULES.md 62.3): primary zamiast secondary - darmowe żetony, potem
      // opcjonalnie drugie badanie za 6 zasobów; całość idzie jednym zgłoszeniem secondary.
      return (
        <TwoReplacedOverlay
          options={options}
          label="Brilliant · primary instead of secondary"
          busy={busy}
          onBack={back}
          submit={submit}
        />
      );
    }
    return (
      <ReplacedResearchOverlay
        options={options}
        title="Technology"
        subtitle="Secondary · 1 strategy token"
        busy={busy}
        onBack={back}
        onResearch={(payload) => submit(payload)}
      />
    );
  }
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
      playerName={responder ? playerName(responder) : ""}
      faction={responder?.faction}
      busy={busy}
      onBack={back}
      onResearch={(payload) => submit(payload)}
    />
  );
}
