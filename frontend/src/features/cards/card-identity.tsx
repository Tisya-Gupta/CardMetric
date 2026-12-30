import { BadgeCheck, CircleHelp, Clock } from "lucide-react";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/surface";
import { formatDate } from "@/lib/format";
import type { CardSummary } from "./use-cards";

export const NETWORKS: Record<string, string> = {
  VISA: "Visa",
  MASTERCARD: "Mastercard",
  RUPAY: "RuPay",
  AMEX: "American Express",
  DINERS: "Diners Club",
};

export function VerificationBadge({ verification }: { verification: CardSummary["verification"] }) {
  if (verification.state === "NOT_VERIFIED") {
    return (
      <Badge>
        <CircleHelp className="size-3.5" aria-hidden />
        Not verified yet
      </Badge>
    );
  }
  const date = verification.last_verified_on ? formatDate(verification.last_verified_on) : "";
  return verification.state === "STALE" ? (
    <Badge tone="warn">
      <Clock className="size-3.5" aria-hidden />
      Last verified {date}
    </Badge>
  ) : (
    <Badge tone="good">
      <BadgeCheck className="size-3.5" aria-hidden />
      Verified {date}
    </Badge>
  );
}

/** Name, bank and network as text. CardMetric never draws a picture of the user's card. */
export function CardIdentity({
  card,
  nickname,
  children,
}: {
  card: CardSummary;
  nickname?: string | null;
  children?: ReactNode;
}) {
  return (
    <div className="min-w-0">
      <p className="font-semibold">
        {nickname ? `${nickname} (${card.name})` : card.name}
        {card.is_demo && (
          <Badge tone="info" className="ml-2 align-middle">
            Demo
          </Badge>
        )}
      </p>
      <p className="text-sm text-muted">
        {card.issuer} · {NETWORKS[card.network] ?? card.network}
      </p>
      {children}
    </div>
  );
}
