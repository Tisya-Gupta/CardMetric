import { ExternalLink } from "lucide-react";
import type { ReactNode } from "react";
import { Badge, Panel, PanelHeading } from "@/components/ui/surface";
import { formatDate, formatINR, formatRate } from "@/lib/format";
import type { Schemas } from "@/services/api";

type Terms = Schemas["CardTerms"];
type Source = Schemas["Source"];

function SourceNote({ source }: { source: Source | null }) {
  if (!source) return null;
  return (
    <details className="mt-1 text-sm">
      <summary className="inline-flex min-h-8 items-center font-medium text-brand hover:underline">
        Source
      </summary>
      <blockquote className="mt-1 border-l-2 border-line-strong pl-3 text-muted">“{source.quote}”</blockquote>
      <p className="mt-1 text-muted">
        {source.title}, page {source.page}, read on {formatDate(source.retrieved_on)}.{" "}
        <a
          href={source.url}
          target="_blank"
          rel="noreferrer noopener"
          className="font-medium text-brand underline"
        >
          Open the bank&apos;s page
          <ExternalLink className="ml-1 inline size-3.5" aria-hidden />
        </a>
      </p>
    </details>
  );
}

function TermList({ children }: { children: ReactNode }) {
  return <ul className="divide-y divide-line">{children}</ul>;
}

const row = "py-3 first:pt-0 last:pb-0";

export function CardTerms({ terms }: { terms: Terms }) {
  return (
    <>
      <Panel>
        <PanelHeading>How it earns</PanelHeading>
        <TermList>
          {terms.earning.map((rule) => (
            <li key={rule.key} className={row}>
              <p className="flex flex-wrap items-baseline justify-between gap-x-4">
                <span className="font-medium">{rule.description}</span>
                <span className="figures font-semibold">{rule.rate}</span>
              </p>
              {[
                ...rule.conditions,
                rule.minimum && `minimum purchase ${formatINR(rule.minimum)}`,
                rule.cap && `limited to ${rule.cap}`,
              ]
                .filter(Boolean)
                .map((note) => (
                  <p key={String(note)} className="text-sm text-muted">
                    {String(note).charAt(0).toUpperCase() + String(note).slice(1)}
                  </p>
                ))}
              <SourceNote source={rule.source} />
            </li>
          ))}
        </TermList>
      </Panel>

      <Panel>
        <PanelHeading>What does not earn</PanelHeading>
        {terms.exclusions.length ? (
          <TermList>
            {terms.exclusions.map((rule) => (
              <li key={rule.key} className={row}>
                <p className="font-medium">{rule.description}</p>
                <SourceNote source={rule.source} />
              </li>
            ))}
          </TermList>
        ) : (
          <p className="text-muted">No exclusions are recorded in the verified terms.</p>
        )}
      </Panel>

      {terms.redemptions.length > 0 && (
        <Panel>
          <PanelHeading>What a point is worth</PanelHeading>
          <TermList>
            {terms.redemptions.map((option) => (
              <li key={option.key} className={row}>
                <p className="flex flex-wrap items-baseline justify-between gap-x-4">
                  <span className="font-medium">
                    {option.label}
                    {option.availability !== "AVAILABLE" && (
                      <Badge tone="warn" className="ml-2">
                        {option.availability === "LIMITED" ? "Limited" : "Suspended"}
                      </Badge>
                    )}
                  </span>
                  <span className="figures font-semibold">
                    {option.inr_per_point
                      ? `${option.is_upper_bound ? "up to " : ""}${formatRate(option.inr_per_point)} per point`
                      : "Depends on the partner"}
                  </span>
                </p>
                {option.restrictions && <p className="text-sm text-muted">{option.restrictions}</p>}
                <SourceNote source={option.source} />
              </li>
            ))}
          </TermList>
          {terms.points_expiry_months && (
            <p className="mt-4 border-t border-line pt-4 text-sm text-muted">
              Points expire {terms.points_expiry_months} months after they are earned.
            </p>
          )}
        </Panel>
      )}

      <Panel>
        <PanelHeading>Fees</PanelHeading>
        <TermList>
          {terms.fees.map((fee) => (
            <li key={fee.key} className={row}>
              <p className="font-medium">{fee.description}</p>
              {fee.conditions.length > 0 && (
                <p className="text-sm text-muted">Applies {fee.conditions.join(", ")}</p>
              )}
              <SourceNote source={fee.source} />
            </li>
          ))}
        </TermList>
        {terms.fees.length === 0 && <p className="text-muted">No fees are recorded in the verified terms.</p>}
      </Panel>

      {terms.not_modelled.length > 0 && (
        <Panel>
          <PanelHeading>Terms we cannot calculate</PanelHeading>
          <ul className="list-disc space-y-1 pl-5">
            {terms.not_modelled.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </Panel>
      )}
    </>
  );
}
