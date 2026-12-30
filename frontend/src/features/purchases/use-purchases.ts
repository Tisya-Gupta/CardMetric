"use client";

import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, query, type Schemas } from "@/services/api";

export type Scenario = Schemas["ScenarioResponse"];
export type Option = Schemas["OptionResponse"];
export type Explanation = Schemas["ExplanationResponse"];
export type RankingName = keyof Schemas["RankingsResponse"];
export type Merchant = Schemas["MerchantResponse"];

export function useMerchants(q: string) {
  return useQuery({
    queryKey: ["merchants", q],
    queryFn: ({ signal }) => api<Merchant[]>(`/merchants${query({ q })}`, { signal }),
    staleTime: 5 * 60_000,
  });
}

export function useCategories() {
  return useQuery({
    queryKey: ["categories"],
    queryFn: ({ signal }) => api<Schemas["CategoryResponse"][]>("/categories", { signal }),
    staleTime: Infinity,
  });
}

export function useLimits(on: string) {
  return useQuery({
    queryKey: ["limits", on],
    queryFn: ({ signal }) => api<Schemas["LimitResponse"][]>(`/purchases/limits${query({ on })}`, { signal }),
    enabled: Boolean(on),
  });
}

function useStoreScenario() {
  const client = useQueryClient();
  return (scenario: Scenario) => {
    client.setQueryData(["comparison", scenario.id], scenario);
    client.invalidateQueries({ queryKey: ["comparisons"] });
    client.invalidateQueries({ queryKey: ["dashboard"] });
  };
}

export function useCompare() {
  const store = useStoreScenario();
  return useMutation({
    mutationFn: (body: unknown) => api<Scenario>("/purchases/compare", { method: "POST", body }),
    onSuccess: store,
  });
}

export function useAnswer(scenarioId: string) {
  const store = useStoreScenario();
  const client = useQueryClient();
  return useMutation({
    mutationFn: (answers: Record<string, boolean>) =>
      api<Scenario>(`/purchases/${scenarioId}/answers`, { method: "POST", body: { answers } }),
    onSuccess: (scenario) => {
      store(scenario);
      client.invalidateQueries({ queryKey: ["me"] });
      client.invalidateQueries({ queryKey: ["comparison", scenarioId] });
    },
  });
}

export function useComparison(id: string) {
  return useQuery({
    queryKey: ["comparison", id],
    queryFn: ({ signal }) => api<Scenario>(`/purchases/${id}`, { signal }),
  });
}

export function useComparisons() {
  return useInfiniteQuery({
    queryKey: ["comparisons"],
    queryFn: ({ pageParam, signal }) =>
      api<Schemas["ScenarioPage"]>(`/purchases/history${query({ before: pageParam })}`, { signal }),
    initialPageParam: null as string | null,
    getNextPageParam: (page) => page.next_before,
  });
}

export function useExplanation(scenarioId: string, optionId: string) {
  return useQuery({
    queryKey: ["explanation", optionId],
    queryFn: ({ signal }) =>
      api<Explanation>(`/purchases/${scenarioId}/options/${optionId}/explanation`, { signal }),
    staleTime: Infinity,
  });
}

export function useReword(scenarioId: string, optionId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () =>
      api<Explanation>(`/purchases/${scenarioId}/options/${optionId}/reword`, { method: "POST" }),
    onSuccess: (data) => client.setQueryData(["explanation", optionId], data),
  });
}
