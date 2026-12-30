"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useToast } from "@/components/ui/toast";
import { api, ApiError, type Schemas } from "@/services/api";

export type Admin = Schemas["AdminResponse"];
export type Version = Schemas["VersionDetails"];
export type Content = Version["content"];
export type Citation = Schemas["CitationResponse"];
export type Candidate = Schemas["CandidateResponse"];

export function useAdmin() {
  return useQuery({
    queryKey: ["admin", "me"],
    queryFn: ({ signal }) =>
      api<Admin>("/admin/auth/me", { signal }).catch((error) => {
        if (error instanceof ApiError && error.status === 401) return null;
        throw error;
      }),
    staleTime: 60_000,
  });
}

export const hasRole = (admin: Admin | null | undefined, role: "EDITOR" | "REVIEWER") =>
  Boolean(admin && (admin.roles.includes(role) || admin.roles.includes("SUPERADMIN")));

/** GET an admin resource. The path is the cache key. */
export function useAdminData<T>(path: string) {
  return useQuery({
    queryKey: ["admin", path],
    queryFn: ({ signal }) => api<T>(`/admin${path}`, { signal }),
  });
}

/** Any admin change refreshes every admin screen: the lists are small and must never look outdated. */
export function useAdminAction<T, V = void>(
  request: (value: V) => { path: string; method?: "POST" | "PUT" | "PATCH" | "DELETE"; body?: unknown },
  message?: string,
) {
  const client = useQueryClient();
  const toast = useToast();
  return useMutation({
    mutationFn: (value: V) => {
      const { path, method = "POST", body } = request(value);
      return api<T>(`/admin${path}`, { method, body });
    },
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ["admin"] });
      if (message) toast(message);
    },
  });
}
