"use client";

import { ExternalLink } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Textarea } from "@/components/ui/field";
import { Alert, Badge, Panel, PanelHeading } from "@/components/ui/surface";
import { Table } from "@/components/ui/table";
import { useToast } from "@/components/ui/toast";
import { formatDate, formatINR, formatInstant, isZero } from "@/lib/format";
import { safeText } from "@/schemas/cards";
import { errorMessage } from "@/services/api";
import { StateBadge } from "./insight-list";
import { useFeedback, type Insight } from "./use-advisor";

function DismissForm({ insight, onDone }: { insight: Insight; onDone: () => void }) {
  const feedback = useFeedback(insight.id);
  const toast = useToast();
  const [reason, setReason] = useState("");
  const [problem, setProblem] = useState<string>();
  return (
    <form
      noValidate
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        const checked = safeText(200).safeParse(reason);
        setProblem(checked.error?.issues[0].message);
        if (!checked.success) return;
        feedback.mutate(
          { status: "DISMISSED", reason: checked.data || null },
          {
            onSuccess: () => {
              toast("Insight dismissed");
              onDone();
            },
          },
        );
      }}
    >
      {feedback.error && (
        <Alert tone="bad" role="alert">
          {errorMessage(feedback.error)}
        </Alert>
      )}
      <Field label="Reason" optional error={problem} hint="Only for your own memory.">
        <Textarea maxLength={200} value={reason} onChange={(event) => setReason(event.target.value)} />
      </Field>
      <div className="flex justify-end">
        <Button type="submit" loading={feedback.isPending}>
          Dismiss insight
        </Button>
      </div>
    </form>
  );
}

function Actions({ insight }: { insight: Insight }) {
  const feedback = useFeedback(insight.id);
  const toast = useToast();
  const [dismissing, setDismissing] = useState(false);
  if (insight.status === "OUTDATED") return null;
  const light = "border-white/40 bg-transparent text-white hover:bg-white/10";
  return (
    <div className="mt-5">
      <div className="flex flex-wrap gap-3">
        {insight.status !== "SAVED" && (
          <Button
            variant="accent"
            loading={feedback.isPending}
            onClick={() => feedback.mutate({ status: "SAVED" }, { onSuccess: () => toast("Insight saved") })}
          >
            {insight.status === "DISMISSED" ? "Bring back" : "Save"}
          </Button>
        )}
        {insight.status !== "DISMISSED" && (
          <Button variant="secondary" className={light} onClick={() => setDismissing(true)}>
            Dismiss
          </Button>
        )}
      </div>
      {feedback.error && (
        <Alert tone="bad" role="alert" className="mt-4">
          {errorMessage(feedback.error)}
        </Alert>
      )}
      <Dialog
        open={dismissing}
        onOpenChange={setDismissing}
        title="Dismiss this insight?"
        description={
          insight.kind === "ADD_CARD"
            ? "We will not suggest this card again for 90 days."
            : "It moves to your dismissed insights."
        }
      >
        <DismissForm insight={insight} onDone={() => setDismissing(false)} />
      </Dialog>
    </div>
  );
}

function Line({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div
      className={`flex items-baseline justify-between gap-4 py-2.5 ${strong ? "border-t-2 border-line-strong font-semibold" : ""}`}
    >
      <dt>{label}</dt>
      <dd className={`figures shrink-0 ${strong ? "text-xl" : "font-medium"}`}>{value}</dd>
    </div>
  );
}

function Sum({ insight }: { insight: Insight }) {
  const { card, fees } = insight;
  if (!card || !fees || !insight.earned || !insight.given_up || !insight.gain || !insight.net_benefit) {
    return null;
  }
  return (
    <Panel>
      <PanelHeading>A year with {card.name}</PanelHeading>
      <dl className="divide-y divide-line">
        <Line label={`Rewards on ${card.name}`} value={formatINR(insight.earned)} />
        <Line label="Your present cards on the same spending" value={`− ${formatINR(insight.given_up)}`} />
        {insight.elsewhere && !isZero(insight.elsewhere) && (
          <Line label="Change on your other spending" value={formatINR(insight.elsewhere)} />
        )}
        <Line
          label={fees.is_waived ? "Annual fee, waived by this spending" : "Annual fee with GST"}
          value={`− ${formatINR(fees.annual)}`}
        />
        {!isZero(fees.joining) && (
          <Line label="Joining fee with GST" value={`− ${formatINR(fees.joining)}`} />
        )}
        <Line
          strong
          label={insight.net_after_first_year ? "Net value in the first year" : "Net value a year"}
          value={formatINR(insight.net_benefit)}
        />
      </dl>
      {insight.net_after_first_year && (
        <p className="figures mt-2 text-sm text-muted">
          {formatINR(insight.net_after_first_year)} in later years, without the joining fee.
        </p>
      )}
    </Panel>
  );
}

