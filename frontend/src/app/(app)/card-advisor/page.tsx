"use client";

import { useState } from "react";
import { PageHeader } from "@/components/layout/page";
import { Button, ButtonLink } from "@/components/ui/button";
import { QueryView } from "@/components/ui/states";
import { Alert, EmptyState, LoadingRows, Panel } from "@/components/ui/surface";
import { InsightList } from "@/features/advisor/insight-list";
import { useAnalyse, useInbox, type Analysis } from "@/features/advisor/use-advisor";
import { errorMessage } from "@/services/api";

const NEXT_STEP = {
  CARDS: { href: "/cards", label: "Add a card" },
  SPENDING: { href: "/portfolio-insights", label: "Enter monthly spending" },
} as const;

function Outcome({ result }: { result: Analysis }) {
  if (result.insight) {
    return (
      <Alert tone="good" role="status" title="Analysis finished">
        The new insight is at the top of the list.
      </Alert>
    );
  }
  const step = result.needs && NEXT_STEP[result.needs];
  return (
    <Alert role="status" title="No new insight">
      <p>{result.message}</p>
      {step && (
        <ButtonLink variant="secondary" href={step.href} className="mt-3">
          {step.label}
        </ButtonLink>
      )}
    </Alert>
  );
}

export default function CardAdvisor() {
  const [dismissed, setDismissed] = useState(false);
  const inbox = useInbox(dismissed);
  const analyse = useAnalyse();
  const start = () => {
    setDismissed(false);
    analyse.mutate();
  };
  return (
    <>
      <PageHeader
        title="Card Advisor"
        description="Tells you whether one more card would clearly pay for itself. Often the answer is no. Banks cannot pay to appear here."
        action={
          <Button loading={analyse.isPending} onClick={start}>
            Refresh analysis
          </Button>
        }
      />
      <div className="space-y-6">
        {analyse.data && !analyse.isPending && <Outcome result={analyse.data} />}
        {analyse.error && (
          <Alert tone="bad" role="alert">
            {errorMessage(analyse.error)}
          </Alert>
        )}
        <QueryView query={inbox} loading={<LoadingRows rows={3} label="Loading your insights" />}>
          {(data) => (
            <>
              {data.items.length ? (
                <Panel>
                  <InsightList items={data.items} />
                </Panel>
              ) : (
                <EmptyState title={dismissed ? "Nothing dismissed" : "No insights yet"}>
                  {!dismissed &&
                    "Refresh the analysis to compare your cards with every other verified card. It uses your recorded purchases of the past 12 months and your usual month."}
                </EmptyState>
              )}
              {(data.dismissed > 0 || dismissed) && (
                <Button variant="quiet" onClick={() => setDismissed(!dismissed)}>
                  {dismissed ? "Back to current insights" : `Show dismissed (${data.dismissed})`}
                </Button>
              )}
            </>
          )}
        </QueryView>
      </div>
    </>
  );
}
