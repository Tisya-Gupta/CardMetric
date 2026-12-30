"use client";

import { ChevronLeft } from "lucide-react";
import Link from "next/link";
import { notFound, useParams } from "next/navigation";
import { QueryView } from "@/components/ui/states";
import { LoadingRows } from "@/components/ui/surface";
import { InsightDetail } from "@/features/advisor/detail";
import { useInsight } from "@/features/advisor/use-advisor";
import { ApiError } from "@/services/api";

export default function AdvisorInsight() {
  const { id } = useParams<{ id: string }>();
  const insight = useInsight(id);
  if (insight.error instanceof ApiError && [404, 422].includes(insight.error.status)) notFound();
  return (
    <>
      <Link
        href="/card-advisor"
        className="mb-2 inline-flex min-h-11 items-center gap-1 text-sm font-medium text-brand hover:underline"
      >
        <ChevronLeft className="size-4" aria-hidden />
        All insights
      </Link>
      <QueryView query={insight} loading={<LoadingRows rows={4} label="Loading the insight" />}>
        {(data) => <InsightDetail insight={data} />}
      </QueryView>
    </>
  );
}
