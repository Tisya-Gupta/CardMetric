"use client";

import type { ReactNode } from "react";
import { ApiError, errorMessage } from "@/services/api";
import { Button } from "./button";
import { Alert } from "./surface";

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const requestId = error instanceof ApiError ? error.requestId : undefined;
  return (
    <Alert tone="bad" role="alert" title={errorMessage(error)}>
      {requestId && <p className="text-sm">Reference: {requestId}</p>}
      {onRetry && (
        <Button variant="secondary" className="mt-3" onClick={onRetry}>
          Try again
        </Button>
      )}
    </Alert>
  );
}

type QueryLike<T> = { data: T | undefined; error: unknown; isPending: boolean; refetch: () => unknown };

/** Renders the loading, error or loaded state of a query so every screen handles all three. */
export function QueryView<T>({
  query,
  loading,
  children,
}: {
  query: QueryLike<T>;
  loading: ReactNode;
  children: (data: T) => ReactNode;
}) {
  if (query.data !== undefined) return children(query.data);
  if (query.isPending) return loading;
  return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
}
