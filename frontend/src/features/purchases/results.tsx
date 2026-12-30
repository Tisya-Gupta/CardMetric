"use client";

import { ChevronDown, CircleHelp, Pencil } from "lucide-react";
import { useRouter } from "next/navigation";
import { useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Alert, Badge, Panel, PanelHeading, type Tone } from "@/components/ui/surface";
import { cn } from "@/lib/cn";
import { formatDate, formatINR, formatQuantity, isZero } from "@/lib/format";
import { errorMessage, query } from "@/services/api";
import { Receipt } from "./receipt";
import { useAnswer, type Option, type RankingName, type Scenario } from "./use-purchases";

const RANKINGS: { key: RankingName; tab: string; winner: string; close: string }[] = [
  {
    key: "lowest_effective_cost",
    tab: "Lowest effective cost",
    winner: "Lowest effective cost",
    close: "The first two cards cost practically the same. Use whichever you prefer.",
  },
  {
    key: "lowest_payable",
    tab: "Pay least now",
    winner: "Lowest payment",
    close: "The first two cards ask you to pay practically the same amount today.",
  },
  {
    key: "highest_reward",
    tab: "Most rewards",
    winner: "Highest reward value",
    close: "The first two cards return practically the same reward value.",
  },
];

const CONFIDENCE: Record<Option["confidence"], { label: string; tone: Tone }> = {
  HIGH: { label: "High confidence", tone: "good" },
  MEDIUM: { label: "Medium confidence", tone: "warn" },
  LOW: { label: "Low confidence", tone: "bad" },
};

export function changeLink(scenario: Scenario): string {
  return `/smart-purchase${query({
    merchant: scenario.merchant_name,
    amount: scenario.amount.replace(/\.00$/, ""),
    category: scenario.category,
    product: scenario.product,
    date: scenario.purchase_date,
    channel: scenario.channel,
    mode: scenario.payment_mode,
    months: scenario.emi_months,
  })}`;
}

function Summary({ scenario }: { scenario: Scenario }) {
  const facts = [
    scenario.category_label,
    formatDate(scenario.purchase_date),
    scenario.channel === "ONLINE" ? "Online" : "In a shop",
    scenario.emi_months ? `No-cost EMI, ${scenario.emi_months} months` : "Paid in full",
  ];
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4 rounded-xl bg-deep p-5 text-white sm:p-6">
      <div className="min-w-0">
        <h1 className="text-xl font-semibold sm:text-2xl">
          {scenario.product ? `${scenario.product} at ` : ""}
          {scenario.merchant_name}
        </h1>
        <p className="figures mt-1 text-3xl font-semibold sm:text-4xl">{formatINR(scenario.amount)}</p>
        <p className="mt-2 text-[0.9375rem] text-white/80">{facts.join(" · ")}</p>
      </div>
      <ButtonLink
        href={changeLink(scenario)}
        variant="quiet"
        className="border border-white/40 text-white hover:bg-white/10"
      >
        <Pencil className="size-4" aria-hidden />
        Change
      </ButtonLink>
    </div>
  );
}

type Answer = (key: string, value: boolean) => void;

function YesNo({
  name,
  busy,
  onAnswer,
}: {
  name: string;
  busy: boolean;
  onAnswer: (value: boolean) => void;
}) {
  return (
    <div role="group" aria-label={name} className="flex gap-2">
      <Button variant="secondary" disabled={busy} onClick={() => onAnswer(true)}>
        Yes
      </Button>
      <Button variant="secondary" disabled={busy} onClick={() => onAnswer(false)}>
        No
      </Button>
    </div>
  );
}

function Questions({ scenario, busy, answer }: { scenario: Scenario; busy: boolean; answer: Answer }) {
  if (!scenario.questions.length || !scenario.is_latest) return null;
  return (
    <section
      aria-label="Questions"
      className="mb-6 divide-y divide-warn/20 rounded-xl bg-warn-soft px-5 text-ink ring-1 ring-warn/25 ring-inset sm:px-6"
    >
      {scenario.questions.map((question) => (
        <div key={question.key} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 py-4">
          <div className="flex min-w-0 flex-1 basis-64 gap-3">
            <CircleHelp className="mt-0.5 size-5 shrink-0 text-warn" aria-hidden />
            <div>
              <p className="font-semibold">{question.text}</p>
              <p className="text-[0.9375rem]">
                If {question.if_answer ? "yes" : "no"}, {question.winner_becomes} becomes the cheapest choice.
              </p>
            </div>
          </div>
          <YesNo name={question.text} busy={busy} onAnswer={(value) => answer(question.key, value)} />
        </div>
      ))}
    </section>
  );
}

function Figure({ label, strong, children }: { label: string; strong: boolean; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-sm text-muted">{label}</dt>
      <dd className={cn("figures font-semibold", strong ? "text-2xl text-brand-dark" : "text-lg")}>
        {children}
      </dd>
    </div>
  );
}

