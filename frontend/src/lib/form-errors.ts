import type { FieldValues, Path, UseFormSetError } from "react-hook-form";
import { ApiError, errorMessage } from "@/services/api";

/** Puts server-side field errors next to their fields. Returns a message for anything that has no field. */
export function applyServerErrors<T extends FieldValues>(
  error: unknown,
  setError: UseFormSetError<T>,
  fields: readonly Path<T>[],
): string | null {
  if (!(error instanceof ApiError) || error.errors.length === 0) return errorMessage(error);
  const unmatched: string[] = [];
  for (const item of error.errors) {
    const field = fields.find((name) => name === item.field);
    if (field) setError(field, { type: "server", message: item.message });
    else unmatched.push(item.message);
  }
  return unmatched.length ? unmatched.join(". ") : null;
}
