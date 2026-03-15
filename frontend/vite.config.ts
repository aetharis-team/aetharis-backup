import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { viteStaticCopy } from "vite-plugin-static-copy";
import path from "path";

const cesiumSource = "node_modules/cesium/Build/Cesium";

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    viteStaticCopy({
      targets: [
        { src: `${cesiumSource}/Workers/**/*`, dest: "cesium/Workers" },
        { src: `${cesiumSource}/Assets/**/*`, dest: "cesium/Assets" },
        { src: `${cesiumSource}/Widgets/**/*`, dest: "cesium/Widgets" },
        { src: `${cesiumSource}/ThirdParty/**/*`, dest: "cesium/ThirdParty" },
      ],
    }),
  ],
  define: {
    CESIUM_BASE_URL: JSON.stringify("/cesium"),
  },
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "src"),
    },
  },
  build: {
    sourcemap: true,
    rollupOptions: {
      output: {
        manualChunks: {
          cesium: ["cesium"],
          aladin: ["aladin-lite"],
          vendor: ["react", "react-dom", "react-router"],
          i18n: ["i18next", "react-i18next"],
        },
      },
    },
  },
  server: {
    port: 5173,
    allowedHosts: ["cosmic"],
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
  test: {
    globals: true,
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    css: true,
    coverage: {
      provider: "v8",
      reporter: ["text", "text-summary"],
      thresholds: {
        lines: 69.27,
        branches: 61.46,
        functions: 61.85,
        statements: 67.63,
        autoUpdate: true,
      },
    },
  },
});
