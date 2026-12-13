import { defineConfig } from "@playwright/test";

// Starts the real stack: built frontend served by FastAPI on its own port, with a throwaway DB that
// `make refresh` fills from made-up source files.
const port = Number(process.env.SMOKE_PORT ?? 8765);
const db = `/tmp/smoke-${port}.db`;
const source = `/tmp/smoke-${port}-source`;

export default defineConfig({
  testDir: "e2e",
  retries: 0,
  use: { baseURL: `http://localhost:${port}`, trace: "off" },
  webServer: {
    command: [
      "cd ../backend",
      `rm -rf ${db} ${source}`,
      `export DB_PATH=${db} SOURCE_URL=file://${source}`,
      `uv run --group refresh python -m tests.fixtures.made_up_source ${source}`,
      "uv run --group refresh python -m app.refresh",
      `STATIC_DIR=../frontend/dist uv run uvicorn app.main:app --port ${port}`,
    ].join(" && "),
    url: `http://localhost:${port}/api/health`,
    reuseExistingServer: false,
    timeout: 30_000,
  },
});
