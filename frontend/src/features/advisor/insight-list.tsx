import { ChevronRight } from "lucide-react";
import Link from "next/link";
import { Badge, type Tone } from "@/components/ui/surface";
import { formatINR, formatInstant } from "@/lib/format";
import type { InsightSummary } from "./use-advisor";

const STATES: Record<InsightSummary["status"], { label: string; tone: Tone }> = {
  NEW: { label: "New", tone: "brand" },
  SAVED: { label: "Saved", tone: "good" },
  DISMISSED: { label: "Dismissed", tone: "neutral" },
  OUTDATED: { label: "Earlier analysis", tone: "neutral" },
};

const CONFIDENCE = { LOW: "Low confidence", MEDIUM: "Medium confidence", HIGH: "High confidence" } as const;

export function StateBadge({ status }: { status: InsightSummary["status"] }) {
  return <Badge tone={STATES[status].tone}>{STATES[status].label}</Badge>;
}

export function InsightList({ items }: { items: InsightSummary[] }) {
  return (
    <ul className="-my-3 divide-y divide-line">
      {items.map((item) => (
        <li key={item.id}>
          <Link
            href={`/card-advisor/${item.id}`}
            className="flex items-center justify-between gap-4 rounded-lg py-4 hover:text-brand"
          >
            <span className="min-w-0">
              <span className="flex flex-wrap items-center gap-2">
                <span className="font-semibold">{item.title}</span>
                <StateBadge status={item.status} />
              </span>
              <span className="mt-0.5 block">{item.text}</span>
              <span className="figures mt-0.5 block text-sm text-muted">
                {formatInstant(item.created_at)}. {CONFIDENCE[item.confidence]}.
                {item.kind === "NO_CHANGE" &&
                  item.card &&
                  item.net_benefit &&
                  ` Closest card: ${item.card.name}, ${formatINR(item.net_benefit)} a year.`}
              </span>
            </span>
            <ChevronRight className="size-4 shrink-0 text-muted" aria-hidden />
          </Link>
        </li>
      ))}
    </ul>
  );
}
