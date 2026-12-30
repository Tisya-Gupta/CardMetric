"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { PageHeader } from "@/components/layout/page";
import { QueryView } from "@/components/ui/states";
import { EmptyState, LoadingRows, Panel, PanelHeading } from "@/components/ui/surface";
import { Table } from "@/components/ui/table";
import { FormDialog } from "@/features/admin/simple-form";
import { REASONS, StatusBadge } from "@/features/admin/status";
import { hasRole, useAdmin, useAdminAction, useAdminData, type Version } from "@/features/admin/use-admin";
import { formatDate } from "@/lib/format";
import type { Schemas } from "@/services/api";

type Card = Schemas["AdminCardDetails"];

function validity(version: Schemas["VersionListItem"]) {
  if (!version.valid_from) return "Not set";
  const start = formatDate(version.valid_from);
  return version.valid_to ? `${start} until ${formatDate(version.valid_to)}` : `From ${start}`;
}

export default function AdminCard() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { data: admin } = useAdmin();
  const card = useAdminData<Card>(`/cards/${id}`);
  const update = useAdminAction<Card, unknown>(
    (body) => ({ path: `/cards/${id}`, method: "PATCH", body }),
    "Saved",
  );
  const createVersion = useAdminAction<Version, unknown>(
    (body) => ({ path: `/cards/${id}/rule-versions`, body }),
    "Draft created",
  );
  const editor = hasRole(admin, "EDITOR");

  return (
    <QueryView query={card} loading={<LoadingRows rows={4} />}>
      {(data) => {
        const published = data.versions.filter((item) => item.status === "PUBLISHED");
        const reasons = published.length ? ["ISSUER_CHANGE", "CORRECTION"] : ["INITIAL"];
        return (
          <>
            <PageHeader
              crumbs={[{ label: "Cards", href: "/admin/cards" }]}
              title={`${data.issuer} ${data.name}`}
              description={data.summary}
              action={
                editor && (
                  <div className="flex flex-wrap gap-3">
                    <FormDialog
                      trigger="Edit card"
                      title="Edit card"
                      submitLabel="Save"
                      initial={{
                        summary: data.summary,
                        status: data.status,
                        official_product_url: data.official_product_url,
                        official_terms_url: data.official_terms_url ?? "",
                      }}
                      fields={[
                        { name: "summary", label: "One-line summary", optional: true },
                        {
                          name: "status",
                          label: "Status",
                          type: "select",
                          options: [
                            { value: "ACTIVE", label: "Active" },
                            { value: "CLOSED_TO_NEW", label: "Closed to new applicants" },
                            { value: "RETIRED", label: "Retired" },
                          ],
                        },
                        { name: "official_product_url", label: "Official page", type: "url" },
                        { name: "official_terms_url", label: "Official terms", type: "url", optional: true },
                      ]}
                      onSubmit={(values) => update.mutateAsync(values)}
                    />
                    <FormDialog
                      trigger="New version"
                      title="New rule version"
                      description={
                        published.length
                          ? "It starts as a copy of the latest published version."
                          : "It starts empty."
                      }
                      variant="primary"
                      submitLabel="Create draft"
                      fields={[
                        {
                          name: "change_reason",
                          label: "Why is this needed?",
                          type: "select",
                          options: reasons.map((value) => ({ value, label: REASONS[value] })),
                        },
                        { name: "change_summary", label: "What changes?" },
                      ]}
                      onSubmit={async (values) => {
                        const draft = await createVersion.mutateAsync({
                          ...values,
                          clone_from: published[0]?.id ?? null,
                        });
                        router.push(`/admin/rule-versions/${draft.id}`);
                      }}
                    />
                  </div>
                )
              }
            />
            <Panel>
              <PanelHeading>Rule versions</PanelHeading>
              {data.versions.length ? (
                <Table label="Rule versions" head={["Version", "Reason", "Summary", "Applies", "Status"]}>
                  {data.versions.map((version) => (
                    <tr key={version.id}>
                      <td>
                        <Link
                          href={`/admin/rule-versions/${version.id}`}
                          className="font-semibold whitespace-nowrap text-brand hover:underline"
                        >
                          Version {version.version_number}
                        </Link>
                      </td>
                      <td>{REASONS[version.change_reason]}</td>
                      <td>{version.change_summary}</td>
                      <td className="whitespace-nowrap">{validity(version)}</td>
                      <td>
                        <StatusBadge status={version.status} />
                      </td>
                    </tr>
                  ))}
                </Table>
              ) : (
                <EmptyState title="No rule versions yet">
                  Users see this card as not verified until a version is published.
                </EmptyState>
              )}
            </Panel>
          </>
        );
      }}
    </QueryView>
  );
}
