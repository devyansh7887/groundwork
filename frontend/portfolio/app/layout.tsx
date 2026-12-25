import type { Metadata } from "next";

export { default } from "../../src/app/layout";

const title = "Groundwork • GitHub issue explorer";
const description = "Browse public GitHub repositories, choose open issues and trace them to ranked source lines. Explore recorded repairs and compare benchmarks.";
const url = "https://thegroundwork.vercel.app/";
const image = {
  url: url + "groundwork.png",
  width: 1200,
  height: 630,
  alt: "Recorded xarray repair showing the one-line patch and independent test checks.",
};

export const metadata: Metadata = {
  title,
  description,
  alternates: { canonical: url },
  openGraph: { type: "website", siteName: "Groundwork", title, description, url, images: [image] },
  twitter: { card: "summary_large_image", title, description, images: [image] },
  icons: { icon: "data:image/svg+xml;base64," + process.env.PORTFOLIO_MARK },
};
