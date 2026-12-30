"use client";

import Link from "next/link";
import { PageHeader } from "@/components/layout/page";
import { ConfirmButton } from "@/components/ui/dialog";
import { QueryView } from "@/components/ui/states";
import { Badge, EmptyState, LoadingRows, Panel, PanelHeading } from "@/components/ui/surface";
import { AddCardButton, EditCardButton } from "@/features/cards/card-dialog";
import { CardIdentity, VerificationBadge } from "@/features/cards/card-identity";
import { Catalogue } from "@/features/cards/catalogue";
import { useHeldCards, useRemoveCard, type CardSummary } from "@/features/cards/use-cards";

function DetailsLink({ card }: { card: CardSummary }) {
  return (
    <Link
      href={`/cards/${card.slug}`}
      className="inline-flex min-h-11 items-center rounded-lg px-3 text-[0.9375rem] font-semibold text-brand hover:bg-brand-soft"
    >
      Terms<span className="sr-only"> of {card.name}</span>
    </Link>
  );
}

const rowClass = "flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-4";

export default function MyCards() {
  const held = useHeldCards();
  const remove = useRemoveCard();
  return (
    <>
      <PageHeader
        title="My Cards"
        description="Tell CardMetric which cards you hold so it can compare them. It never asks for a card number."
      />
      <div className="space-y-6">
        <Panel>
          <PanelHeading>Your cards</PanelHeading>
          <QueryView query={held} loading={<LoadingRows rows={2} label="Loading your cards" />}>
            {(cards) =>
              cards.length ? (
                <ul className="-my-4 divide-y divide-line" aria-label="Your cards">
                  {cards.map((item) => (
                    <li key={item.id} className={rowClass}>
                      <CardIdentity card={item.card} nickname={item.nickname}>
                        <p className="mt-1 flex flex-wrap items-center gap-2">
                          <VerificationBadge verification={item.card.verification} />
                          {item.statement_day && (
                            <span className="text-sm text-muted">Statement day {item.statement_day}</span>
                          )}
                        </p>
                      </CardIdentity>
                      <div className="flex flex-wrap items-center">
                        <DetailsLink card={item.card} />
                        <EditCardButton held={item} />
                        <ConfirmButton
                          trigger={
                            <>
                              Remove<span className="sr-only"> {item.card.name}</span>
                            </>
                          }
                          title={`Remove ${item.card.name}?`}
                          description="It will no longer be compared. Purchases you recorded with it stay in your history."
                          confirmLabel="Remove card"
                          onConfirm={() => remove.mutateAsync(item.id)}
                        />
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState title="You have not added any cards">Add a card to start comparing.</EmptyState>
              )
            }
          </QueryView>
        </Panel>
        <Panel>
          <PanelHeading>Add a card</PanelHeading>
          <Catalogue>
            {(card) => (
              <div className={rowClass}>
                <CardIdentity card={card}>
                  {card.summary && <p className="text-sm">{card.summary}</p>}
                  <p className="mt-1">
                    <VerificationBadge verification={card.verification} />
                  </p>
                </CardIdentity>
                <div className="flex items-center gap-2">
                  <DetailsLink card={card} />
                  {card.held_card_id ? (
                    <Badge tone="brand">In your cards</Badge>
                  ) : (
                    <AddCardButton card={card} />
                  )}
                </div>
              </div>
            )}
          </Catalogue>
        </Panel>
      </div>
    </>
  );
}
