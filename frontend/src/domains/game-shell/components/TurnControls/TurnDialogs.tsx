import { useState } from "react";
import { IconCards, IconDiamond, IconFlask, IconHandStop, IconSparkles, IconUserStar } from "@tabler/icons-react";
import { ComponentInfoButton, type ComponentKind } from "@/domains/cards/components/ComponentInfo";
import { ExpeditionModal } from "@/domains/thunders-edge/ExpeditionModal";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import { Button, Group, Stack, Text } from "@/ds";
import { AppModal } from "@/shared/ui/AppModal";
import { ActionCardPlayModal } from "./ActionCardPlayModal";
import { KIND_LABEL, type ComponentActionChoice, type ComponentActionKind } from "./componentActions";
import { FactionComponentUseModal } from "./FactionComponentUseModal";
import { LegendaryUseModal } from "./LegendaryUseModal";
import { TechnologyUseModal } from "./TechnologyUseModal";
import { TransactionModal } from "./TransactionModal";
import type { TurnActions } from "./useTurnActions";
import styles from "./TurnControls.module.css";

/** Which component description the info button opens. */
const INFO_KIND: Record<ComponentActionKind, ComponentKind> = {
  "action-card": "actionCard",
  ability: "ability",
  leader: "leader",
  technology: "tech",
  relic: "relic",
  legendary: "legendary",
  breakthrough: "breakthrough",
};
const COMPONENT_KIND_ICON: Record<
  ComponentActionKind,
  typeof IconCards
> = {
  "action-card": IconCards,
  ability: IconSparkles,
  leader: IconUserStar,
  technology: IconFlask,
  relic: IconDiamond,
  legendary: IconDiamond,
  breakthrough: IconSparkles,
};

