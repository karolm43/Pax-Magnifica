import { IconArrowLeft, IconCpu } from "@tabler/icons-react";
import { useState } from "react";
import { Button, Stack, Text, Title, ToggleChip } from "@/ds";
import { AppModal } from "@/shared/ui/AppModal";
import { DECISION_WIDTH, DecisionFrame } from "@/shared/ui/DecisionFrame";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { getPlanetData } from "@/entities/lookup/planets";
import { relicPlanetName } from "@/shared/ui/PlanetCard";
import { CommoditiesSwitch } from "@/domains/offers/CommoditiesSwitch";
import { PaymentTiles, type PaymentPlanet } from "@/domains/offers/PaymentTiles";
import { useBlockingSceneOpen } from "@/hooks/useBlockingScene";
import { tutorialTarget } from "@/domains/tutorial/targets";
import { autoPay, type ResearchOptions } from "./techModel";

/*
 * A research REPLACED by gaining command tokens (Propagation, RULES.md 62.24; user decision
 * 2026-12-24): ONE compact centred decision window (AppModal + DecisionFrame : the shared
 * shell, no tree and no pick). It names the replacing ability, the command tokens really
 * gained (fewer in reinforcements = fewer, 0 = nothing is gained), the cost once (Free /
 * Cost N) and the usual payment. Placing the tokens is the Nekro's own decision afterwards.
 */

export type ReplacedResearchPayload = {
  planets: string[];
  trade_goods: number;
  commodities_as_trade_goods?: boolean;
  discounts?: string[];
};

type Payment = {
  planets: string[];
  tradeGoods: number;
  commodities?: boolean;
};

export type ReplacedResearchOverlayProps = {
  options: ResearchOptions;
  title: string;
  subtitle: string;
  /** Restored first answer when Back returns to the first research of one window. */
  initial?: ReplacedResearchPayload;
  busy: boolean;
  declineLabel?: string;
  onDecline?: () => void;
  onBack?: () => void;
  onResearch: (payload: ReplacedResearchPayload) => void;
  /** The paid second research of the primary: "Gain N more for 6 resources". */
  more?: boolean;
};

