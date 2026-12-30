"use client";

import { FileUp, LoaderCircle } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type DragEvent } from "react";
import { Alert, Panel } from "@/components/ui/surface";
import { cn } from "@/lib/cn";
import { errorMessage } from "@/services/api";
import { ACCEPTED, fileProblem, useUploadReceipt } from "./use-receipts";

export function UploadPanel() {
  const router = useRouter();
  const upload = useUploadReceipt();
  const [problem, setProblem] = useState<string | null>(null);
  const [isOver, setIsOver] = useState(false);
  const busy = upload.isPending || upload.isSuccess;

  function send(file: File | undefined) {
    if (!file || busy) return;
    const found = fileProblem(file);
    setProblem(found);
    if (found) return;
    upload.mutate(file, {
      onSuccess: (receipt) => router.push(`/receipts/${receipt.id}`),
      onError: (error) => setProblem(errorMessage(error)),
    });
  }

  function drop(event: DragEvent) {
    event.preventDefault();
    setIsOver(false);
    send(event.dataTransfer.files[0]);
  }

  return (
    <Panel>
      {problem && (
        <Alert tone="bad" role="alert" className="mb-4">
          {problem}
        </Alert>
      )}
      {busy ? (
        <div role="status" className="flex flex-col items-center gap-3 py-14 text-center">
          <LoaderCircle className="size-8 animate-spin text-brand" aria-hidden />
          <p className="font-semibold">Reading your receipt</p>
        </div>
      ) : (
        <label
          onDragOver={(event) => {
            event.preventDefault();
            setIsOver(true);
          }}
          onDragLeave={() => setIsOver(false)}
          onDrop={drop}
          className={cn(
            "flex cursor-pointer flex-col items-center gap-2 rounded-lg border-2 border-dashed border-line-strong px-4 py-12 text-center hover:border-brand hover:bg-brand-soft has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-marigold",
            isOver && "border-brand bg-brand-soft",
          )}
        >
          <FileUp className="size-8 text-brand" aria-hidden />
          <span className="font-semibold">Choose a receipt or drop it here</span>
          <span className="text-sm text-muted">JPG, PNG, WebP or PDF, up to 5 MB</span>
          <input
            type="file"
            accept={ACCEPTED.join(",")}
            className="sr-only"
            onChange={(event) => {
              send(event.target.files?.[0]);
              event.target.value = "";
            }}
          />
        </label>
      )}
      <p className="mt-4 text-sm text-muted">
        We read the text on our own server and share it with nobody. The file is deleted when you confirm or
        discard it, otherwise after 7 days. Cover card numbers before you take the picture.
      </p>
    </Panel>
  );
}