function breakdown(option: Option): string[] {
  const lines = [];
  if (!isZero(option.instant_discount)) lines.push(`${formatINR(option.instant_discount)} off at checkout`);
  if (!isZero(option.points)) {
    const as = option.points_valued_as ? ` as ${option.points_valued_as.toLowerCase()}` : "";
    lines.push(`${formatQuantity(option.points)} points, about ${formatINR(option.points_value)}${as}`);
  }
  if (!isZero(option.cashback)) lines.push(`${formatINR(option.cashback)} cashback`);
  if (!isZero(option.store_balance)) lines.push(`${formatINR(option.store_balance)} store balance`);
  if (!isZero(option.posted_offers))
    lines.push(`${formatINR(option.posted_offers)} offer cashback, paid later`);
  if (!isZero(option.card_fees)) lines.push(`${formatINR(option.card_fees)} card fee`);
  if (!isZero(option.emi_extra)) lines.push(`${formatINR(option.emi_extra)} EMI charges`);
  return lines;
}

/** Each open question can be answered here, except the decisive ones, which are asked above the results. */
function Assumptions({
  scenario,
  option,
  busy,
  answer,
}: {
  scenario: Scenario;
  option: Option;
  busy: boolean;
  answer: Answer;
}) {
  if (!option.assumptions.length) return null;
  const askedAbove = new Set(scenario.questions.map((question) => question.key));
  return (
    <div className="mt-4 rounded-lg bg-sunken p-4">
      <p className="text-sm font-semibold">What we assume</p>
      <ul className="mt-1 space-y-2 text-[0.9375rem]">
        {option.assumptions.map(({ key, question, text }) => (
          <li key={key ?? text}>
            {key && question && scenario.is_latest && !askedAbove.has(key) ? (
              <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
                <p>
                  {question} <span className="text-muted">We assumed no.</span>
                </p>
                <YesNo name={question} busy={busy} onAnswer={(value) => answer(key, value)} />
              </div>
            ) : (
              <p>{text}.</p>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

function OptionRow({
  scenario,
  option,
  ranking,
  label,
  busy,
  answer,
}: {
  scenario: Scenario;
  option: Option;
  ranking: RankingName;
  label: string | null;
  busy: boolean;
  answer: Answer;
}) {
  const [open, setOpen] = useState(false);
  const panelId = `calculation-${option.id}`;
  const confidence = CONFIDENCE[option.confidence];
  const lines = breakdown(option);
  return (
    <li
      className={cn(
        "rounded-xl border bg-surface p-5 shadow-panel sm:p-6",
        label ? "border-2 border-brand" : "border-line",
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <div>
          {label && <p className="mb-1 text-sm font-semibold text-brand">{label}</p>}
          <h3 className="text-lg font-semibold">
            {option.card.name}
            {option.card.is_demo && (
              <Badge tone="info" className="ml-2 align-middle">
                Demo
              </Badge>
            )}
          </h3>
          <p className="text-sm text-muted">{option.card.issuer}</p>
        </div>
        <Badge tone={confidence.tone}>{confidence.label}</Badge>
      </div>

      <dl className="mt-4 grid grid-cols-2 items-end gap-x-6 gap-y-3 sm:grid-cols-3">
        <Figure label="You pay" strong={ranking === "lowest_payable"}>
          {formatINR(option.amount_payable)}
        </Figure>
        <Figure label="Reward value" strong={ranking === "highest_reward"}>
          {formatINR(option.reward_value)}
        </Figure>
        <Figure label="Effective cost" strong={ranking === "lowest_effective_cost"}>
          {formatINR(option.effective_cost)}
        </Figure>
      </dl>

      {lines.length ? (
        <ul className="figures mt-3 flex flex-wrap gap-x-5 gap-y-1 text-[0.9375rem]">
          {lines.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      ) : (
        <p className="mt-3 text-[0.9375rem]">No rewards or discounts apply.</p>
      )}
      {option.effective_cost_low !== option.effective_cost_high && (
        <p className="figures mt-2 text-sm text-muted">
          Between {formatINR(option.effective_cost_low)} and {formatINR(option.effective_cost_high)},
          depending on what we assume below.
        </p>
      )}

      <Assumptions scenario={scenario} option={option} busy={busy} answer={answer} />
      {option.notes.length > 0 && (
        <ul className="mt-3 list-disc space-y-0.5 pl-5 text-sm text-muted">
          {option.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      )}
      {option.rejected_offers.length > 0 && (
        <details className="mt-3 text-sm">
          <summary className="inline-flex min-h-8 items-center font-medium text-brand hover:underline">
            Offers that do not apply<span className="sr-only"> to {option.card.name}</span>
          </summary>
          <ul className="space-y-1 text-muted">
            {option.rejected_offers.map((offer) => (
              <li key={offer.title}>
                {offer.title}: {offer.reason.charAt(0).toLowerCase() + offer.reason.slice(1)}
              </li>
            ))}
          </ul>
        </details>
      )}

      <div className="mt-4 flex flex-wrap gap-3">
        <Button
          variant="quiet"
          className="-ml-3"
          aria-expanded={open}
          aria-controls={panelId}
          onClick={() => setOpen(!open)}
        >
          How we calculated this<span className="sr-only"> for {option.card.name}</span>
          <ChevronDown className={cn("size-4 transition-transform", open && "rotate-180")} aria-hidden />
        </Button>
        <ButtonLink
          variant="secondary"
          href={`/purchases/new${query({ comparison: scenario.id, result: option.id })}`}
        >
          I bought this<span className="sr-only"> with {option.card.name}</span>
        </ButtonLink>
      </div>
      <div id={panelId} hidden={!open} className="mt-4 border-t border-line pt-5">
        {open && <Receipt scenarioId={scenario.id} optionId={option.id} />}
      </div>
    </li>
  );
}

function Tabs({ active, onChange }: { active: RankingName; onChange: (key: RankingName) => void }) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  function onKeyDown(event: KeyboardEvent, index: number) {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!step) return;
    const next = (index + step + RANKINGS.length) % RANKINGS.length;
    onChange(RANKINGS[next].key);
    refs.current[next]?.focus();
  }
  return (
    <div role="tablist" aria-label="Rank cards by" className="mb-4 flex border-b border-line-strong/40">
      {RANKINGS.map(({ key, tab }, index) => (
        <button
          key={key}
          ref={(node) => {
            refs.current[index] = node;
          }}
          type="button"
          role="tab"
          id={`tab-${key}`}
          aria-selected={key === active}
          aria-controls="ranking"
          tabIndex={key === active ? 0 : -1}
          onClick={() => onChange(key)}
          onKeyDown={(event) => onKeyDown(event, index)}
          className={cn(
            "-mb-px min-h-12 flex-1 border-b-3 px-2 text-[0.9375rem] font-semibold sm:flex-none sm:px-5",
            key === active ? "border-brand text-brand-dark" : "border-transparent text-muted hover:text-ink",
          )}
        >
          {tab}
        </button>
      ))}
    </div>
  );
}

function offersNote(scenario: Scenario): string | null {
  if (scenario.verified_offers_found) return null;
  return scenario.merchant_slug
    ? "We know of no verified offers for this shop on this date. If you see one at checkout, add it under More details."
    : "This shop is not in our list, so only your cards' normal rules are used. If you see an offer at checkout, add it under More details.";
}

export function Results({ scenario }: { scenario: Scenario }) {
  const router = useRouter();
  const [ranking, setRanking] = useState<RankingName>("lowest_effective_cost");
  const answering = useAnswer(scenario.id);
  const answer: Answer = (key, value) =>
    answering.mutate({ [key]: value }, { onSuccess: (next) => router.push(`/smart-purchase/${next.id}`) });

  const byId = new Map(scenario.options.map((option) => [option.id, option]));
  const { option_ids: ids, practically_equal: close } = scenario.rankings[ranking];
  const meta = RANKINGS.find((item) => item.key === ranking)!;
  const note = offersNote(scenario);
  const several = ids.length > 1;

  return (
    <>
      <Summary scenario={scenario} />
      {!scenario.is_latest && (
        <Alert className="mb-6">This is an earlier result. You answered a question after it.</Alert>
      )}
      {answering.error && (
        <Alert tone="bad" role="alert" className="mb-6">
          {errorMessage(answering.error)}
        </Alert>
      )}
      <Questions scenario={scenario} busy={answering.isPending} answer={answer} />

      {ids.length === 0 ? (
        <Alert tone="warn" title="None of these cards can be compared yet" className="mb-6">
          <ButtonLink href="/cards" variant="secondary" className="mt-3">
            Review my cards
          </ButtonLink>
        </Alert>
      ) : (
        <section aria-label="Results" className="mb-6">
          {several && <Tabs active={ranking} onChange={setRanking} />}
          <div {...(several && { role: "tabpanel", id: "ranking", "aria-labelledby": `tab-${ranking}` })}>
            <h2 className="sr-only">{several ? meta.tab : "What this purchase earns"}</h2>
            {several && close && (
              <Alert className="mb-4" title="Practically equal">
                {meta.close}
              </Alert>
            )}
            <ol className="space-y-4">
              {ids.map((id, index) => (
                <OptionRow
                  key={id}
                  scenario={scenario}
                  option={byId.get(id)!}
                  ranking={ranking}
                  label={several && !close && index === 0 ? meta.winner : null}
                  busy={answering.isPending}
                  answer={answer}
                />
              ))}
            </ol>
          </div>
        </section>
      )}

      {note && <p className="mb-6 max-w-prose text-[0.9375rem] text-muted">{note}</p>}
      {scenario.not_compared.length > 0 && (
        <Panel>
          <PanelHeading>Not compared</PanelHeading>
          <ul className="space-y-3">
            {scenario.not_compared.map(({ card, reason }) => (
              <li key={card.slug}>
                <p className="font-medium">{card.name}</p>
                <p className="text-[0.9375rem] text-muted">{reason}</p>
              </li>
            ))}
          </ul>
        </Panel>
      )}
      <p className="mt-6 max-w-prose text-sm text-muted">
        Estimates from published card terms and what you told us. Your bank decides the final rewards.
      </p>
    </>
  );
}
