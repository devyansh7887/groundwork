import type { Metadata } from "next";

export { default } from "../../src/app/layout";

export const metadata: Metadata = {
  title: "Groundwork • Recorded issue review",
  description: "Inspect an AI-generated patch, the code it changes and its test evidence. Compare retrieval on real GitHub issues.",
  icons: { icon: "data:image/svg+xml;base64," + process.env.PORTFOLIO_MARK },
};
