"use client";

import { PageHeader } from "@/components/layout/page";
import { ButtonLink } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/surface";
import { useMe } from "@/hooks/use-session";

export default function Dashboard() {
  const { data: user } = useMe();
  return (
    <>
      <PageHeader title={`Welcome, ${user?.display_name ?? ""}`} />
      <EmptyState
        title="Your account is ready"
        action={
          <ButtonLink variant="secondary" href="/settings">
            Review your settings
          </ButtonLink>
        }
      >
        <p>Card selection and purchase comparison are being added next.</p>
      </EmptyState>
    </>
  );
}
