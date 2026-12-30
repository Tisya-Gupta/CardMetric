"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";
import { Alert, Panel } from "@/components/ui/surface";
import { emailSchema } from "@/schemas/account";
import { api, errorMessage, type Schemas } from "@/services/api";
import { LinkSent } from "./link-sent";

type Values = z.infer<typeof emailSchema>;

/** Asks for an address and requests a verification or reset link. */
export function EmailForm({
  title,
  intro,
  path,
  submitLabel,
}: {
  title: string;
  intro: string;
  path: "/auth/resend-verification" | "/auth/forgot-password";
  submitLabel: string;
}) {
  const { register, handleSubmit, formState } = useForm<Values>({
    resolver: zodResolver(emailSchema),
    defaultValues: { email: "" },
  });
  const send = useMutation({
    mutationFn: (body: Values) => api<Schemas["LinkResponse"]>(path, { method: "POST", body }),
  });
  if (send.data) return <LinkSent title="Check your email" result={send.data} />;
  return (
    <Panel>
      <h1 className="text-2xl font-semibold">{title}</h1>
      <p className="mt-1 text-muted">{intro}</p>
      {send.error && (
        <Alert tone="bad" role="alert" className="mt-4">
          {errorMessage(send.error)}
        </Alert>
      )}
      <form noValidate onSubmit={handleSubmit((values) => send.mutate(values))} className="mt-6 space-y-5">
        <Field label="Email" error={formState.errors.email?.message}>
          <Input type="email" autoComplete="email" {...register("email")} />
        </Field>
        <Button type="submit" className="w-full" loading={send.isPending}>
          {submitLabel}
        </Button>
      </form>
    </Panel>
  );
}
