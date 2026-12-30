import { Alert } from "@/components/ui/surface";
import { formatDate } from "@/lib/format";
import type { Insights } from "./use-insights";

/** What the numbers rest on. Shown above every result, never hidden. */
export function BasisNote({ basis }: { basis: Insights["basis"] }) {
  const low = basis.sufficiency === "LOW";
  return (
    <Alert tone={low ? "warn" : "info"} title={low ? "Low confidence" : undefined}>
      <p>
        {basis.notice} {formatDate(basis.from_date)} to {formatDate(basis.to_date)}.
      </p>
      {low && <p>More purchases, or your usual monthly spending, make the result more reliable.</p>}
    </Alert>
  );
}
