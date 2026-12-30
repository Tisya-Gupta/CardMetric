"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Schemas } from "@/services/api";

export type InsightSummary = Schemas["InsightSummary"];
export type Insight = Schemas["InsightResponse"];
export type Analysis = Schemas["AnalysisResponse"];

export function useInbox(dismissed: boolean) {
  return useQuery({
    queryKey: ["advisor", "inbox", dismissed],
    queryFn: ({ signal }) =>
      api<Schemas["InsightList"]>(`/advisor/recommendations?dismissed=${dismissed}`, { signal }),
  });
}

export function useInsight(id: string) {
  return useQuery({
    queryKey: ["advisor", "insight", id],
    queryFn: ({ signal }) => api<Insight>(`/advisor/recommendations/${id}`, { signal }),
  });
}

export function useAnalyse() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => api<Analysis>("/advisor/analyze", { method: "POST" }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["advisor"] }),
  });
}

export function useFeedback(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: { status: "SAVED" | "DISMISSED"; reason?: string | null }) =>
      api<Insight>(`/advisor/recommendations/${id}/feedback`, { method: "POST", body }),
    onSuccess: (insight) => {
      client.setQueryData(["advisor", "insight", id], insight);
      client.invalidateQueries({ queryKey: ["advisor", "inbox"] });
    },
  });
}
