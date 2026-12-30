"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useToast } from "@/components/ui/toast";
import { api, query, type Schemas } from "@/services/api";

export type CardSummary = Schemas["CardSummary"];
export type CatalogueItem = Schemas["CatalogueItem"];
export type CardDetails = Schemas["CardDetails"];
export type UserCard = Schemas["UserCardResponse"];

export function useHeldCards() {
  return useQuery({ queryKey: ["cards"], queryFn: ({ signal }) => api<UserCard[]>("/cards", { signal }) });
}

export function useCatalogue(q: string, issuer: string) {
  return useQuery({
    queryKey: ["catalogue", q, issuer],
    queryFn: ({ signal }) =>
      api<Schemas["CatalogueResponse"]>(`/cards/catalog${query({ q, issuer })}`, { signal }),
    placeholderData: keepPreviousData,
  });
}

export function useCard(slug: string) {
  return useQuery({
    queryKey: ["card", slug],
    queryFn: ({ signal }) => api<CardDetails>(`/cards/catalog/${encodeURIComponent(slug)}`, { signal }),
  });
}

/** Everything that depends on which cards are held. */
export function useCardsChanged() {
  const client = useQueryClient();
  return () => {
    for (const key of ["cards", "catalogue", "card", "me", "dashboard", "insights", "advisor"]) {
      client.invalidateQueries({ queryKey: [key] });
    }
  };
}

type CardExtras = { nickname?: string | null; statement_day?: number | null };

export function useAddCard() {
  const changed = useCardsChanged();
  const toast = useToast();
  return useMutation({
    mutationFn: (body: { card_slug: string } & CardExtras) =>
      api<UserCard>("/cards", { method: "POST", body }),
    onSuccess: (card) => {
      changed();
      toast(`${card.card.name} added`);
    },
  });
}

export function useUpdateCard(id: string) {
  const changed = useCardsChanged();
  const toast = useToast();
  return useMutation({
    mutationFn: (body: CardExtras) => api<UserCard>(`/cards/${id}`, { method: "PATCH", body }),
    onSuccess: () => {
      changed();
      toast("Saved");
    },
  });
}

export function useRemoveCard() {
  const changed = useCardsChanged();
  const toast = useToast();
  return useMutation({
    mutationFn: (id: string) => api(`/cards/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      changed();
      toast("Card removed");
    },
  });
}
