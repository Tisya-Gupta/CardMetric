"use client";

import { CircleHelp, Copy, RefreshCw } from "lucide-react";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Alert, Badge, Panel } from "@/components/ui/surface";
import { useToast } from "@/components/ui/toast";
import { formatDate, isNegative } from "@/lib/format";
import { errorMessage } from "@/services/api";
import { formatReward, statusLabel } from "./status";
import { useCheckAgain, useReply, type Reply, type Report, type Transaction } from "./use-transactions";

const REPLIES: [Reply, string][] = [
  ["YES", "Yes"],
  ["NO", "No"],
  ["NOT_SURE", "Not sure"],
];

function Figure({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="figures text-lg font-semibold">{children}</dd>
    </div>
  );
}

function Questions({ report }: { report: Report }) {
  const reply = useReply();
  if (!report.questions.length) return null;
  return (
    <div className="mt-5 divide-y divide-warn/20 rounded-lg bg-warn-soft px-4 ring-1 ring-warn/25 ring-inset">
      {report.questions.map((question) => (
        <div key={question.key} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 py-4">
          <div className="flex min-w-0 flex-1 basis-64 gap-3">
            <CircleHelp className="mt-0.5 size-5 shrink-0 text-warn" aria-hidden />
            <div>
              <p className="font-semibold">{question.text}</p>
              {question.reply === "NOT_SURE" && (
                <p className="text-[0.9375rem]">
                  You were not sure. That is fine: this stays the most likely reason until you know.
                </p>
              )}
            </div>
          </div>
          <div role="group" aria-label={question.text} className="flex flex-wrap gap-2">
            {REPLIES.map(([value, label]) => (
              <Button
                key={value}
                variant="secondary"
                disabled={reply.isPending || question.reply === value}
                onClick={() => reply.mutate({ report: report.id, answers: { [question.key]: value } })}
              >
                {label}
              </Button>
            ))}
          </div>
        </div>
      ))}
      {reply.error && (
        <p role="alert" className="py-3 text-sm font-medium text-bad">
          {errorMessage(reply.error)}
        </p>
      )}
    </div>
  );
}

function BankMessage({ text }: { text: string }) {
  const toast = useToast();
  return (
    <div className="mt-5 rounded-lg bg-sunken p-4">
      <h3 className="font-semibold">A question you can send to your bank</h3>
      <p className="mt-2 select-all">{text}</p>
      <Button
        variant="secondary"
        className="mt-3"
        onClick={() =>
          navigator.clipboard.writeText(text).then(
            () => toast("Message copied"),
            () => toast("Copying is blocked here. Select the text instead"),
          )
        }
      >
        <Copy className="size-4" aria-hidden />
        Copy message
      </Button>
    </div>
  );
}

/** What we found for this purchase. It explains, asks, or suggests a question for the bank. */
export function ReportPanel({ item, onEnter }: { item: Transaction; onEnter: () => void }) {
  const { report, prediction } = item;
  const again = useCheckAgain(item.id);
  const { label, tone } = statusLabel(report);
  const waiting = report.status === "AWAITING_REWARDS";
  return (
    <Panel aria-label="Reward check">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h2 className="min-w-0 flex-1 basis-60 text-lg font-semibold">{report.headline}</h2>
        <Badge tone={tone}>{label}</Badge>
      </div>
      {waiting && prediction && (
        <p className="mt-1 text-muted">
          {report.is_overdue ? "They were expected by " : "They should arrive by "}
          {formatDate(prediction.post_by)}.
        </p>
      )}
      {report.actual !== null && report.expected !== null && (
        <dl className="mt-4 grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-3">
          <Figure label="Expected">{formatReward(report.unit, report.expected)}</Figure>
          <Figure label="Received">{formatReward(report.unit, report.actual)}</Figure>
          {report.difference !== null && report.status !== "MATCHED" && (
            <Figure label="Difference">
              {isNegative(report.difference) ? "" : "+"}
              {formatReward(report.unit, report.difference)}
            </Figure>
          )}
        </dl>
      )}
      {report.explanations.length > 0 && (
        <div className="mt-4 max-w-prose space-y-2">
          {report.confidence === "PROBABLE" && <p className="font-semibold">The likely reason</p>}
          {report.explanations.map((text) => (
            <p key={text}>{text}</p>
          ))}
        </div>
      )}
      {report.missing.length > 0 && (
        <Alert className="mt-4" title="What would help">
          <ul className="space-y-1">
            {report.missing.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </Alert>
      )}
      <Questions report={report} />
      {report.bank_message && <BankMessage text={report.bank_message} />}
      {report.checked.length > 0 && (
        <p className="mt-4 text-sm text-muted">We checked: {report.checked.join(", ")}.</p>
      )}
      <div className="mt-5 flex flex-wrap items-center gap-3">
        {report.status !== "INVALIDATED_BY_REFUND" && (
          <Button key={String(waiting)} variant={waiting ? "primary" : "secondary"} onClick={onEnter}>
            {item.actual_rewards.length ? "Add another entry" : "Enter actual rewards"}
          </Button>
        )}
        <Button variant="quiet" loading={again.isPending} onClick={() => again.mutate()}>
          <RefreshCw className="size-4" aria-hidden />
          Check again
        </Button>
        {again.error && (
          <p role="alert" className="text-sm font-medium text-bad">
            {errorMessage(again.error)}
          </p>
        )}
      </div>
    </Panel>
  );
}
