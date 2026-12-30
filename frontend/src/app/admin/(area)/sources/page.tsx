"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { PageHeader } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { Dialog } from "@/components/ui/dialog";
import { QueryView } from "@/components/ui/states";
import { Alert, Badge, EmptyState, LoadingRows, Panel } from "@/components/ui/surface";
import { Table } from "@/components/ui/table";
import { hasRole, useAdmin, useAdminAction, useAdminData } from "@/features/admin/use-admin";
import { formatDate, plural } from "@/lib/format";
import { ApiError, errorMessage, type Schemas } from "@/services/api";

type Details = Schemas["SourceDetails"];

function AddSource() {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [kind, setKind] = useState<"pdf" | "text">("pdf");
  const issuers = useAdminData<Schemas["AdminIssuer"][]>("/issuers");
  const add = useAdminAction<Details, FormData>((form) => {
    if (kind === "pdf") {
      form.delete("text");
      if (!form.get("issuer_id")) form.delete("issuer_id");
      return { path: "/sources/pdf", body: form };
    }
    const body = Object.fromEntries(
      ["title", "url", "issuer_id", "text"].map((name) => [name, form.get(name) || null]),
    );
    return { path: "/sources/text", body };
  }, "Document added");
  const errors = add.error instanceof ApiError ? add.error.errors : [];
  return (
    <>
      <Button onClick={() => setOpen(true)}>Add document</Button>
      <Dialog
        open={open}
        onOpenChange={setOpen}
        title="Add an official document"
        description="Nothing is downloaded. Upload the PDF, or paste the text you read on the bank's page."
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            add.mutate(new FormData(event.currentTarget), {
              onSuccess: (document) => router.push(`/admin/sources/${document.id}`),
            });
          }}
        >
          {add.error && (
            <Alert tone="bad" role="alert">
              {errors.length ? errors.map((item) => item.message).join(". ") : errorMessage(add.error)}
            </Alert>
          )}
          <Field label="Title">
            <Input name="title" required maxLength={200} />
          </Field>
          <Field label="Official address" hint="Where the document can be read">
            <Input name="url" type="url" required placeholder="https://" />
          </Field>
          <Field label="Issuer" optional>
            <Select name="issuer_id">
              <option value="">Not set</option>
              {issuers.data?.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Format">
            <Select value={kind} onChange={(event) => setKind(event.target.value as "pdf" | "text")}>
              <option value="pdf">PDF file</option>
              <option value="text">Copied text</option>
            </Select>
          </Field>
          {kind === "pdf" ? (
            <Field label="PDF file" hint="Up to 10 MB">
              <Input name="file" type="file" accept="application/pdf" required />
            </Field>
          ) : (
            <Field label="Text">
              <Textarea name="text" rows={8} required minLength={20} />
            </Field>
          )}
          <div className="flex justify-end">
            <Button type="submit" loading={add.isPending}>
              Add document
            </Button>
          </div>
        </form>
      </Dialog>
    </>
  );
}

export default function Sources() {
  const { data: admin } = useAdmin();
  const sources = useAdminData<Schemas["SourceListItem"][]>("/sources");
  return (
    <>
      <PageHeader title="Sources" action={hasRole(admin, "EDITOR") && <AddSource />} />
      <Panel>
        <QueryView query={sources} loading={<LoadingRows rows={5} />}>
          {(items) =>
            items.length ? (
              <Table label="Source documents" head={["Document", "Issuer", "Added", "Proposals"]}>
                {items.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <Link
                        href={`/admin/sources/${item.id}`}
                        className="font-semibold text-brand hover:underline"
                      >
                        {item.title}
                      </Link>{" "}
                      <span className="text-sm text-muted">{plural(item.page_count, "page")}</span>
                    </td>
                    <td>{item.issuer ?? "Not set"}</td>
                    <td className="whitespace-nowrap">{formatDate(item.retrieved_at)}</td>
                    <td>
                      {item.pending_candidates ? (
                        <Badge tone="warn">{item.pending_candidates} to review</Badge>
                      ) : (
                        "None waiting"
                      )}
                    </td>
                  </tr>
                ))}
              </Table>
            ) : (
              <EmptyState title="No documents yet" />
            )
          }
        </QueryView>
      </Panel>
    </>
  );
}
