"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { ConfirmButton } from "@/components/ui/dialog";
import { Badge, Panel, PanelHeading } from "@/components/ui/surface";
import { ItemDialog } from "./item-dialog";
import { CONDITIONS, GROUPS, summarise, type Group, type Values } from "./rule-fields";
import { FormDialog } from "./simple-form";
import { useAdminAction, type Citation, type Content, type Version } from "./use-admin";

function conditionText(condition: Values): string {
  const spec = CONDITIONS[String(condition.type)];
  const detail = spec.fields
    .map((field) => condition[field.name])
    .map((value) =>
      Array.isArray(value) ? value.join(", ") : value === true ? "yes" : value === false ? "no" : value,
    )
    .join(", ");
  return `${condition.negate ? "Not: " : ""}${spec.label}: ${detail}`;
}

export function ContentEditor({ version, editable }: { version: Version; editable: boolean }) {
  const [editing, setEditing] = useState<{ group: Group; index: number | null } | null>(null);
  const [added, setAdded] = useState<Citation[]>([]);
  const save = useAdminAction<Version, unknown>(
    (body) => ({ path: `/rule-versions/${version.id}/content`, method: "PUT", body }),
    "Draft saved",
  );
  const { content } = version;
  const citations = [
    ...version.citations,
    ...added.filter((a) => !version.citations.some((c) => c.id === a.id)),
  ];
  const itemsOf = (group: Group) => content[group.key] as unknown as Values[];

  const saveItems = (group: Group, items: Values[]) => save.mutateAsync({ ...content, [group.key]: items });

  return (
    <>
      {GROUPS.map((group) => {
        const items = itemsOf(group);
        return (
          <Panel key={group.key}>
            <PanelHeading
              action={
                editable && (
                  <Button variant="secondary" onClick={() => setEditing({ group, index: null })}>
                    Add {group.singular}
                  </Button>
                )
              }
            >
              {group.title}
            </PanelHeading>
            {items.length ? (
              <ul className="divide-y divide-line">
                {items.map((item, index) => {
                  const cited = citations.find((entry) => entry.id === item.citation_id);
                  return (
                    <li key={index} className="flex flex-wrap items-start justify-between gap-3 py-3">
                      <div className="min-w-0 flex-1 basis-80">
                        <p className="font-semibold break-words">{String(item[group.itemKey])}</p>
                        <p className="text-[0.9375rem]">{summarise(group.fields, item)}</p>
                        {((item.conditions as Values[]) ?? []).map((condition, position) => (
                          <p key={position} className="text-sm text-muted">
                            {conditionText(condition)}
                          </p>
                        ))}
                        {group.withoutSource ? null : cited ? (
                          <p className="mt-1 text-sm text-muted">
                            “{cited.quoted_text}” ({cited.document_title}, page {cited.page}){" "}
                            {!cited.quote_verified && <Badge tone="bad">Quote not found</Badge>}
                          </p>
                        ) : (
                          <Badge tone="bad" className="mt-1">
                            No source
                          </Badge>
                        )}
                      </div>
                      {editable && (
                        <div className="flex">
                          <Button variant="quiet" onClick={() => setEditing({ group, index })}>
                            Edit
                          </Button>
                          <ConfirmButton
                            trigger="Remove"
                            title={`Remove this ${group.singular}?`}
                            description={String(item[group.itemKey])}
                            confirmLabel="Remove"
                            onConfirm={() =>
                              saveItems(
                                group,
                                items.filter((_, position) => position !== index),
                              )
                            }
                          />
                        </div>
                      )}
                    </li>
                  );
                })}
              </ul>
            ) : (
              <p className="text-muted">None recorded.</p>
            )}
          </Panel>
        );
      })}

      <Lists
        content={content}
        editable={editable}
        onSave={(changes) => save.mutateAsync({ ...content, ...changes })}
      />

      {editing && (
        <ItemDialog
          group={editing.group}
          item={editing.index === null ? null : itemsOf(editing.group)[editing.index]}
          citations={citations}
          onAddCitation={(citation) => setAdded((list) => [...list, citation])}
          onClose={() => setEditing(null)}
          onSave={(item) => {
            const items = [...itemsOf(editing.group)];
            if (editing.index === null) items.push(item);
            else items[editing.index] = item;
            return saveItems(editing.group, items);
          }}
        />
      )}
    </>
  );
}

const split = (value: string | null) =>
  (value ?? "")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);

function Lists({
  content,
  editable,
  onSave,
}: {
  content: Content;
  editable: boolean;
  onSave: (changes: Partial<Content>) => Promise<unknown>;
}) {
  const kinds = [
    {
      key: "merchant_sets" as const,
      singular: "merchant list",
      hint: "Merchant slugs separated by commas, for example shopkart, skytrip",
    },
    {
      key: "mcc_sets" as const,
      singular: "category code list",
      hint: "Codes or ranges separated by commas, for example 5811-5814, 5411",
    },
  ];
  return (
    <Panel>
      <PanelHeading>Lists and expiry</PanelHeading>
      <div className="space-y-4">
        {kinds.map((kind) => {
          const sets = (content[kind.key] ?? {}) as Record<string, string[]>;
          const fields = [
            { name: "key", label: "Key", hint: "Small letters, digits and _" },
            { name: "members", label: "Members", type: "textarea" as const, hint: kind.hint },
          ];
          const store = (values: Record<string, string | null>) =>
            onSave({ [kind.key]: { ...sets, [values.key ?? ""]: split(values.members) } });
          return (
            <div key={kind.key}>
              {Object.entries(sets).map(([key, members]) => (
                <div
                  key={key}
                  className="flex flex-wrap items-center justify-between gap-3 border-b border-line py-2"
                >
                  <p>
                    <span className="font-semibold">{key}</span>: {members.join(", ")}
                  </p>
                  {editable && (
                    <div className="flex">
                      <FormDialog
                        trigger="Edit"
                        variant="quiet"
                        title={`Edit ${kind.singular}`}
                        submitLabel="Save"
                        fields={fields}
                        initial={{ key, members: members.join(", ") }}
                        onSubmit={store}
                      />
                      <ConfirmButton
                        trigger="Remove"
                        title={`Remove this ${kind.singular}?`}
                        description={key}
                        confirmLabel="Remove"
                        onConfirm={() =>
                          onSave({
                            [kind.key]: Object.fromEntries(
                              Object.entries(sets).filter(([name]) => name !== key),
                            ),
                          })
                        }
                      />
                    </div>
                  )}
                </div>
              ))}
              {editable && (
                <div className="mt-3">
                  <FormDialog
                    trigger={`Add ${kind.singular}`}
                    title={`Add ${kind.singular}`}
                    submitLabel="Save"
                    fields={fields}
                    onSubmit={store}
                  />
                </div>
              )}
            </div>
          );
        })}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p>
            {content.points_expiry_months
              ? `Points expire after ${content.points_expiry_months} months`
              : "No expiry recorded"}
          </p>
          {editable && (
            <FormDialog
              trigger="Edit expiry"
              title="Points expiry"
              submitLabel="Save"
              fields={[
                { name: "months", label: "Months", optional: true, hint: "Empty if points don't expire" },
              ]}
              initial={{ months: content.points_expiry_months?.toString() ?? "" }}
              onSubmit={(values) =>
                onSave({ points_expiry_months: values.months ? Number(values.months) : null })
              }
            />
          )}
        </div>
      </div>
    </Panel>
  );
}
