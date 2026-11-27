import type { Metadata } from "next";
import { GeistSans } from "geist/font/sans";
import { ShellHeader } from "@/components/shell-header";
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
        <ShellHeader />
        {children}
        <footer className="footer">
          <div className="shell footer-inner">
            <span>Voice-AI-Imperial <span className="footer-divider">/</span> Student project</span>
            <span>Imperial College London</span>
          </div>
        </footer>
      </body>
    </html>
  );
}
