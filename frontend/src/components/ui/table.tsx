import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

/** A plain data table. It scrolls sideways inside its own box on small screens. */
export function Table({
  label,
  head,
  children,
  className,
}: {
  label: string;
  head: ReactNode[];
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className="-mx-5 overflow-x-auto px-5 sm:-mx-6 sm:px-6"
      tabIndex={0}
      role="region"
      aria-label={label}
    >
      <table className={cn("w-full text-left text-[0.9375rem]", className)}>
        <thead className="border-b border-line-strong/50 text-sm text-muted">
          <tr>
            {head.map((cell, index) => (
              <th key={index} scope="col" className="py-2 pr-4 font-semibold whitespace-nowrap last:pr-0">
                {cell}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line [&_td]:py-3 [&_td]:pr-4 [&_td]:align-top [&_td:last-child]:pr-0">
          {children}
        </tbody>
      </table>
    </div>
  );
}
