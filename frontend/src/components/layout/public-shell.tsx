import Link from "next/link";
import type { ReactNode } from "react";
import { Brand } from "./brand";
import { SessionLinks } from "./session-links";

export function PublicShell({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-3 sm:px-6">
          <Brand href="/" />
          <nav aria-label="Main" className="flex shrink-0 items-center gap-1 sm:gap-2">
            <Link
              href="/how-it-works"
              className="hidden rounded-lg px-3 py-2.5 font-medium hover:bg-sunken sm:block"
            >
              How it works
            </Link>
            <SessionLinks />
          </nav>
        </div>
      </header>
      <main id="main" className="flex-1">
        {children}
      </main>
      <footer className="border-t border-line bg-surface">
        <div className="mx-auto flex max-w-6xl flex-wrap justify-between gap-x-8 gap-y-2 px-4 py-6 text-sm text-muted sm:px-6">
          <p className="max-w-prose">
            Estimates are based on published card terms and the facts you enter. Your bank decides final
            rewards.
          </p>
          <nav aria-label="Legal" className="flex gap-4">
            <Link href="/how-it-works" className="py-1 hover:underline">
              How it works
            </Link>
            <Link href="/privacy" className="py-1 hover:underline">
              Privacy
            </Link>
            <Link href="/terms" className="py-1 hover:underline">
              Terms
            </Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
