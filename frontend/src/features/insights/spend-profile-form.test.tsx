import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ToastProvider } from "@/components/ui/toast";
import { SpendProfileForm } from "./spend-profile-form";
import type { SpendProfile } from "./use-insights";

const profile: SpendProfile = {
  total: "6000.00",
  categories: [
    { category: "DINING", label: "Dining", group: "DINING", group_label: "Dining", monthly_amount: "6000.00" },
    { category: "FUEL", label: "Fuel", group: "OTHER", group_label: "Other", monthly_amount: null },
  ],
}; // prettier-ignore

function show() {
  const onDone = vi.fn();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ToastProvider>
        <SpendProfileForm profile={profile} onDone={onDone} />
      </ToastProvider>
    </QueryClientProvider>,
  );
  return onDone;
}

afterEach(() => vi.unstubAllGlobals());

describe("SpendProfileForm", () => {
  it("refuses wrong amounts before sending anything", async () => {
    const fetcher = vi.fn();
    vi.stubGlobal("fetch", fetcher);
    show();
    await userEvent.type(screen.getByLabelText("Fuel"), "lots");
    await userEvent.click(screen.getByRole("button", { name: "Save monthly spending" }));
    expect(await screen.findByText(/Use digits only/)).toBeInTheDocument();
    expect(fetcher).not.toHaveBeenCalled();
  });

  it("sends the whole profile without empty fields", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify(profile), { status: 200 }));
    vi.stubGlobal("fetch", fetcher);
    const onDone = show();
    expect(screen.getByLabelText("Dining")).toHaveValue("6000");
    await userEvent.click(screen.getByRole("button", { name: "Save monthly spending" }));
    await vi.waitFor(() => expect(onDone).toHaveBeenCalled());
    expect(JSON.parse(fetcher.mock.calls[0][1].body)).toEqual({ amounts: { DINING: "6000" } });
  });
});
