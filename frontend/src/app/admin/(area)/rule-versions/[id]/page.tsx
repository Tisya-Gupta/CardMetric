"use client";

import { useParams, useRouter } from "next/navigation";
import { PageHeader } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { ConfirmButton } from "@/components/ui/dialog";
import { QueryView } from "@/components/ui/states";
import { Alert, LoadingRows, Panel, PanelHeading } from "@/components/ui/surface";
import { ContentEditor } from "@/features/admin/content-editor";
import { FormDialog, type FormField } from "@/features/admin/simple-form";
import { REASONS, StatusBadge } from "@/features/admin/status";
import {
  hasRole,
  useAdmin,
  useAdminAction,
  useAdminData,
  type Admin,
  type Version,
} from "@/features/admin/use-admin";
import { formatDate } from "@/lib/format";
import { ApiError, errorMessage } from "@/services/api";

function Actions({ version, admin }: { version: Version; admin: Admin }) {
  const router = useRouter();
  const base = `/rule-versions/${version.id}`;
  const submit = useAdminAction<Version>(() => ({ path: `${base}/submit` }), "Sent for review");
  const approve = useAdminAction<Version>(() => ({ path: `${base}/approve` }), "Approved");
  const reject = useAdminAction<Version, unknown>((body) => ({ path: `${base}/reject`, body }), "Sent back");
  const publish = useAdminAction<Version, unknown>(
    (body) => ({ path: `${base}/publish`, body }),
    "Published",
  );
  const verify = useAdminAction<Version, unknown>(
    (body) => ({ path: `${base}/verifications`, body }),
    "Verification recorded",
  );
  const remove = useAdminAction(() => ({ path: base, method: "DELETE" }), "Draft deleted");
  const editor = hasRole(admin, "EDITOR");
  const reviewer = hasRole(admin, "REVIEWER");
  const failed = submit.error ?? approve.error;

  const dates: FormField[] =
    version.change_reason === "CORRECTION"
      ? []
      : [
          { name: "valid_from", label: "First day these rules apply", type: "date" },
          { name: "valid_to", label: "Ends before", type: "date", optional: true },
        ];

  return (
    <div className="mb-6 space-y-3">
      {failed && (
        <Alert tone="bad" role="alert" title={errorMessage(failed)}>
          {failed instanceof ApiError &&
            failed.errors.map((item, index) => <p key={index}>{item.message}</p>)}
        </Alert>
      )}
      <div className="flex flex-wrap gap-3">
        {editor && version.status === "DRAFT" && (
          <>
            <Button loading={submit.isPending} onClick={() => submit.mutate()}>
              Submit for review
            </Button>
            <ConfirmButton
              trigger="Delete draft"
              title="Delete this draft?"
              description="Its rules are removed. The audit log keeps a note of the deletion."
              confirmLabel="Delete draft"
              onConfirm={async () => {
                await remove.mutateAsync();
                router.push(`/admin/cards/${version.card_id}`);
              }}
            />
          </>
        )}
        {reviewer && version.status === "IN_REVIEW" && version.can_review && (
          <Button loading={approve.isPending} onClick={() => approve.mutate()}>
            Approve
          </Button>
        )}
        {reviewer && version.status === "APPROVED" && version.can_review && (
          <FormDialog
            trigger="Publish"
            title="Publish this version"
            description={
              dates.length
                ? "From this day the rules are used in calculations. An earlier open version ends the same day."
                : "It replaces the version it corrects, for the same dates. Past predictions keep their numbers."
            }
            variant="primary"
            submitLabel="Publish"
            fields={dates}
            onSubmit={(values) => publish.mutateAsync(values)}
          />
        )}
        {reviewer && ["IN_REVIEW", "APPROVED"].includes(version.status) && (
          <FormDialog
            trigger="Send back"
            title="Send back to the author"
            submitLabel="Send back"
            fields={[{ name: "reason", label: "What needs to change?", type: "textarea" }]}
            onSubmit={(values) => reject.mutateAsync(values)}
          />
        )}
        {reviewer && version.status === "PUBLISHED" && (
          <FormDialog
            trigger="Mark as verified again"
            title="Verified against the source"
            description="Confirm that you compared this version with the bank's current document today."
            submitLabel="Record verification"
            fields={[{ name: "notes", label: "Notes", type: "textarea", optional: true }]}
            onSubmit={(values) => verify.mutateAsync({ notes: values.notes ?? "" })}
          />
        )}
      </div>
      {["IN_REVIEW", "APPROVED"].includes(version.status) && !version.can_review && (
        <p className="text-muted">Another reviewer has to approve and publish this version.</p>
      )}
    </div>
  );
}

export default function RuleVersion() {
  const { id } = useParams<{ id: string }>();
  const { data: admin } = useAdmin();
  const query = useAdminData<Version>(`/rule-versions/${id}`);
  return (
    <QueryView query={query} loading={<LoadingRows rows={6} />}>
      {(version) => (
        <>
          <PageHeader
            crumbs={[
              { label: "Cards", href: "/admin/cards" },
              { label: version.card_name, href: `/admin/cards/${version.card_id}` },
            ]}
            title={`Version ${version.version_number}`}
            description={
              <span className="flex flex-wrap items-center gap-2">
                <StatusBadge status={version.status} /> {version.change_summary}
              </span>
            }
          />
          {admin && <Actions version={version} admin={admin} />}
          <div className="space-y-6">
            {version.rejection_reason && (
              <Alert tone="warn" title="Sent back by a reviewer">
                {version.rejection_reason}
              </Alert>
            )}
            {version.problems.length > 0 && (
              <Alert tone="warn" title="Fix these before submitting">
                <ul className="mt-1 list-disc pl-5">
                  {version.problems.map((problem, index) => (
                    <li key={index}>
                      <span className="font-medium">{problem.where}</span>: {problem.message}
                    </li>
                  ))}
                </ul>
              </Alert>
            )}
            <Panel>
              <PanelHeading>About this version</PanelHeading>
              <dl className="grid gap-x-8 gap-y-3 sm:grid-cols-2 lg:grid-cols-3 [&_dt]:text-sm [&_dt]:text-muted">
                {[
                  ["Reason", REASONS[version.change_reason]],
                  ["Written by", version.author],
                  ["Reviewed by", version.reviewer ?? "Nobody yet"],
                  [
                    "Applies",
                    version.valid_from
                      ? `${formatDate(version.valid_from)}${version.valid_to ? ` until ${formatDate(version.valid_to)}` : " onwards"}`
                      : "Set when it is published",
                  ],
                  [
                    "Last verified",
                    version.last_verified_on ? formatDate(version.last_verified_on) : "Never",
                  ],
                  ["Content fingerprint", version.content_hash?.slice(0, 16) ?? "Created when published"],
                ].map(([label, value]) => (
                  <div key={label}>
                    <dt>{label}</dt>
                    <dd className="font-medium">{value}</dd>
                  </div>
                ))}
              </dl>
              {version.changes.length > 0 && (
                <>
                  <h3 className="mt-5 mb-1 font-semibold">Changed since the previous published version</h3>
                  <ul className="list-disc pl-5">
                    {version.changes.map((change, index) => (
                      <li key={index}>
                        {change.item} <span className="font-medium">{change.key}</span> was{" "}
                        {change.kind.toLowerCase()}
                        {change.detail && ` (${change.detail.replaceAll("_", " ")})`}
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </Panel>
            <ContentEditor
              version={version}
              editable={version.status === "DRAFT" && hasRole(admin, "EDITOR")}
            />
          </div>
        </>
      )}
    </QueryView>
  );
}
