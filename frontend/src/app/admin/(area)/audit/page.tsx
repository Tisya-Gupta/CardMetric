"use client";

import { useInfiniteQuery } from "@tanstack/react-query";
import { useState } from "react";
import { PageHeader } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { Field, Select } from "@/components/ui/field";
import { ErrorState } from "@/components/ui/states";
import { Alert, EmptyState, LoadingRows, Panel } from "@/components/ui/surface";
import { Table } from "@/components/ui/table";
import { useAdminData } from "@/features/admin/use-admin";
import { formatInstant, plural } from "@/lib/format";
import { api, query, type Schemas } from "@/services/api";

const TYPES = [
  ["card_rule_version", "Rule versions"],
  ["card_product", "Cards"],
  ["card_issuer", "Issuers"],
  ["source_document", "Sources"],
  ["merchant_offer", "Offers"],
  ["admin_user", "Administrators"],
  ["user", "User accounts"],
];

export default function AuditLog() {
  const [type, setType] = useState("");
  const integrity = useAdminData<Schemas["AuditIntegrity"]>("/audit-logs/integrity");
  const log = useInfiniteQuery({
    queryKey: ["admin", "audit", type],
    initialPageParam: null as number | null,
    queryFn: ({ pageParam, signal }) =>
      api<Schemas["AuditPage"]>(`/admin/audit-logs${query({ before: pageParam, entity_type: type })}`, {
        signal,
      }),
    getNextPageParam: (page) => page.next_before,
  });
  const entries = log.data?.pages.flatMap((page) => page.items) ?? [];

  return (
    <>
      <PageHeader
        title="Audit log"
        description="Entries can only be added. Each one is linked to the one before it."
      />
      {integrity.data && (
        <Alert tone={integrity.data.intact ? "good" : "bad"} className="mb-6">
          {integrity.data.intact
            ? `${plural(integrity.data.entries_checked, "entry", "entries")} checked. The chain is intact.`
            : `The chain is broken at entry ${integrity.data.first_broken_id}.`}
        </Alert>
      )}
      <Panel>
        <Field label="Show" className="mb-4 max-w-xs">
          <Select value={type} onChange={(event) => setType(event.target.value)}>
            <option value="">Everything</option>
            {TYPES.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </Field>
        {log.isPending ? (
          <LoadingRows rows={6} />
        ) : log.error ? (
          <ErrorState error={log.error} onRetry={() => log.refetch()} />
        ) : entries.length ? (
          <>
            <Table label="Audit entries" head={["Time", "Who", "Action", "Details"]}>
              {entries.map((entry) => (
                <tr key={entry.id}>
                  <td className="whitespace-nowrap">{formatInstant(entry.occurred_at)}</td>
                  <td>{entry.actor ?? (entry.actor_type === "USER" ? "A user" : "System")}</td>
                  <td className="font-medium">
                    {entry.action.replaceAll("_", " ").replace(".", ": ").toLowerCase()}
                  </td>
                  <td className="text-sm break-all text-muted">
                    {Object.entries(entry.details)
                      .map(([key, value]) => `${key.replaceAll("_", " ")}: ${value}`)
                      .join(", ")}
                  </td>
                </tr>
              ))}
            </Table>
            {log.hasNextPage && (
              <Button
                variant="secondary"
                className="mt-4"
                loading={log.isFetchingNextPage}
                onClick={() => log.fetchNextPage()}
              >
                Show older entries
              </Button>
            )}
          </>
        ) : (
          <EmptyState title="No entries" />
        )}
      </Panel>
    </>
  );
}
