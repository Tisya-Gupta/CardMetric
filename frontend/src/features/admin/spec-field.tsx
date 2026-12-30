"use client";

import { Checkbox, Field, Input, Select } from "@/components/ui/field";
import { factsText, type FieldSpec, type Values } from "./rule-fields";

export function SpecField({
  spec,
  values,
  onChange,
}: {
  spec: FieldSpec;
  values: Values;
  onChange: (values: Values) => void;
}) {
  const value = values[spec.name];
  const set = (next: unknown) => onChange({ ...values, [spec.name]: next });
  if (spec.kind === "check") {
    return <Checkbox label={spec.label} checked={value === true} onChange={(e) => set(e.target.checked)} />;
  }
  const text =
    spec.kind === "facts" ? factsText(value) : Array.isArray(value) ? value.join(", ") : String(value ?? "");
  return (
    <Field label={spec.label} hint={spec.hint} optional={spec.optional}>
      {spec.kind === "select" ? (
        <Select value={text} onChange={(event) => set(event.target.value)}>
          {spec.options?.map(([key, label]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </Select>
      ) : (
        <Input
          type={spec.kind === "date" ? "date" : "text"}
          inputMode={spec.kind === "number" ? "decimal" : undefined}
          autoComplete="off"
          required={!spec.optional && spec.kind !== "list"}
          value={text}
          onChange={(event) => set(event.target.value)}
        />
      )}
    </Field>
  );
}
