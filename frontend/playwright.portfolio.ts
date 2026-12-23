import { defineConfig } from "@playwright/test";
import live from "./playwright.config";

const baseURL = "http://127.0.0.1:3193";
export default defineConfig({
  ...live,
  testDir: "portfolio-tests",
  use: { ...live.use, baseURL },
  webServer: {
    command: "python3 -m http.server 3193 --bind 127.0.0.1 --directory portfolio/out",
    url: baseURL,
    reuseExistingServer: false,
  },
});
