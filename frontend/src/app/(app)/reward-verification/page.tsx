"use client";

import { PageHeader } from "@/components/layout/page";
import { ButtonLink } from "@/components/ui/button";
import { QueryView } from "@/components/ui/states";
import { EmptyState, LoadingRows, Panel } from "@/components/ui/surface";
import { GROUPS } from "@/features/transactions/status";
import { TransactionList } from "@/features/transactions/transaction-list";
import { useAudit } from "@/features/transactions/use-transactions";
import { plural } from "@/lib/format";

export default function RewardVerification() {
  const audit = useAudit();
  return (
    <>
      <PageHeader
        title="Reward verification"
        description="We compare what arrived with what the card's published terms say, and look for the reason when they differ."
        action={
          <ButtonLink variant="secondary" href="/purchases/new">
            Record purchase
          </ButtonLink>
        }
      />
      <QueryView query={audit} loading={<LoadingRows rows={4} label="Loading your checks" />}>
        {({ total, groups }) => {
          if (!total) {
            return (
              <EmptyState
                title="Nothing to verify yet"
                action={<ButtonLink href="/purchases/new">Record purchase</ButtonLink>}
              >
                Record a purchase first. When its rewards arrive, enter them here and we check them.
              </EmptyState>
            );
          }
          const shown = groups.filter((group) => group.count);
          return (
            <>
              <nav aria-label="Groups" className="mb-6 flex flex-wrap gap-2">
                {shown.map((group) => (
                  <a
                    key={group.key}
                    href={`#${group.key}`}
                    className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-line bg-surface px-3 text-[0.9375rem] font-medium hover:border-brand"
                  >
                    <span className="figures text-lg font-semibold">{group.count}</span>
                    {GROUPS[group.key].title}
                  </a>
                ))}
              </nav>
              <div className="space-y-6">
                {shown.map((group) => (
                  <Panel key={group.key} id={group.key} aria-labelledby={`${group.key}-title`}>
                    <h2 id={`${group.key}-title`} className="text-lg font-semibold">
                      {GROUPS[group.key].title}
                    </h2>
                    <p className="mb-5 text-muted">{GROUPS[group.key].about}</p>
                    <TransactionList items={group.items} />
                    {group.count > group.items.length && (
                      <p className="mt-5 text-sm text-muted">
                        {plural(group.count - group.items.length, "older purchase")} under Purchases.
                      </p>
                    )}
                  </Panel>
                ))}
              </div>
            </>
          );
        }}
      </QueryView>
    </>
  );
}
