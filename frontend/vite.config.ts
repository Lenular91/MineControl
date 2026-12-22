import { fileURLToPath, URL } from "node:url";

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// The backend only accepts browser requests from its own port and from this
// dev server (MINECONTROL_DEV_FRONTEND_PORT, 5173): keep both in sync.
const backendPort = process.env.MINECONTROL_PORT ?? "8000";
const devPort = Number(process.env.MINECONTROL_DEV_FRONTEND_PORT ?? "5173");

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    rolldownOptions: {
      output: {
        codeSplitting: {
          // Cache the React runtime independently of changes to the dashboard.
          groups: [{ name: "react", test: /[\\/]node_modules[\\/](react|react-dom|scheduler)[\\/]/ }],
        },
      },
    },
  },
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  server: {
    host: "127.0.0.1",
    port: devPort,
    strictPort: true, // another port would not be in the backend Origin allowlist
    proxy: {
      "/api": { target: `http://127.0.0.1:${backendPort}` },
      "/ws": { target: `ws://127.0.0.1:${backendPort}`, ws: true },
    },
  },
  preview: { host: "127.0.0.1", port: devPort, strictPort: true },
  // Unit tests of the pure logic, in Node: what needs a page stays in e2e/ (Playwright).
  test: { include: ["src/**/*.test.ts"], environment: "node", unstubGlobals: true },
});
