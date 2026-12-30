"use client";

import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { PageHeader } from "@/components/layout/page";
import { ButtonLink } from "@/components/ui/button";
import { QueryView } from "@/components/ui/states";
import { EmptyState, LoadingRows } from "@/components/ui/surface";
import { useHeldCards } from "@/features/cards/use-cards";
import { useCategories, useComparison, type Scenario } from "@/features/purchases/use-purchases";
import { RecordForm } from "@/features/transactions/record-form";

const loading = <LoadingRows rows={4} label="Loading the form" />;

function Loader({ scenario, optionId }: { scenario?: Scenario; optionId?: string | null }) {
  const cards = useHeldCards();
  const categories = useCategories();
  return (
    <QueryView query={cards} loading={loading}>
      {(held) =>
        held.length ? (
          <QueryView query={categories} loading={loading}>
            {(list) => <RecordForm cards={held} categories={list} scenario={scenario} optionId={optionId} />}
          </QueryView>
        ) : (
          <EmptyState title="Add a card first" action={<ButtonLink href="/cards">Add a card</ButtonLink>}>
            Choose the cards you hold. CardMetric never asks for a card number.
          </EmptyState>
        )
      }
    </QueryView>
  );
}

function FromComparison({ id, optionId }: { id: string; optionId: string | null }) {
  const comparison = useComparison(id);
  return (
    <QueryView query={comparison} loading={loading}>
      {(scenario) => <Loader scenario={scenario} optionId={optionId} />}
    </QueryView>
  );
}

function Form() {
  const params = useSearchParams();
  const comparison = params.get("comparison");
  return comparison ? <FromComparison id={comparison} optionId={params.get("result")} /> : <Loader />;
}

export default function NewPurchase() {
  return (
    <>
      <PageHeader
        title="Record a purchase"
        crumbs={[{ label: "Purchases", href: "/purchases" }]}
        description="Enter what you really paid and the card you used. We save the rewards it should bring."
      />
      <Suspense fallback={loading}>
        <Form />
      </Suspense>
    </>
  );
}
