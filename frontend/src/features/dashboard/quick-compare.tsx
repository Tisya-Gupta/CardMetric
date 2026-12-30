"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Field, RupeeInput } from "@/components/ui/field";
import { MerchantInput } from "@/features/purchases/merchant-field";
import { amountProblem, cleanAmount } from "@/schemas/purchase";
import { query } from "@/services/api";

/** The first two answers. The full form opens with them filled in. */
export function QuickCompare() {
  const router = useRouter();
  const [merchant, setMerchant] = useState("");
  const [category, setCategory] = useState("");
  const [amount, setAmount] = useState("");
  const [errors, setErrors] = useState<{ merchant?: string; amount?: string }>({});
  return (
    <form
      noValidate
      className="grid items-start gap-4 sm:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)_auto]"
      onSubmit={(event) => {
        event.preventDefault();
        const next = {
          merchant: merchant.trim().length < 2 ? "Enter the shop or website" : undefined,
          amount: amountProblem(amount) ?? undefined,
        };
        setErrors(next);
        if (next.merchant || next.amount) return;
        router.push(`/smart-purchase${query({ merchant, category, amount: cleanAmount(amount) })}`);
      }}
    >
      <Field label="Where are you buying?" error={errors.merchant}>
        <MerchantInput
          value={merchant}
          onChange={(value) => {
            setMerchant(value);
            setCategory("");
          }}
          onPick={(item) => setCategory(item.default_category)}
        />
      </Field>
      <Field label="Price before discounts" error={errors.amount}>
        <RupeeInput placeholder="24,999" value={amount} onChange={(event) => setAmount(event.target.value)} />
      </Field>
      <Button type="submit" variant="accent" className="sm:mt-[1.6875rem]">
        Compare cards
      </Button>
    </form>
  );
}
