"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Segmented } from "@/components/ui/choice";
import { Checkbox, Field, Input, RupeeInput, Select } from "@/components/ui/field";
import { Alert } from "@/components/ui/surface";
import { addDays, formatINR, todayIST } from "@/lib/format";
import { applyServerErrors } from "@/lib/form-errors";
import { cleanAmount } from "@/schemas/purchase";
import {
  refundSchema,
  rewardSchema,
  toRewardRequest,
  type RefundValues,
  type RewardValues,
} from "@/schemas/transaction";
import { ApiError } from "@/services/api";
import { useAddEntry, type Transaction } from "./use-transactions";

export function RewardForm({ item, onDone }: { item: Transaction; onDone: () => void }) {
  const add = useAddEntry(item.id, "actual-rewards");
  const [message, setMessage] = useState<string | null>(null);
  const [duplicate, setDuplicate] = useState(false);
  const known = item.unit as RewardValues["unit"] | null;
  const form = useForm<RewardValues>({
    resolver: zodResolver(rewardSchema),
    defaultValues: {
      quantity: "", direction: "CREDITED", unit: known ?? "POINTS", credited_on: todayIST(), unchanged: false,
      reported_mcc: item.reported_mcc ?? "",
    }, // prettier-ignore
  });
  const { errors } = form.formState;
  const points = known === "POINTS";

  const send = (separate: boolean) =>
    form.handleSubmit(async (values) => {
      setMessage(null);
      setDuplicate(false);
      try {
        await add.mutateAsync(toRewardRequest(values, separate));
        onDone();
      } catch (error) {
        if (error instanceof ApiError && error.code === "DUPLICATE_REWARD") setDuplicate(true);
        else setMessage(applyServerErrors(error, form.setError, ["quantity", "credited_on", "reported_mcc"]));
      }
    });

  const label = known === "MERCHANT_BALANCE_INR" ? "Store balance" : points ? "Points" : "Rewards";
  return (
    <form noValidate onSubmit={send(false)} className="space-y-4">
      {message && (
        <Alert tone="bad" role="alert">
          {message}
        </Alert>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <Controller
          control={form.control}
          name="direction"
          render={({ field }) => (
            <Segmented
              legend="What happened"
              value={field.value}
              onChange={field.onChange}
              options={[
                ["CREDITED", "Credited"],
                ["TAKEN_BACK", "Taken back"],
              ]}
            />
          )}
        />
        <Field
          label={known === "CASHBACK_INR" ? "Cashback" : label}
          error={errors.quantity?.message}
          hint="For this purchase only. Enter 0 if nothing arrived."
        >
          {known && !points ? (
            <RupeeInput {...form.register("quantity")} />
          ) : (
            <Input inputMode="decimal" autoComplete="off" {...form.register("quantity")} />
          )}
        </Field>
        {!known && (
          <Field label="Kind of reward">
            <Select {...form.register("unit")}>
              <option value="POINTS">Points</option>
              <option value="CASHBACK_INR">Cashback in rupees</option>
              <option value="MERCHANT_BALANCE_INR">Store balance in rupees</option>
            </Select>
          </Field>
        )}
        <Field label="Date on your statement" error={errors.credited_on?.message}>
          <Input
            type="date"
            min={item.transaction_date}
            max={addDays(todayIST(), 7)}
            {...form.register("credited_on")}
          />
        </Field>
        <Field
          label="Category code (MCC)"
          optional
          error={errors.reported_mcc?.message}
          hint="Four digits. Some statements and bank apps show it."
        >
          <Input inputMode="numeric" autoComplete="off" maxLength={4} {...form.register("reported_mcc")} />
        </Field>
      </div>
      <Checkbox
        label="This purchase was not refunded and not converted to EMI"
        {...form.register("unchanged")}
      />
      {duplicate && (
        <Alert tone="warn" role="alert" title="You already entered the same rewards for this date">
          <Button variant="secondary" className="mt-3" onClick={send(true)}>
            Save it as a separate entry
          </Button>
        </Alert>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" loading={add.isPending}>
          Check my rewards
        </Button>
        <Button variant="quiet" onClick={onDone}>
          Cancel
        </Button>
        <p role="status" className="text-sm text-muted">
          {add.isPending && "Checking limits, exclusions and rules"}
        </p>
      </div>
    </form>
  );
}

export function RefundForm({ item, onDone }: { item: Transaction; onDone: () => void }) {
  const add = useAddEntry(item.id, "adjustments");
  const [message, setMessage] = useState<string | null>(null);
  const form = useForm<RefundValues>({
    resolver: zodResolver(refundSchema),
    defaultValues: {
      adjustment_type: "REFUND",
      amount: item.refundable.replace(/\.00$/, ""),
      adjustment_date: todayIST(),
    },
  });
  const { errors } = form.formState;
  const submit = form.handleSubmit(async (values) => {
    setMessage(null);
    try {
      await add.mutateAsync({ ...values, amount: cleanAmount(values.amount) });
      onDone();
    } catch (error) {
      setMessage(applyServerErrors(error, form.setError, ["amount", "adjustment_date"]));
    }
  });
  return (
    <form noValidate onSubmit={submit} className="space-y-4">
      {message && (
        <Alert tone="bad" role="alert">
          {message}
        </Alert>
      )}
      <Field label="What happened">
        <Select {...form.register("adjustment_type")}>
          <option value="REFUND">The shop refunded money</option>
          <option value="REVERSAL">The payment was reversed</option>
          <option value="CHARGEBACK">The bank paid me back after a dispute</option>
        </Select>
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Amount" error={errors.amount?.message} hint={`Up to ${formatINR(item.refundable)}`}>
          <RupeeInput {...form.register("amount")} />
        </Field>
        <Field label="Date" error={errors.adjustment_date?.message}>
          <Input
            type="date"
            min={item.transaction_date}
            max={todayIST()}
            {...form.register("adjustment_date")}
          />
        </Field>
      </div>
      <div className="flex flex-wrap gap-3">
        <Button type="submit" loading={add.isPending}>
          Save refund
        </Button>
        <Button variant="quiet" onClick={onDone}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
