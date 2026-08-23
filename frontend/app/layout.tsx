import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "O.R.B.I.T. - Optimization-driven Research through Bayesian Iterative Trial design",
  description: "Research-grade platform for adaptive experimental design and Bayesian optimization.",
  icons: {
    icon: "/next.svg",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full flex flex-col font-sans text-slate-900 bg-white">{children}</body>
    </html>
  );
}
