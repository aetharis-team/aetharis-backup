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
    chunkSizeWarningLimit: 5000,
    rollupOptions: {
      output: {
        manualChunks: {
          cesium: ["cesium"],
          aladin: ["aladin-lite"],
          "react-pdf": ["@react-pdf/renderer"],
          vendor: ["react", "react-dom", "react-router"],
          i18n: ["i18next", "react-i18next"],
        },
      },
    },
  },
  server: {
    port: 5173,
    allowedHosts: ["cosmic"],
    watch: {
      ignored: ["**/src/test/**"],
    },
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
        lines: 73.22,
        branches: 65.30,
        functions: 67.25,
        statements: 71.95,
        autoUpdate: true,
      },
    },
  },
});
