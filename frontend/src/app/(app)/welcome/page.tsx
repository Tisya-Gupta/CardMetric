"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { PageHeader } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { Alert, Badge, Panel } from "@/components/ui/surface";
import { CardIdentity, VerificationBadge } from "@/features/cards/card-identity";
import { Catalogue } from "@/features/cards/catalogue";
import { useCardsChanged } from "@/features/cards/use-cards";
import { plural } from "@/lib/format";
import { api, errorMessage } from "@/services/api";

export default function Welcome() {
  const router = useRouter();
  const changed = useCardsChanged();
  const [chosen, setChosen] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const toggle = (slug: string) =>
    setChosen((list) => (list.includes(slug) ? list.filter((item) => item !== slug) : [...list, slug]));

  async function finish(slugs: string[]) {
    setBusy(true);
    setError(null);
    try {
      for (const slug of slugs) {
        await api("/cards", { method: "POST", body: { card_slug: slug } });
        setChosen((list) => list.filter((item) => item !== slug));
      }
      await api("/users/me", { method: "PATCH", body: { onboarded: true } });
      changed();
      router.push("/dashboard");
    } catch (cause) {
      changed();
      setError(errorMessage(cause));
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Which cards do you hold?"
        description="Choose them once. CardMetric compares them for every purchase and never needs a card number."
      />
      {error && (
        <Alert tone="bad" role="alert" className="mb-4">
          {error}
        </Alert>
      )}
      <Panel>
        <Catalogue>
          {(card) =>
            card.held_card_id ? (
              <div className="flex items-center justify-between gap-4 py-4">
                <CardIdentity card={card} />
                <Badge tone="brand">In your cards</Badge>
              </div>
            ) : (
              <label className="flex cursor-pointer items-center gap-4 py-4">
                <input
                  type="checkbox"
                  className="size-5 shrink-0 accent-brand"
                  checked={chosen.includes(card.slug)}
                  onChange={() => toggle(card.slug)}
                />
                <CardIdentity card={card}>
                  <span className="mt-1 block">
                    <VerificationBadge verification={card.verification} />
                  </span>
                </CardIdentity>
              </label>
            )
          }
        </Catalogue>
      </Panel>
      <div className="sticky bottom-20 z-10 mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface p-4 shadow-panel md:bottom-4">
        <p aria-live="polite" className="font-medium">
          {chosen.length ? `${plural(chosen.length, "card")} selected` : "No cards selected"}
        </p>
        <div className="flex gap-3">
          <Button variant="quiet" disabled={busy} onClick={() => finish([])}>
            Skip for now
          </Button>
          <Button loading={busy} disabled={!chosen.length} onClick={() => finish(chosen)}>
            Continue
          </Button>
        </div>
      </div>
    </>
  );
}
