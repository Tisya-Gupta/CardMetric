"use client";

import { Suspense } from "react";
import { PageHeader } from "@/components/layout/page";
import { ButtonLink } from "@/components/ui/button";
import { QueryView } from "@/components/ui/states";
import { EmptyState, LoadingRows } from "@/components/ui/surface";
import { useHeldCards } from "@/features/cards/use-cards";
import { CompareForm } from "@/features/purchases/compare-form";
import { useCategories } from "@/features/purchases/use-purchases";

function Loader() {
  const cards = useHeldCards();
  const categories = useCategories();
  const loading = <LoadingRows rows={4} label="Loading the form" />;
  return (
    <QueryView query={cards} loading={loading}>
      {(held) =>
        held.length ? (
          <QueryView query={categories} loading={loading}>
            {(list) => <CompareForm cards={held} categories={list} />}
          </QueryView>
        ) : (
          <EmptyState title="Add a card first" action={<ButtonLink href="/cards">Add a card</ButtonLink>}>
            CardMetric compares the cards you hold. It never asks for a card number.
          </EmptyState>
        )
      }
    </QueryView>
  );
}

export default function SmartPurchase() {
  return (
    <>
      <PageHeader
        title="What are you about to buy?"
        description="Compare your cards before you pay. You pay on the shop's site or at its counter as usual."
        action={
          <ButtonLink variant="secondary" href="/smart-purchase/history">
            Past comparisons
          </ButtonLink>
        }
      />
      <Suspense fallback={<LoadingRows rows={4} label="Loading the form" />}>
        <Loader />
      </Suspense>
    </>
  );
}