function Categories({ insight }: { insight: Insight }) {
  if (!insight.categories.length || !insight.card) return null;
  return (
    <Panel>
      <PanelHeading>Where the difference comes from</PanelHeading>
      <Table
        label="Comparison by category"
        head={["Category", "Yearly spending", "Your cards now", `With ${insight.card.name}`, "Extra"]}
      >
        {insight.categories.map((item) => (
          <tr key={item.category}>
            <td className="font-medium">{item.label}</td>
            <td className="figures">{formatINR(item.amount)}</td>
            <td className="figures">
              {formatINR(item.before)}
              {item.current_card && (
                <span className="block text-sm text-muted">{item.current_card.name}</span>
              )}
            </td>
            <td className="figures">{formatINR(item.after)}</td>
            <td className="figures font-semibold">{formatINR(item.extra)}</td>
          </tr>
        ))}
      </Table>
    </Panel>
  );
}

function Links({ insight }: { insight: Insight }) {
  const { links, card } = insight;
  if (!links || !card) return null;
  const pages = [
    ["Open official page", links.product_url],
    ["Official terms", links.terms_url],
  ] as const;
  return (
    <Panel>
      <PanelHeading>Before you apply</PanelHeading>
      <ul className="list-disc space-y-1.5 pl-5">
        {insight.conditions.map((text, index) => (
          <li key={index}>{text}</li>
        ))}
        <li>The bank decides whether you get the card. We do not know your eligibility.</li>
      </ul>
      <ul className="mt-4 flex flex-wrap gap-x-6">
        {pages.map(
          ([label, url]) =>
            url && (
              <li key={label}>
                <a
                  href={url}
                  target="_blank"
                  rel="noreferrer noopener"
                  className="inline-flex min-h-11 items-center gap-1.5 font-semibold text-brand hover:underline"
                >
                  {label}
                  <ExternalLink className="size-4" aria-hidden />
                  <span className="sr-only">(opens in a new tab)</span>
                </a>
              </li>
            ),
        )}
      </ul>
      {insight.rules_last_verified_on && (
        <p className="text-sm text-muted">
          Terms last verified on {formatDate(insight.rules_last_verified_on)}.
        </p>
      )}
    </Panel>
  );
}

const CONFIDENCE = { LOW: "Low", MEDIUM: "Medium", HIGH: "High" } as const;

function DataBasis({ insight }: { insight: Insight }) {
  return (
    <Panel>
      <PanelHeading>What this is based on</PanelHeading>
      <p>{insight.basis_notice} Shop offers are not part of it.</p>
      <dl className="mt-2 divide-y divide-line">
        <Line label="Spending in 12 months" value={formatINR(insight.yearly_spend)} />
        <Line label="Rewards from your cards now" value={formatINR(insight.current_value)} />
        <Line label="We suggest a card from" value={`${formatINR(insight.threshold)} a year`} />
        <Line label="Confidence" value={CONFIDENCE[insight.confidence]} />
      </dl>
    </Panel>
  );
}

function OtherCards({ cards }: { cards: Insight["other_cards"] }) {
  if (!cards.length) return null;
  return (
    <Panel>
      <PanelHeading>Other cards we checked</PanelHeading>
      <ul className="-my-2 divide-y divide-line">
        {cards.map((item) => (
          <li key={item.card.slug} className="flex items-baseline justify-between gap-4 py-2.5">
            <span>
              <span className="block font-medium">{item.card.name}</span>
              <span className="figures block text-sm text-muted">
                {formatINR(item.gain)} more rewards, {formatINR(item.fees)} fees
              </span>
            </span>
            <span className="figures shrink-0 font-semibold">{formatINR(item.net)}</span>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

export function InsightDetail({ insight }: { insight: Insight }) {
  return (
    <>
      <div className="on-dark mb-6 rounded-xl bg-deep p-5 text-white sm:p-6">
        <div className="mb-2 flex flex-wrap gap-2">
          <StateBadge status={insight.status} />
          {insight.card?.is_demo && <Badge tone="info">Demo card</Badge>}
        </div>
        <h1 className="text-xl font-semibold sm:text-2xl">{insight.title}</h1>
        <p className="mt-1 max-w-prose">{insight.text}</p>
        <p className="mt-2 text-[0.9375rem] text-white/80">{formatInstant(insight.created_at)}</p>
        <Actions insight={insight} />
      </div>
      <div className="space-y-6">
        {insight.is_held && insight.card && (
          <Alert>You hold {insight.card.name} now. Refresh the analysis to include it.</Alert>
        )}
        {insight.status === "OUTDATED" && <Alert>A newer analysis has replaced this one.</Alert>}
        {insight.status === "DISMISSED" && (
          <Alert title="You dismissed this insight">
            {insight.dismiss_reason && <p>Your reason: {insight.dismiss_reason}</p>}
            {insight.kind === "ADD_CARD" && insight.hidden_until && (
              <p>We will not suggest this card before {formatDate(insight.hidden_until)}.</p>
            )}
          </Alert>
        )}
        <div className="grid items-start gap-6 lg:grid-cols-[3fr_2fr]">
          <div className="min-w-0 space-y-6">
            <Panel>
              <PanelHeading>
                {insight.kind === "ADD_CARD" ? "Why this card" : "Why nothing qualified"}
              </PanelHeading>
              <p>{insight.reason}</p>
            </Panel>
            <Sum insight={insight} />
            <Categories insight={insight} />
          </div>
          <div className="min-w-0 space-y-6">
            <DataBasis insight={insight} />
            {insight.kind === "ADD_CARD" && <Links insight={insight} />}
            <OtherCards cards={insight.other_cards} />
          </div>
        </div>
      </div>
    </>
  );
}
