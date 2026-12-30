"use client";

import { Button } from "@/components/ui/button";

export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <main
      id="main"
      className="mx-auto flex min-h-dvh max-w-lg flex-col items-start justify-center gap-4 px-6"
    >
      <h1 className="text-3xl font-semibold">Something went wrong</h1>
      <p className="text-muted">Nothing you saved was lost. Try loading this page again.</p>
      <Button onClick={reset}>Try again</Button>
    </main>
  );
}
