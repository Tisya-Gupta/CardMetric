"use client";

import { notFound, useParams } from "next/navigation";
import { PageHeader } from "@/components/layout/page";
import { QueryView } from "@/components/ui/states";
import { LoadingRows } from "@/components/ui/surface";
import { useHeldCards } from "@/features/cards/use-cards";
import { useCategories, useComparison } from "@/features/purchases/use-purchases";
import { RecordForm } from "@/features/transactions/record-form";
import { useTransaction, type Transaction } from "@/features/transactions/use-transactions";
import { ApiError } from "@/services/api";

const loading = <LoadingRows rows={4} label="Loading the form" />;

function Form({ item }: { item: Transaction }) {
  const cards = useHeldCards();
  const categories = useCategories();
  return (
    <QueryView query={cards} loading={loading}>
      {(held) => (
        <QueryView query={categories} loading={loading}>
          {(list) =>
            item.comparison ? (
              <WithOffers id={item.comparison.scenario_id}>
                {(scenario) => (
                  <RecordForm cards={held} categories={list} existing={item} scenario={scenario} />
                )}
              </WithOffers>
            ) : (
              <RecordForm cards={held} categories={list} existing={item} />
            )
          }
        </QueryView>
      )}
    </QueryView>
  );
}

type Comparison = NonNullable<ReturnType<typeof useComparison>["data"]>;

function WithOffers({ id, children }: { id: string; children: (s: Comparison) => React.ReactNode }) {
  return (
    <QueryView query={useComparison(id)} loading={loading}>
      {children}
    </QueryView>
  );
}

export default function EditPurchase() {
  const { id } = useParams<{ id: string }>();
  const purchase = useTransaction(id);
  if (purchase.error instanceof ApiError && [404, 422].includes(purchase.error.status)) notFound();
  return (
    <>
      <PageHeader
        title="Edit purchase"
        crumbs={[
          { label: "Purchases", href: "/purchases" },
          { label: purchase.data?.merchant_name ?? "Purchase", href: `/purchases/${id}` },
        ]}
        description="The first expectation stays in the history. We add a new one for the corrected details."
      />
      <QueryView query={purchase} loading={loading}>
        {(item) => <Form item={item} />}
      </QueryView>
    </>
  );
}
