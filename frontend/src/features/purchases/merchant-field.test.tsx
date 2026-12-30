import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { Field } from "@/components/ui/field";
import { MerchantInput } from "./merchant-field";
import type { Merchant } from "./use-purchases";

const shops = ["ShopKart", "StyleStreet"].map((name) => ({
  slug: name.toLowerCase(),
  name,
  channel: "ONLINE",
  default_category: "FASHION",
  is_demo: true,
}));

beforeEach(() => {
  vi.stubGlobal("fetch", (url: string) => {
    const q = new URL(url, "http://localhost").searchParams.get("q")?.toLowerCase() ?? "";
    return Promise.resolve(Response.json(shops.filter((shop) => shop.name.toLowerCase().includes(q))));
  });
});
afterEach(() => vi.unstubAllGlobals());

function Harness({ onPick }: { onPick: (merchant: Merchant) => void }) {
  const [value, setValue] = useState("");
  return (
    <Field label="Shop">
      <MerchantInput value={value} onChange={setValue} onPick={onPick} />
    </Field>
  );
}

function show(onPick = vi.fn()) {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Harness onPick={onPick} />
    </QueryClientProvider>,
  );
  return onPick;
}

it("suggests known shops and can be used with the keyboard", async () => {
  const onPick = show();
  const input = screen.getByRole("combobox", { name: "Shop" });
  await userEvent.type(input, "st");
  await screen.findByRole("option", { name: "StyleStreet" });
  await userEvent.keyboard("{ArrowDown}{Enter}");
  expect(input).toHaveValue("StyleStreet");
  expect(onPick).toHaveBeenCalledWith(shops[1]);
  expect(input).toHaveAttribute("aria-expanded", "false");
});

it("keeps a shop we do not know", async () => {
  const onPick = show();
  const input = screen.getByRole("combobox", { name: "Shop" });
  await userEvent.type(input, "Corner Shop{Enter}");
  expect(input).toHaveValue("Corner Shop");
  expect(onPick).not.toHaveBeenCalled();
});
