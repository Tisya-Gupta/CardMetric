"use client";

import { useState } from "react";
import { PageHeader } from "@/components/layout/page";
import { Button, ButtonLink } from "@/components/ui/button";
import { Field, Select } from "@/components/ui/field";
import { QueryView } from "@/components/ui/states";
import { EmptyState, LoadingRows, Panel } from "@/components/ui/surface";
import { useHeldCards } from "@/features/cards/use-cards";
import { STATUSES } from "@/features/transactions/status";
import { TransactionList } from "@/features/transactions/transaction-list";
import { useTransactions } from "@/features/transactions/use-transactions";

export default function Purchases() {
  const [card, setCard] = useState("");
  const [status, setStatus] = useState("");
  const cards = useHeldCards();
  const purchases = useTransactions({ card, status });
  const filtered = Boolean(card || status);
  return (
    <>
      <PageHeader
        title="Purchases"
        description="Purchases you recorded, with the rewards they should bring."
        action={
          <div className="flex flex-wrap gap-3">
            <ButtonLink variant="secondary" href="/receipts">
              Upload receipt
            </ButtonLink>
            <ButtonLink href="/purchases/new">Record purchase</ButtonLink>
          </div>
        }
      />
      <div className="mb-4 grid gap-4 sm:max-w-lg sm:grid-cols-2">
        <Field label="Card">
          <Select value={card} onChange={(event) => setCard(event.target.value)}>
            <option value="">All cards</option>
            {cards.data?.map((item) => (
              <option key={item.id} value={item.id}>
                {item.nickname ?? item.card.name}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Status">
          <Select value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="">Every status</option>
            {Object.entries(STATUSES).map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </Select>
        </Field>
      </div>
      <QueryView query={purchases} loading={<LoadingRows rows={4} label="Loading your purchases" />}>
        {({ pages }) => {
          const items = pages.flatMap((page) => page.items);
          if (!items.length) {
            return filtered ? (
              <EmptyState
                title="No purchase matches"
                action={
                  <Button
                    variant="secondary"
                    onClick={() => {
                      setCard("");
                      setStatus("");
                    }}
                  >
                    Clear filters
                  </Button>
                }
              />
            ) : (
              <EmptyState
                title="No purchases recorded yet"
                action={<ButtonLink href="/purchases/new">Record purchase</ButtonLink>}
              >
                Record what you bought. We save the rewards you should get and check them with you later.
              </EmptyState>
            );
          }
          return (
            <Panel>
              <TransactionList items={items} />
              {purchases.hasNextPage && (
                <Button
                  variant="secondary"
                  className="mt-5"
                  loading={purchases.isFetchingNextPage}
                  onClick={() => purchases.fetchNextPage()}
                >
                  Show more
                </Button>
              )}
            </Panel>
          );
        }}
      </QueryView>
    </>
  );
}
