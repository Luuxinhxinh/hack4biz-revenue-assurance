import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Hack4Biz Revenue Assurance — VPBank SME",
  description:
    "Deterministic reconciliation, Customer-Money-First triage, and PDPL-compliant governance console.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased">
        {children}
      </body>
    </html>
  );
}
