import { defineConfig } from "@playwright/test";

const baseURL = "http://127.0.0.1:3191";

export default defineConfig({
  testDir: "e2e",
  use: {
    baseURL, browserName: "chromium",
    channel: process.platform === "darwin" ? "chrome" : undefined,
    reducedMotion: "reduce",
  },
  projects: [
    { name: "desktop", use: { viewport: { width: 1440, height: 960 } } },
    { name: "mobile", use: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } },
  ],
  workers: 1,
  webServer: {
    command: "node_modules/.bin/next start -H 127.0.0.1 -p 3191",
    url: baseURL,
    reuseExistingServer: false,
  },
});
