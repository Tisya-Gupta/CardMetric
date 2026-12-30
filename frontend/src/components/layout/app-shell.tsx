"use client";

import { LogOut, Menu, Scale } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { ButtonLink } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ErrorState } from "@/components/ui/states";
import { LoadingRows } from "@/components/ui/surface";
import { useLogout, useMe } from "@/hooks/use-session";
import { cn } from "@/lib/cn";
import { Brand } from "./brand";
import { accountNav, isActive, mobileTabs, primaryNav, type NavItem } from "./navigation";

const hasOptimizer = primaryNav.some((item) => item.href === "/smart-purchase");

function SideLink({ item, active, onDark }: { item: NavItem; active: boolean; onDark: boolean }) {
  const Icon = item.icon;
  return (
    <Link
      href={item.href}
      aria-current={active ? "page" : undefined}
      className={cn(
        "flex min-h-11 items-center gap-3 rounded-lg px-3 text-[0.9375rem] font-medium",
        onDark
          ? active
            ? "bg-white/15 text-white"
            : "text-white/80 hover:bg-white/10 hover:text-white"
          : active
            ? "bg-brand-soft text-brand-dark"
            : "hover:bg-sunken",
      )}
    >
      <Icon className="size-5 shrink-0" aria-hidden />
      {item.label}
    </Link>
  );
}

function LogoutButton({ className }: { className?: string }) {
  const logout = useLogout();
  return (
    <button
      type="button"
      onClick={() => logout.mutate()}
      disabled={logout.isPending}
      className={cn(
        "flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-[0.9375rem] font-medium",
        className,
      )}
    >
      <LogOut className="size-5" aria-hidden />
      Log out
    </button>
  );
}

function MobileBar({ pathname }: { pathname: string }) {
  // The path the menu was opened on: navigating elsewhere closes it without an effect.
  const [openOn, setOpenOn] = useState<string | null>(null);
  const tabs = primaryNav.filter((item) => mobileTabs.includes(item.href));
  const rest = [...primaryNav.filter((item) => !mobileTabs.includes(item.href)), ...accountNav];
  const tab = "flex min-h-14 flex-1 flex-col items-center justify-center gap-0.5 text-xs font-medium";
  return (
    <>
      <nav
        aria-label="Main"
        className="fixed inset-x-0 bottom-0 z-30 flex print:hidden border-t border-line bg-surface pb-[env(safe-area-inset-bottom)] md:hidden"
      >
        {tabs.map((item) => {
          const active = isActive(pathname, item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? "page" : undefined}
              className={cn(tab, active ? "text-brand" : "text-muted")}
            >
              <item.icon className="size-5" aria-hidden />
              {item.short ?? item.label}
            </Link>
          );
        })}
        <button type="button" className={cn(tab, "text-muted")} onClick={() => setOpenOn(pathname)}>
          <Menu className="size-5" aria-hidden />
          More
        </button>
      </nav>
      <Dialog
        open={openOn === pathname}
        onOpenChange={(open) => setOpenOn(open ? pathname : null)}
        title="More"
      >
        <nav aria-label="More pages" className="space-y-1">
          {rest.map((item) => (
            <SideLink key={item.href} item={item} active={isActive(pathname, item.href)} onDark={false} />
          ))}
          <LogoutButton className="hover:bg-sunken" />
        </nav>
      </Dialog>
    </>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const me = useMe();
  const signedOut = me.data === null;

  useEffect(() => {
    if (signedOut) router.replace(`/login?next=${encodeURIComponent(pathname + window.location.search)}`);
  }, [signedOut, pathname, router]);

  return (
    <div className="md:grid md:min-h-dvh md:grid-cols-[15.500rem_minmax(0,1fr)]">
      <aside className="on-dark sticky top-0 hidden h-dvh print:hidden flex-col overflow-y-auto bg-deep p-4 text-white md:flex">
        <div className="mb-6 px-2 pt-2">
          <Brand href="/dashboard" tone="light" />
        </div>
        {hasOptimizer && (
          <ButtonLink href="/smart-purchase" variant="accent" className="mb-5">
            <Scale className="size-5" aria-hidden />
            Compare a purchase
          </ButtonLink>
        )}
        <nav aria-label="Main" className="space-y-1">
          {primaryNav.map((item) => (
            <SideLink key={item.href} item={item} active={isActive(pathname, item.href)} onDark />
          ))}
        </nav>
        <div className="mt-auto space-y-1 border-t border-white/15 pt-4">
          {accountNav.map((item) => (
            <SideLink key={item.href} item={item} active={isActive(pathname, item.href)} onDark />
          ))}
          <LogoutButton className="text-white/80 hover:bg-white/10 hover:text-white" />
          {me.data && <p className="truncate px-3 pt-2 text-sm text-white/70">{me.data.email}</p>}
        </div>
      </aside>
      <div className="min-w-0 pb-24 md:pb-0">
        <header className="border-b border-line bg-surface px-4 py-3 md:hidden">
          <Brand href="/dashboard" />
        </header>
        <main id="main" className="mx-auto w-full max-w-5xl px-4 py-6 sm:px-6 md:py-9">
          {me.data ? (
            children
          ) : me.isError ? (
            <ErrorState error={me.error} onRetry={() => me.refetch()} />
          ) : (
            <LoadingRows label="Loading your account" />
          )}
        </main>
      </div>
      <MobileBar pathname={pathname} />
    </div>
  );
}
