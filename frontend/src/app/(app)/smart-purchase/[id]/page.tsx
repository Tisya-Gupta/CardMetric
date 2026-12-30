"use client";

import { ChevronLeft } from "lucide-react";
import Link from "next/link";
import { notFound, useParams } from "next/navigation";
import { QueryView } from "@/components/ui/states";
import { LoadingRows } from "@/components/ui/surface";
import { Results } from "@/features/purchases/results";
import { useComparison } from "@/features/purchases/use-purchases";
import { ApiError } from "@/services/api";

export default function Comparison() {
  const { id } = useParams<{ id: string }>();
  const comparison = useComparison(id);
  if (comparison.error instanceof ApiError && [404, 422].includes(comparison.error.status)) notFound();
  return (
    <>
      <Link
        href="/smart-purchase"
        className="mb-2 inline-flex min-h-11 items-center gap-1 text-sm font-medium text-brand hover:underline"
      >
        <ChevronLeft className="size-4" aria-hidden />
        New comparison
      </Link>
      <QueryView query={comparison} loading={<LoadingRows rows={4} label="Loading the comparison" />}>
        {(scenario) => <Results key={scenario.id} scenario={scenario} />}
      </QueryView>
    </>
  );
}
