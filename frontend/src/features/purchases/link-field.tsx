"use client";

import { useMutation } from "@tanstack/react-query";
import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";
import { api, ApiError, errorMessage, type Schemas } from "@/services/api";

export type LinkResult = Schemas["ShoppingLinkResponse"];

function outcome({ host, merchant, product }: LinkResult): string {
  const shop = merchant ? `Recognised ${merchant.name}.` : `We don't know the shop behind ${host}.`;
  return `${shop}${product ? " Check the product name." : ""} Enter the price yourself, because we never open the link.`;
}

/** Fills the shop and product from the text of a link. It sits outside the form data on purpose. */
export function LinkField({ onRead }: { onRead: (result: LinkResult) => void }) {
  const [url, setUrl] = useState("");
  const statusId = useId();
  const read = useMutation({
    mutationFn: (text: string) =>
      api<LinkResult>("/shopping-links/parse", { method: "POST", body: { url: text } }),
    onSuccess: onRead,
  });
  const error =
    read.error instanceof ApiError && read.error.errors.length
      ? "Enter a web address, for example https://www.shop.in/phone"
      : read.error && errorMessage(read.error);
  const submit = () => url.trim() && !read.isPending && read.mutate(url.trim());
  return (
    <div>
      <div className="flex items-start gap-2">
        <Field label="Shopping link" optional error={error ?? undefined} className="flex-1">
          <Input
            type="url"
            autoComplete="off"
            placeholder="https://"
            value={url}
            onChange={(event) => {
              setUrl(event.target.value);
              if (!read.isIdle) read.reset();
            }}
            onKeyDown={(event) => {
              if (event.key !== "Enter") return;
              event.preventDefault();
              submit();
            }}
          />
        </Field>
        <Button
          variant="secondary"
          className="mt-[1.6875rem]"
          loading={read.isPending}
          aria-describedby={statusId}
          onClick={submit}
        >
          Use link
        </Button>
      </div>
      <p id={statusId} role="status" className="text-sm text-muted">
        {read.data && <span className="mt-1.5 block">{outcome(read.data)}</span>}
      </p>
    </div>
  );
}
