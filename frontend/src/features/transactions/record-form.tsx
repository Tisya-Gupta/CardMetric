"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm, useWatch, type UseFormReturn } from "react-hook-form";
import { Button, ButtonLink } from "@/components/ui/button";
import { Checkbox, Field, Input, RupeeInput, Textarea } from "@/components/ui/field";
import { Alert, Panel } from "@/components/ui/surface";
import { useToast } from "@/components/ui/toast";
import type { UserCard } from "@/features/cards/use-cards";
import { CategoryField, PaymentFields, ShopField, type SharedForm } from "@/features/purchases/shared-fields";
import type { Scenario } from "@/features/purchases/use-purchases";
import type { Receipt } from "@/features/receipts/use-receipts";
import { addDays, isZero, todayIST } from "@/lib/format";
import { applyServerErrors } from "@/lib/form-errors";
import { recordSchema, toRecordRequest, type RecordValues } from "@/schemas/transaction";
import type { Schemas } from "@/services/api";
import { useSaveTransaction, type Transaction } from "./use-transactions";

const SERVER_FIELDS = [
  "merchant", "category", "product", "original_price", "transaction_date", "user_card_id", "reported_mcc", "note",
] as const; // prettier-ignore

const short = (amount: string) => amount.replace(/\.00$/, "");

const BLANK: RecordValues = {
  merchant: "", category: "", amount: "", original_price: "", product: "", transaction_date: "", channel: "ONLINE",
  payment_mode: "FULL", emi_months: "6", user_card_id: "", reported_mcc: "", note: "", offer_ids: [],
}; // prettier-ignore

/** Starts from the comparison the user came from. Everything can still be changed. */
export function fromComparison(scenario: Scenario, optionId: string | null): RecordValues {
  const option = scenario.options.find((item) => item.id === optionId);
  const paid = option && !isZero(option.instant_discount);
  const today = todayIST();
  return {
    ...BLANK,
    merchant: scenario.merchant_name,
    category: scenario.category,
    product: scenario.product ?? "",
    amount: short(paid ? option.amount_after_discount : scenario.amount),
    original_price: paid ? short(scenario.amount) : "",
    transaction_date: scenario.purchase_date <= today ? scenario.purchase_date : today,
    channel: scenario.channel as RecordValues["channel"],
    payment_mode: scenario.payment_mode as RecordValues["payment_mode"],
    emi_months: String(scenario.emi_months ?? 6) as RecordValues["emi_months"],
    user_card_id: option?.user_card_id ?? "",
    offer_ids: option?.published_offers.map((offer) => offer.id) ?? [],
  };
}

/** Suggestions from a receipt. The card stays empty: a receipt does not prove which one was used. */
export function fromReceipt({ suggestion }: Receipt): RecordValues {
  const { merchant } = suggestion;
  return {
    ...BLANK,
    merchant: suggestion.merchant_name ?? "",
    category: merchant?.default_category ?? "",
    amount: suggestion.amount ? short(suggestion.amount) : "",
    product: suggestion.product ?? "",
    transaction_date: suggestion.purchase_date ?? "",
    channel: merchant?.channel === "ONLINE" ? "ONLINE" : "OFFLINE",
  };
}

export function fromTransaction(item: Transaction): RecordValues {
  return {
    merchant: item.merchant_name,
    category: item.category,
    product: item.product ?? "",
    amount: short(item.amount_charged),
    original_price: item.original_price ? short(item.original_price) : "",
    transaction_date: item.transaction_date,
    channel: item.channel as RecordValues["channel"],
    payment_mode: item.payment_mode as RecordValues["payment_mode"],
    emi_months: String(item.emi_months ?? 6) as RecordValues["emi_months"],
    user_card_id: item.user_card_id,
    reported_mcc: item.reported_mcc ?? "",
    note: item.note ?? "",
    offer_ids: item.offers.map((offer) => offer.id),
  };
}

type Form = UseFormReturn<RecordValues>;
type CardOption = { id: string; name: string; issuer: string };

function CardUsed({ form, cards }: { form: Form; cards: CardOption[] }) {
  const error = form.formState.errors.user_card_id?.message;
  return (
    <fieldset aria-describedby={error ? "card-used-error" : undefined}>
      <legend className="mb-1.5 text-sm font-semibold">Card you paid with</legend>
      <div className="flex flex-wrap gap-2">
        {cards.map(({ id, name, issuer }) => (
          <label
            key={id}
            className="flex min-h-11 cursor-pointer items-center gap-2 rounded-lg border border-line-strong bg-surface px-3 text-[0.9375rem] font-medium has-checked:border-brand has-checked:bg-brand-soft has-checked:text-brand-dark"
          >
            <input
              type="radio"
              value={id}
              className="size-4 accent-brand"
              {...form.register("user_card_id", { onChange: () => form.setValue("offer_ids", []) })}
            />
            {name}
            <span className="sr-only">, {issuer}</span>
          </label>
        ))}
      </div>
      {error && (
        <p id="card-used-error" className="mt-1.5 text-sm font-medium text-bad">
          {error}
        </p>
      )}
    </fieldset>
  );
}

