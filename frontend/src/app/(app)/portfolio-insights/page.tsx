"use client";

import { useState } from "react";
import { PageHeader } from "@/components/layout/page";
import { ButtonLink } from "@/components/ui/button";
import { Segmented } from "@/components/ui/choice";
import { QueryView } from "@/components/ui/states";
import { LoadingRows } from "@/components/ui/surface";
import { BasisNote } from "@/features/insights/basis";
import { InsightsOverview } from "@/features/insights/overview";
import { SpendProfilePanel } from "@/features/insights/spend-profile-form";
import { SpendingGroups } from "@/features/insights/spending-groups";
import { useInsights, useSpending, type Months } from "@/features/insights/use-insights";
import { isZero } from "@/lib/format";

export default function PortfolioInsights() {
  const [months, setMonths] = useState<Months>("6");
  const insights = useInsights(months);
  const spending = useSpending(months);
  return (
    <>
      <PageHeader
        title="Insights"
        description="How well the cards you hold fit what you buy."
        action={
          <ButtonLink variant="secondary" href="/card-advisor">
            Would another card help?
          </ButtonLink>
        }
      />
      <div className="space-y-6">
        <Segmented
          legend="Period"
          className="max-w-sm"
          value={months}
          onChange={setMonths}
          options={[
            ["3", "3 months"],
            ["6", "6 months"],
            ["12", "12 months"],
          ]}
        />
        <QueryView query={insights} loading={<LoadingRows rows={4} label="Working out your insights" />}>
          {(data) => (
            <>
              {data.basis.sufficiency !== "NONE" && <BasisNote basis={data.basis} />}
              <InsightsOverview data={data} />
            </>
          )}
        </QueryView>
        <QueryView query={spending} loading={<LoadingRows rows={2} label="Loading your spending" />}>
          {(data) => (isZero(data.total) ? null : <SpendingGroups data={data} />)}
        </QueryView>
        <SpendProfilePanel />
      </div>
    </>
  );
}