export function ReplacedResearchOverlay(props: ReplacedResearchOverlayProps) {
  const { options, busy } = props;
  const replaced = options.replaced;
  const sceneBlocked = useBlockingSceneOpen();
  const [payment, setPayment] = useState<Payment | null>(() =>
    props.initial
      ? {
          planets: [...(props.initial.planets ?? [])],
          tradeGoods: props.initial.trade_goods ?? 0,
          commodities: props.initial.commodities_as_trade_goods === true,
        }
      : null,
  );
  const [discounts, setDiscounts] = useState<string[]>(() => [
    ...(props.initial?.discounts ?? []),
  ]);
  if (replaced === null) return null;

  const tokens = Math.max(0, replaced.tokens);
  const tokenWord = tokens === 1 ? "command token" : "command tokens";
  const gainText =
    tokens === 0
      ? "Nothing is gained"
      : `Gain ${tokens}${props.more ? " more" : ""} ${tokenWord}`;
  const costUnit = options.tradeGoodsOnly ? "trade goods" : "resources";
  const used = discounts.filter((d) => options.costDiscounts.some((h) => h.player === d));
  const cost = Math.max(0, options.cost - used.length);
  const paidMore = props.more && cost > 0;
  const headingText = paidMore
    ? `Gain ${tokens} more for ${cost} ${costUnit}`
    : gainText;
  const pay: Payment =
    payment ?? autoPay(options.planets, [], options.tradeGoods, cost, options.tradeGoodValue);
  const tgMax = options.tradeGoods + (pay.commodities ? (options.commodities ?? 0) : 0);
  const paid =
    pay.planets.reduce((sum, id) => sum + (options.planets[id] ?? 0), 0) +
    pay.tradeGoods * options.tradeGoodValue;
  const short = Math.max(0, cost - paid);
  const canSubmit = !busy && short === 0;

  const planetOptions: PaymentPlanet[] = Object.keys(options.planets)
    .sort(
      (a, b) =>
        (options.planets[b] ?? 0) - (options.planets[a] ?? 0) || a.localeCompare(b),
    )
    .map((id) => ({
      id,
      value: id,
      label: getPlanetData(id)?.name ?? relicPlanetName(id) ?? id,
      meta: { planet: id, value: options.planets[id], valueKind: costUnit },
    }));

  const submit = () => {
    props.onResearch({
      planets: cost > 0 ? pay.planets : [],
      trade_goods: cost > 0 ? pay.tradeGoods : 0,
      ...(cost > 0 && pay.commodities ? { commodities_as_trade_goods: true } : {}),
      ...(used.length > 0 ? { discounts: used } : {}),
    });
  };

  const context = props.subtitle ? `${props.title} · ${props.subtitle}` : props.title;
  return (
    <AppModal
      floating
      opened
      onClose={() => {}}
      withCloseButton={false}
      closeOnClickOutside={false}
      closeOnEscape={false}
      ariaLabel="Technology research"
      size={DECISION_WIDTH.wide}
      {...(sceneBlocked ? { concealed: true } : {})}
    >
      <div {...tutorialTarget("technology")}>
        <DecisionFrame
          embedded
          ariaLabel={`${replaced.name}: ${gainText}`}
          kind={context}
          icon={<IconCpu size={18} aria-hidden="true" />}
          title={<Title order={4}>{headingText}</Title>}
          subtitle={paidMore ? undefined : cost > 0 ? `Cost ${cost} ${costUnit}` : "Free"}
          actions={
            props.onBack ? (
              <Button
                variant="subtle"
                size="sm"
                leftSection={<IconArrowLeft size={14} aria-hidden="true" />}
                disabled={busy}
                onClick={props.onBack}
              >
                Back
              </Button>
            ) : undefined
          }
          onSkip={props.declineLabel && props.onDecline ? props.onDecline : undefined}
          skipLabel={props.declineLabel}
          onUse={submit}
          useLabel={tokens === 0 ? "Continue" : gainText}
          canUse={canSubmit}
          busy={busy}
        >
          <Stack gap="sm">
            <Text size="sm">
              <b>{replaced.name}:</b> when you would research a technology, you gain
              command tokens instead
              {tokens === 0
                ? " - no command tokens are left in your reinforcements"
                : ""}
              .
            </Text>

            {options.cost > 0 ? (
              <>
                {options.discount > 0 ? (
                  <Text size="sm">
                    Doctor Sucaban: cost reduced by <b>{options.discount}</b>
                  </Text>
                ) : null}
                {options.costDiscounts.length > 0 ? (
                  <Stack gap="xs">
                    <Text size="sm">
                      <b>Aello · pay 1 resource less</b>
                    </Text>
                    <Stack gap="xs" align="flex-start">
                      {options.costDiscounts.map((holder) => (
                        <ToggleChip
                          key={holder.player}
                          checked={used.includes(holder.player)}
                          disabled={
                            busy || (!used.includes(holder.player) && cost <= 0)
                          }
                          label={
                            <>
                              {holder.faction ? (
                                <CircularFactionIcon faction={holder.faction} size={16} />
                              ) : null}{" "}
                              {holder.name}
                            </>
                          }
                          onChange={() => {
                            setDiscounts((cur) =>
                              cur.includes(holder.player)
                                ? cur.filter((d) => d !== holder.player)
                                : [...cur, holder.player],
                            );
                            setPayment(null);
                          }}
                        />
                      ))}
                    </Stack>
                  </Stack>
                ) : null}
                <PaymentTiles
                  unit={costUnit}
                  cost={cost}
                  paid={paid}
                  title="Payment"
                  planets={planetOptions}
                  picked={pay.planets}
                  onTogglePlanet={(id) =>
                    setPayment({
                      ...pay,
                      planets: pay.planets.includes(id)
                        ? pay.planets.filter((p) => p !== id)
                        : [...pay.planets, id],
                    })
                  }
                  tradeGoods={pay.tradeGoods}
                  tradeGoodsMax={tgMax}
                  tradeGoodValue={options.tradeGoodValue}
                  onTradeGoods={(tradeGoods) => setPayment({ ...pay, tradeGoods })}
                  onAuto={
                    cost > 0
                      ? () =>
                          setPayment({
                            ...autoPay(
                              options.planets,
                              [],
                              options.tradeGoods,
                              cost,
                              options.tradeGoodValue,
                            ),
                            commodities: false,
                          })
                      : undefined
                  }
                  disabled={busy}
                />
                <CommoditiesSwitch
                  available={options.commodities ?? 0}
                  checked={pay.commodities === true}
                  disabled={busy}
                  onChange={(next) => {
                    setPayment({
                      ...pay,
                      commodities: next,
                      tradeGoods: next
                        ? pay.tradeGoods
                        : Math.min(pay.tradeGoods, options.tradeGoods),
                    });
                  }}
                />
                {short > 0 ? (
                  <Text size="sm" style={{ color: "var(--ds-red-4)" }}>
                    {short} {costUnit} short
                  </Text>
                ) : null}
              </>
            ) : null}
          </Stack>
        </DecisionFrame>
      </div>
    </AppModal>
  );
}
