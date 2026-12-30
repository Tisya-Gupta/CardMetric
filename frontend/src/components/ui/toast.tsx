"use client";

import { CircleCheck } from "lucide-react";
import { createContext, use, useCallback, useEffect, useState, type ReactNode } from "react";

const ToastContext = createContext<(message: string) => void>(() => {});

export const useToast = () => use(ToastContext);

/** Short confirmations. The live region is always mounted so screen readers announce changes. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<{ id: number; message: string } | null>(null);
  const show = useCallback((message: string) => setToast({ id: Date.now(), message }), []);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 5000);
    return () => clearTimeout(timer);
  }, [toast]);

  return (
    <ToastContext value={show}>
      {children}
      <div
        role="status"
        className="pointer-events-none fixed inset-x-0 bottom-20 z-50 flex justify-center px-4 md:bottom-6"
      >
        {toast && (
          <p className="flex items-center gap-2 rounded-lg bg-deep px-4 py-3 text-[0.9375rem] font-medium text-white shadow-2xl">
            <CircleCheck className="size-5 text-marigold" aria-hidden />
            {toast.message}
          </p>
        )}
      </div>
    </ToastContext>
  );
}
