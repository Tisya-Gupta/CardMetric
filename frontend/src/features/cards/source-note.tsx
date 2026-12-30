import { ExternalLink } from "lucide-react";
import { formatDate } from "@/lib/format";
import type { Schemas } from "@/services/api";

/** The sentence in the bank's document that a rule comes from. */
export function SourceNote({ source, about }: { source: Schemas["Source"] | null; about?: string }) {
  if (!source) return null;
  return (
    <details className="mt-1 text-sm">
      <summary className="inline-flex min-h-8 items-center font-medium text-brand hover:underline">
        Source{about && <span className="sr-only"> for {about}</span>}
      </summary>
      <blockquote className="mt-1 border-l-2 border-line-strong pl-3 text-muted">“{source.quote}”</blockquote>
      <p className="mt-1 text-muted">
        {source.title}, page {source.page}, read on {formatDate(source.retrieved_on)}.{" "}
        <a
          href={source.url}
          target="_blank"
          rel="noreferrer noopener"
          className="font-medium text-brand underline"
        >
          Open the official page
          <ExternalLink className="ml-1 inline size-3.5" aria-hidden />
        </a>
      </p>
    </details>
  );
}
