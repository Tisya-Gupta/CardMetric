"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { PageHeader } from "@/components/layout/page";
import { QueryView } from "@/components/ui/states";
import { Badge, EmptyState, LoadingRows, Panel } from "@/components/ui/surface";
import { Table } from "@/components/ui/table";
import { FormDialog } from "@/features/admin/simple-form";
import { hasRole, useAdmin, useAdminAction, useAdminData } from "@/features/admin/use-admin";
import { NETWORKS } from "@/features/cards/card-identity";
import { formatDate } from "@/lib/format";
import type { Schemas } from "@/services/api";

export default function AdminCards() {
  const router = useRouter();
  const { data: admin } = useAdmin();
  const cards = useAdminData<Schemas["AdminCard"][]>("/cards");
  const issuers = useAdminData<Schemas["AdminIssuer"][]>("/issuers");
  const create = useAdminAction<Schemas["AdminCardDetails"], unknown>(
    (body) => ({ path: "/cards", body }),
    "Card added",
  );
  return (
    <>
      <PageHeader
        title="Cards"
        action={
          hasRole(admin, "EDITOR") && (
            <FormDialog
              trigger="Add card"
              title="Add card"
              description="One entry per variant: the same card on another network is a separate product."
              submitLabel="Add card"
              fields={[
                {
                  name: "issuer_id",
                  label: "Issuer",
                  type: "select",
                  options: (issuers.data ?? []).map((item) => ({ value: item.id, label: item.name })),
                },
                { name: "name", label: "Card name" },
                {
                  name: "network",
                  label: "Network",
                  type: "select",
                  options: Object.entries(NETWORKS).map(([value, label]) => ({ value, label })),
                },
                {
                  name: "official_product_url",
                  label: "Official page",
                  type: "url",
                  placeholder: "https://",
                },
              ]}
              onSubmit={async (values) => {
                const card = await create.mutateAsync(values);
                router.push(`/admin/cards/${card.id}`);
              }}
            />
          )
        }
      />
      <Panel>
        <QueryView query={cards} loading={<LoadingRows rows={5} />}>
          {(items) =>
            items.length ? (
              <Table label="Cards" head={["Card", "Issuer", "Network", "Rules", "Last verified"]}>
                {items.map((card) => (
                  <tr key={card.id}>
                    <td>
                      <Link
                        href={`/admin/cards/${card.id}`}
                        className="font-semibold text-brand hover:underline"
                      >
                        {card.name}
                      </Link>{" "}
                      {card.is_demo && <Badge tone="info">Demo</Badge>}
                    </td>
                    <td>{card.issuer}</td>
                    <td>{NETWORKS[card.network]}</td>
                    <td>
                      {card.current_version ? (
                        <Badge tone="good">Version {card.current_version}</Badge>
                      ) : (
                        <Badge>None</Badge>
                      )}
                    </td>
                    <td className="whitespace-nowrap">
                      {card.last_verified_on ? formatDate(card.last_verified_on) : "Never"}{" "}
                      {card.is_stale && <Badge tone="warn">Stale</Badge>}
                    </td>
                  </tr>
                ))}
              </Table>
            ) : (
              <EmptyState title="No cards yet" />
            )
          }
        </QueryView>
      </Panel>
    </>
  );
}
