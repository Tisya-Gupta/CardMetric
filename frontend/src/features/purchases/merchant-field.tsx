"use client";

import { useDeferredValue, useId, useRef, useState, type KeyboardEvent, type Ref } from "react";
import { Input } from "@/components/ui/field";
import { cn } from "@/lib/cn";
import { useMerchants, type Merchant } from "./use-purchases";

/** A text box with suggestions. Any other name can be typed too. Use it inside a Field. */
export function MerchantInput({
  value,
  onChange,
  onPick,
  onBlur,
  inputRef,
}: {
  value: string;
  onChange: (value: string) => void;
  onPick: (merchant: Merchant) => void;
  onBlur?: () => void;
  inputRef?: Ref<HTMLInputElement>;
}) {
  const listId = useId();
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const closing = useRef<ReturnType<typeof setTimeout>>(undefined);
  const search = useDeferredValue(value.trim());
  const { data = [] } = useMerchants(search);
  const isExact = data.some((item) => item.name === value);
  const shown = open && !isExact ? data.slice(0, 7) : [];

  function pick(merchant: Merchant) {
    onChange(merchant.name);
    onPick(merchant);
    setOpen(false);
    setActive(-1);
  }

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      setOpen(true);
      const step = event.key === "ArrowDown" ? 1 : -1;
      if (shown.length) setActive((index) => (index + step + shown.length) % shown.length);
    } else if (event.key === "Enter" && shown[active]) {
      event.preventDefault();
      pick(shown[active]);
    } else if (event.key === "Escape" && shown.length) {
      event.stopPropagation();
      setOpen(false);
    }
  }

  return (
    <div className="relative">
      <Input
        ref={inputRef}
        role="combobox"
        aria-expanded={shown.length > 0}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={shown[active] ? `${listId}-${active}` : undefined}
        autoComplete="off"
        placeholder="Shop or website"
        value={value}
        onChange={(event) => {
          onChange(event.target.value);
          setOpen(true);
          setActive(-1);
        }}
        onFocus={() => {
          clearTimeout(closing.current);
          setOpen(true);
        }}
        onBlur={() => {
          closing.current = setTimeout(() => setOpen(false), 120);
          onBlur?.();
        }}
        onKeyDown={onKeyDown}
      />
      <ul
        id={listId}
        role="listbox"
        aria-label="Shops"
        hidden={shown.length === 0}
        className="absolute inset-x-0 top-full z-20 mt-1 max-h-72 overflow-y-auto rounded-lg border border-line-strong/60 bg-surface py-1 shadow-2xl"
      >
        {shown.map((merchant, index) => (
          <li
            key={merchant.slug}
            id={`${listId}-${index}`}
            role="option"
            aria-selected={index === active}
            onPointerDown={(event) => event.preventDefault()}
            onClick={() => pick(merchant)}
            className={cn(
              "flex min-h-11 cursor-pointer items-center px-3 text-[0.9375rem] hover:bg-brand-soft",
              index === active && "bg-brand-soft",
            )}
          >
            {merchant.name}
          </li>
        ))}
      </ul>
    </div>
  );
}
