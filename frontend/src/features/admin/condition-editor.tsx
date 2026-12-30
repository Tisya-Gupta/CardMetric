"use client";

import { Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox, Field, Select } from "@/components/ui/field";
import { CONDITIONS, emptyItem, type Values } from "./rule-fields";
import { SpecField } from "./spec-field";

export function ConditionEditor({
  conditions,
  types = Object.keys(CONDITIONS),
  onChange,
}: {
  conditions: Values[];
  types?: string[];
  onChange: (conditions: Values[]) => void;
}) {
  const replace = (index: number, next: Values) =>
    onChange(conditions.map((item, position) => (position === index ? next : item)));
  const add = () =>
    onChange([...conditions, { type: "CATEGORY_IN", ...emptyItem(CONDITIONS.CATEGORY_IN.fields) }]);

  return (
    <fieldset className="space-y-3 rounded-lg border border-line p-4">
      <legend className="px-1 text-sm font-semibold">Conditions, all must be met</legend>
      {conditions.map((condition, index) => {
        const type = String(condition.type);
        return (
          <div key={index} className="space-y-3 rounded-lg bg-sunken p-3">
            <div className="flex items-end gap-2">
              <Field label="Condition" className="flex-1">
                <Select
                  value={type}
                  onChange={(event) =>
                    replace(index, {
                      type: event.target.value,
                      ...emptyItem(CONDITIONS[event.target.value].fields),
                    })
                  }
                >
                  {types.map((key) => (
                    <option key={key} value={key}>
                      {CONDITIONS[key].label}
                    </option>
                  ))}
                </Select>
              </Field>
              <Button
                variant="quiet"
                aria-label="Remove condition"
                onClick={() => onChange(conditions.filter((_, position) => position !== index))}
              >
                <Trash2 className="size-5" aria-hidden />
              </Button>
            </div>
            {CONDITIONS[type].fields.map((spec) => (
              <SpecField
                key={spec.name}
                spec={spec}
                values={condition}
                onChange={(next) => replace(index, next)}
              />
            ))}
            <Checkbox
              label="Reverse it (must not be true)"
              checked={condition.negate === true}
              onChange={(event) => replace(index, { ...condition, negate: event.target.checked })}
            />
          </div>
        );
      })}
      <Button variant="secondary" onClick={add}>
        Add condition
      </Button>
    </fieldset>
  );
}

export const conditionPayload = (conditions: Values[]): Values[] =>
  conditions.map((condition) => {
    const payload: Values = { type: condition.type, negate: condition.negate === true };
    for (const spec of CONDITIONS[String(condition.type)].fields) {
      const value = condition[spec.name];
      payload[spec.name] =
        spec.kind === "list"
          ? (Array.isArray(value) ? value : String(value ?? "").split(","))
              .map((item) => String(item).trim())
              .filter(Boolean)
          : value;
    }
    return payload;
  });
