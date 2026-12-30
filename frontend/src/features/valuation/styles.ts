import type { User } from "@/hooks/use-session";

export type Style = User["valuation_profile"];

export const STYLES: { key: Style; label: string; description: string }[] = [
  { key: "PRACTICAL", label: "Everyday", description: "Vouchers, products or statement credit" },
  { key: "CONSERVATIVE", label: "Cash only", description: "Statement credit, the most cautious value" },
  { key: "TRAVEL", label: "Travel", description: "Flights, hotels and partner transfers too" },
  { key: "CUSTOM", label: "My own value", description: "You set what a point is worth to you" },
];
