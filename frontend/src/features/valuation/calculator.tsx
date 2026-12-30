"use client";

import { useMutation } from "@tanstack/react-query";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Field, Input, Select } from "@/components/ui/field";
import { Alert, Panel, PanelHeading } from "@/components/ui/surface";
import { useSaveUser } from "@/features/account/profile-settings";
import type { UserCard } from "@/features/cards/use-cards";
import type { User } from "@/hooks/use-session";
import { formatDate, formatINR, formatQuantity, formatRate } from "@/lib/format";
import { cleanAmount } from "@/schemas/purchase";
import { api, errorMessage, type Schemas } from "@/services/api";
import { PointValueTable } from "./point-value-table";
import { customProblem, StylePicker } from "./style-picker";
import type { Style } from "./styles";

function Result({ data }: { data: Schemas["ValuationResponse"] }) {
  return (
    <Panel aria-live="polite">
      <p className="text-muted">
        {formatQuantity(data.points)} {data.card.name} points are worth about
      </p>
      <p className="figures mt-1 text-4xl font-semibold">{formatINR(data.value)}</p>
      <p className="figures mt-1">
        {data.valued_as ? `As ${data.valued_as.toLowerCase()}, ` : ""}
        {formatRate(data.per_point)} for each point. Depending on how you redeem, from{" "}
        {formatINR(data.lowest)} to {formatINR(data.highest)}.
      </p>
      {data.notes.length > 0 && (
        <ul className="mt-3 list-disc space-y-0.5 pl-5 text-sm text-muted">
          {data.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      )}
      <h3 className="mt-6 mb-3 font-semibold">Every documented way to redeem</h3>
      <PointValueTable options={data.options} />
      <p className="mt-4 border-t border-line pt-4 text-sm text-muted">
        Card terms last verified on {formatDate(data.rules_last_verified_on)}.
        {data.points_expiry_months && ` Points expire after ${data.points_expiry_months} months.`} Fees are
        spread over a typical request of 5,000 points.
      </p>
    </Panel>
  );
}

export function Calculator({ user, cards }: { user: User; cards: UserCard[] }) {
  const params = useSearchParams();
  const usable = cards.filter((item) => item.card.verification.state !== "NOT_VERIFIED");
  const asked = params.get("card");
  const [slug, setSlug] = useState(
    usable.some((item) => item.card.slug === asked) ? asked! : (usable[0]?.card.slug ?? ""),
  );
  const [points, setPoints] = useState(params.get("points") ?? "");
  const [style, setStyle] = useState<Style>(user.valuation_profile);
  const [custom, setCustom] = useState(user.custom_inr_per_point ?? "");
  const [errors, setErrors] = useState<{ points?: string; custom?: string }>({});
  const valuate = useMutation({
    mutationFn: (body: unknown) =>
      api<Schemas["ValuationResponse"]>("/rewards/valuate", { method: "POST", body }),
  });
  const save = useSaveUser("/users/me/preferences", "PUT");
  const changed =
    style !== user.valuation_profile || (style === "CUSTOM" && custom !== user.custom_inr_per_point);

  function submit() {
    const quantity = cleanAmount(points);
    const valid = /^\d{1,8}(\.\d{1,2})?$/.test(quantity) && Number(quantity) >= 1;
    const next = {
      points: valid ? undefined : "Enter how many points you have",
      custom: customProblem(style, custom),
    };
    setErrors(next);
    if (next.points || next.custom) return;
    valuate.mutate({
      card_slug: slug,
      points: quantity,
      valuation_profile: style,
      custom_inr_per_point: style === "CUSTOM" ? custom : null,
    });
  }

  return (
    <div className="space-y-6">
      <Panel>
        <form
          noValidate
          className="space-y-5"
          onSubmit={(event) => {
            event.preventDefault();
            submit();
          }}
        >
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Card">
              <Select value={slug} onChange={(event) => setSlug(event.target.value)}>
                {usable.map(({ id, nickname, card }) => (
                  <option key={id} value={card.slug}>
                    {nickname ?? card.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Points" error={errors.points}>
              <Input
                inputMode="decimal"
                autoComplete="off"
                placeholder="5,000"
                value={points}
                onChange={(event) => setPoints(event.target.value)}
              />
            </Field>
          </div>
          <StylePicker
            value={style}
            custom={custom}
            customError={errors.custom}
            onChange={setStyle}
            onCustom={setCustom}
          />
          <div className="flex flex-wrap gap-3">
            <Button type="submit" loading={valuate.isPending}>
              Show the value
            </Button>
            {changed && (
              <Button
                variant="secondary"
                loading={save.isPending}
                onClick={() => {
                  const problem = customProblem(style, custom);
                  setErrors({ custom: problem });
                  if (!problem) {
                    save.mutate({
                      valuation_profile: style,
                      custom_inr_per_point: style === "CUSTOM" ? custom : null,
                    });
                  }
                }}
              >
                Use this style in comparisons
              </Button>
            )}
          </div>
        </form>
      </Panel>
      {(valuate.error || save.error) && (
        <Alert tone="bad" role="alert">
          {errorMessage(valuate.error ?? save.error)}
        </Alert>
      )}
      {valuate.data && <Result data={valuate.data} />}
      {!valuate.data && !valuate.error && (
        <Panel>
          <PanelHeading>Why the value differs</PanelHeading>
          <p className="max-w-prose text-muted">
            The same points can be worth three or four times more as flights than as statement credit. Banks
            advertise the highest figure. CardMetric uses the value you are likely to get, after fees.
          </p>
        </Panel>
      )}
    </div>
  );
}
