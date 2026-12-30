import { Alert, Panel } from "@/components/ui/surface";
import type { Schemas } from "@/services/api";

/** Shown after an email was requested. Without a mail server in development the link appears here. */
export function LinkSent({ title, result }: { title: string; result: Schemas["LinkResponse"] }) {
  return (
    <Panel>
      <h1 className="text-2xl font-semibold">{title}</h1>
      <p className="mt-2 text-muted">
        {result.message}. It can take a minute, so check your spam folder too.
      </p>
      {result.local_link && (
        <Alert tone="info" className="mt-5" title="Local development">
          <p>No mail server is set up, so the link is shown here.</p>
          <a href={result.local_link} className="mt-1 inline-block py-1 font-semibold underline">
            Open the link
          </a>
        </Alert>
      )}
    </Panel>
  );
}
