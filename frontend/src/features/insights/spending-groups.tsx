import { Panel, PanelHeading } from "@/components/ui/surface";
import { formatINR, formatQuantity, isZero, plural } from "@/lib/format";
import type { Spending } from "./use-insights";

/** One bar per group, on one scale. The number stands beside each bar, so the bar itself is decoration. */
export function SpendingGroups({ data }: { data: Spending }) {
  return (
    <Panel>
      <PanelHeading action={<p className="figures font-semibold">{formatINR(data.total)}</p>}>
        Where you spend
      </PanelHeading>
      <ul className="space-y-4">
        {data.groups
          .filter((group) => !isZero(group.amount))
          .map((group) => (
            <li key={group.group}>
              <div className="flex items-baseline justify-between gap-4">
                <span className="font-medium">{group.label}</span>
                <span className="figures">
                  <span className="font-semibold">{formatINR(group.amount)}</span>{" "}
                  <span className="text-muted">{formatQuantity(group.share)}%</span>
                </span>
              </div>
              <div aria-hidden className="mt-1.5 h-2 rounded-r bg-sunken">
                <div className="h-full min-w-0.5 rounded-r bg-brand" style={{ width: `${group.share}%` }} />
              </div>
              <p className="figures mt-1 text-sm text-muted">
                {[
                  group.recorded_purchases &&
                    `${formatINR(group.recorded_amount)} in ${plural(group.recorded_purchases, "purchase")}`,
                  !isZero(group.declared_amount) && `${formatINR(group.declared_amount)} estimated`,
                ]
                  .filter(Boolean)
                  .join(", ")}
              </p>
            </li>
          ))}
      </ul>
    </Panel>
  );
}
