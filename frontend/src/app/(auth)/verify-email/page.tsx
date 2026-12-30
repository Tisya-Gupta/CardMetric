"use client";

import { useMutation } from "@tanstack/react-query";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef } from "react";
import { ButtonLink } from "@/components/ui/button";
import { Panel, Skeleton } from "@/components/ui/surface";
import { EmailForm } from "@/features/account/email-form";
import { api } from "@/services/api";

function VerifyEmail() {
  const token = useSearchParams().get("token");
  const started = useRef(false);
  const verify = useMutation({
    mutationFn: (value: string) => api("/auth/verify-email", { method: "POST", body: { token: value } }),
  });
  const { mutate } = verify;

  useEffect(() => {
    if (!token || started.current) return;
    started.current = true; // links work once, so never send the request twice
    mutate(token);
  }, [token, mutate]);

  if (!token || verify.isError) {
    return (
      <EmailForm
        title={token ? "This link no longer works" : "Confirm your email"}
        intro={
          token
            ? "It has expired or was already used. If you've confirmed before, just log in. Otherwise request a new link."
            : "Enter your email to get a new confirmation link."
        }
        path="/auth/resend-verification"
        submitLabel="Send a new link"
      />
    );
  }
  if (!verify.isSuccess) {
    return (
      <Panel role="status">
        <p className="font-semibold">Confirming your email</p>
        <Skeleton className="mt-4 h-11" />
      </Panel>
    );
  }
  return (
    <Panel>
      <h1 className="text-2xl font-semibold">Email confirmed</h1>
      <p className="mt-1 mb-6 text-muted">Your account is ready.</p>
      <ButtonLink href="/login" className="w-full">
        Log in
      </ButtonLink>
    </Panel>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense>
      <VerifyEmail />
    </Suspense>
  );
}
