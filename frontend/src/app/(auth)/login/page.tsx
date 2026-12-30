"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { Alert, Panel } from "@/components/ui/surface";
import { LoginForm, type LoginValues } from "@/features/account/login-form";
import type { User } from "@/hooks/use-session";
import { safeNext } from "@/schemas/account";
import { api, ApiError, errorMessage } from "@/services/api";

function Login() {
  const router = useRouter();
  const client = useQueryClient();
  const next = useSearchParams().get("next");
  const login = useMutation({
    mutationFn: (body: LoginValues) => api<User>("/auth/login", { method: "POST", body }),
    onSuccess: (user) => {
      client.clear(); // nothing of an earlier session may be shown
      client.setQueryData(["me"], user);
      router.replace(safeNext(next, user.onboarded ? "/dashboard" : "/welcome"));
    },
  });
  const unverified = login.error instanceof ApiError && login.error.code === "EMAIL_NOT_VERIFIED";

  return (
    <Panel>
      <h1 className="text-2xl font-semibold">Log in</h1>
      {login.error && (
        <Alert tone={unverified ? "warn" : "bad"} role="alert" className="mt-4">
          {errorMessage(login.error)}
          {unverified && (
            <Link href="/verify-email" className="mt-1 block font-semibold underline">
              Send a new link
            </Link>
          )}
        </Alert>
      )}
      <LoginForm onSubmit={(values) => login.mutate(values)} loading={login.isPending || login.isSuccess} />
      <div className="mt-5 flex flex-wrap justify-between gap-2">
        <Link href="/forgot-password" className="py-1 font-semibold text-brand underline">
          Forgot your password?
        </Link>
        <Link href="/register" className="py-1 font-semibold text-brand underline">
          Create account
        </Link>
      </div>
    </Panel>
  );
}

export default function LoginPage() {
  return (
    <Suspense>
      <Login />
    </Suspense>
  );
}
