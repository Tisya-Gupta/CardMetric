"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useToast } from "@/components/ui/toast";
import { api, type Schemas } from "@/services/api";

export type Insights = Schemas["InsightsResponse"];
export type Spending = Schemas["SpendingAnalysisResponse"];
export type SpendProfile = Schemas["SpendProfileResponse"];
export type Months = "3" | "6" | "12";

export function useInsights(months: Months) {
  return useQuery({
    queryKey: ["insights", "cards", months],
    queryFn: ({ signal }) => api<Insights>(`/portfolio/insights?months=${months}`, { signal }),
    placeholderData: keepPreviousData,
  });
}

export function useSpending(months: Months) {
  return useQuery({
    queryKey: ["insights", "spending", months],
    queryFn: ({ signal }) => api<Spending>(`/portfolio/spending-analysis?months=${months}`, { signal }),
    placeholderData: keepPreviousData,
  });
}

export function useSpendProfile() {
  return useQuery({
    queryKey: ["spend-profile"],
    queryFn: ({ signal }) => api<SpendProfile>("/portfolio/spend-profile", { signal }),
  });
}

export function useSaveSpendProfile() {
  const client = useQueryClient();
  const toast = useToast();
  return useMutation({
    mutationFn: (amounts: Record<string, string>) =>
      api<SpendProfile>("/portfolio/spend-profile", { method: "PUT", body: { amounts } }),
    onSuccess: (profile) => {
      client.setQueryData(["spend-profile"], profile);
      client.invalidateQueries({ queryKey: ["insights"] });
      toast("Monthly spending saved");
    },
  });
}
