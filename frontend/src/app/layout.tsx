import "@fontsource-variable/instrument-sans";
import "./globals.css";
import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import { Providers } from "./providers";

export const metadata: Metadata = {
  title: { default: "CardMetric: make every credit-card purchase count", template: "%s | CardMetric" },
  description:
    "Compare the credit cards you already hold for one purchase, see why a card wins, and check that the rewards arrive.",
  icons: { icon: "/icon.svg" },
};

export const viewport: Viewport = { themeColor: "#0c2b2e" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en-IN">
      <body>
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-lg focus:bg-surface focus:px-4 focus:py-3 focus:font-semibold"
        >
          Skip to content
        </a>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
