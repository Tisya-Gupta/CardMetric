"use client";

import { PageHeader } from "@/components/layout/page";
import { Button, ButtonLink } from "@/components/ui/button";
import { QueryView } from "@/components/ui/states";
import { EmptyState, LoadingRows, Panel } from "@/components/ui/surface";
import { ComparisonList } from "@/features/purchases/comparison-list";
import { useComparisons } from "@/features/purchases/use-purchases";

export default function PastComparisons() {
  const comparisons = useComparisons();
  return (
    <>
      <PageHeader
        crumbs={[{ label: "Smart Purchase", href: "/smart-purchase" }]}
        title="Past comparisons"
        description="Results stay exactly as they were calculated, even when a bank changes its rules later."
      />
      <QueryView query={comparisons} loading={<LoadingRows rows={4} label="Loading comparisons" />}>
        {({ pages }) => {
          const items = pages.flatMap((page) => page.items);
          return items.length ? (
            <Panel>
              <ComparisonList items={items} />
              {comparisons.hasNextPage && (
                <Button
                  variant="secondary"
                  className="mt-6"
                  loading={comparisons.isFetchingNextPage}
                  onClick={() => comparisons.fetchNextPage()}
                >
                  Load more
                </Button>
              )}
            </Panel>
          ) : (
            <EmptyState
              title="No comparisons yet"
              action={<ButtonLink href="/smart-purchase">Compare a purchase</ButtonLink>}
            />
          );
        }}
      </QueryView>
    </>
  );
}
