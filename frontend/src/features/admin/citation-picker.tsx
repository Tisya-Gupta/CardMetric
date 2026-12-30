"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { Alert, Badge } from "@/components/ui/surface";
import { errorMessage, type Schemas } from "@/services/api";
import { useAdminAction, useAdminData, type Citation } from "./use-admin";

/** Choose a quote that is already cited in this version, or cite a new one from a stored document. */
export function CitationPicker({
  value,
  citations,
  onAdd,
  onChange,
}: {
  value: string | null;
  citations: Citation[];
  onAdd: (citation: Citation) => void;
  onChange: (id: string | null) => void;
}) {
  const [adding, setAdding] = useState(false);
  const chosen = citations.find((item) => item.id === value);
  return (
    <fieldset className="space-y-3 rounded-lg border border-line p-4">
      <legend className="px-1 text-sm font-semibold">Source</legend>
      <Field label="Cited quote">
        <Select value={value ?? ""} onChange={(event) => onChange(event.target.value || null)}>
          <option value="">Not cited yet</option>
          {citations.map((item) => (
            <option key={item.id} value={item.id}>
              {item.quoted_text.slice(0, 80)} (page {item.page})
            </option>
          ))}
        </Select>
      </Field>
      {chosen && (
        <Badge tone={chosen.quote_verified ? "good" : "bad"}>
          {chosen.quote_verified ? "Found in the document" : "Not found in the document"}
        </Badge>
      )}
      {adding ? (
        <NewCitation
          onDone={(citation) => {
            if (citation) {
              onAdd(citation);
              onChange(citation.id);
            }
            setAdding(false);
          }}
        />
      ) : (
        <Button variant="secondary" onClick={() => setAdding(true)}>
          Cite a new quote
        </Button>
      )}
    </fieldset>
  );
}

function NewCitation({ onDone }: { onDone: (citation?: Citation) => void }) {
  const sources = useAdminData<Schemas["SourceListItem"][]>("/sources");
  const [form, setForm] = useState({ source: "", page: "1", quote: "", note: "" });
  const cite = useAdminAction<Citation>(() => ({
    path: `/sources/${form.source}/citations`,
    body: { page: Number(form.page) || 0, quote: form.quote, note: form.note },
  }));
  return (
    <div className="space-y-3">
      {cite.error && (
        <Alert tone="bad" role="alert">
          {errorMessage(cite.error)}
        </Alert>
      )}
      <div className="grid gap-3 sm:grid-cols-[1fr_6rem]">
        <Field label="Document">
          <Select value={form.source} onChange={(event) => setForm({ ...form, source: event.target.value })}>
            <option value="">Choose</option>
            {sources.data?.map((item) => (
              <option key={item.id} value={item.id}>
                {item.title}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Page">
          <Input
            inputMode="numeric"
            value={form.page}
            onChange={(event) => setForm({ ...form, page: event.target.value })}
          />
        </Field>
      </div>
      <Field label="Exact quote">
        <Textarea value={form.quote} onChange={(event) => setForm({ ...form, quote: event.target.value })} />
      </Field>
      <Field
        label="Reviewer note"
        optional
        hint="Needed only when the text can't be found, for example in a scanned page"
      >
        <Input value={form.note} onChange={(event) => setForm({ ...form, note: event.target.value })} />
      </Field>
      <div className="flex gap-3">
        <Button
          loading={cite.isPending}
          disabled={!form.source || form.quote.trim().length < 8}
          onClick={() => cite.mutate(undefined, { onSuccess: onDone })}
        >
          Save quote
        </Button>
        <Button variant="quiet" onClick={() => onDone()}>
          Cancel
        </Button>
      </div>
    </div>
  );
}
