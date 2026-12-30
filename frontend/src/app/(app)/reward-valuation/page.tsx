"use client";

import { Suspense } from "react";
import { PageHeader } from "@/components/layout/page";
import { ButtonLink } from "@/components/ui/button";
import { QueryView } from "@/components/ui/states";
import { EmptyState, LoadingRows } from "@/components/ui/surface";
import { useHeldCards } from "@/features/cards/use-cards";
import { Calculator } from "@/features/valuation/calculator";
import { useMe } from "@/hooks/use-session";

function Loader() {
  const { data: user } = useMe();
  const held = useHeldCards();
  return (
    <QueryView query={held} loading={<LoadingRows rows={3} label="Loading your cards" />}>
      {(cards) =>
        user && cards.some((item) => item.card.verification.state !== "NOT_VERIFIED") ? (
          <Calculator user={user} cards={cards} />
        ) : (
          <EmptyState
            title={cards.length ? "None of your cards has verified terms yet" : "Add a card first"}
            action={<ButtonLink href="/cards">{cards.length ? "Review my cards" : "Add a card"}</ButtonLink>}
          >
            Points can be valued once we have checked how a card lets you redeem them.
          </EmptyState>
        )
      }
    </QueryView>
  );
}

export default function RewardValuation() {
  return (
    <>
      <PageHeader title="What are your points worth?" />
      <Suspense fallback={<LoadingRows rows={3} />}>
        <Loader />
      </Suspense>
    </>
  );
}
