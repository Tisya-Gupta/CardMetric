"use client";

import { PageHeader } from "@/components/layout/page";
import { QueryView } from "@/components/ui/states";
import { EmptyState, LoadingRows, Panel } from "@/components/ui/surface";
import { QueueTable } from "@/features/admin/queue-table";
import { useAdminData } from "@/features/admin/use-admin";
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
          {({ waiting }) =>
            waiting.length ? (
              <QueueTable label="Card rules waiting" items={waiting} />
            ) : (
              <EmptyState title="Nothing waiting for review" />
            )
          }
        </QueryView>
      </Panel>
    </>
  );
}
