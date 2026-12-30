import type { Metadata } from "next";
import { EmailForm } from "@/features/account/email-form";

export const metadata: Metadata = { title: "Reset your password" };

export default function ForgotPassword() {
  return (
    <EmailForm
      title="Reset your password"
      intro="Enter your email and we'll send a link that works for one hour."
      path="/auth/forgot-password"
      submitLabel="Send reset link"
    />
  );
}
