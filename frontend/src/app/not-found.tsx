import { ButtonLink } from "@/components/ui/button";

export default function NotFound() {
  return (
    <main
      id="main"
      className="mx-auto flex min-h-dvh max-w-lg flex-col items-start justify-center gap-4 px-6"
    >
      <h1 className="text-3xl font-semibold">We couldn&apos;t find that page</h1>
      <p className="text-muted">The link may be old, or the item may have been deleted.</p>
      <ButtonLink href="/">Go to the start page</ButtonLink>
    </main>
  );
}
