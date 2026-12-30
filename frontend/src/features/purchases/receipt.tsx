"use client";

import { Printer } from "lucide-react";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { QueryView } from "@/components/ui/states";
import { Alert, Badge, LoadingRows, type Tone } from "@/components/ui/surface";
import { SourceNote } from "@/features/cards/source-note";
import { PointValueTable } from "@/features/valuation/point-value-table";
import { cn } from "@/lib/cn";
import { formatDate, formatINR, formatQuantity, isNegative, isZero } from "@/lib/format";
import { errorMessage } from "@/services/api";
import { useExplanation, useReword, type Explanation } from "./use-purchases";

type Step = Explanation["steps"][number];

const TOTALS = ["PRICE", "PAYABLE", "EFFECTIVE"];
const LEFT_OUT = ["SKIPPED", "EXCLUSION"];
const REWARDS = ["EARN", "POSTED", "VALUATION"];

function amountText(step: Step): string {
  if (step.amount === null) return "";
  if (step.unit === "POINTS") return `${formatQuantity(step.amount)} points`;
  const sign = REWARDS.includes(step.kind) && !isZero(step.amount) ? "−" : "";
  return `${sign}${formatINR(step.amount)}`;
}

function StepLine({ step }: { step: Step }) {
  const total = TOTALS.includes(step.kind);
  return (
    <li className={cn("py-2.5", step.kind === "PAYABLE" && "border-t border-dashed border-line-strong/70")}>
      <p className={cn("flex items-baseline justify-between gap-4", total && "font-semibold")}>
        <span className="min-w-0">{step.title}</span>
        <span
          className={cn(
            "figures shrink-0",
            step.kind === "EFFECTIVE" && "text-lg",
            step.amount && isNegative(step.amount) && "text-good",
          )}
        >
          {amountText(step)}
        </span>
      </p>
      {step.detail && <p className="text-sm text-muted">{step.detail}</p>}
      <SourceNote source={step.source} about={step.title} />
    </li>
  );
}

const RESULTS: Record<string, { label: string; tone: Tone }> = {
  TRUE: { label: "Met", tone: "good" },
  FALSE: { label: "Not met", tone: "neutral" },
  UNKNOWN: { label: "Unknown", tone: "warn" },
};

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <details className="border-t border-line">
      <summary className="flex min-h-12 items-center font-semibold hover:text-brand">{title}</summary>
      <div className="pb-4">{children}</div>
    </details>
  );
}

function Reworded({ scenarioId, data }: { scenarioId: string; data: Explanation }) {
  const reword = useReword(scenarioId, data.option.id);
  if (data.reworded_summary) {
    return (
      <div className="rounded-lg bg-sunken p-4">
        <p>{data.reworded_summary}</p>
        <p className="mt-2 text-sm text-muted">
          Wording by a language model. Every number comes from the calculation below.
        </p>
      </div>
    );
  }
  if (!data.can_reword) return null;
  return (
    <div>
      <Button variant="secondary" loading={reword.isPending} onClick={() => reword.mutate()}>
        Say it more simply
      </Button>
      {reword.error && (
        <p role="alert" className="mt-2 text-sm font-medium text-bad">
          {errorMessage(reword.error)}
        </p>
      )}
    </div>
  );
}

function Body({ scenarioId, data }: { scenarioId: string; data: Explanation }) {
  const lines = data.steps.filter((step) => !LEFT_OUT.includes(step.kind));
  const leftOut = data.steps.filter((step) => LEFT_OUT.includes(step.kind));
  return (
    <div className="space-y-5">
      <p className="max-w-prose">{data.summary.join(" ")}</p>
      <Reworded scenarioId={scenarioId} data={data} />
      <div className="receipt-edge mx-auto max-w-xl bg-sunken px-5 pt-5 pb-8 ring-1 ring-line ring-inset sm:px-6">
        <div className="mb-2 flex items-baseline justify-between gap-4 border-b border-dashed border-line-strong/70 pb-3">
          <p className="font-semibold">{data.option.card.name}</p>
          <p className="text-right text-sm text-muted">
            {data.merchant_name}, {formatDate(data.purchase_date)}
          </p>
        </div>
        <ol aria-label="Calculation">
          {lines.map((step, index) => (
            <StepLine key={index} step={step} />
          ))}
        </ol>
      </div>
      <div>
        {leftOut.length > 0 && (
          <Section title="Rules that did not add rewards">
            <ul className="space-y-3">
              {leftOut.map((step, index) => (
                <li key={index}>
                  <p className="font-medium">{step.title}</p>
                  {step.detail && <p className="text-sm text-muted">{step.detail}</p>}
                  <SourceNote source={step.source} about={step.title} />
                </li>
              ))}
            </ul>
          </Section>
        )}
        {data.conditions.length > 0 && (
          <Section title="Conditions we checked">
            <ul className="space-y-2">
              {data.conditions.map((item, index) => (
                <li key={index} className="flex items-start justify-between gap-4">
                  <span>
                    <span className="font-medium">{item.subject}</span>
                    <span className="text-muted">: {item.text}</span>
                  </span>
                  <Badge tone={RESULTS[item.result].tone}>{RESULTS[item.result].label}</Badge>
                </li>
              ))}
            </ul>
          </Section>
        )}
        {data.point_values.length > 0 && (
          <Section title="Other ways to use these points">
            <PointValueTable options={data.point_values} />
          </Section>
        )}
        <Section title="Where the rules come from">
          <p>
            Version {data.rules_version} of the card&apos;s rules, valid from{" "}
            {formatDate(data.rules_valid_from)} and last compared with the bank&apos;s document on{" "}
            {formatDate(data.rules_last_verified_on)}.
          </p>
          <a
            href={data.official_terms_url}
            target="_blank"
            rel="noreferrer noopener"
            className="mt-2 inline-flex min-h-11 items-center font-medium text-brand underline"
          >
            Open the bank&apos;s page
          </a>
        </Section>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-prose text-sm text-muted">{data.disclaimer}</p>
        <Button variant="quiet" onClick={() => window.print()}>
          <Printer className="size-4" aria-hidden />
          Print
        </Button>
      </div>
    </div>
  );
}

/** The stored calculation, shown as a receipt. Nothing here is computed in the browser. */
export function Receipt({ scenarioId, optionId }: { scenarioId: string; optionId: string }) {
  const explanation = useExplanation(scenarioId, optionId);
  return (
    <QueryView query={explanation} loading={<LoadingRows rows={4} label="Loading the calculation" />}>
      {(data) =>
        isZero(data.option.reward_value) ? (
          <div className="space-y-5">
            <Alert>No rewards are expected here. The rules below show why.</Alert>
            <Body scenarioId={scenarioId} data={data} />
          </div>
        ) : (
          <Body scenarioId={scenarioId} data={data} />
        )
      }
    </QueryView>
  );
}
