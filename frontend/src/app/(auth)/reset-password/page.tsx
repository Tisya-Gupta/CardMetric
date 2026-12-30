"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { Button, ButtonLink } from "@/components/ui/button";
import { Field, PasswordInput } from "@/components/ui/field";
import { Alert, Panel } from "@/components/ui/surface";
import { newPasswordSchema } from "@/schemas/account";
import { api, ApiError, errorMessage } from "@/services/api";

type Values = z.infer<typeof newPasswordSchema>;

function ResetPassword() {
  const token = useSearchParams().get("token") ?? "";
  const { register, handleSubmit, formState } = useForm<Values>({
    resolver: zodResolver(newPasswordSchema),
    defaultValues: { password: "" },
  });
  const reset = useMutation({
    mutationFn: ({ password }: Values) =>
      api("/auth/reset-password", { method: "POST", body: { token, password } }),
  });
  if (reset.isSuccess) {
    return (
      <Panel>
        <h1 className="text-2xl font-semibold">Password changed</h1>
        <p className="mt-1 mb-6 text-muted">You&apos;ve been logged out everywhere else.</p>
        <ButtonLink href="/login" className="w-full">
          Log in
        </ButtonLink>
      </Panel>
    );
  }
  const message =
    reset.error instanceof ApiError && reset.error.errors.length
      ? reset.error.errors[0].message
      : reset.error && errorMessage(reset.error);
  return (
    <Panel>
      <h1 className="text-2xl font-semibold">Choose a new password</h1>
      {(message || !token) && (
        <Alert tone="bad" role="alert" className="mt-4">
          {message ?? "This link is incomplete."}{" "}
          <Link href="/forgot-password" className="font-semibold underline">
            Request a new link
          </Link>
        </Alert>
      )}
      <form noValidate onSubmit={handleSubmit((values) => reset.mutate(values))} className="mt-6 space-y-5">
        <Field label="New password" hint="At least 10 characters" error={formState.errors.password?.message}>
          <PasswordInput autoComplete="new-password" {...register("password")} />
        </Field>
        <Button type="submit" className="w-full" loading={reset.isPending} disabled={!token}>
          Change password
        </Button>
      </form>
    </Panel>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense>
      <ResetPassword />
    </Suspense>
  );
}
