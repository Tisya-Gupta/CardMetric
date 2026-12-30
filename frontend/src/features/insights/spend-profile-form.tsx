"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, RupeeInput } from "@/components/ui/field";
import { QueryView } from "@/components/ui/states";
import { Alert, LoadingRows, Panel, PanelHeading } from "@/components/ui/surface";
import { formatINR } from "@/lib/format";
import { applyServerErrors } from "@/lib/form-errors";
import { spendProfileSchema, toAmounts, type SpendProfileValues } from "@/schemas/spend-profile";
import { useSaveSpendProfile, useSpendProfile, type SpendProfile } from "./use-insights";

export function SpendProfileForm({ profile, onDone }: { profile: SpendProfile; onDone: () => void }) {
  const save = useSaveSpendProfile();
  const [message, setMessage] = useState<string | null>(null);
  const { register, handleSubmit, setError, formState } = useForm<SpendProfileValues>({
    resolver: zodResolver(spendProfileSchema),
    defaultValues: {
      amounts: Object.fromEntries(
        profile.categories.map((item) => [item.category, item.monthly_amount?.replace(/\.00$/, "") ?? ""]),
      ),
    },
  });
  const groups = [...new Set(profile.categories.map((item) => item.group_label))];
  const submit = handleSubmit(async (values) => {
    setMessage(null);
    try {
      await save.mutateAsync(toAmounts(values));
      onDone();
    } catch (error) {
      const fields = profile.categories.map((item) => `amounts.${item.category}` as const);
      setMessage(applyServerErrors(error, setError, fields));
    }
  });
  return (
    <form noValidate onSubmit={submit} className="space-y-6">
      {message && (
        <Alert tone="bad" role="alert">
          {message}
        </Alert>
      )}
      {groups.map((group) => (
        <fieldset key={group}>
          <legend className="mb-3 font-semibold">{group}</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            {profile.categories
              .filter((item) => item.group_label === group)
              .map((item) => (
                <Field
                  key={item.category}
                  label={item.label}
                  error={formState.errors.amounts?.[item.category]?.message}
                >
                  <RupeeInput {...register(`amounts.${item.category}`)} />
                </Field>
              ))}
          </div>
        </fieldset>
      ))}
      <Button type="submit" loading={save.isPending} className="w-full">
        Save monthly spending
      </Button>
    </form>
  );
}

export function SpendProfilePanel() {
  const profile = useSpendProfile();
  const [editing, setEditing] = useState(false);
  return (
    <Panel>
      <QueryView query={profile} loading={<LoadingRows rows={1} label="Loading your monthly spending" />}>
        {(data) => {
          const entered = data.categories.filter((item) => item.monthly_amount);
          return (
            <>
              <PanelHeading
                action={
                  <Button variant="secondary" onClick={() => setEditing(true)}>
                    {entered.length ? "Edit monthly spending" : "Enter monthly spending"}
                  </Button>
                }
              >
                Your usual month
              </PanelHeading>
              {entered.length ? (
                <>
                  <dl className="grid gap-x-8 sm:grid-cols-2">
                    {entered.map((item) => (
                      <div
                        key={item.category}
                        className="flex justify-between gap-4 border-b border-line py-2"
                      >
                        <dt>{item.label}</dt>
                        <dd className="figures font-semibold">{formatINR(item.monthly_amount!)}</dd>
                      </div>
                    ))}
                  </dl>
                  <p className="mt-3 text-sm text-muted">
                    <span className="figures">{formatINR(data.total)}</span> a month. It only fills what you
                    did not record, and counts as one purchase per category and month at no particular shop.
                  </p>
                </>
              ) : (
                <p className="text-muted">
                  Optional. A rough amount per category makes the results useful even if you record few
                  purchases.
                </p>
              )}
              <Dialog
                open={editing}
                onOpenChange={setEditing}
                title="Monthly spending"
                description="Rough amounts are fine. Leave out what you do not pay by card."
              >
                <SpendProfileForm profile={data} onDone={() => setEditing(false)} />
              </Dialog>
            </>
          );
        }}
      </QueryView>
    </Panel>
  );
}
