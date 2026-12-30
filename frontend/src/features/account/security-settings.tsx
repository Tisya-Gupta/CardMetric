"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, PasswordInput } from "@/components/ui/field";
import { Alert, Panel, PanelHeading } from "@/components/ui/surface";
import { useToast } from "@/components/ui/toast";
import { applyServerErrors } from "@/lib/form-errors";
import { changePasswordSchema } from "@/schemas/account";
import { api, ApiError, errorMessage } from "@/services/api";

type Values = z.infer<typeof changePasswordSchema>;

export function PasswordSettings() {
  const toast = useToast();
  const [formError, setFormError] = useState<string | null>(null);
  const { register, handleSubmit, setError, reset, formState } = useForm<Values>({
    resolver: zodResolver(changePasswordSchema),
    defaultValues: { current_password: "", new_password: "" },
  });
  const save = useMutation({
    mutationFn: (body: Values) => api("/users/me/password", { method: "POST", body }),
    onMutate: () => setFormError(null),
    onSuccess: () => {
      reset();
      toast("Password changed");
    },
    onError: (error) =>
      setFormError(applyServerErrors(error, setError, ["current_password", "new_password"])),
  });
  return (
    <Panel>
      <PanelHeading>Password</PanelHeading>
      <form noValidate onSubmit={handleSubmit((values) => save.mutate(values))} className="space-y-4">
        {formError && (
          <Alert tone="bad" role="alert">
            {formError}
          </Alert>
        )}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Current password" error={formState.errors.current_password?.message}>
            <PasswordInput autoComplete="current-password" {...register("current_password")} />
          </Field>
          <Field
            label="New password"
            hint="At least 10 characters"
            error={formState.errors.new_password?.message}
          >
            <PasswordInput autoComplete="new-password" {...register("new_password")} />
          </Field>
        </div>
        <Button type="submit" variant="secondary" loading={save.isPending}>
          Change password
        </Button>
      </form>
    </Panel>
  );
}

export function DownloadData() {
  return (
    <Panel>
      <PanelHeading>Download my data</PanelHeading>
      <p className="mb-4 max-w-prose text-muted">
        One file (JSON) with everything stored about you: profile, consents, cards, comparisons, purchases,
        checks and advice.
      </p>
      {/* A normal link, so the browser saves the file itself. */}
      <a
        href="/api/v1/users/me/export"
        download="cardmetric-data.json"
        className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-line-strong bg-surface px-4 py-2 text-[0.9375rem] font-semibold hover:bg-sunken"
      >
        <Download className="size-4" aria-hidden />
        Download my data
      </a>
    </Panel>
  );
}

export function DeleteAccount() {
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const remove = useMutation({
    mutationFn: () => api("/users/me/deletion", { method: "POST", body: { password } }),
    // A full page load also clears personal data held in memory.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    onSuccess: () => window.location.assign("/"),
  });
  const message =
    remove.error instanceof ApiError && remove.error.errors.length
      ? remove.error.errors[0].message
      : remove.error && errorMessage(remove.error);
  return (
    <Panel>
      <PanelHeading>Delete account</PanelHeading>
      <p className="mb-4 max-w-prose text-muted">
        Removes your cards, comparisons, purchases and everything else you saved. This can&apos;t be undone.
      </p>
      <Button variant="danger" onClick={() => setOpen(true)}>
        Delete my account
      </Button>
      <Dialog
        open={open}
        onOpenChange={setOpen}
        title="Delete your account?"
        description="All your records are removed at once. Enter your password to confirm."
      >
        <form
          className="space-y-5"
          onSubmit={(event) => {
            event.preventDefault();
            remove.mutate();
          }}
        >
          <Field label="Password" error={message ?? undefined}>
            <PasswordInput
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
            />
          </Field>
          <div className="flex flex-wrap justify-end gap-3">
            <Button variant="secondary" onClick={() => setOpen(false)}>
              Keep my account
            </Button>
            <Button type="submit" variant="danger" loading={remove.isPending} disabled={!password}>
              Delete everything
            </Button>
          </div>
        </form>
      </Dialog>
    </Panel>
  );
}
