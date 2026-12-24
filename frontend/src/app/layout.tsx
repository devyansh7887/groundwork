import type { Metadata } from "next";
import "@fontsource-variable/geist";
import "@fontsource-variable/geist-mono";
import "./globals.css";
import "./benchmark.css";

export const metadata: Metadata = {
  title: "Groundwork • GitHub issue review",
  description: "Find source lines for a public GitHub issue and review patches against a pinned commit.",
  icons: { icon: "/mark.svg" },
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
