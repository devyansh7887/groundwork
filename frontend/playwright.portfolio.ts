import { defineConfig } from "@playwright/test";
import live from "./playwright.config";

const baseURL = "http://127.0.0.1:3192";
export default defineConfig({
  ...live,
  testDir: "portfolio-tests",
  use: { ...live.use, baseURL },
  webServer: {
    command: "npm run preview:portfolio",
    url: baseURL,
    reuseExistingServer: false,
  },
});
