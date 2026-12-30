import { ChevronRight } from "lucide-react";
import Link from "next/link";
import { formatDate, formatINR } from "@/lib/format";
import type { Schemas } from "@/services/api";

export function ComparisonList({ items }: { items: Schemas["ScenarioSummary"][] }) {
  return (
    <ul className="-my-3 divide-y divide-line">
      {items.map((item) => (
        <li key={item.id}>
          <Link
            href={`/smart-purchase/${item.id}`}
            className="flex items-center justify-between gap-4 rounded-lg py-3 hover:text-brand"
          >
            <span className="min-w-0">
              <span className="block font-medium">
                {item.product ? `${item.product} at ${item.merchant_name}` : item.merchant_name}
              </span>
              <span className="block text-sm text-muted">
                {formatDate(item.purchase_date)}
                {item.best_card && `, lowest cost with ${item.best_card}`}
              </span>
            </span>
            <span className="flex shrink-0 items-center gap-2">
              <span className="figures font-semibold">{formatINR(item.amount)}</span>
              <ChevronRight className="size-4 text-muted" aria-hidden />
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
