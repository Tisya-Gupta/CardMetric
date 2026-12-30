"use client";

import { ChevronRight } from "lucide-react";
import Link from "next/link";
import { PageHeader } from "@/components/layout/page";
import { ButtonLink } from "@/components/ui/button";
import { QueryView } from "@/components/ui/states";
import { EmptyState, LoadingRows, Panel, PanelHeading } from "@/components/ui/surface";
import { UploadPanel } from "@/features/receipts/upload-panel";
import { useReceipts } from "@/features/receipts/use-receipts";
import { formatDate, formatINR, formatInstant } from "@/lib/format";

const byHand = (
  <ButtonLink variant="secondary" href="/purchases/new">
    Record by hand
  </ButtonLink>
);

export default function Receipts() {
  const receipts = useReceipts();
  return (
    <>
      <PageHeader
        title="Receipts"
        crumbs={[{ label: "Purchases", href: "/purchases" }]}
        description="Upload a receipt and check what we read. You choose the card, because a receipt does not prove which one you used."
        action={byHand}
      />
      <QueryView query={receipts} loading={<LoadingRows rows={3} label="Loading your receipts" />}>
        {({ is_enabled: isEnabled, items }) => (
          <div className="space-y-6">
            {isEnabled ? (
              <UploadPanel />
            ) : (
              <EmptyState title="Receipt reading is switched off" action={byHand}>
                Everything else works as usual. Enter the purchase by hand.
              </EmptyState>
            )}
            {(isEnabled || items.length > 0) && (
              <Panel>
                <PanelHeading>Waiting for you</PanelHeading>
                {items.length ? (
                  <ul className="-my-3 divide-y divide-line">
                    {items.map((item) => (
                      <li key={item.id}>
                        <Link
                          href={`/receipts/${item.id}`}
                          className="flex items-center justify-between gap-4 rounded-lg py-3 hover:text-brand"
                        >
                          <span className="min-w-0">
                            <span className="block truncate font-medium">{item.title}</span>
                            <span className="block text-sm text-muted">
                              Uploaded {formatInstant(item.created_at)}, deleted after{" "}
                              {formatDate(item.expires_on)}
                            </span>
                          </span>
                          <span className="flex shrink-0 items-center gap-2">
                            {item.amount && (
                              <span className="figures font-semibold">{formatINR(item.amount)}</span>
                            )}
                            <ChevronRight className="size-4 text-muted" aria-hidden />
                          </span>
                        </Link>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-muted">No receipts waiting.</p>
                )}
              </Panel>
            )}
          </div>
        )}
      </QueryView>
    </>
  );
}
