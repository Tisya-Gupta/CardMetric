import { Badge, type Tone } from "@/components/ui/surface";

const STATES: Record<string, { label: string; tone: Tone }> = {
  DRAFT: { label: "Draft", tone: "neutral" },
  IN_REVIEW: { label: "In review", tone: "warn" },
  APPROVED: { label: "Approved", tone: "info" },
  PUBLISHED: { label: "Published", tone: "good" },
  SUPERSEDED: { label: "Superseded", tone: "neutral" },
  WITHDRAWN: { label: "Withdrawn", tone: "neutral" },
};

export function StatusBadge({ status }: { status: string }) {
  const state = STATES[status] ?? { label: status, tone: "neutral" as const };
  return <Badge tone={state.tone}>{state.label}</Badge>;
}

export const REASONS: Record<string, string> = {
  INITIAL: "First version",
  ISSUER_CHANGE: "The bank changed its terms",
  CORRECTION: "We made a mistake",
};
