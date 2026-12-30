import { ChevronRight } from "lucide-react";
import Link from "next/link";
import { Badge } from "@/components/ui/surface";
import { formatDate, formatINR } from "@/lib/format";
import { formatReward, statusLabel } from "./status";
import type { TransactionSummary } from "./use-transactions";

function rewards(item: TransactionSummary): string | null {
  if (item.expected === null)
    return item.actual === null ? null : `${formatReward(item.unit, item.actual)} received`;
  const expected = `${formatReward(item.unit, item.expected)} expected`;
  return item.actual === null ? expected : `${expected}, ${formatReward(item.unit, item.actual)} received`;
}

export function TransactionList({ items }: { items: TransactionSummary[] }) {
  return (
    <ul className="-my-3 divide-y divide-line">
      {items.map((item) => {
        const { label, tone } = statusLabel(item);
        return (
          <li key={item.id}>
            <Link
              href={`/purchases/${item.id}`}
              className="flex items-center justify-between gap-4 rounded-lg py-3 hover:text-brand"
            >
              <span className="min-w-0">
                <span className="block font-medium">
                  {item.product ? `${item.product} at ${item.merchant_name}` : item.merchant_name}
                </span>
                <span className="block text-sm text-muted">
                  {formatDate(item.transaction_date)}, {item.card_name}
                </span>
                <span className="figures block text-sm text-muted">{rewards(item)}</span>
              </span>
              <span className="flex shrink-0 items-center gap-2">
                <span className="flex flex-col items-end gap-1">
                  <span className="figures font-semibold">{formatINR(item.amount_charged)}</span>
                  <Badge tone={tone}>{label}</Badge>
                </span>
                <ChevronRight className="size-4 text-muted" aria-hidden />
              </span>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
