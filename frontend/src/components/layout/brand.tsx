import Link from "next/link";
import { cn } from "@/lib/cn";

export function Mark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={cn("size-8", className)} aria-hidden>
      <rect width="32" height="32" rx="8" fill="#10383c" />
      <path d="M8 21v-6m5.300 6V11m5.400 10V8" stroke="#8fc7c4" strokeWidth="3" strokeLinecap="round" />
      <path d="M24 21V6" stroke="#f2a900" strokeWidth="3" strokeLinecap="round" />
      <path d="M7 25.500h18" stroke="#fff" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

export function Brand({ href, tone = "ink" }: { href: string; tone?: "ink" | "light" }) {
  return (
    <Link
      href={href}
      className={cn(
        "inline-flex items-center gap-2.5 rounded-lg text-lg font-semibold tracking-tight",
        tone === "light" ? "text-white" : "text-ink",
      )}
    >
      <Mark />
      CardMetric
    </Link>
  );
}
