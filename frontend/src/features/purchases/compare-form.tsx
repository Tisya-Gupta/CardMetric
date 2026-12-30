"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { ChevronDown, LoaderCircle, RotateCcw } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { Controller, useForm, useWatch, type UseFormReturn } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Segmented } from "@/components/ui/choice";
import { Field, Input, RupeeInput, Select } from "@/components/ui/field";
import { Alert, Panel } from "@/components/ui/surface";
import type { UserCard } from "@/features/cards/use-cards";
import { cn } from "@/lib/cn";
import { addDays, formatQuantity, isZero, todayIST } from "@/lib/format";
import { applyServerErrors } from "@/lib/form-errors";
import { compareSchema, limitKey, toCompareRequest, type CompareValues } from "@/schemas/purchase";
import type { Schemas } from "@/services/api";
import { MerchantInput } from "./merchant-field";
import { useCompare, useLimits } from "./use-purchases";

type Category = Schemas["CategoryResponse"];
type Form = UseFormReturn<CompareValues>;

const SERVER_FIELDS = ["merchant", "category", "amount", "product", "purchase_date", "card_ids"] as const;

function CardChoice({ form, cards }: { form: Form; cards: UserCard[] }) {
  const chosen = useWatch({ control: form.control, name: "card_ids" });
  const error = form.formState.errors.card_ids?.message;
  const toggle = (id: string) =>
    form.setValue("card_ids", chosen.includes(id) ? chosen.filter((x) => x !== id) : [...chosen, id], {
      shouldValidate: form.formState.isSubmitted,
    });
  return (
    <fieldset aria-describedby={error ? "cards-error" : undefined}>
      <legend className="mb-1.5 text-sm font-semibold">Cards to compare</legend>
      <div className="flex flex-wrap gap-2">
        {cards.map(({ id, nickname, card }) => (
          <label
            key={id}
            className="flex min-h-11 cursor-pointer items-center gap-2 rounded-lg border border-line-strong bg-surface px-3 text-[0.9375rem] font-medium has-checked:border-brand has-checked:bg-brand-soft has-checked:text-brand-dark"
          >
            <input
              type="checkbox"
              className="size-4 accent-brand"
              checked={chosen.includes(id)}
              onChange={() => toggle(id)}
            />
            {nickname ?? card.name}
            {card.verification.state === "NOT_VERIFIED" && (
              <span className="text-sm font-normal text-muted">(not verified)</span>
            )}
          </label>
        ))}
      </div>
      {error && (
        <p id="cards-error" className="mt-1.5 text-sm font-medium text-bad">
          {error}
        </p>
      )}
    </fieldset>
  );
}

function MoreDetails({ form, cards }: { form: Form; cards: UserCard[] }) {
  const { control, register, formState } = form;
  const [day, chosen, kind] = useWatch({ control, name: ["purchase_date", "card_ids", "offer_kind"] });
  const limits = useLimits(day);
  const relevant = limits.data?.filter((limit) => chosen.includes(limit.card_id)) ?? [];
  return (
    <details className="group rounded-lg border border-line bg-sunken">
      <summary className="flex min-h-12 items-center justify-between gap-3 px-4 font-semibold [&::-webkit-details-marker]:hidden">
        More details
        <ChevronDown className="size-5 text-muted transition-transform group-open:rotate-180" aria-hidden />
      </summary>
      <div className="space-y-6 border-t border-line p-4">
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label="Offer you see at checkout" hint="We mark it as not verified.">
            <Select {...register("offer_kind")}>
              <option value="">None</option>
              <option value="INSTANT_DISCOUNT">Discount at checkout</option>
              <option value="POSTED_CASHBACK">Cashback later</option>
            </Select>
          </Field>
          {kind && (
            <>
              <Field label="Offer amount" error={formState.errors.offer_amount?.message}>
                <RupeeInput {...register("offer_amount")} />
              </Field>
              <Field label="Valid with">
                <Select {...register("offer_card")}>
                  <option value="">Every card</option>
                  {cards
                    .filter((item) => chosen.includes(item.id))
                    .map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.nickname ?? item.card.name}
                      </option>
                    ))}
                </Select>
              </Field>
            </>
          )}
        </div>
        {relevant.length > 0 && (
          <fieldset>
            <legend className="text-sm font-semibold">Reward limits you may have used already</legend>
            <p className="mb-3 text-sm text-muted">
              Leave empty if you are not sure. We then count only the purchases you recorded here.
            </p>
            <div className="grid gap-4 sm:grid-cols-2">
              {relevant.map((limit) => {
                const key = limitKey(limit.card_id, limit.cap_key);
                return (
                  <Field
                    key={key}
                    label={`${limit.card_name}: ${limit.title}`}
                    error={formState.errors.limits?.[key]?.message}
                    hint={`Limit: ${limit.limit_text}${isZero(limit.used) ? "" : `. Recorded so far: ${formatQuantity(limit.used)}`}`}
                  >
                    <Input
                      inputMode="decimal"
                      autoComplete="off"
                      placeholder={limit.unit === "POINTS" ? "Points earned so far" : "₹ earned so far"}
                      {...register(`limits.${key}`)}
                    />
                  </Field>
                );
              })}
            </div>
          </fieldset>
        )}
      </div>
    </details>
  );
}

