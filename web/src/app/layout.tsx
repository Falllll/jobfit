import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import Link from "next/link";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "JobFit",
  description: "Honest CV to job description fit reports on a local LLM",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">
        <nav aria-label="Main" className="border-b border-rule-soft">
          <div className="mx-auto flex h-12 w-full max-w-5xl items-center justify-between px-6">
            <span className="flex items-center gap-6">
              <Link href="/" className="text-sm font-semibold tracking-tight text-ink">
                JobFit
              </Link>
              <Link href="/history" className="text-sm text-pencil transition-colors hover:text-ink">
                History
              </Link>
              <Link href="/demo" className="text-sm text-pencil transition-colors hover:text-ink">
                Demo
              </Link>
            </span>
            <span className="font-mono text-[11px] text-pencil">local model · no data leaves this machine</span>
          </div>
        </nav>
        {children}
      </body>
    </html>
  );
}
