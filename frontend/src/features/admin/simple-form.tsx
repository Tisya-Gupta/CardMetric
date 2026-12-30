"use client";

import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { Alert } from "@/components/ui/surface";
import { ApiError, errorMessage } from "@/services/api";

export type FormField = {
  name: string;
  label: string;
  type?: "text" | "url" | "date" | "textarea" | "select";
  options?: { value: string; label: string }[];
  hint?: string;
  optional?: boolean;
  placeholder?: string;
};

/** A dialog with a short form. The API validates; its messages appear next to the fields. */
export function FormDialog({
  trigger,
  title,
  description,
  fields,
  initial = {},
  submitLabel,
  variant = "secondary",
  onSubmit,
}: {
  trigger: ReactNode;
  title: string;
  description?: ReactNode;
  fields: FormField[];
  initial?: Record<string, string>;
  submitLabel: string;
  variant?: "primary" | "secondary" | "quiet";
  onSubmit: (values: Record<string, string | null>) => Promise<unknown>;
}) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const fieldErrors = error instanceof ApiError ? error.errors : [];
  const unmatched = fieldErrors.filter((item) => !fields.some((field) => field.name === item.field));

  async function submit(form: HTMLFormElement) {
    setBusy(true);
    setError(null);
    const data = new FormData(form);
    const values = Object.fromEntries(
      fields.map(({ name }) => [name, String(data.get(name) ?? "").trim() || null]),
    );
    try {
      await onSubmit(values);
      setOpen(false);
    } catch (cause) {
      setError(cause);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Button
        variant={variant}
        onClick={() => {
          setError(null);
          setOpen(true);
        }}
      >
        {trigger}
      </Button>
      <Dialog open={open} onOpenChange={setOpen} title={title} description={description}>
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            submit(event.currentTarget);
          }}
        >
          {error !== null && (unmatched.length > 0 || fieldErrors.length === 0) && (
            <Alert tone="bad" role="alert">
              {unmatched.length ? unmatched.map((item) => item.message).join(". ") : errorMessage(error)}
            </Alert>
          )}
          {fields.map((field) => {
            const common = {
              name: field.name,
              defaultValue: initial[field.name] ?? "",
              required: !field.optional,
              placeholder: field.placeholder,
            };
            return (
              <Field
                key={field.name}
                label={field.label}
                hint={field.hint}
                optional={field.optional}
                error={fieldErrors.find((item) => item.field === field.name)?.message}
              >
                {field.type === "select" ? (
                  <Select {...common}>
                    <option value="">Choose</option>
                    {field.options?.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </Select>
                ) : field.type === "textarea" ? (
                  <Textarea {...common} />
                ) : (
                  <Input type={field.type ?? "text"} autoComplete="off" {...common} />
                )}
              </Field>
            );
          })}
          <div className="flex justify-end">
            <Button type="submit" loading={busy}>
              {submitLabel}
            </Button>
          </div>
        </form>
      </Dialog>
    </>
  );
}
