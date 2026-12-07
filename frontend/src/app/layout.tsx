import type { Metadata } from "next";
import { GeistSans } from "geist/font/sans";
import { PolicyShell } from "@/components/policy-shell";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Policy Desk | Student policy assistant", template: "%s | Policy Desk" },
  description: "A student project exploring voice and text interfaces for Imperial College London academic policies.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en-GB" className={GeistSans.variable}>
      <body>
        <a className="skip-link" href="#main-content">Skip to content</a>
        <PolicyShell>{children}</PolicyShell>
      </body>
    </html>
  );
}
