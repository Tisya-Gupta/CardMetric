"use client";

import { Pencil, Trash2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { ConfirmButton, Dialog } from "@/components/ui/dialog";
import { Disclosure } from "@/components/ui/disclosure";
import { Alert, Badge, Panel, PanelHeading } from "@/components/ui/surface";
import { useToast } from "@/components/ui/toast";
import { LEFT_OUT, StepLine } from "@/features/purchases/receipt";
import { formatDate, formatINR, formatInstant, isNegative, isZero } from "@/lib/format";
import { RefundForm, RewardForm } from "./entry-forms";
import { ReportPanel } from "./report";
import { formatReward, statusLabel } from "./status";
import { useDeleteTransaction, useRemoveEntry, type Entry, type Transaction } from "./use-transactions";

const REFUND_LABELS: Record<string, string> = {
  REFUND: "Refund",
  REVERSAL: "Payment reversed",
  CHARGEBACK: "Paid back after a dispute",
};

function Header({ item }: { item: Transaction }) {
  const router = useRouter();
  const toast = useToast();
  const remove = useDeleteTransaction(item.id);
  const facts = [
    item.card_name,
    item.category_label,
    formatDate(item.transaction_date),
    item.channel === "ONLINE" ? "Online" : "In a shop",
    item.emi_months ? `No-cost EMI, ${item.emi_months} months` : "Paid in full",
  ];
  const light = "border border-white/40 text-white hover:bg-white/10";
  return (
    <div className="mb-6 rounded-xl bg-deep p-5 text-white sm:p-6">
      <h1 className="text-xl font-semibold sm:text-2xl">
        {item.product ? `${item.product} at ` : ""}
        {item.merchant_name}
      </h1>
      <p className="figures mt-1 text-3xl font-semibold sm:text-4xl">{formatINR(item.amount_charged)}</p>
      <p className="mt-2 text-[0.9375rem] text-white/80">{facts.join(" · ")}</p>
      {item.original_price && (
        <p className="figures mt-1 text-[0.9375rem] text-white/80">
          {formatINR(item.original_price)} before discounts
        </p>
      )}
      {item.note && <p className="mt-3 max-w-prose text-[0.9375rem]">{item.note}</p>}
      <div className="mt-4 flex flex-wrap gap-3">
        <ButtonLink href={`/purchases/${item.id}/edit`} variant="quiet" className={light}>
          <Pencil className="size-4" aria-hidden />
          Edit
        </ButtonLink>
        <ConfirmButton
          className={light}
          trigger={
            <>
              <Trash2 className="size-4" aria-hidden />
              Delete
            </>
          }
          title="Delete this purchase?"
          description="Its expected rewards, your entries and all reports are deleted too. Limits of later purchases are worked out again."
          confirmLabel="Delete purchase"
          onConfirm={async () => {
            await remove.mutateAsync();
            toast("Purchase deleted");
            router.replace("/purchases");
          }}
        />
      </div>
    </div>
  );
}

function Expected({ item }: { item: Transaction }) {
  const { prediction } = item;
  if (!prediction) {
    return (
      <Panel>
        <PanelHeading>Expected rewards</PanelHeading>
        <p className="text-muted">
          We have no verified terms for this card on {formatDate(item.transaction_date)}, so we show no
          number. As soon as they are verified, the expected rewards appear here.
        </p>
      </Panel>
    );
  }
  const { unit } = prediction;
  const steps = prediction.steps.filter((step) => !LEFT_OUT.includes(step.kind));
  const leftOut = prediction.steps.filter((step) => LEFT_OUT.includes(step.kind));
  return (
    <Panel>
      <PanelHeading>Expected rewards</PanelHeading>
      <p className="figures text-2xl font-semibold text-brand-dark">
        {formatReward(unit, prediction.expected)}
      </p>
      {unit === "POINTS" && !isZero(prediction.expected) && (
        <p className="text-muted">Worth about {formatINR(prediction.value)} the way you redeem points.</p>
      )}
      {prediction.worst !== prediction.best && (
        <p className="figures mt-1 text-sm text-muted">
          Between {formatReward(unit, prediction.worst)} and {formatReward(unit, prediction.best)}, depending
          on what we do not know.
        </p>
      )}
      {prediction.components.length > 0 && (
        <ul className="mt-4 divide-y divide-line">
          {prediction.components.map((part) => (
            <li key={part.title} className="flex items-baseline justify-between gap-4 py-2.5">
              <span>
                <span className="block font-medium">{part.title}</span>
                <span className="block text-sm text-muted">by {formatDate(part.post_by)}</span>
              </span>
              <span className="figures shrink-0 font-semibold">{formatReward(unit, part.expected)}</span>
            </li>
          ))}
        </ul>
      )}
      {!isZero(prediction.offer_credits) && (
        <p className="mt-3">
          The offer also promises {formatINR(prediction.offer_credits)} back. That is not a card reward, so
          look for it on your statement separately.
        </p>
      )}
      {prediction.assumptions.length > 0 && (
        <div className="mt-4 rounded-lg bg-sunken p-4">
          <h3 className="text-sm font-semibold">What we assume</h3>
          <ul className="mt-1 space-y-1 text-[0.9375rem]">
            {prediction.assumptions.map((assumption) => (
              <li key={assumption.text}>{assumption.text}.</li>
            ))}
          </ul>
        </div>
      )}
      <Disclosure title="How we calculated this" className="mt-4">
        <ol aria-label="Calculation" className="pb-2">
          {steps.map((step, index) => (
            <StepLine key={index} step={step} />
          ))}
        </ol>
        {leftOut.length > 0 && (
          <ul className="space-y-1 pb-3 text-sm text-muted">
            {leftOut.map((step, index) => (
              <li key={index}>
                Not counted: {step.title}
                {step.detail && ` (${step.detail.charAt(0).toLowerCase()}${step.detail.slice(1)})`}
              </li>
            ))}
          </ul>
        )}
        <p className="pb-3 text-sm text-muted">
          Version {prediction.rules_version} of the card&apos;s rules, valid from{" "}
          {formatDate(prediction.rules_valid_from)}, last verified on{" "}
          {formatDate(prediction.rules_last_verified_on)}.{" "}
          <a
            href={prediction.official_terms_url}
            target="_blank"
            rel="noreferrer noopener"
            className="font-medium text-brand underline"
          >
            Open the bank&apos;s page
          </a>
        </p>
      </Disclosure>
    </Panel>
  );
}

function EntryRow({
  item,
  kind,
  id,
  title,
  detail,
  value,
}: {
  item: Transaction;
  kind: Entry;
  id: string;
  title: string;
  detail: string;
  value: ReactNode;
}) {
  const remove = useRemoveEntry(item.id, kind);
  return (
    <li className="flex items-center justify-between gap-4 py-2">
      <span>
        <span className="block font-medium">{title}</span>
        <span className="block text-sm text-muted">{detail}</span>
      </span>
      <span className="flex items-center gap-1">
        <span className="figures font-semibold">{value}</span>
        <ConfirmButton
          trigger={
            <>
              <Trash2 className="size-4" aria-hidden />
              <span className="sr-only">
                Delete {title.toLowerCase()} of {detail}
              </span>
            </>
          }
          title="Delete this entry?"
          description="We check the rewards again without it."
          confirmLabel="Delete entry"
          onConfirm={() => remove.mutateAsync(id)}
        />
      </span>
    </li>
  );
}

function Entries({ item, onRefund }: { item: Transaction; onRefund: () => void }) {
  return (
    <Panel>
      <PanelHeading
        action={
          !isZero(item.refundable) && (
            <Button variant="secondary" onClick={onRefund}>
              Add a refund
            </Button>
          )
        }
      >
        What you recorded
      </PanelHeading>
      {item.actual_rewards.length + item.adjustments.length === 0 ? (
        <p className="text-muted">No rewards or refunds yet.</p>
      ) : (
        <ul className="divide-y divide-line">
          {item.actual_rewards.map((reward) => (
            <EntryRow
              key={reward.id}
              item={item}
              kind="actual-rewards"
              id={reward.id}
              title={isNegative(reward.quantity) ? "Rewards taken back" : "Rewards credited"}
              detail={formatDate(reward.credited_on)}
              value={formatReward(reward.unit, reward.quantity)}
            />
          ))}
          {item.adjustments.map((refund) => (
            <EntryRow
              key={refund.id}
              item={item}
              kind="adjustments"
              id={refund.id}
              title={REFUND_LABELS[refund.adjustment_type]}
              detail={formatDate(refund.adjustment_date)}
              value={formatINR(refund.amount)}
            />
          ))}
        </ul>
      )}
    </Panel>
  );
}

function Comparison({ comparison }: { comparison: NonNullable<Transaction["comparison"]> }) {
  return (
    <Panel>
      <PanelHeading>Your comparison</PanelHeading>
      {comparison.notes.length ? (
        <ul className="space-y-2">
          {comparison.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      ) : (
        <p>You bought it the way you compared it.</p>
      )}
      <Link
        href={`/smart-purchase/${comparison.scenario_id}`}
        className="mt-2 inline-flex min-h-11 items-center font-semibold text-brand hover:underline"
      >
        Open the comparison
      </Link>
    </Panel>
  );
}

function History({ item }: { item: Transaction }) {
  if (item.prediction_history.length < 2 && !item.report_history.length) return null;
  return (
    <Panel>
      <PanelHeading>History</PanelHeading>
      {item.prediction_history.length > 1 && (
        <>
          <h3 className="font-semibold">Expected rewards</h3>
          <ul className="divide-y divide-line">
            {item.prediction_history.map((entry) => (
              <li key={`${entry.kind}-${entry.created_at}`} className="flex justify-between gap-4 py-2">
                <span>
                  <span className="block">
                    {entry.label}
                    {entry.is_current && (
                      <Badge tone="brand" className="ml-2">
                        Current
                      </Badge>
                    )}
                  </span>
                  <span className="block text-sm text-muted">{formatInstant(entry.created_at)}</span>
                </span>
                <span className="figures shrink-0 font-semibold">
                  {formatReward(entry.unit, entry.expected)}
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
      {item.report_history.length > 0 && (
        <Disclosure title="Earlier checks" className="mt-3">
          <ul className="divide-y divide-line">
            {item.report_history.map((entry) => (
              <li key={entry.id} className="py-2">
                <span className="block">{entry.headline}</span>
                <span className="block text-sm text-muted">
                  {statusLabel({ status: entry.status, group: "AWAITING" }).label},{" "}
                  {formatInstant(entry.created_at)}
                </span>
              </li>
            ))}
          </ul>
        </Disclosure>
      )}
    </Panel>
  );
}

export function TransactionDetail({ item }: { item: Transaction }) {
  const [entering, setEntering] = useState(false);
  const [refunding, setRefunding] = useState(false);
  return (
    <>
      <Header item={item} />
      {!item.card_is_active && (
        <Alert className="mb-6">{item.card_name} is no longer in your profile. This purchase stays.</Alert>
      )}
      <div className="grid items-start gap-6 lg:grid-cols-[3fr_2fr]">
        <div className="space-y-6">
          <ReportPanel item={item} onEnter={() => setEntering(true)} />
          <Expected item={item} />
        </div>
        <div className="space-y-6">
          <Entries item={item} onRefund={() => setRefunding(true)} />
          {item.comparison && <Comparison comparison={item.comparison} />}
          <History item={item} />
        </div>
      </div>
      <Dialog
        open={entering}
        onOpenChange={setEntering}
        title="Actual rewards"
        description="Look them up on your statement or in your bank's app."
      >
        <RewardForm item={item} onDone={() => setEntering(false)} />
      </Dialog>
      <Dialog open={refunding} onOpenChange={setRefunding} title="Add a refund">
        <RefundForm item={item} onDone={() => setRefunding(false)} />
      </Dialog>
    </>
  );
}
