"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { PageHeader } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Select } from "@/components/ui/field";
import { ErrorState, QueryView } from "@/components/ui/states";
import { Alert, Badge, EmptyState, LoadingRows, Panel, PanelHeading } from "@/components/ui/surface";
import { emptyItem, GROUPS, summarise, toPayload, type Values } from "@/features/admin/rule-fields";
import { SpecField } from "@/features/admin/spec-field";
import {
  hasRole,
  useAdmin,
  useAdminAction,
  useAdminData,
  type Candidate,
  type Version,
} from "@/features/admin/use-admin";
import { useToast } from "@/components/ui/toast";
import { errorMessage, type Schemas } from "@/services/api";

type Source = Schemas["SourceDetails"];

const GROUP_OF: Record<string, (typeof GROUPS)[number]> = {
  EARN_RULE: GROUPS[0],
  EXCLUSION: GROUPS[1],
  CAP: GROUPS[2],
  FEE: GROUPS[3],
  REDEMPTION: GROUPS[4],
};

const TRIAGE = {
  GREEN: { tone: "good", label: "Checks passed" },
  AMBER: { tone: "warn", label: "Read carefully" },
  RED: { tone: "bad", label: "Needs correction" },
} as const;

function AcceptDialog({ candidate, onClose }: { candidate: Candidate; onClose: () => void }) {
  const group = GROUP_OF[candidate.candidate_type];
  const toast = useToast();
  const overview = useAdminData<Schemas["Overview"]>("/overview");
  const [draft, setDraft] = useState("");
  const [values, setValues] = useState<Values>({ ...emptyItem(group.fields), ...candidate.proposed });
  const accept = useAdminAction<Version>(() => ({
    path: `/candidates/${candidate.id}/accept`,
    body: {
      rule_version_id: draft,
      proposed: {
        ...toPayload(group.fields, values),
        ...(candidate.proposed.conditions ? { conditions: candidate.proposed.conditions } : {}),
      },
    },
  }));
  return (
    <Dialog
      open
      onOpenChange={(open) => !open && onClose()}
      title={`Add this ${group.singular} to a draft`}
      description={`“${candidate.quote}”`}
    >
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          accept.mutate(undefined, {
            onSuccess: () => {
              toast("Added to the draft");
              onClose();
            },
          });
        }}
      >
        <Field label="Draft" hint="Create a draft on the card's page first if none is listed">
          <Select required value={draft} onChange={(event) => setDraft(event.target.value)}>
            <option value="">Choose</option>
            {overview.data?.drafts.map((item) => (
              <option key={item.id} value={item.id}>
                {item.card_name}, version {item.version_number}
              </option>
            ))}
          </Select>
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          {group.fields.map((spec) => (
            <SpecField key={spec.name} spec={spec} values={values} onChange={setValues} />
          ))}
        </div>
        {accept.error && (
          <Alert tone="bad" role="alert">
            {errorMessage(accept.error)}
          </Alert>
        )}
        <div className="flex justify-end gap-3">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={accept.isPending}>
            Add to draft
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

function CandidateRow({ candidate, editable }: { candidate: Candidate; editable: boolean }) {
  const [accepting, setAccepting] = useState(false);
  const reject = useAdminAction<Candidate>(
    () => ({ path: `/candidates/${candidate.id}/reject` }),
    "Rejected",
  );
  const group = GROUP_OF[candidate.candidate_type];
  const triage = TRIAGE[candidate.triage];
  return (
    <li className="py-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1 basis-80">
          <p className="flex flex-wrap items-center gap-2 font-semibold">
            {group.singular.charAt(0).toUpperCase() + group.singular.slice(1)}
            <Badge tone={triage.tone}>{triage.label}</Badge>
          </p>
          <blockquote className="mt-1 border-l-2 border-line-strong pl-3">“{candidate.quote}”</blockquote>
          <p className="mt-1 text-sm text-muted">
            Page {candidate.page}. {summarise(group.fields, candidate.proposed)}
          </p>
        </div>
        {candidate.review_status !== "PENDING" ? (
          <Badge>{candidate.review_status === "ACCEPTED" ? "Accepted" : "Rejected"}</Badge>
        ) : (
          editable && (
            <div className="flex gap-2">
              <Button variant="secondary" onClick={() => setAccepting(true)}>
                Check and add
              </Button>
              <Button variant="quiet" loading={reject.isPending} onClick={() => reject.mutate()}>
                Reject
              </Button>
            </div>
          )
        )}
      </div>
      {reject.error && <ErrorState error={reject.error} />}
      {accepting && <AcceptDialog candidate={candidate} onClose={() => setAccepting(false)} />}
    </li>
  );
}

export default function SourcePage() {
  const { id } = useParams<{ id: string }>();
  const { data: admin } = useAdmin();
  const source = useAdminData<Source>(`/sources/${id}`);
  const extract = useAdminAction<Source>(() => ({ path: `/sources/${id}/extract` }), "Document read");
  const editable = hasRole(admin, "EDITOR");
  return (
    <QueryView query={source} loading={<LoadingRows rows={5} />}>
      {(data) => (
        <>
          <PageHeader
            crumbs={[{ label: "Sources", href: "/admin/sources" }]}
            title={data.title}
            description={
              <Link
                href={data.url}
                className="break-all text-brand underline"
                target="_blank"
                rel="noreferrer"
              >
                {data.url}
              </Link>
            }
            action={
              editable && (
                <Button loading={extract.isPending} onClick={() => extract.mutate()}>
                  Find rules
                </Button>
              )
            }
          />
          <div className="space-y-6">
            {extract.error && <ErrorState error={extract.error} />}
            <Panel>
              <PanelHeading>Proposals</PanelHeading>
              <p className="mb-2 text-muted">
                Found automatically. Nothing here affects a calculation until an editor adds it to a draft and
                a reviewer publishes that draft.
              </p>
              {data.candidates.length ? (
                <ul className="divide-y divide-line">
                  {data.candidates.map((candidate) => (
                    <CandidateRow key={candidate.id} candidate={candidate} editable={editable} />
                  ))}
                </ul>
              ) : (
                <EmptyState title="Nothing recognised">
                  Choose Find rules, or enter the rules by hand in a draft and cite this document.
                </EmptyState>
              )}
            </Panel>
            <Panel>
              <PanelHeading>Text of the document</PanelHeading>
              {data.pages.map((page, index) => (
                <details key={index} open={index === 0} className="border-t border-line py-2 first:border-0">
                  <summary className="min-h-11 py-2 font-medium">Page {index + 1}</summary>
                  <p className="text-[0.9375rem] whitespace-pre-wrap">
                    {page || "No readable text on this page."}
                  </p>
                </details>
              ))}
            </Panel>
          </div>
        </>
      )}
    </QueryView>
  );
}
