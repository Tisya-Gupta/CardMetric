"use client";

import { ButtonLink } from "@/components/ui/button";
import { useMe } from "@/hooks/use-session";

export function SessionLinks() {
  const { data: user } = useMe();
  if (user) return <ButtonLink href="/dashboard">Open dashboard</ButtonLink>;
  return (
    <>
      <ButtonLink variant="quiet" href="/login" className="px-2 sm:px-4">
        Log in
      </ButtonLink>
      <ButtonLink href="/register" className="px-3 sm:px-4">
        Create account
      </ButtonLink>
    </>
  );
}
