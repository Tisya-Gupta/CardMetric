"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Checkbox, Field, Input } from "@/components/ui/field";
import { Alert, Panel, PanelHeading } from "@/components/ui/surface";
import { useToast } from "@/components/ui/toast";
import type { User } from "@/hooks/use-session";
import { api, errorMessage } from "@/services/api";

/** Saves one section of the profile and refreshes everything that depends on it. */
export function useSaveUser(path: string, method: "PATCH" | "PUT", invalidate: string[] = []) {
  const client = useQueryClient();
  const toast = useToast();
  return useMutation({
    mutationFn: (body: unknown) => api<User>(path, { method, body }),
    onSuccess: (user) => {
      client.setQueryData(["me"], user);
      for (const key of invalidate) client.invalidateQueries({ queryKey: [key] });
      toast("Saved");
    },
  });
}

export function ProfileSettings({ user }: { user: User }) {
  const [name, setName] = useState(user.display_name);
  const save = useSaveUser("/users/me", "PATCH");
  return (
    <Panel>
      <PanelHeading>Profile</PanelHeading>
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate({ display_name: name });
        }}
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Name" error={save.error ? errorMessage(save.error) : undefined}>
            <Input value={name} onChange={(event) => setName(event.target.value)} autoComplete="name" />
          </Field>
          <Field label="Email">
            <Input value={user.email} disabled />
          </Field>
        </div>
        <Button type="submit" variant="secondary" loading={save.isPending} disabled={!name.trim()}>
          Save name
        </Button>
      </form>
    </Panel>
  );
}

const consents = [
  { key: "REWARD_REMINDERS", label: "Email me when rewards are due" },
  {
    key: "AI_NARRATION",
    label:
      "Reword explanations with a language model, if the operator has set one up. Calculations never use it.",
  },
] as const;

export function ConsentSettings({ user }: { user: User }) {
  const save = useSaveUser("/users/me/consents", "PUT");
  // Shows the new choice at once, while it is being saved.
  const [saving, setSaving] = useState<Record<string, boolean>>({});
  return (
    <Panel>
      <PanelHeading>Optional consents</PanelHeading>
      {save.error && (
        <Alert tone="bad" role="alert">
          {errorMessage(save.error)}
        </Alert>
      )}
      {consents.map(({ key, label }) => (
        <Checkbox
          key={key}
          label={label}
          checked={saving[key] ?? user.consents[key] ?? false}
          disabled={save.isPending}
          onChange={(event) => {
            const choice = { [key]: event.target.checked };
            setSaving(choice);
            save.mutate(choice, { onSettled: () => setSaving({}) });
          }}
        />
      ))}
    </Panel>
  );
}
