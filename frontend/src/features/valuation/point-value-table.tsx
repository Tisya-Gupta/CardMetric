import { Badge } from "@/components/ui/surface";
import { SourceNote } from "@/features/cards/source-note";
import { formatINR, formatQuantity, formatRate, isZero } from "@/lib/format";
import type { Schemas } from "@/services/api";

export function PointValueTable({ options }: { options: Schemas["RedemptionValue"][] }) {
  return (
    <ul className="divide-y divide-line" aria-label="Ways to redeem">
      {options.map((option) => (
        <li key={option.key} className="py-3 first:pt-0 last:pb-0">
          <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
            <p className="flex flex-wrap items-center gap-2 font-medium">
              {option.label}
              {option.is_chosen && <Badge tone="brand">Used here</Badge>}
              {option.availability === "LIMITED" && <Badge tone="warn">Limited</Badge>}
              {option.availability === "SUSPENDED" && <Badge tone="bad">Suspended</Badge>}
            </p>
            <p className="figures font-semibold">
              {(option.is_upper_bound || option.availability === "LIMITED") && (
                <span className="font-normal text-muted">up to </span>
              )}
              {formatINR(option.value)}
            </p>
          </div>
          <p className="figures text-sm text-muted">
            {formatRate(option.gross_per_point)} per point
            {!isZero(option.fee_per_point) &&
              `, ${formatRate(option.net_per_point)} after the redemption fee`}
            {option.is_estimate && ". The value of a partner mile is our estimate"}
            {option.minimum_points &&
              !isZero(option.minimum_points) &&
              `. From ${formatQuantity(option.minimum_points)} points`}
          </p>
          {option.restrictions && <p className="text-sm text-muted">{option.restrictions}</p>}
          <SourceNote source={option.source ?? null} about={option.label} />
        </li>
      ))}
    </ul>
  );
}
