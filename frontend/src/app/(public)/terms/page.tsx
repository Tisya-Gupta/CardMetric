import type { Metadata } from "next";
import { Prose } from "@/components/layout/prose";

export const metadata: Metadata = { title: "Terms" };

export default function Terms() {
  return (
    <Prose title="Terms of use" intro="Version 2026-12-30.">
      <h2>What CardMetric does</h2>
      <p>
        CardMetric estimates the cost and rewards of paying with cards you say you hold. It does not make
        payments, issue cards or act for any bank.
      </p>
      <h2>Estimates, not promises</h2>
      <p>
        Results depend on published terms, the details you enter and stated assumptions. Your card issuer
        decides what is credited. Check important terms with the official source linked beside each rule.
      </p>
      <h2>Demo data</h2>
      <p>Cards, shops and offers marked Demo are fictional and don&apos;t represent any real product.</p>
      <h2>Your account</h2>
      <p>You must be 18 or older. Keep your password private and record only your own purchases.</p>
      <h2>Independence</h2>
      <p>
        Bank and card names identify the products they refer to. CardMetric isn&apos;t affiliated with those
        banks and receives no commission for its suggestions.
      </p>
      <p className="text-sm text-muted">These terms need legal review before a public launch.</p>
    </Prose>
  );
}