/** The windows behind the action buttons: pass, component action and its forms, expedition, transaction. */
export function TurnDialogs({ t }: { t: TurnActions }) {
  const { active, busy, run } = t;
  const close = () => t.setDialog(null);
  // The component picked from the list opens its own form (RULES.md 53, 57, 60.3, 61.3).
  const [playingCard, setPlayingCard] = useState<ComponentActionChoice | null>(null);
  const [usingTech, setUsingTech] = useState<{ id: string; name: string } | null>(null);
  const [usingLegendary, setUsingLegendary] = useState<{ id: string; name: string } | null>(null);
  const [usingFaction, setUsingFaction] = useState<{
    kind: "leader" | "ability" | "breakthrough" | "technology";
    id: string;
    name: string;
  } | null>(null);
  return (
    <>
      <AppModal
        opened={t.dialog === "pass"}
        onClose={close}
        title="Pass this round?"
        size={420}
      >
        <Stack gap="md">
          <Text size="sm">
            Passing ends your turns for this Action Phase. You can still resolve
            other players' strategy card secondaries. You still have to hand over
            this turn with <b>End turn</b> afterwards.
          </Text>
          <Group justify="flex-end" gap="sm">
            <Button
              variant="default"
              disabled={busy}
              onClick={close}
            >
              Cancel
            </Button>
            <Button
              disabled={busy}
              leftSection={<IconHandStop size={16} />}
              {...tutorialTarget(TUTORIAL_TARGETS.passConfirm)}
              onClick={t.pass}
            >
              Yes, pass
            </Button>
          </Group>
        </Stack>
      </AppModal>

      {usingTech && active.discordId && (
        <TechnologyUseModal
          key={usingTech.id}
          techId={usingTech.id}
          techName={usingTech.name}
          playerId={active.discordId}
          onClose={() => setUsingTech(null)}
          onDone={() => setUsingTech(null)}
        />
      )}

      {usingFaction && active.discordId && (
        <FactionComponentUseModal
          key={`${usingFaction.kind}:${usingFaction.id}`}
          kind={usingFaction.kind}
          componentId={usingFaction.id}
          name={usingFaction.name}
          playerId={active.discordId}
          onClose={() => setUsingFaction(null)}
          onDone={() => setUsingFaction(null)}
        />
      )}
      {usingLegendary && active.discordId && (
        <LegendaryUseModal
          key={usingLegendary.id}
          planetId={usingLegendary.id}
          abilityName={usingLegendary.name}
          playerId={active.discordId}
          onClose={() => setUsingLegendary(null)}
          onDone={() => setUsingLegendary(null)}
        />
      )}

      {playingCard && active.discordId && (
        <ActionCardPlayModal
          key={`${playingCard.kind}:${playingCard.id}`}
          kind={playingCard.kind === "relic" ? "relic" : "card"}
          cardId={playingCard.id}
          cardName={playingCard.name}
          playerId={active.discordId}
          onClose={() => setPlayingCard(null)}
          onPlayed={() => setPlayingCard(null)}
        />
      )}

      {t.dialog === "expedition" && (
        <ExpeditionModal
          opened
          onClose={close}
          gameId={t.gameId}
          playerId={active.discordId ?? null}
        />
      )}

      {/* RULES.md 47.1b. Mounted only while open, so that its hand queries do not run all the time. */}
      {t.transactionOpen && t.trader && (
        <TransactionModal
          opened
          onClose={() => t.setTransactionOpen(false)}
          gameId={t.gameId}
          me={t.trader}
          players={t.players}
        />
      )}

      {/* Every row opens the form of its component and the engine applies the effect (RULES.md 53-61). Action cards
          are not here: they are dragged from the hand. */}
      <AppModal
        floating
        opened={t.dialog === "component"}
        onClose={close}
        title="Play a component action"
        size={440}
      >
        <Stack gap="md">
          <Text size="sm" c="dimmed">
            Pick what you're playing. Components open a form where you make the choices and
            the engine applies the effect. Action cards are played by dragging them from your
            hand.
          </Text>

          <div className={styles.compList} role="list">
            {t.components.map((choice) => {
              const Icon = COMPONENT_KIND_ICON[choice.kind];
              const infoKind = INFO_KIND[choice.kind];
              return (
                <div key={`${choice.kind}:${choice.id}`} className={styles.compRow}>
                <button
                  type="button"
                  role="listitem"
                  className={styles.compItem}
                  disabled={busy || !!choice.unavailable}
                  title={choice.unavailable}
                  onClick={() => {
                    if (choice.kind === "action-card" || choice.kind === "relic") {
                      close();
                      setPlayingCard(choice);
                      return;
                    }
                    if (choice.kind === "legendary") {
                      close();
                      setUsingLegendary({ id: choice.id, name: choice.name });
                      return;
                    }
                    if (
                      choice.kind === "leader" ||
                      choice.kind === "ability" ||
                      choice.kind === "breakthrough"
                    ) {
                      close();
                      setUsingFaction({ kind: choice.kind, id: choice.id, name: choice.name });
                      return;
                    }
                    if (choice.kind === "technology") {
                      close();
                      setUsingTech({ id: choice.id, name: choice.name });
                      return;
                    }
                    run(() =>
                      t.playComponentAction(active.discordId, choice.id).finally(close),
                    );
                  }}
                >
                  <Icon size={17} aria-hidden="true" />
                  <span className={styles.compItemName}>{choice.name}</span>
                  <small className={styles.compItemTag}>
                    {choice.unavailable
                      ? `${KIND_LABEL[choice.kind]} · ${choice.unavailable}`
                      : KIND_LABEL[choice.kind]}
                  </small>
                </button>
                <ComponentInfoButton
                  componentRef={{ kind: infoKind, id: choice.id }}
                  name={choice.name}
                />
                </div>
              );
            })}

            {/* Relic fragments for a relic (RULES.md 59.7). */}
            {t.forges.map((opt) => {
                const ready = opt.reason === null && opt.fragments.length > 0;
                return (
                  <button
                    key={`fragments:${opt.kind}`}
                    type="button"
                    role="listitem"
                    className={styles.compItem}
                    disabled={busy || !ready}
                    title={
                      opt.reason ??
                      (opt.deckEmpty
                        ? "The relic deck is empty - you purge the fragments without gaining a relic."
                        : undefined)
                    }
                    onClick={() =>
                      run(async () => {
                        try {
                          await t.forgeRelic(active.discordId ?? "", opt.fragments);
                        } catch {
                          // The reason of a 422 is already on the notice (postRaw).
                        } finally {
                          close();
                        }
                      })
                    }
                  >
                    <IconDiamond size={17} aria-hidden="true" />
                    <span className={styles.compItemName}>
                      Purge {opt.needed} {opt.kind} fragments to gain a relic
                    </span>
                    <small className={styles.compItemTag}>
                      {opt.owned}
                      {opt.wildcards > 0 ? ` + ${opt.wildcards} unknown` : ""} / {opt.needed}
                    </small>
                  </button>
                );
              })}
          </div>

          {/* Technology abilities without an action (e.g. Psychoarchaeology). */}
          {t.freeAbilities.length > 0 && (
            <>
              <Text size="xs" c="dimmed">
                Technology abilities (not an action)
              </Text>
              <div className={styles.compList} role="list">
                {t.freeAbilities.map((ability) => (
                  <div key={ability.tech_id} className={styles.compRow}>
                  <button
                    type="button"
                    role="listitem"
                    className={styles.compItem}
                    disabled={busy || !ability.usable}
                    title={ability.reason || undefined}
                    onClick={() => {
                      close();
                      setUsingTech({ id: ability.tech_id, name: ability.name });
                    }}
                  >
                    <IconSparkles size={17} aria-hidden="true" />
                    <span className={styles.compItemName}>{ability.name}</span>
                    <small className={styles.compItemTag}>
                      {ability.usable ? "Free" : ability.reason}
                    </small>
                  </button>
                  <ComponentInfoButton
                    componentRef={{ kind: "tech", id: ability.tech_id }}
                    name={ability.name}
                  />
                  </div>
                ))}
              </div>
            </>
          )}

          <Group justify="flex-end" gap="sm">
            <Button
              variant="default"
              disabled={busy}
              onClick={close}
            >
              Cancel
            </Button>
          </Group>
        </Stack>
      </AppModal>
    </>
  );
}
