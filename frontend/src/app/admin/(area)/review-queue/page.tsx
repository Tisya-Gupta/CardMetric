"use client";

import Link from "next/link";
import { PageHeader } from "@/components/layout/page";
import { QueryView } from "@/components/ui/states";
import { EmptyState, LoadingRows, Panel } from "@/components/ui/surface";
import { QueueTable } from "@/features/admin/queue-table";
import { useAdminData } from "@/features/admin/use-admin";
import { plural } from "@/lib/format";
import type { Schemas } from "@/services/api";

export default function ReviewQueue() {
  const overview = useAdminData<Schemas["Overview"]>("/overview");
  return (
    <>
      <PageHeader
        title="Review queue"
        description="Everything here needs a second person. You can't approve something you wrote yourself."
      />
      <Panel>
        <QueryView query={overview} loading={<LoadingRows />}>
          {({ waiting, offers_waiting: offers }) => (
            <div className="space-y-4">
              {waiting.length > 0 && <QueueTable label="Card rules waiting" items={waiting} />}
              {offers > 0 && (
                <p>
                  {plural(offers, "offer")} waiting.{" "}
                  <Link href="/admin/offers" className="font-semibold text-brand underline">
                    Open offers
                  </Link>
                </p>
              )}
              {!waiting.length && !offers && <EmptyState title="Nothing waiting for review" />}
            </div>
          )}
        </QueryView>
      </Panel>
    </>
  );
}
