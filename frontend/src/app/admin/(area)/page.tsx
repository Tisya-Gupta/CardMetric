"use client";

import Link from "next/link";
import { PageHeader } from "@/components/layout/page";
import { QueryView } from "@/components/ui/states";
import { EmptyState, LoadingRows, Panel, PanelHeading } from "@/components/ui/surface";
import { QueueTable } from "@/features/admin/queue-table";
import { useAdminData } from "@/features/admin/use-admin";
import { formatDate, plural } from "@/lib/format";
import type { Schemas } from "@/services/api";

export default function AdminOverview() {
  const overview = useAdminData<Schemas["Overview"]>("/overview");
  return (
    <>
      <PageHeader title="Overview" />
      <QueryView query={overview} loading={<LoadingRows rows={4} />}>
        {(data) => (
          <div className="space-y-6">
            <Panel>
              <PanelHeading>Waiting for a reviewer</PanelHeading>
              {data.waiting.length ? (
                <QueueTable label="Waiting for a reviewer" items={data.waiting} />
              ) : (
                <EmptyState title="Nothing waiting" />
              )}
            </Panel>
            <Panel>
              <PanelHeading>Drafts</PanelHeading>
              {data.drafts.length ? (
                <QueueTable label="Drafts" items={data.drafts} />
              ) : (
                <EmptyState title="No drafts">Start one from a card.</EmptyState>
              )}
            </Panel>
            <Panel>
              <PanelHeading>Catalogue health</PanelHeading>
              <ul className="space-y-2">
                <li>
                  {plural(data.published_cards, "card")} with published rules.{" "}
                  {plural(data.cards_without_rules, "card")} without.{" "}
                  <Link href="/admin/cards" className="font-semibold text-brand underline">
                    Open cards
                  </Link>
                </li>
                <li>
                  {plural(data.pending_candidates, "extracted proposal")} waiting for an editor.{" "}
                  <Link href="/admin/sources" className="font-semibold text-brand underline">
                    Open sources
                  </Link>
                </li>
                {data.stale_cards.map((card) => (
                  <li key={card.id}>
                    <Link href={`/admin/cards/${card.id}`} className="font-semibold text-brand underline">
                      {card.issuer} {card.name}
                    </Link>{" "}
                    was last verified on {card.last_verified_on && formatDate(card.last_verified_on)}. Verify
                    it again.
                  </li>
                ))}
              </ul>
            </Panel>
          </div>
        )}
      </QueryView>
    </>
  );
}
