"use client";

import { PageHeader } from "@/components/layout/page";
import { QueryView } from "@/components/ui/states";
import { Badge, EmptyState, LoadingRows, Panel } from "@/components/ui/surface";
import { Table } from "@/components/ui/table";
import { FormDialog } from "@/features/admin/simple-form";
import { hasRole, useAdmin, useAdminAction, useAdminData } from "@/features/admin/use-admin";
import type { Schemas } from "@/services/api";

export default function Issuers() {
  const { data: admin } = useAdmin();
  const issuers = useAdminData<Schemas["AdminIssuer"][]>("/issuers");
  const create = useAdminAction<Schemas["AdminIssuer"], unknown>(
    (body) => ({ path: "/issuers", body }),
    "Issuer added",
  );
  return (
    <>
      <PageHeader
        title="Issuers"
        action={
          hasRole(admin, "EDITOR") && (
            <FormDialog
              trigger="Add issuer"
              title="Add issuer"
              submitLabel="Add issuer"
              fields={[
                { name: "name", label: "Name" },
                { name: "short_code", label: "Short code", hint: "Capital letters, for example AURORA" },
                {
                  name: "website_url",
                  label: "Website",
                  type: "url",
                  optional: true,
                  placeholder: "https://",
                },
              ]}
              onSubmit={(values) => create.mutateAsync(values)}
            />
          )
        }
      />
      <Panel>
        <QueryView query={issuers} loading={<LoadingRows />}>
          {(items) =>
            items.length ? (
              <Table label="Issuers" head={["Name", "Code", "Website"]}>
                {items.map((issuer) => (
                  <tr key={issuer.id}>
                    <td className="font-medium">
                      {issuer.name} {issuer.is_demo && <Badge tone="info">Demo</Badge>}
                    </td>
                    <td>{issuer.short_code}</td>
                    <td>{issuer.website_url ?? "Not set"}</td>
                  </tr>
                ))}
              </Table>
            ) : (
              <EmptyState title="No issuers yet" />
            )
          }
        </QueryView>
      </Panel>
    </>
  );
}
