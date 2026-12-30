"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { Brand } from "@/components/layout/brand";
import { isActive } from "@/components/layout/navigation";
import { ErrorState } from "@/components/ui/states";
import { LoadingRows } from "@/components/ui/surface";
import { cn } from "@/lib/cn";
import { api } from "@/services/api";
import { hasRole, useAdmin } from "./use-admin";

const links = [
  { href: "/admin", label: "Overview" },
  { href: "/admin/review-queue", label: "Review queue" },
  { href: "/admin/cards", label: "Cards" },
  { href: "/admin/offers", label: "Offers" },
  { href: "/admin/issuers", label: "Issuers" },
  { href: "/admin/sources", label: "Sources" },
];

export function AdminShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const admin = useAdmin();
  const signedOut = admin.data === null;

  useEffect(() => {
    if (signedOut) router.replace("/admin/login");
  }, [signedOut, router]);

  async function logout() {
    await api("/admin/auth/logout", { method: "POST" }).catch(() => undefined);
    // A full page load also clears admin data held in memory.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.assign("/admin/login");
  }

  const items = hasRole(admin.data, "REVIEWER")
    ? [...links, { href: "/admin/audit", label: "Audit log" }]
    : links;

  return (
    <>
      <header className="on-dark bg-deep text-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-6 gap-y-2 px-4 pt-3 sm:px-6">
          <div className="flex items-center gap-3">
            <Brand href="/admin" tone="light" />
            <span className="rounded bg-white/15 px-2 py-0.5 text-sm font-medium">Admin</span>
          </div>
          {admin.data && (
            <p className="flex items-center gap-4 text-sm text-white/80">
              {admin.data.display_name}
              <button
                type="button"
                onClick={logout}
                className="min-h-11 rounded-lg px-2 font-semibold text-white hover:underline"
              >
                Log out
              </button>
            </p>
          )}
          <nav aria-label="Administration" className="-mb-px flex w-full gap-1 overflow-x-auto">
            {items.map((item) => {
              const active = item.href === "/admin" ? pathname === "/admin" : isActive(pathname, item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "flex min-h-11 items-center border-b-3 px-3 text-[0.9375rem] font-medium whitespace-nowrap",
                    active
                      ? "border-marigold text-white"
                      : "border-transparent text-white/75 hover:text-white",
                  )}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>
      </header>
      <main id="main" className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 md:py-9">
        {admin.data ? (
          children
        ) : admin.isError ? (
          <ErrorState error={admin.error} onRetry={() => admin.refetch()} />
        ) : (
          <LoadingRows label="Loading" />
        )}
      </main>
    </>
  );
}
