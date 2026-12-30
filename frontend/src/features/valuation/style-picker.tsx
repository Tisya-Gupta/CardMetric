"use client";

import { useId } from "react";
import { Field, RupeeInput } from "@/components/ui/field";
import { STYLES, type Style } from "./styles";

export function StylePicker({
  value,
  custom,
  customError,
  onChange,
  onCustom,
}: {
  value: Style;
  custom: string;
  customError?: string;
  onChange: (value: Style) => void;
  onCustom: (value: string) => void;
}) {
  const name = useId();
  return (
    <fieldset>
      <legend className="mb-1.5 text-sm font-semibold">How do you use your points?</legend>
      <div className="grid gap-2 sm:grid-cols-2">
        {STYLES.map((style) => (
          <label
            key={style.key}
            className="flex cursor-pointer items-start gap-3 rounded-lg border border-line-strong p-3 has-checked:border-brand has-checked:bg-brand-soft"
          >
            <input
              type="radio"
              name={name}
              checked={style.key === value}
              onChange={() => onChange(style.key)}
              className="mt-1 size-4 accent-brand"
            />
            <span>
              <span className="block font-medium">{style.label}</span>
              <span className="block text-sm text-muted">{style.description}</span>
            </span>
          </label>
        ))}
      </div>
      {value === "CUSTOM" && (
        <Field
          label="Value of one point"
          error={customError}
          hint="From ₹0.01 to ₹10. It is lowered if no bank option reaches it."
          className="mt-4 max-w-60"
        >
          <RupeeInput placeholder="0.40" value={custom} onChange={(event) => onCustom(event.target.value)} />
        </Field>
      )}
    </fieldset>
  );
}

export function customProblem(style: Style, value: string): string | undefined {
  if (style !== "CUSTOM") return undefined;
  const valid = /^\d{1,2}(\.\d{1,4})?$/.test(value) && Number(value) >= 0.01 && Number(value) <= 10;
  return valid ? undefined : "Enter a value from 0.01 to 10";
}