const STAGES = [
  "Reading the rules valid on your purchase date",
  "Checking offers and their conditions",
  "Applying limits and exclusions",
  "Valuing points the way you redeem them",
  "Ranking your cards",
];

function Analysing() {
  return (
    <Panel role="status" className="py-10">
      <div className="mx-auto max-w-sm">
        <LoaderCircle className="size-8 animate-spin text-brand" aria-hidden />
        <h2 className="mt-4 text-xl font-semibold">Comparing your cards</h2>
        <ul className="mt-3 space-y-1.5 text-muted">
          {STAGES.map((stage) => (
            <li key={stage}>{stage}</li>
          ))}
        </ul>
      </div>
    </Panel>
  );
}

export function CompareForm({ cards, categories }: { cards: UserCard[]; categories: Category[] }) {
  const router = useRouter();
  const params = useSearchParams();
  const compare = useCompare();
  const [message, setMessage] = useState<string | null>(null);

  const blank: CompareValues = {
    merchant: "", category: "", amount: "", product: "", purchase_date: todayIST(), channel: "ONLINE",
    payment_mode: "FULL", emi_months: "6", card_ids: cards.slice(0, 10).map((item) => item.id), limits: {},
    offer_kind: "", offer_amount: "", offer_card: "",
  }; // prettier-ignore
  const from = (key: string, allowed: string[]) => {
    const value = params.get(key);
    return value && allowed.includes(value) ? value : undefined;
  };
  const form = useForm<CompareValues>({
    resolver: zodResolver(compareSchema),
    defaultValues: {
      ...blank,
      merchant: params.get("merchant") ?? "",
      amount: params.get("amount") ?? "",
      product: params.get("product") ?? "",
      purchase_date: params.get("date") ?? blank.purchase_date,
      category:
        from(
          "category",
          categories.map((c) => c.key),
        ) ?? "",
      channel: (from("channel", ["ONLINE", "OFFLINE"]) as CompareValues["channel"]) ?? "ONLINE",
      payment_mode: (from("mode", ["FULL", "NO_COST_EMI"]) as CompareValues["payment_mode"]) ?? "FULL",
      emi_months: (from("months", ["3", "6", "9", "12"]) as CompareValues["emi_months"]) ?? "6",
    },
  });
  const { errors } = form.formState;
  const mode = useWatch({ control: form.control, name: "payment_mode" });

  const submit = form.handleSubmit(async (values) => {
    setMessage(null);
    try {
      const scenario = await compare.mutateAsync(toCompareRequest(values));
      router.push(`/smart-purchase/${scenario.id}`);
    } catch (error) {
      setMessage(applyServerErrors(error, form.setError, SERVER_FIELDS));
    }
  });

  return (
    <>
      {(compare.isPending || compare.isSuccess) && <Analysing />}
      <Panel className={cn((compare.isPending || compare.isSuccess) && "hidden")}>
        <form noValidate onSubmit={submit} className="space-y-6">
          {message && (
            <Alert tone="bad" role="alert">
              {message}
            </Alert>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Where are you buying?" error={errors.merchant?.message}>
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
                        form.setValue("channel", merchant.channel as CompareValues["channel"]);
                      }
                    }}
                  />
                )}
              />
            </Field>
            <Field label="Price before discounts" error={errors.amount?.message}>
              <RupeeInput placeholder="24,999" {...form.register("amount")} />
            </Field>
            <Field
              label="What are you buying?"
              error={errors.category?.message}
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
            <Field label="Product" optional error={errors.product?.message} hint="Only for your own history.">
              <Input autoComplete="off" {...form.register("product")} />
            </Field>
            <Field label="Purchase date" error={errors.purchase_date?.message}>
              <Input
                type="date"
                min={addDays(todayIST(), -365)}
                max={addDays(todayIST(), 90)}
                {...form.register("purchase_date")}
              />
            </Field>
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
          </div>
          <CardChoice form={form} cards={cards} />
          <MoreDetails form={form} cards={cards} />
          <div className="flex flex-wrap gap-3">
            <Button type="submit" className="min-w-44">
              Compare cards
            </Button>
            <Button variant="quiet" onClick={() => form.reset(blank)}>
              <RotateCcw className="size-4" aria-hidden />
              Clear
            </Button>
          </div>
        </form>
      </Panel>
    </>
  );
}
