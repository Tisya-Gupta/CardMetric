"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { Button } from "@/components/ui/button";
import { Checkbox, Field, Input, PasswordInput } from "@/components/ui/field";
import { Alert, Panel } from "@/components/ui/surface";
import { LinkSent } from "@/features/account/link-sent";
import { applyServerErrors } from "@/lib/form-errors";
import { registerSchema } from "@/schemas/account";
import { api, type Schemas } from "@/services/api";

type Values = z.infer<typeof registerSchema>;

export default function Register() {
  const [formError, setFormError] = useState<string | null>(null);
  const { register, handleSubmit, setError, formState } = useForm<Values>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      display_name: "",
      email: "",
      password: "",
      age_confirmed: false,
      privacy_accepted: false,
      reward_reminders: false,
    },
  });
  const { errors } = formState;
  const submit = useMutation({
    mutationFn: (body: Values) => api<Schemas["LinkResponse"]>("/auth/register", { method: "POST", body }),
    onMutate: () => setFormError(null),
    onError: (error) =>
      setFormError(
        applyServerErrors(error, setError, [
          "display_name",
          "email",
          "password",
          "age_confirmed",
          "privacy_accepted",
        ]),
      ),
  });

  if (submit.data) return <LinkSent title="Check your email" result={submit.data} />;

  return (
    <Panel>
      <h1 className="text-2xl font-semibold">Create your account</h1>
      <p className="mt-1 text-muted">You&apos;ll never be asked for a card number.</p>
      <form noValidate onSubmit={handleSubmit((values) => submit.mutate(values))} className="mt-6 space-y-5">
        {formError && (
          <Alert tone="bad" role="alert">
            {formError}
          </Alert>
        )}
        <Field label="Name" error={errors.display_name?.message}>
          <Input autoComplete="name" {...register("display_name")} />
        </Field>
        <Field label="Email" error={errors.email?.message}>
          <Input type="email" autoComplete="email" {...register("email")} />
        </Field>
        <Field
          label="Password"
          hint="At least 10 characters. A few random words work well."
          error={errors.password?.message}
        >
          <PasswordInput autoComplete="new-password" {...register("password")} />
        </Field>
        <div>
          <Checkbox
            label="I'm 18 or older"
            error={errors.age_confirmed?.message}
            {...register("age_confirmed")}
          />
          <Checkbox
            label={
              <>
                I accept the{" "}
                <Link href="/privacy" className="font-semibold text-brand underline">
                  privacy notice
                </Link>{" "}
                and{" "}
                <Link href="/terms" className="font-semibold text-brand underline">
                  terms
                </Link>
              </>
            }
            error={errors.privacy_accepted?.message}
            {...register("privacy_accepted")}
          />
          <Checkbox label="Email me when rewards are due (optional)" {...register("reward_reminders")} />
        </div>
        <Button type="submit" className="w-full" loading={submit.isPending}>
          Create account
        </Button>
      </form>
      <p className="mt-5 text-center text-muted">
        Already have an account?{" "}
        <Link href="/login" className="font-semibold text-brand underline">
          Log in
        </Link>
      </p>
    </Panel>
  );
}
