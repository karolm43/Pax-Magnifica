import { useState } from "react";
import { IconAlertTriangle, IconArrowLeft, IconCheck } from "@tabler/icons-react";
import { Button } from "@/ds";
import {
  ConfirmButton,
  Hint,
  PaymentPicker,
  PoolDistributor,
  PromptShell,
  paymentTotal,
  type Payment,
} from "../PromptParts";
import { EMPTY_SPLIT, num, numberMap, type PoolSplit } from "../strategyPrompt";
import type { PrimaryViewProps, SecondaryViewProps } from "./types";

/*
 * Leadership (RULES.md 30.7): zdobądź 3 żetony, potem opcjonalnie wydaj wpływ
 * (1 żeton za 3 wpływu); secondary - to samo bez 3 żetonów i bez żetonu strategii.
 */

const NO_PAYMENT: Payment = { planets: [], tradeGoods: 0 };

function useInfluencePlan(options: Record<string, unknown>, baseGain: number) {
  const values = numberMap(options.planets);
  const perToken = num(options.per_token) || 3;
  const reinforcements = num(options.reinforcements);
  const tgValue = num(options.trade_good_value) || 1;
  const [payment, setPayment] = useState<Payment>(NO_PAYMENT);
  const paid = paymentTotal(values, payment, tgValue);
  const bought = Math.floor(paid / perToken);
  const gain = Math.min(baseGain + bought, reinforcements);
  // Płatność w dowolnej kwocie (decyzja użytkownika): reszta niepodzielna przez `perToken`
  // przepada, ale UI tego nie blokuje - tylko informuje (`leftover`).
  const leftover = paid - bought * perToken;
  // „Auto”: kup tyle żetonów, ile da się opłacić (limit: pula zapasów), najtańszą płatnością.
  // ⚠️ ZAŁOŻENIE (R30.7): Auto = maksimum stać-i-mieści-się, nie „bez wydatku”.
  const tgAvailable =
    num(options.trade_goods) + (payment.commodities ? num(options.commodities) : 0);
  const affordable = Math.floor(
    (Object.values(values).reduce((s, v) => s + v, 0) + tgAvailable * tgValue) / perToken,
  );
  const autoTokens = Math.max(0, Math.min(affordable, reinforcements - baseGain));
  const autoTarget = autoTokens * perToken;
  return {
    values, perToken, reinforcements, payment, setPayment, paid, bought, gain, leftover, tgValue,
    autoTarget,
  };
}

export function LeadershipPrimary(props: PrimaryViewProps) {
  const { prompt, shell, busy, submit } = props;
  if (prompt.step === "distribute") {
    return <DistributeStep {...props} total={num(prompt.draft.gain)} />;
  }
  return <SpendStep prompt={prompt} shell={shell} busy={busy} submit={submit} />;
}

function SpendStep({
  prompt,
  shell,
  busy,
  submit,
}: Pick<PrimaryViewProps, "prompt" | "shell" | "busy" | "submit">) {
  const o = prompt.options;
  // Bazowy zysk podaje silnik (RULES.md 30.7) - bez stałej 3 w UI.
  const baseGain = num(o.base_gain);
  const plan = useInfluencePlan(o, baseGain);
  // R30.7: tokens are gained only up to the reinforcements - the headline must not
  // promise the uncapped base gain when the cap bites (PT-20).
  const cappedBaseGain = Math.min(baseGain, plan.reinforcements);
  return (
    <PromptShell
      hue={shell.hue}
      initiative={shell.initiative}
      title={shell.title}
      badge="Primary"
      subtitle="Gain command tokens"
      footer={
        <ConfirmButton
          disabled={busy}
          icon={<IconCheck size={16} />}
          onClick={() =>
            submit({
              planets: plan.payment.planets,
              trade_goods: plan.payment.tradeGoods,
              commodities_as_trade_goods: plan.payment.commodities === true,
            })
          }
        >
          {plan.paid === 0 ? "Continue without spending" : `Spend ${plan.paid} influence`}
        </ConfirmButton>
      }
    >
      <Hint>
        {cappedBaseGain < baseGain ? (
          <>
            You gain <b>up to {cappedBaseGain} command token{cappedBaseGain === 1 ? "" : "s"}</b>{" "}
            (limited by your reinforcements). You may also spend influence - planets and trade
            goods (1 trade good = 1 influence) - to gain{" "}
            <b>1 more token for every {plan.perToken}</b>.
          </>
        ) : (
          <>
            You gain <b>{baseGain} command token{baseGain === 1 ? "" : "s"}</b>. You may also spend
            influence - planets and trade goods (1 trade good = 1 influence) - to gain{" "}
            <b>1 more token for every {plan.perToken}</b>.
          </>
        )}
      </Hint>
      <PaymentPicker
        values={plan.values}
        tradeGoodsAvailable={num(o.trade_goods)}
        commoditiesAvailable={num(o.commodities)}
        tradeGoodValue={num(o.trade_good_value) || 1}
        value={plan.payment}
        onChange={plan.setPayment}
        unit="influence"
        busy={busy}
        target={plan.autoTarget}
      />
      <SpendSummary plan={plan} base={baseGain} />
    </PromptShell>
  );
}