/** Offers the comparison applied to this card. Only the user knows whether they really came through. */
function OffersReceived({ form, scenario }: { form: Form; scenario: Scenario }) {
  const [card, chosen] = useWatch({ control: form.control, name: ["user_card_id", "offer_ids"] });
  const offers = new Map(
    scenario.options
      .filter((option) => option.user_card_id === card)
      .flatMap((option) => option.published_offers.map(({ id, title }) => [id, title] as const)),
  );
  if (!offers.size) return null;
  return (
    <fieldset>
      <legend className="text-sm font-semibold">Offers you received</legend>
      {[...offers].map(([id, title]) => (
        <Checkbox
          key={id}
          label={title}
          checked={chosen.includes(id)}
          onChange={(event) =>
            form.setValue(
              "offer_ids",
              event.target.checked ? [...chosen, id] : chosen.filter((x) => x !== id),
            )
          }
        />
      ))}
    </fieldset>
  );
}

export function RecordForm({
  cards,
  categories,
  scenario,
  optionId = null,
  existing,
  receipt,
}: {
  cards: UserCard[];
  categories: Schemas["CategoryResponse"][];
  scenario?: Scenario;
  optionId?: string | null;
  existing?: Transaction;
  receipt?: Receipt;
}) {
  const router = useRouter();
  const toast = useToast();
  const save = useSaveTransaction({ id: existing?.id, receipt: receipt?.id });
  const [message, setMessage] = useState<string | null>(null);
  // Sent along so that pressing the button twice, or retrying after a lost connection, saves one purchase.
  const [clientKey] = useState(() => crypto.randomUUID());
  const form = useForm<RecordValues>({
    resolver: zodResolver(recordSchema),
    defaultValues: existing
      ? fromTransaction(existing)
      : scenario
        ? fromComparison(scenario, optionId)
        : receipt
          ? fromReceipt(receipt)
          : { ...BLANK, transaction_date: todayIST() },
  });
  const { errors } = form.formState;
  const shared = form as unknown as SharedForm;

  const choices = cards.map((item) => ({
    id: item.id,
    name: item.nickname ?? item.card.name,
    issuer: item.card.issuer,
  }));
  if (existing && !choices.some((card) => card.id === existing.user_card_id)) {
    choices.push({ id: existing.user_card_id, name: existing.card_name, issuer: existing.card.issuer });
  }

  const submit = form.handleSubmit(async (values) => {
    setMessage(null);
    const body = toRecordRequest(values);
    try {
      const saved = await save.mutateAsync(
        existing || receipt ? body : { ...body, client_key: clientKey, scenario_id: scenario?.id ?? null },
      );
      toast(existing ? "Changes saved" : "Purchase saved");
      router.replace(`/purchases/${saved.id}`);
    } catch (error) {
      setMessage(applyServerErrors(error, form.setError, SERVER_FIELDS));
    }
  });
  const busy = save.isPending || save.isSuccess;

  return (
    <Panel>
      <form noValidate onSubmit={submit} className="space-y-6">
        {message && (
          <Alert tone="bad" role="alert">
            {message}
          </Alert>
        )}
        <CardUsed form={form} cards={choices} />
        <div className="grid gap-4 sm:grid-cols-2">
          <ShopField form={shared} label="Where did you buy it?" />
          <CategoryField form={shared} label="What did you buy?" categories={categories} />
          <Field
            label="Amount charged to the card"
            error={errors.amount?.message}
            hint="After discounts, as on your statement."
          >
            <RupeeInput {...form.register("amount")} />
          </Field>
          <Field
            label="Price before discounts"
            optional
            error={errors.original_price?.message}
            hint="Only if you got a discount at checkout."
          >
            <RupeeInput {...form.register("original_price")} />
          </Field>
          <Field label="Purchase date" error={errors.transaction_date?.message}>
            <Input
              type="date"
              min={addDays(todayIST(), -730)}
              max={todayIST()}
              {...form.register("transaction_date")}
            />
          </Field>
          <Field label="Product" optional error={errors.product?.message} hint="Only for your own history.">
            <Input autoComplete="off" {...form.register("product")} />
          </Field>
          <PaymentFields form={shared} />
          {existing && (
            <Field
              label="Category code (MCC)"
              optional
              error={errors.reported_mcc?.message}
              hint="Four digits. Some statements and bank apps show it."
            >
              <Input
                inputMode="numeric"
                autoComplete="off"
                maxLength={4}
                {...form.register("reported_mcc")}
              />
            </Field>
          )}
        </div>
        {scenario && <OffersReceived form={form} scenario={scenario} />}
        <Field label="Note" optional error={errors.note?.message} hint="Never enter a card number here.">
          <Textarea rows={2} {...form.register("note")} />
        </Field>
        <div className="flex flex-wrap gap-3">
          <Button type="submit" className="min-w-40" loading={busy}>
            {existing ? "Save changes" : receipt ? "Confirm purchase" : "Save purchase"}
          </Button>
          <ButtonLink
            variant="quiet"
            href={existing ? `/purchases/${existing.id}` : receipt ? "/receipts" : "/purchases"}
          >
            {receipt ? "Decide later" : "Cancel"}
          </ButtonLink>
        </div>
      </form>
    </Panel>
  );
}
