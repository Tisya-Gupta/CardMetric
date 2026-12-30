"use client";

import { ChevronLeft } from "lucide-react";
import Link from "next/link";
import { notFound, useParams } from "next/navigation";
import { QueryView } from "@/components/ui/states";
import { LoadingRows } from "@/components/ui/surface";
import { TransactionDetail } from "@/features/transactions/detail";
import { useTransaction } from "@/features/transactions/use-transactions";
import { ApiError } from "@/services/api";

export default function Purchase() {
  const { id } = useParams<{ id: string }>();
  const purchase = useTransaction(id);
  if (purchase.error instanceof ApiError && [404, 422].includes(purchase.error.status)) notFound();
  return (
    <>
      <Link
        href="/purchases"
        className="mb-2 inline-flex min-h-11 items-center gap-1 text-sm font-medium text-brand hover:underline"
      >
        <ChevronLeft className="size-4" aria-hidden />
        All purchases
      </Link>
      <QueryView query={purchase} loading={<LoadingRows rows={4} label="Loading the purchase" />}>
        {(item) => <TransactionDetail item={item} />}
      </QueryView>
    </>
  );
}
