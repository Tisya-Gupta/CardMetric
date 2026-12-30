import type { Tone } from "@/components/ui/surface";
import { formatINR, formatQuantity } from "@/lib/format";
import type { TransactionSummary } from "./use-transactions";

type Group = TransactionSummary["group"];

export const GROUPS: Record<Group, { title: string; about: string }> = {
  NEEDS_ANSWER: { title: "Needs your answer", about: "One more detail would settle these." },
  ASK_BANK: {
    title: "Needs investigation",
    about: "The published terms do not explain the difference. We have a message ready for your bank.",
  },
  OVERDUE: { title: "Did the rewards arrive?", about: "The usual waiting time is over." },
  AWAITING: { title: "Awaiting rewards", about: "Nothing to do yet." },
  CHECKED: { title: "Checked", about: "Matched, explained or refunded." },
  NOT_COVERED: {
    title: "Can't be checked",
    about: "We have no verified terms for these cards on that date.",
  },
};

export const STATUSES = {
  AWAITING_REWARDS: "Awaiting rewards",
  MATCHED: "Matched",
  EXPLAINED_DIFFERENCE: "Explained difference",
  NEEDS_INVESTIGATION: "Needs investigation",
  INSUFFICIENT_INFORMATION: "Needs one more detail",
  INVALIDATED_BY_REFUND: "Refunded",
} as const;

const TONES: Record<keyof typeof STATUSES, Tone> = {
  AWAITING_REWARDS: "info",
  MATCHED: "good",
  EXPLAINED_DIFFERENCE: "good",
  NEEDS_INVESTIGATION: "warn",
  INSUFFICIENT_INFORMATION: "warn",
  INVALIDATED_BY_REFUND: "neutral",
};

export function statusLabel({ status, group }: { status: string; group: Group }): {
  label: string;
  tone: Tone;
} {
  if (group === "OVERDUE") return { label: "Did they arrive?", tone: "warn" };
  if (group === "NOT_COVERED") return { label: "No verified terms", tone: "neutral" };
  const known = status as keyof typeof STATUSES;
  if (known === "NEEDS_INVESTIGATION" && group === "CHECKED")
    return { label: "More than expected", tone: "info" };
  return { label: STATUSES[known], tone: TONES[known] };
}

const UNITS: Record<string, string> = { CASHBACK_INR: "cashback", MERCHANT_BALANCE_INR: "store balance" };

/** "400 points" or "₹499 store balance". */
export function formatReward(unit: string | null, value: string): string {
  if (!unit || unit === "POINTS") return `${formatQuantity(value)} points`;
  return `${formatINR(value)} ${UNITS[unit]}`;
}
