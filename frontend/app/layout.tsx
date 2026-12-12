import type { Metadata } from "next";

import { AuthProvider } from "@/context/auth-context";

import "./globals.css";

export const metadata: Metadata = {
  title: "MediAssist AI | Ophthalmology & Eye Care Collaboration Platform",
  description:
    "AI-powered ophthalmology and eye-care collaboration platform for eye medical records, fundus imaging, OCT scans, prescriptions, and clinician support.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-white text-slate-900">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
