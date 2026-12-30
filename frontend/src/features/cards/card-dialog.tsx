"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input } from "@/components/ui/field";
import { Alert } from "@/components/ui/surface";
import { applyServerErrors } from "@/lib/form-errors";
import { cardExtrasSchema } from "@/schemas/cards";
import { useAddCard, useUpdateCard, type CardSummary, type UserCard } from "./use-cards";

type Values = z.infer<typeof cardExtrasSchema>;
type Extras = { nickname: string | null; statement_day: number | null };

function ExtrasForm({
  initial,
  submitLabel,
  onSave,
  onDone,
}: {
  initial: Values;
  submitLabel: string;
  onSave: (values: Extras) => Promise<unknown>;
  onDone: () => void;
}) {
  const [message, setMessage] = useState<string | null>(null);
  const form = useForm<Values>({ resolver: zodResolver(cardExtrasSchema), defaultValues: initial });
  const { errors, isSubmitting } = form.formState;

  const submit = form.handleSubmit(async (values) => {
    setMessage(null);
    try {
      await onSave({
        nickname: values.nickname || null,
        statement_day: values.statement_day ? Number(values.statement_day) : null,
      });
      onDone();
    } catch (error) {
      setMessage(applyServerErrors(error, form.setError, ["nickname", "statement_day"]));
    }
  });

  return (
    <form noValidate onSubmit={submit} className="space-y-4">
      {message && (
        <Alert tone="bad" role="alert">
          {message}
        </Alert>
      )}
      <Field label="Nickname" optional error={errors.nickname?.message}>
        <Input autoComplete="off" placeholder="For example, Travel card" {...form.register("nickname")} />
      </Field>
      <Field
        label="Statement day"
        optional
        error={errors.statement_day?.message}
        hint="The day your bill is generated. Some reward limits reset on this day."
      >
        <Input
          inputMode="numeric"
          autoComplete="off"
          className="max-w-28"
          {...form.register("statement_day")}
        />
      </Field>
      <div className="flex justify-end">
        <Button type="submit" loading={isSubmitting}>
          {submitLabel}
        </Button>
      </div>
    </form>
  );
}

export function AddCardButton({ card, primary = false }: { card: CardSummary; primary?: boolean }) {
  const [open, setOpen] = useState(false);
  const add = useAddCard();
  return (
    <>
      <Button variant={primary ? "primary" : "secondary"} onClick={() => setOpen(true)}>
        Add card<span className="sr-only"> {card.name}</span>
      </Button>
      <Dialog
        open={open}
        onOpenChange={setOpen}
        title={`Add ${card.name}`}
        description="CardMetric only needs to know which card you hold. Never enter a card number."
      >
        <ExtrasForm
          initial={{ nickname: "", statement_day: "" }}
          submitLabel="Add card"
          onSave={(extras) => add.mutateAsync({ card_slug: card.slug, ...extras })}
          onDone={() => setOpen(false)}
        />
      </Dialog>
    </>
  );
}

export function EditCardButton({ held }: { held: UserCard }) {
  const [open, setOpen] = useState(false);
  const update = useUpdateCard(held.id);
  return (
    <>
      <Button variant="quiet" onClick={() => setOpen(true)}>
        Edit<span className="sr-only"> {held.card.name}</span>
      </Button>
      <Dialog open={open} onOpenChange={setOpen} title={`Edit ${held.card.name}`}>
        <ExtrasForm
          initial={{ nickname: held.nickname ?? "", statement_day: held.statement_day?.toString() ?? "" }}
          submitLabel="Save"
          onSave={(extras) => update.mutateAsync(extras)}
          onDone={() => setOpen(false)}
        />
      </Dialog>
    </>
  );
}
