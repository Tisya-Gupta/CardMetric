"use client";

import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, query, type Schemas } from "@/services/api";

export type Transaction = Schemas["TransactionResponse"];
export type TransactionSummary = Schemas["TransactionSummary"];
export type Report = Schemas["ReportResponse"];
export type Reply = "YES" | "NO" | "NOT_SURE";

/** Recorded purchases also change limits, used offers and everything built on them. */
const AFFECTED = ["purchases", "audit", "dashboard", "limits", "insights", "advisor", "receipts", "receipt"];

function useStore() {
  const client = useQueryClient();
  return (transaction?: Transaction) => {
    if (transaction) client.setQueryData(["purchase", transaction.id], transaction);
    client.invalidateQueries({
      predicate: ({ queryKey }) =>
        AFFECTED.includes(String(queryKey[0])) ||
        (queryKey[0] === "purchase" && queryKey[1] !== transaction?.id),
    });
  };
}

export function useTransactions(filters: { card: string; status: string }) {
  return useInfiniteQuery({
    queryKey: ["purchases", filters],
    queryFn: ({ pageParam, signal }) =>
      api<Schemas["TransactionPage"]>(
        `/transactions${query({ card_id: filters.card, status: filters.status, before: pageParam })}`,
        { signal },
      ),
    initialPageParam: null as string | null,
    getNextPageParam: (page) => page.next_before,
  });
}

export function useTransaction(id: string) {
  return useQuery({
    queryKey: ["purchase", id],
    queryFn: ({ signal }) => api<Transaction>(`/transactions/${id}`, { signal }),
  });
}

export function useAudit() {
  return useQuery({
    queryKey: ["audit"],
    queryFn: ({ signal }) => api<Schemas["AuditResponse"]>("/reconciliations", { signal }),
  });
}

/** Saves a new purchase, confirms a receipt, or changes an existing purchase when an id is given. */
export function useSaveTransaction({ id, receipt }: { id?: string; receipt?: string }) {
  const path = id ? `/transactions/${id}` : receipt ? `/receipts/${receipt}/confirm` : "/transactions";
  const store = useStore();
  return useMutation({
    mutationFn: (body: unknown) => api<Transaction>(path, { method: id ? "PATCH" : "POST", body }),
    onSuccess: store,
  });
}

export function useDeleteTransaction(id: string) {
  const store = useStore();
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => api(`/transactions/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      client.removeQueries({ queryKey: ["purchase", id] });
      store();
    },
  });
}

export type Entry = "actual-rewards" | "adjustments";

export function useAddEntry(id: string, kind: Entry) {
  const store = useStore();
  return useMutation({
    mutationFn: (body: unknown) => api<Transaction>(`/transactions/${id}/${kind}`, { method: "POST", body }),
    onSuccess: store,
  });
}

export function useRemoveEntry(id: string, kind: Entry) {
  const store = useStore();
  return useMutation({
    mutationFn: (entryId: string) =>
      api<Transaction>(`/transactions/${id}/${kind}/${entryId}`, { method: "DELETE" }),
    onSuccess: store,
  });
}

export function useReply() {
  const store = useStore();
  return useMutation({
    mutationFn: ({ report, answers }: { report: string; answers: Record<string, Reply> }) =>
      api<Transaction>(`/reconciliations/${report}/answers`, { method: "POST", body: { answers } }),
    onSuccess: store,
  });
}

export function useCheckAgain(id: string) {
  const store = useStore();
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => api<Report>("/reconciliations", { method: "POST", body: { transaction_id: id } }),
    onSuccess: () => {
      store();
      return client.invalidateQueries({ queryKey: ["purchase", id] });
    },
  });
}
