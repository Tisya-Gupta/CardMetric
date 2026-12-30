"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { Button } from "@/components/ui/button";
import { Field, Input, PasswordInput } from "@/components/ui/field";
import { loginSchema } from "@/schemas/account";

export type LoginValues = z.infer<typeof loginSchema>;

export function LoginForm({
  onSubmit,
  loading,
}: {
  onSubmit: (values: LoginValues) => void;
  loading: boolean;
}) {
  const { register, handleSubmit, formState } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });
  return (
    <form noValidate onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-5">
      <Field label="Email" error={formState.errors.email?.message}>
        <Input type="email" autoComplete="email" {...register("email")} />
      </Field>
      <Field label="Password" error={formState.errors.password?.message}>
        <PasswordInput autoComplete="current-password" {...register("password")} />
      </Field>
      <Button type="submit" className="w-full" loading={loading}>
        Log in
      </Button>
    </form>
  );
}
