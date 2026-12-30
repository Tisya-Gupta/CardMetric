"use client";

import { useId } from "react";
import { cn } from "@/lib/cn";

/** A small set of options shown side by side. Works like, and is announced as, radio buttons. */
export function Segmented<T extends string>({
  legend,
  value,
  options,
  onChange,
  className,
}: {
  legend: string;
  value: T;
  options: readonly (readonly [T, string])[];
  onChange: (value: T) => void;
  className?: string;
}) {
  const name = useId();
  return (
    <fieldset className={cn("min-w-0", className)}>
      <legend className="mb-1.5 text-sm font-semibold">{legend}</legend>
      <div className="flex flex-wrap gap-1 rounded-lg border border-line-strong bg-sunken p-1">
        {options.map(([key, label]) => (
          <label
            key={key}
            className="flex min-h-9 flex-1 cursor-pointer items-center justify-center rounded-md px-3 text-center text-[0.9375rem] font-medium text-muted has-checked:bg-brand has-checked:text-white has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-marigold"
          >
            <input
              type="radio"
              name={name}
              value={key}
              checked={key === value}
              onChange={() => onChange(key)}
              className="sr-only"
            />
            {label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
