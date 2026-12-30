"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { ChevronDown, LoaderCircle, RotateCcw } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { useForm, useWatch, type UseFormReturn } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Field, Input, RupeeInput, Select } from "@/components/ui/field";
import { Alert, Panel } from "@/components/ui/surface";
import type { UserCard } from "@/features/cards/use-cards";
import { cn } from "@/lib/cn";
import { addDays, formatQuantity, isZero, todayIST } from "@/lib/format";
import { applyServerErrors } from "@/lib/form-errors";
import { compareSchema, limitKey, toCompareRequest, type CompareValues } from "@/schemas/purchase";
import type { Schemas } from "@/services/api";
import { LinkField, type LinkResult } from "./link-field";
import { CategoryField, PaymentFields, ShopField, type SharedForm } from "./shared-fields";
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
  const [cleared, setCleared] = useState(0);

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
  const shared = form as unknown as SharedForm;

  function fillFromLink({ merchant, product }: LinkResult) {
    if (product) form.setValue("product", product);
    if (!merchant) return;
    form.setValue("merchant", merchant.name, { shouldValidate: form.formState.isSubmitted });
    form.setValue("category", merchant.default_category, { shouldValidate: form.formState.isSubmitted });
    form.setValue("channel", "ONLINE");
  }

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
          <LinkField key={cleared} onRead={fillFromLink} />
          <div className="grid gap-4 sm:grid-cols-2">
            <ShopField form={shared} label="Where are you buying?" />
            <Field label="Price before discounts" error={errors.amount?.message}>
              <RupeeInput placeholder="24,999" {...form.register("amount")} />
            </Field>
            <CategoryField form={shared} label="What are you buying?" categories={categories} />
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
            <PaymentFields form={shared} />
          </div>
          <CardChoice form={form} cards={cards} />
          <MoreDetails form={form} cards={cards} />
          <div className="flex flex-wrap gap-3">
            <Button type="submit" className="min-w-44">
              Compare cards
            </Button>
            <Button
              variant="quiet"
              onClick={() => {
                form.reset(blank);
                setCleared(cleared + 1);
              }}
            >
              <RotateCcw className="size-4" aria-hidden />
              Clear
            </Button>
          </div>
        </form>
      </Panel>
    </>
  );
}
