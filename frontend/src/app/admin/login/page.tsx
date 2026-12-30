"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { Brand } from "@/components/layout/brand";
import { Alert, Panel } from "@/components/ui/surface";
import { LoginForm, type LoginValues } from "@/features/account/login-form";
import type { Admin } from "@/features/admin/use-admin";
import { api, errorMessage } from "@/services/api";

export default function AdminLogin() {
  const router = useRouter();
  const client = useQueryClient();
  const login = useMutation({
    mutationFn: (body: LoginValues) => api<Admin>("/admin/auth/login", { method: "POST", body }),
    onSuccess: (admin) => {
      client.removeQueries({ queryKey: ["admin"] });
      client.clear(); // nothing of an earlier session may be shown
      client.setQueryData(["admin", "me"], admin);
      router.push("/admin");
    },
  });
  return (
    <main
      id="main"
      className="mx-auto flex min-h-dvh w-full max-w-md flex-col justify-center gap-6 px-4 py-10"
    >
      <Brand href="/" />
      <Panel>
        <h1 className="text-2xl font-semibold">Administration</h1>
        <p className="mt-1 text-muted">For CardMetric staff. Customer accounts do not work here.</p>
        {login.error && (
          <Alert tone="bad" role="alert" className="mt-4">
            {errorMessage(login.error)}
          </Alert>
        )}
        <LoginForm onSubmit={(values) => login.mutate(values)} loading={login.isPending} />
      </Panel>
    </main>
  );
}
