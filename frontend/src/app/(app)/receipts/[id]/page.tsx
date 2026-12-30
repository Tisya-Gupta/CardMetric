"use client";

import { Trash2 } from "lucide-react";
import { notFound, useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { PageHeader } from "@/components/layout/page";
import { ButtonLink } from "@/components/ui/button";
import { ConfirmButton } from "@/components/ui/dialog";
import { QueryView } from "@/components/ui/states";
import { Alert, EmptyState, LoadingRows, Panel, PanelHeading } from "@/components/ui/surface";
import { useToast } from "@/components/ui/toast";
import { useHeldCards } from "@/features/cards/use-cards";
import { useCategories } from "@/features/purchases/use-purchases";
import { useDiscardReceipt, useReceipt, type Receipt } from "@/features/receipts/use-receipts";
import { RecordForm } from "@/features/transactions/record-form";
import { ApiError } from "@/services/api";

const loading = <LoadingRows rows={4} label="Loading the receipt" />;

function Preview({ receipt }: { receipt: Receipt }) {
  const [missing, setMissing] = useState(false);
  const hasPicture = receipt.has_picture && !missing;
  return (
    <Panel className="lg:sticky lg:top-6">
      <PanelHeading>{hasPicture ? "Your receipt" : "What we read"}</PanelHeading>
      {hasPicture ? (
        <a href={`/api/v1/receipts/${receipt.id}/picture`} target="_blank" rel="noreferrer noopener">
          {/* A private picture behind the session, so the image optimiser must not see it. */}
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={`/api/v1/receipts/${receipt.id}/picture`}
            alt="Uploaded receipt, opens in full size"
            onError={() => setMissing(true)}
            className="max-h-[32rem] w-full rounded-lg border border-line bg-sunken object-contain"
          />
        </a>
      ) : receipt.lines.length ? (
        <pre
          tabIndex={0}
          aria-label="Text of the receipt"
          className="max-h-[32rem] overflow-auto rounded-lg border border-line bg-sunken p-4 text-sm whitespace-pre-wrap"
        >
          {receipt.lines.join("\n")}
        </pre>
      ) : (
        <p className="text-muted">There is no text in this PDF.</p>
      )}
    </Panel>
  );
}

function Review({ receipt }: { receipt: Receipt }) {
  const cards = useHeldCards();
  const categories = useCategories();
  return (
    <div className="grid items-start gap-6 lg:grid-cols-[2fr_3fr]">
      <Preview receipt={receipt} />
      <div className="min-w-0 space-y-4">
        {receipt.was_read ? (
          <Alert>Check every value against the receipt. Reading can go wrong.</Alert>
        ) : (
          <Alert tone="warn" title="We couldn't read this receipt">
            Type the details below, or discard it and upload a sharper picture.
          </Alert>
        )}
        <QueryView query={cards} loading={loading}>
          {(held) =>
            held.length ? (
              <QueryView query={categories} loading={loading}>
                {(list) => <RecordForm cards={held} categories={list} receipt={receipt} />}
              </QueryView>
            ) : (
              <EmptyState title="Add a card first" action={<ButtonLink href="/cards">Add a card</ButtonLink>}>
                The receipt waits here. Choose the cards you hold, then come back.
              </EmptyState>
            )
          }
        </QueryView>
      </div>
    </div>
  );
}

export default function ReviewReceipt() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const toast = useToast();
  const receipt = useReceipt(id);
  const discard = useDiscardReceipt(id);
  if (receipt.error instanceof ApiError && [404, 422].includes(receipt.error.status)) notFound();
  const waiting = receipt.data?.status === "WAITING";
  return (
    <>
      <PageHeader
        title="Check your receipt"
        crumbs={[
          { label: "Purchases", href: "/purchases" },
          { label: "Receipts", href: "/receipts" },
        ]}
        action={
          waiting && (
            <ConfirmButton
              variant="secondary"
              trigger={
                <>
                  <Trash2 className="size-4" aria-hidden />
                  Discard
                </>
              }
              title="Discard this receipt?"
              description="The file and everything we read from it are deleted."
              confirmLabel="Discard receipt"
              onConfirm={async () => {
                await discard.mutateAsync();
                toast("Receipt discarded");
                router.replace("/receipts");
              }}
            />
          )
        }
      />
      <QueryView query={receipt} loading={loading}>
        {(data) =>
          data.status === "CONFIRMED" ? (
            <EmptyState
              title="This receipt is already a purchase"
              action={<ButtonLink href={`/purchases/${data.transaction_id}`}>Open the purchase</ButtonLink>}
            >
              We deleted the file when you confirmed it.
            </EmptyState>
          ) : (
            <Review receipt={data} />
          )
        }
      </QueryView>
    </>
  );
}
