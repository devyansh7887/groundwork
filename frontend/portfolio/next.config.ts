import type { NextConfig } from "next";
import { readFileSync } from "node:fs";
import path from "node:path";

const config: NextConfig = {
  output: "export",
  // Chromium otherwise re-requests the favicon on every hash transition.
  env: { PORTFOLIO_MARK: readFileSync(path.resolve(__dirname, "../public/mark.svg"), "base64") },
  poweredByHeader: false,
  turbopack: { root: path.resolve(__dirname, "..") },
};
export default config;
