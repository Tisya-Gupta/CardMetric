import type { Metadata } from "next";
import { Prose } from "@/components/layout/prose";

export const metadata: Metadata = { title: "Privacy" };

export default function Privacy() {
  return (
    <Prose
      title="Privacy notice"
      intro="Version 2026-12-30. Written to describe exactly what this software stores."
    >
      <h2>What we store</h2>
      <ul>
        <li>Your name, email address and a one-way hash of your password.</li>
        <li>Which card types you say you hold, with an optional nickname and statement day.</li>
        <li>Purchases you compare or record, and rewards you enter.</li>
        <li>Facts and monthly spending you choose to declare, and your consent choices.</li>
      </ul>
      <h2>What we never ask for</h2>
      <p>
        Card numbers, expiry dates, CVV, OTP, PIN, bank logins, or access to your email or SMS. Text fields
        reject anything that looks like a card number.
      </p>
      <h2>Receipts</h2>
      <p>
        Reading a receipt is optional and happens on our own server. The file is deleted when you confirm or
        discard the purchase. Files you leave unconfirmed are deleted after seven days.
      </p>
      <h2>Shopping links</h2>
      <p>
        We read only the text of a link you paste, to recognise the shop. We don&apos;t open it, and we
        don&apos;t store it.
      </p>
      <h2>Automated text</h2>
      <p>
        Calculations never use a language model. If an operator enables one to reword explanations, it is used
        only if you switch it on in Settings, and it receives the calculation without your name, email or
        notes.
      </p>
      <h2>Your choices</h2>
      <p>
        In Settings you can download your data, change optional consents and delete your account. Deletion
        removes your records at once. An entry without personal details remains in the security log.
      </p>
      <h2>Cookies</h2>
      <p>One cookie keeps you logged in. There are no advertising or tracking cookies.</p>
      <p className="text-sm text-muted">
        Before offering CardMetric to the public, the operator must add its legal name and grievance contact
        here and have this notice reviewed under Indian data-protection law.
      </p>
    </Prose>
  );
}
