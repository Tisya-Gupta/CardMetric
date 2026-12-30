import { ChevronRight } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

export function PageHeader({
  title,
  description,
  crumbs,
  action,
}: {
  title: string;
  description?: ReactNode;
  crumbs?: { label: string; href: string }[];
  action?: ReactNode;
}) {
  return (
    <header className="mb-6">
      {crumbs && (
        <nav aria-label="Breadcrumb" className="mb-2">
          <ol className="flex flex-wrap items-center gap-1 text-sm text-muted">
            {crumbs.map((crumb) => (
              <li key={crumb.href} className="flex items-center gap-1">
                <Link href={crumb.href} className="rounded py-1 font-medium text-brand hover:underline">
                  {crumb.label}
                </Link>
                <ChevronRight className="size-4" aria-hidden />
              </li>
            ))}
            <li aria-current="page">{title}</li>
          </ol>
        </nav>
      )}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-2xl font-semibold sm:text-[1.75rem]">{title}</h1>
          {description && <div className="mt-1 max-w-prose text-muted">{description}</div>}
        </div>
        {action}
      </div>
    </header>
  );
}
