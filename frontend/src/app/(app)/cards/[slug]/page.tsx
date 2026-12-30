"use client";

import { ExternalLink } from "lucide-react";
import { notFound, useParams } from "next/navigation";
import { PageHeader } from "@/components/layout/page";
import { QueryView } from "@/components/ui/states";
import { Alert, Badge, LoadingRows, Panel, PanelHeading } from "@/components/ui/surface";
import { AddCardButton } from "@/features/cards/card-dialog";
import { NETWORKS, VerificationBadge } from "@/features/cards/card-identity";
import { CardTerms } from "@/features/cards/card-terms";
import { useCard } from "@/features/cards/use-cards";
import { formatDate } from "@/lib/format";
import { ApiError } from "@/services/api";

export default function CardPage() {
  const { slug } = useParams<{ slug: string }>();
  const card = useCard(slug);
  if (card.error instanceof ApiError && card.error.status === 404) notFound();

  return (
    <QueryView query={card} loading={<LoadingRows rows={5} label="Loading card terms" />}>
      {(data) => (
        <>
          <PageHeader
            crumbs={[{ label: "My Cards", href: "/cards" }]}
            title={data.name}
            description={
              <span className="flex flex-wrap items-center gap-2">
                {data.issuer} · {NETWORKS[data.network] ?? data.network}
                <VerificationBadge verification={data.verification} />
                {data.is_demo && <Badge tone="info">Demo</Badge>}
              </span>
            }
            action={
              data.held_card_id ? (
                <Badge tone="brand">In your cards</Badge>
              ) : (
                <AddCardButton card={data} primary />
              )
            }
          />
          <div className="space-y-6">
            {data.is_demo && (
              <Alert>This is a fictional card for trying CardMetric. No bank offers it.</Alert>
            )}
            {data.verification.state === "STALE" && (
              <Alert tone="warn">
                We last compared these terms with the bank&apos;s document{" "}
                {data.verification.days_since_verified} days ago. Check the official page before relying on
                them.
              </Alert>
            )}
            {data.terms ? (
              <CardTerms terms={data.terms} />
            ) : (
              <Alert title="Not verified yet">
                Nobody has checked this card&apos;s reward terms against the bank&apos;s document, so no rates
                are shown. You can add it, but comparisons will skip it.
              </Alert>
            )}
            <Panel>
              <PanelHeading>Official information</PanelHeading>
              <ul className="space-y-1">
                {[
                  { label: "Card page", url: data.official_product_url },
                  { label: "Terms and conditions", url: data.official_terms_url },
                ]
                  .filter((link) => link.url)
                  .map((link) => (
                    <li key={link.label}>
                      <a
                        href={link.url!}
                        target="_blank"
                        rel="noreferrer noopener"
                        className="inline-flex min-h-11 items-center gap-1 font-medium text-brand underline"
                      >
                        {link.label}
                        <ExternalLink className="size-4" aria-hidden />
                      </a>
                    </li>
                  ))}
              </ul>
              {data.history.length > 0 && (
                <>
                  <h3 className="mt-4 mb-2 font-semibold">Versions of these terms</h3>
                  <ul className="space-y-2">
                    {data.history.map((version) => (
                      <li key={version.version_number}>
                        <span className="font-medium">
                          {version.valid_from && formatDate(version.valid_from)}
                          {version.valid_to ? ` until ${formatDate(version.valid_to)}` : " onwards"}
                        </span>
                        <span className="text-muted">: {version.change_summary}</span>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </Panel>
          </div>
        </>
      )}
    </QueryView>
  );
}
