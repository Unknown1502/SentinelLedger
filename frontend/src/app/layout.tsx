import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = { title: "SentinelLedger", description: "Alert triage with a verifiable record" };

// Each response needs its own CSP nonce, so pages cannot be prerendered.
export const dynamic = "force-dynamic";

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
