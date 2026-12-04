import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

// In dev, API calls go to the FastAPI app (make dev) on APP_PORT from the repo's .env;
// in production FastAPI serves this build itself.
const routes = ["/health", "/metrics", "/analyses", "/data-quality", "/docs", "/openapi.json"];

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, "..", "");
  const api = `http://localhost:${env.APP_PORT || "8000"}`;
  return {
    plugins: [react()],
    server: { proxy: Object.fromEntries(routes.map((r) => [r, api])) },
  };
});
