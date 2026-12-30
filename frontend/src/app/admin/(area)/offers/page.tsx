"use client";

import { useState } from "react";
import { PageHeader } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { ConfirmButton } from "@/components/ui/dialog";
import { QueryView } from "@/components/ui/states";
import { Alert, Badge, EmptyState, LoadingRows, Panel } from "@/components/ui/surface";
import { ItemDialog } from "@/features/admin/item-dialog";
import { CONDITIONS, offerGroup, type Values } from "@/features/admin/rule-fields";
import { FormDialog } from "@/features/admin/simple-form";
import { StatusBadge } from "@/features/admin/status";
import {
  hasRole,
  useAdmin,
  useAdminAction,
  useAdminData,
  type Admin,
  type Citation,
} from "@/features/admin/use-admin";
import { formatDate, formatINR, formatQuantity } from "@/lib/format";
import { errorMessage, type Schemas } from "@/services/api";

type Offer = Schemas["AdminOffer"];

// Merchant and category-code lists belong to a card's rules, so offers cannot use them.
const CONDITION_TYPES = Object.keys(CONDITIONS).filter((type) => !type.endsWith("_IN_SET"));

const benefit = (offer: Offer) =>
  `${offer.value_type === "FLAT" ? formatINR(offer.value) : `${formatQuantity(offer.value)}%`} ${
    offer.offer_type === "INSTANT_DISCOUNT" ? "off at checkout" : "cashback later"
  }${offer.max_benefit ? `, at most ${formatINR(offer.max_benefit)}` : ""}`;

