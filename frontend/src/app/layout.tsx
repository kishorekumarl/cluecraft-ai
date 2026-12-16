import type { Metadata } from "next";
import "katex/dist/katex.min.css";
import { AuthProvider } from "@/context/AuthContext";
import "./globals.css";

export const metadata: Metadata = {
  title: "ClueCraft AI — Adaptive AMC Math & ELA Portal",
  description:
    "Middle school adaptive assessment and Socratic AI tutoring portal for Grades 6–8.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
