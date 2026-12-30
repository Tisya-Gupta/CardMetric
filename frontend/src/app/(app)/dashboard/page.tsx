"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { ButtonLink } from "@/components/ui/button";
import { QueryView } from "@/components/ui/states";
import { Alert, EmptyState, LoadingRows, Panel, PanelHeading } from "@/components/ui/surface";
import { QuickCompare } from "@/features/dashboard/quick-compare";
import { ComparisonList } from "@/features/purchases/comparison-list";
import { TransactionList } from "@/features/transactions/transaction-list";
import { useMe } from "@/hooks/use-session";
import { plural } from "@/lib/format";
import { api, type Schemas } from "@/services/api";

type DashboardData = Schemas["DashboardResponse"];

const textLink = "inline-flex min-h-11 items-center font-semibold text-brand hover:underline";

function Overview({ data }: { data: DashboardData }) {
  if (data.cards_held === 0) {
    return (
      <EmptyState title="Add the cards you hold" action={<ButtonLink href="/cards">Add a card</ButtonLink>}>
        CardMetric then compares them for every purchase. It never asks for a card number.
      </EmptyState>
    );
  }
  return (
    <div className="space-y-6">
      <section className="rounded-xl bg-brand-soft p-5 ring-1 ring-brand/15 ring-inset sm:p-6">
        <h2 className="mb-4 text-lg font-semibold">What are you about to buy?</h2>
        <QuickCompare />
      </section>
      {data.cards_without_rules > 0 && (
        <Alert>
          {plural(data.cards_without_rules, "card")} in your profile{" "}
          {data.cards_without_rules === 1 ? "has" : "have"} no verified terms yet, so comparisons skip{" "}
          {data.cards_without_rules === 1 ? "it" : "them"}.{" "}
          <Link href="/cards" className="font-semibold underline">
            Review my cards
          </Link>
        </Alert>
      )}
      {data.to_check.count > 0 && (
        <Panel>
          <PanelHeading
            action={
              <Link href="/reward-verification" className={textLink}>
                Open verification
              </Link>
            }
          >
            {plural(data.to_check.count, "purchase")} to check
          </PanelHeading>
          <TransactionList items={data.to_check.items} />
        </Panel>
      )}
      <Panel>
        <PanelHeading
          action={
            data.recent_comparisons.length > 0 && (
              <Link href="/smart-purchase/history" className={textLink}>
                All comparisons
              </Link>
            )
          }
        >
          Recent comparisons
        </PanelHeading>
        {data.recent_comparisons.length ? (
          <ComparisonList items={data.recent_comparisons} />
        ) : (
          <p className="text-muted">Your comparisons appear here, so you can come back to them.</p>
        )}
      </Panel>
      {data.recent_purchases.length > 0 && (
        <Panel>
          <PanelHeading
            action={
              <Link href="/purchases" className={textLink}>
                All purchases
              </Link>
            }
          >
            Recent purchases
          </PanelHeading>
          <TransactionList items={data.recent_purchases} />
        </Panel>
      )}
    </div>
  );
}

export default function Dashboard() {
  const { data: user } = useMe();
  const dashboard = useQuery({
    queryKey: ["dashboard"],
    queryFn: ({ signal }) => api<DashboardData>("/dashboard", { signal }),
  });
  return (
    <>
      <h1 className="mb-6 text-2xl font-semibold sm:text-[1.75rem]">Hello, {user?.display_name}</h1>
      <QueryView query={dashboard} loading={<LoadingRows rows={3} label="Loading your dashboard" />}>
        {(data) => <Overview data={data} />}
      </QueryView>
    </>
  );
}
