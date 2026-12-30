"use client";

import { Controller, useWatch, type UseFormReturn } from "react-hook-form";
import { Segmented } from "@/components/ui/choice";
import { Field, Select } from "@/components/ui/field";
import type { Schemas } from "@/services/api";
import { MerchantInput } from "./merchant-field";

/** The fields that comparing and recording a purchase have in common. */
export type SharedForm = UseFormReturn<{
  merchant: string;
  category: string;
  channel: "ONLINE" | "OFFLINE";
  payment_mode: "FULL" | "NO_COST_EMI";
  emi_months: "3" | "6" | "9" | "12";
}>;

export function ShopField({ form, label }: { form: SharedForm; label: string }) {
  return (
    <Field label={label} error={form.formState.errors.merchant?.message}>
      <Controller
        control={form.control}
        name="merchant"
        render={({ field }) => (
          <MerchantInput
            value={field.value}
            onChange={field.onChange}
            onBlur={field.onBlur}
            inputRef={field.ref}
            onPick={(merchant) => {
              form.setValue("category", merchant.default_category, {
                shouldValidate: form.formState.isSubmitted,
              });
              if (merchant.channel !== "BOTH") {
                form.setValue("channel", merchant.channel as "ONLINE" | "OFFLINE");
              }
            }}
          />
        )}
      />
    </Field>
  );
}

export function CategoryField({
  form,
  label,
  categories,
}: {
  form: SharedForm;
  label: string;
  categories: Schemas["CategoryResponse"][];
}) {
  return (
    <Field
      label={label}
      error={form.formState.errors.category?.message}
      hint="Some offers and rewards depend on this."
    >
      <Select {...form.register("category")}>
        <option value="">Choose a category</option>
        {categories.map((category) => (
          <option key={category.key} value={category.key}>
            {category.label}
          </option>
        ))}
      </Select>
    </Field>
  );
}

export function PaymentFields({ form }: { form: SharedForm }) {
  const mode = useWatch({ control: form.control, name: "payment_mode" });
  return (
    <>
      <Controller
        control={form.control}
        name="channel"
        render={({ field }) => (
          <Segmented
            legend="How"
            value={field.value}
            onChange={field.onChange}
            options={[
              ["ONLINE", "Online"],
              ["OFFLINE", "In a shop"],
            ]}
          />
        )}
      />
      <Controller
        control={form.control}
        name="payment_mode"
        render={({ field }) => (
          <Segmented
            legend="Payment"
            value={field.value}
            onChange={field.onChange}
            options={[
              ["FULL", "Pay in full"],
              ["NO_COST_EMI", "No-cost EMI"],
            ]}
          />
        )}
      />
      {mode === "NO_COST_EMI" && (
        <Field label="EMI months" hint="GST on interest and processing fees are included.">
          <Select {...form.register("emi_months")}>
            {["3", "6", "9", "12"].map((months) => (
              <option key={months} value={months}>
                {months} months
              </option>
            ))}
          </Select>
        </Field>
      )}
    </>
  );
}
