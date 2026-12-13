import { defineConfig } from "@playwright/test";

// Starts the real stack: built frontend served by FastAPI on its own port with a throwaway DB.
const port = Number(process.env.SMOKE_PORT ?? 8765);

export default defineConfig({
  testDir: "e2e",
  retries: 0,
  use: { baseURL: `http://localhost:${port}`, trace: "off" },
  webServer: {
    command: `cd ../backend && rm -f /tmp/smoke-${port}.db && DB_PATH=/tmp/smoke-${port}.db STATIC_DIR=../frontend/dist uv run uvicorn app.main:app --port ${port}`,
    url: `http://localhost:${port}/api/health`,
    reuseExistingServer: false,
    timeout: 30_000,
  },
});
