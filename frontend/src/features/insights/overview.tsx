import { ChevronRight } from "lucide-react";
import Link from "next/link";
import { ButtonLink } from "@/components/ui/button";
import { Alert, EmptyState, Panel, PanelHeading } from "@/components/ui/surface";
import { Table } from "@/components/ui/table";
import { formatDate, formatINR, formatQuantity, isZero, plural } from "@/lib/format";
import type { Insights } from "./use-insights";

type Category = Insights["categories"][number];

function bestCard(item: Category): string {
  const [best] = item.returns;
  if (!best || isZero(best.value)) return "None of your cards";
  return best.card.name;
}

function Coverage({ categories }: { categories: Category[] }) {
  return (
    <Panel>
      <PanelHeading>Your best card for each category</PanelHeading>
      <Table
        label="Best card for each category"
        head={["Category", "Spending", "Best card", "Return", "Used"]}
      >
        {categories.map((item) => {
          const [best, ...others] = item.returns;
          return (
            <tr key={item.category}>
              <td className="font-medium">{item.label}</td>
              <td className="figures">{formatINR(item.amount)}</td>
              <td className="min-w-44">
                {bestCard(item)}
                {others.length > 0 && (
                  <span className="figures block text-sm text-muted">
                    {others.map((other) => `${other.card.name} ${formatQuantity(other.percent)}%`).join(", ")}
                  </span>
                )}
              </td>
              <td className="figures whitespace-nowrap">
                {best && (
                  <>
                    <span className="font-semibold">{formatQuantity(best.percent)}%</span>
                    <span className="block text-sm text-muted">{formatINR(best.value)}</span>
                  </>
                )}
              </td>
              <td className="whitespace-nowrap">
                {item.recorded_purchases
                  ? `${item.on_best_card} of ${plural(item.recorded_purchases, "purchase")}`
                  : "No purchases yet"}
              </td>
            </tr>
          );
        })}
      </Table>
      <p className="mt-4 text-sm text-muted">
        Return is the value of rewards under today&apos;s terms if that card pays for the whole category,
        monthly limits included. Shop offers are not part of it.
      </p>
    </Panel>
  );
}

function Missed({ missed }: { missed: NonNullable<Insights["missed"]> }) {
  return (
    <Panel>
      <PanelHeading>Missed opportunities</PanelHeading>
      {missed.count ? (
        <>
          <p>
            Another card you hold would have returned{" "}
            <strong className="figures">{formatINR(missed.total)}</strong> more on {missed.count} of{" "}
            {plural(missed.compared, "purchase")}.
          </p>
          <ul className="mt-3 divide-y divide-line">
            {missed.items.map((item) => (
              <li key={item.transaction_id}>
                <Link
                  href={`/purchases/${item.transaction_id}`}
                  className="flex items-center justify-between gap-4 rounded-lg py-3 hover:text-brand"
                >
                  <span className="min-w-0">
                    <span className="block font-medium">
                      {item.product ? `${item.product} at ${item.merchant_name}` : item.merchant_name}
                      <span className="figures">, {formatINR(item.amount)}</span>
                    </span>
                    <span className="figures block text-sm text-muted">
                      {formatDate(item.transaction_date)}. {item.better_card.name}{" "}
                      {formatINR(item.better_value)}, {item.card.name} {formatINR(item.value)}
                    </span>
                  </span>
                  <span className="flex shrink-0 items-center gap-2">
                    <span className="figures font-semibold">{formatINR(item.extra)}</span>
                    <ChevronRight className="size-4 text-muted" aria-hidden />
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <p>
          {missed.compared
            ? `None in ${plural(missed.compared, "recorded purchase")}. You used a card that returned as much as any other you hold.`
            : "No recorded purchase to compare yet."}
        </p>
      )}
      <p className="mt-3 text-sm text-muted">
        Uses the terms of each purchase date, without shop offers. Differences under ₹10 are left out.
        {missed.not_compared > 0 &&
          ` ${plural(missed.not_compared, "purchase")} could not be compared, because the card had no verified terms on that date.`}
      </p>
    </Panel>
  );
}

function Usage({ usage }: { usage: Insights["usage"] }) {
  if (!usage.length) return null;
  return (
    <Panel>
      <PanelHeading>Cards you used</PanelHeading>
      <ul className="-my-2 divide-y divide-line">
        {usage.map((item) => (
          <li key={item.card.slug} className="flex items-baseline justify-between gap-4 py-2.5">
            <span>
              <span className="block font-medium">{item.card.name}</span>
              <span className="block text-sm text-muted">{plural(item.purchases, "purchase")}</span>
            </span>
            <span className="figures text-right">
              <span className="block font-semibold">{formatINR(item.amount)}</span>
              <span className="block text-sm text-muted">{formatQuantity(item.share)}%</span>
            </span>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function Overlaps({ overlaps }: { overlaps: Insights["overlaps"] }) {
  return (
    <Panel>
      <PanelHeading>Cards that do the same job</PanelHeading>
      {overlaps.length ? (
        <ul className="space-y-3">
          {overlaps.map((item) => (
            <li key={item.cards.map((card) => card.slug).join()}>
              <span className="block font-medium">{item.cards.map((card) => card.name).join(" and ")}</span>
              <span className="block text-sm text-muted">
                Nearly the same return for {item.categories.join(", ")}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-muted">None of your cards return nearly the same for a category.</p>
      )}
    </Panel>
  );
}

export function InsightsOverview({ data }: { data: Insights }) {
  const { categories, missed, cards_without_rules: unverified } = data;
  if (!data.cards_held) {
    return (
      <EmptyState title="Add the cards you hold" action={<ButtonLink href="/cards">Add a card</ButtonLink>}>
        Then we can show which of them fits which spending.
      </EmptyState>
    );
  }
  if (data.basis.sufficiency === "NONE") {
    return (
      <EmptyState
        title="Not enough data yet"
        action={<ButtonLink href="/purchases/new">Record purchase</ButtonLink>}
      >
        You recorded {plural(data.basis.recorded_purchases, "purchase")} in this period. We show results from
        five purchases, or as soon as you enter your usual month below.
      </EmptyState>
    );
  }
  return (
    <>
      {unverified.length > 0 && (
        <Alert tone="warn">
          Without verified terms we leave out {unverified.map((card) => card.name).join(", ")}.
        </Alert>
      )}
      {categories.some((item) => item.returns.length) && <Coverage categories={categories} />}
      {missed && <Missed missed={missed} />}
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Usage usage={data.usage} />
        {data.cards_held > 1 && <Overlaps overlaps={data.overlaps} />}
      </div>
    </>
  );
}