/** Podsumowanie wydatku: ile żetonów, ewentualne ostrzeżenie o zbędnym wpływie. */
function SpendSummary({
  plan,
  base,
}: {
  plan: ReturnType<typeof useInfluencePlan>;
  base: number;
}) {
  return (
    <Hint>
      Spending <b>{plan.paid}</b> influence buys <b>{plan.bought}</b> token(s) - you will gain{" "}
      <b>{plan.gain}</b> in total
      {plan.gain < base + plan.bought
        ? ` (limited by ${plan.reinforcements} in reinforcements)`
        : ""}
      .
      {plan.leftover > 0 && (
        <>
          {" "}
          <IconAlertTriangle size={14} aria-hidden="true" /> {plan.leftover} influence is left
          over and buys nothing.
        </>
      )}
    </Hint>
  );
}

function DistributeStep({
  shell,
  owner,
  busy,
  submit,
  total,
}: PrimaryViewProps & { total: number }) {
  const [split, setSplit] = useState<PoolSplit>(EMPTY_SPLIT);
  const placed = split.tactical + split.fleet + split.strategic;
  return (
    <PromptShell
      hue={shell.hue}
      initiative={shell.initiative}
      title={shell.title}
      badge="Primary"
      subtitle="Place your tokens"
      footer={
        <ConfirmButton
          disabled={busy || placed !== total}
          icon={<IconCheck size={16} />}
          onClick={() => submit({ ...split })}
        >
          Confirm
        </ConfirmButton>
      }
    >
      <PoolDistributor
        total={total}
        value={split}
        onChange={setSplit}
        player={owner}
        busy={busy}
      />
    </PromptShell>
  );
}

export function LeadershipSecondary({
  prompt,
  shell,
  responder,
  busy,
  submit,
  back,
}: SecondaryViewProps) {
  const o = prompt.options;
  const plan = useInfluencePlan(o, 0);
  const [split, setSplit] = useState<PoolSplit>(EMPTY_SPLIT);
  const placed = split.tactical + split.fleet + split.strategic;
  // Przy zmianie płatności rozkład bywa zbyt duży - przytnij do nowego limitu.
  const safeSplit = placed > plan.gain ? EMPTY_SPLIT : split;
  const safePlaced = safeSplit.tactical + safeSplit.fleet + safeSplit.strategic;
  return (
    <PromptShell
      hue={shell.hue}
      initiative={shell.initiative}
      title={shell.title}
      badge="Secondary"
      subtitle="Spend influence for command tokens"
      footer={
        <>
          <Button variant="default" disabled={busy} leftSection={<IconArrowLeft size={16} />} onClick={back}>
            Back
          </Button>
          <ConfirmButton
            disabled={busy || safePlaced !== plan.gain || plan.gain === 0}
            icon={<IconCheck size={16} />}
            onClick={() =>
              submit({
                planets: plan.payment.planets,
                trade_goods: plan.payment.tradeGoods,
                commodities_as_trade_goods: plan.payment.commodities === true,
                ...safeSplit,
              })
            }
          >
            {plan.gain === 0 ? `Spend at least ${plan.perToken} influence` : `Gain ${plan.gain} token(s)`}
          </ConfirmButton>
        </>
      }
    >
      <Hint>
        Spend influence - planets and trade goods (1 trade good = 1 influence):{" "}
        <b>1 command token for every {plan.perToken}</b>. This costs no token from your
        strategy pool.
      </Hint>
      <PaymentPicker
        values={plan.values}
        tradeGoodsAvailable={num(o.trade_goods)}
        commoditiesAvailable={num(o.commodities)}
        tradeGoodValue={num(o.trade_good_value) || 1}
        value={plan.payment}
        onChange={(next) => {
          plan.setPayment(next);
          setSplit(EMPTY_SPLIT);
        }}
        unit="influence"
        busy={busy}
        target={plan.autoTarget}
      />
      {plan.gain > 0 ? (
        <PoolDistributor
          total={plan.gain}
          value={safeSplit}
          onChange={setSplit}
          player={responder}
          busy={busy}
        />
      ) : (
        <SpendSummary plan={plan} base={0} />
      )}
    </PromptShell>
  );
}
