import {
  BadgeCheck,
  ChartNoAxesColumn,
  Coins,
  CreditCard,
  LayoutDashboard,
  Lightbulb,
  Scale,
  Settings,
  ShoppingBag,
  type LucideIcon,
} from "lucide-react";

export type NavItem = { href: string; label: string; short?: string; icon: LucideIcon };

export const primaryNav: NavItem[] = [
  { href: "/dashboard", label: "Dashboard", short: "Home", icon: LayoutDashboard },
  { href: "/smart-purchase", label: "Smart Purchase", short: "Compare", icon: Scale },
  { href: "/purchases", label: "Purchases", icon: ShoppingBag },
  { href: "/reward-verification", label: "Verification", short: "Verify", icon: BadgeCheck },
  { href: "/reward-valuation", label: "Point value", icon: Coins },
  { href: "/portfolio-insights", label: "Insights", icon: ChartNoAxesColumn },
  { href: "/card-advisor", label: "Advisor", icon: Lightbulb },
  { href: "/cards", label: "My Cards", icon: CreditCard },
];

export const accountNav: NavItem[] = [{ href: "/settings", label: "Settings and privacy", icon: Settings }];

/** The routes kept in the phone's bottom bar; everything else is under More. */
export const mobileTabs = ["/dashboard", "/smart-purchase", "/purchases", "/reward-verification"];

export const isActive = (pathname: string, href: string) =>
  pathname === href || pathname.startsWith(`${href}/`);
