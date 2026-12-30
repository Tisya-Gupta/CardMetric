"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Schemas } from "@/services/api";

export type Receipt = Schemas["ReceiptResponse"];
export type ReceiptSummary = Schemas["ReceiptSummary"];

export const MAX_BYTES = 5 * 1024 * 1024;
export const ACCEPTED = ["image/jpeg", "image/png", "image/webp", "application/pdf"];

/** A quick check before uploading. The server decides by the content of the file. */
export function fileProblem(file: { size: number; type: string }): string | null {
  if (!ACCEPTED.includes(file.type)) return "This file type is not supported. Use a JPG, PNG, WebP or PDF.";
  if (!file.size) return "The file is empty.";
  if (file.size > MAX_BYTES) return "The file is larger than 5 MB.";
  return null;
}

export function useReceipts() {
  return useQuery({
    queryKey: ["receipts"],
    queryFn: ({ signal }) => api<Schemas["ReceiptList"]>("/receipts", { signal }),
  });
}

export function useReceipt(id: string) {
  return useQuery({
    queryKey: ["receipt", id],
    queryFn: ({ signal }) => api<Receipt>(`/receipts/${id}`, { signal }),
  });
}

export function useUploadReceipt() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => {
      const body = new FormData();
      body.set("file", file);
      return api<Receipt>("/receipts/upload", { method: "POST", body });
    },
    onSuccess: (receipt) => {
      client.setQueryData(["receipt", receipt.id], receipt);
      client.invalidateQueries({ queryKey: ["receipts"] });
    },
  });
}

export function useDiscardReceipt(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => api(`/receipts/${id}`, { method: "DELETE" }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["receipts"] }),
  });
}
