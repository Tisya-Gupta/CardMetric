"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Alert } from "@/components/ui/surface";
import { ApiError, errorMessage } from "@/services/api";
import { CitationPicker } from "./citation-picker";
import { ConditionEditor, conditionPayload } from "./condition-editor";
import { emptyItem, toPayload, type Group, type Values } from "./rule-fields";
import { SpecField } from "./spec-field";
import type { Citation } from "./use-admin";

function describeError(error: unknown): string {
  if (!(error instanceof ApiError) || !error.errors.length) return errorMessage(error);
  return error.errors.map((item) => `${item.field.split(".").at(-1)}: ${item.message}`).join(". ");
}

export function ItemDialog({
  group,
  item,
  citations,
  onAddCitation,
  conditionTypes,
  onSave,
  onClose,
}: {
  group: Pick<Group, "singular" | "hasConditions" | "withoutSource" | "fields">;
  item: Values | null;
  citations: Citation[];
  onAddCitation: (citation: Citation) => void;
  conditionTypes?: string[];
  onSave: (item: Values) => Promise<unknown>;
  onClose: () => void;
}) {
  const [values, setValues] = useState<Values>(() => ({ ...emptyItem(group.fields), ...item }));
  const [conditions, setConditions] = useState<Values[]>(() => (item?.conditions as Values[]) ?? []);
  const [citation, setCitation] = useState<string | null>((item?.citation_id as string) ?? null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function save() {
    setBusy(true);
    setError(null);
    try {
      await onSave({
        ...toPayload(group.fields, values),
        ...(group.withoutSource ? {} : { citation_id: citation }),
        ...(group.hasConditions ? { conditions: conditionPayload(conditions) } : {}),
      });
      onClose();
    } catch (cause) {
      setError(cause);
      setBusy(false);
    }
  }

  return (
    <Dialog
      open
      onOpenChange={(open) => !open && onClose()}
      title={`${item ? "Edit" : "Add"} ${group.singular}`}
    >
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          event.stopPropagation();
          save();
        }}
      >
        <div className="grid gap-4 sm:grid-cols-2">
          {group.fields.map((spec) => (
            <SpecField key={spec.name} spec={spec} values={values} onChange={setValues} />
          ))}
        </div>
        {group.hasConditions && (
          <ConditionEditor conditions={conditions} types={conditionTypes} onChange={setConditions} />
        )}
        {!group.withoutSource && (
          <CitationPicker
            value={citation}
            citations={citations}
            onAdd={onAddCitation}
            onChange={setCitation}
          />
        )}
        {error !== null && (
          <Alert tone="bad" role="alert">
            {describeError(error)}
          </Alert>
        )}
        <div className="flex justify-end gap-3">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy}>
            Save
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
