"use client";

import { Search } from "lucide-react";
import { useDeferredValue, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Field, Input, Select } from "@/components/ui/field";
import { QueryView } from "@/components/ui/states";
import { EmptyState, LoadingRows } from "@/components/ui/surface";
import { useCatalogue, type CatalogueItem } from "./use-cards";

/** Searchable catalogue. The caller decides what each row looks like. */
export function Catalogue({ children }: { children: (card: CatalogueItem) => ReactNode }) {
  const [text, setText] = useState("");
  const [issuer, setIssuer] = useState("");
  const search = useDeferredValue(text.trim());
  const catalogue = useCatalogue(search, issuer);

  return (
    <>
      <div className="mb-4 grid gap-4 sm:grid-cols-[1fr_14rem]">
        <Field label="Search cards">
          <div className="relative">
            <Search className="pointer-events-none absolute top-3 left-3 size-5 text-muted" aria-hidden />
            <Input
              type="search"
              className="pl-10"
              placeholder="Card or bank name"
              maxLength={80}
              value={text}
              onChange={(event) => setText(event.target.value)}
            />
          </div>
        </Field>
        <Field label="Bank">
          <Select value={issuer} onChange={(event) => setIssuer(event.target.value)}>
            <option value="">All banks</option>
            {catalogue.data?.issuers.map((item) => (
              <option key={item.short_code} value={item.short_code}>
                {item.name}
              </option>
            ))}
          </Select>
        </Field>
      </div>
      <QueryView query={catalogue} loading={<LoadingRows rows={5} label="Loading cards" />}>
        {({ items }) =>
          items.length ? (
            <ul className="divide-y divide-line" aria-label="Card catalogue">
              {items.map((card) => (
                <li key={card.slug}>{children(card)}</li>
              ))}
            </ul>
          ) : (
            <EmptyState
              title="No card matches your search"
              action={
                <Button
                  variant="secondary"
                  onClick={() => {
                    setText("");
                    setIssuer("");
                  }}
                >
                  Clear search
                </Button>
              }
            >
              Check the spelling or clear the bank filter.
            </EmptyState>
          )
        }
      </QueryView>
    </>
  );
}