function OfferRow({
  offer,
  offers,
  admin,
  onEdit,
}: {
  offer: Offer;
  offers: Offer[];
  admin: Admin;
  onEdit: () => void;
}) {
  const base = `/offers/${offer.id}`;
  const submit = useAdminAction<Offer>(() => ({ path: `${base}/submit` }), "Sent for review");
  const publish = useAdminAction<Offer>(() => ({ path: `${base}/publish` }), "Offer published");
  const reject = useAdminAction<Offer, unknown>((body) => ({ path: `${base}/reject`, body }), "Sent back");
  const withdraw = useAdminAction<Offer, unknown>(
    (body) => ({ path: `${base}/withdraw`, body }),
    "Offer withdrawn",
  );
  const remove = useAdminAction(() => ({ path: base, method: "DELETE" }), "Draft deleted");
  const combine = useAdminAction<Offer, { other_offer_id: string; combine: boolean }>(
    (body) => ({ path: `${base}/compatibility`, method: "PUT", body }),
    "Saved",
  );
  const editor = hasRole(admin, "EDITOR") && offer.status === "DRAFT";
  const reviewer = hasRole(admin, "REVIEWER");
  const error = submit.error ?? publish.error ?? combine.error;
  const combinable = offers.filter(
    (other) =>
      other.id !== offer.id &&
      other.status !== "WITHDRAWN" &&
      (!other.merchant_slug || !offer.merchant_slug || other.merchant_slug === offer.merchant_slug) &&
      !offer.combines_with.some((item) => item.id === other.id),
  );
  return (
    <li className="py-5 first:pt-0 last:pb-0">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="font-semibold">{offer.title}</h2>
        <StatusBadge status={offer.status} />
        {offer.is_demo && <Badge tone="info">Demo</Badge>}
      </div>
      <p className="text-[0.9375rem]">
        {offer.merchant_name ?? "Every shop"}, {formatDate(offer.first_day)} to {formatDate(offer.last_day)}:{" "}
        {benefit(offer)}
      </p>
      <p className="text-sm text-muted">
        {[...offer.condition_texts, offer.once_per_card && "once per card"].filter(Boolean).join("; ") ||
          "No conditions"}
        . Written by {offer.is_mine ? "you" : offer.author}.
      </p>
      {offer.citation ? (
        <p className="text-sm text-muted">
          “{offer.citation.quoted_text}” ({offer.citation.document_title}, page {offer.citation.page})
        </p>
      ) : (
        <Badge tone="bad">No source</Badge>
      )}
      {offer.rejection_reason && offer.status === "DRAFT" && (
        <p className="mt-1 text-sm font-medium text-warn">Sent back: {offer.rejection_reason}</p>
      )}
      {offer.combines_with.length > 0 && (
        <ul className="mt-1 text-sm">
          {offer.combines_with.map((other) => (
            <li key={other.id} className="flex flex-wrap items-center gap-2">
              Can be combined with “{other.title}”
              {reviewer && (
                <Button
                  variant="quiet"
                  onClick={() => combine.mutate({ other_offer_id: other.id, combine: false })}
                >
                  Stop combining
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
      {error && (
        <Alert tone="bad" role="alert" className="mt-3">
          {errorMessage(error)}
        </Alert>
      )}
      <div className="mt-2 flex flex-wrap gap-2">
        {editor && (
          <>
            <Button loading={submit.isPending} onClick={() => submit.mutate()}>
              Submit for review
            </Button>
            <Button variant="secondary" onClick={onEdit}>
              Edit<span className="sr-only"> {offer.title}</span>
            </Button>
            <ConfirmButton
              trigger="Delete draft"
              title="Delete this draft?"
              description={offer.title}
              confirmLabel="Delete draft"
              onConfirm={() => remove.mutateAsync()}
            />
          </>
        )}
        {offer.status === "IN_REVIEW" && offer.can_review && (
          <>
            <Button loading={publish.isPending} onClick={() => publish.mutate()}>
              Publish offer
            </Button>
            <FormDialog
              trigger="Send back"
              title="Send back to the author"
              submitLabel="Send back"
              fields={[{ name: "reason", label: "What needs to change?", type: "textarea" }]}
              onSubmit={(values) => reject.mutateAsync(values)}
            />
          </>
        )}
        {offer.status === "IN_REVIEW" && !offer.can_review && (
          <p className="text-[0.9375rem] text-muted">Another reviewer has to publish this offer.</p>
        )}
        {reviewer && offer.status === "PUBLISHED" && (
          <FormDialog
            trigger="Withdraw"
            title="Withdraw this offer"
            description="New comparisons stop using it. Earlier results keep their numbers."
            submitLabel="Withdraw offer"
            fields={[{ name: "reason", label: "Why?", type: "textarea" }]}
            onSubmit={(values) => withdraw.mutateAsync(values)}
          />
        )}
        {reviewer && offer.status !== "WITHDRAWN" && combinable.length > 0 && (
          <FormDialog
            trigger="Allow combining"
            variant="quiet"
            title="Which offer can be used together with this one?"
            description="Only if the terms say so. Without this, CardMetric never adds two offers up."
            submitLabel="Allow combining"
            fields={[
              {
                name: "other",
                label: "Other offer",
                type: "select",
                options: combinable.map((other) => ({ value: other.id, label: other.title })),
              },
            ]}
            onSubmit={(values) => combine.mutateAsync({ other_offer_id: values.other!, combine: true })}
          />
        )}
      </div>
    </li>
  );
}

export default function Offers() {
  const { data: admin } = useAdmin();
  const offers = useAdminData<Offer[]>("/offers");
  const shops = useAdminData<Schemas["MerchantResponse"][]>("/merchants");
  const [editing, setEditing] = useState<Offer | "new" | null>(null);
  const [added, setAdded] = useState<Citation[]>([]);
  const save = useAdminAction<Offer, { id?: string; body: unknown }>(
    ({ id, body }) => ({ path: id ? `/offers/${id}` : "/offers", method: id ? "PUT" : "POST", body }),
    "Draft saved",
  );
  const group = offerGroup((shops.data ?? []).map((shop) => [shop.slug, shop.name] as const));
  const current = editing && editing !== "new" ? editing : null;
  const cited = current?.citation ? [current.citation] : [];

  return (
    <>
      <PageHeader
        title="Offers"
        description="Time-limited bank offers at shops. Each needs a source and a second person."
        action={
          hasRole(admin, "EDITOR") && (
            <Button disabled={!shops.data} onClick={() => setEditing("new")}>
              Add offer
            </Button>
          )
        }
      />
      <Panel>
        <QueryView query={offers} loading={<LoadingRows />}>
          {(items) =>
            items.length && admin ? (
              <ul className="divide-y divide-line">
                {items.map((offer) => (
                  <OfferRow
                    key={offer.id}
                    offer={offer}
                    offers={items}
                    admin={admin}
                    onEdit={() => setEditing(offer)}
                  />
                ))}
              </ul>
            ) : (
              <EmptyState title="No offers yet" />
            )
          }
        </QueryView>
      </Panel>
      {editing && (
        <ItemDialog
          group={group}
          item={
            current &&
            ({
              ...current,
              citation_id: current.citation?.id,
              merchant_slug: current.merchant_slug ?? "",
            } as Values)
          }
          citations={[...cited, ...added]}
          conditionTypes={CONDITION_TYPES}
          onAddCitation={(citation) => setAdded((list) => [...list, citation])}
          onClose={() => setEditing(null)}
          onSave={(body) => save.mutateAsync({ id: current?.id, body })}
        />
      )}
    </>
  );
}
