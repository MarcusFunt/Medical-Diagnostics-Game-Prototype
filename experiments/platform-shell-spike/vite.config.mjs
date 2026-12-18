import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";

const here = path => fileURLToPath(new URL(path, import.meta.url));
export default defineConfig({
  base: "./",
  plugins: [react()],
  server: { fs: { allow: [here("../../")] } },
  build: {
    rollupOptions: { input: {
      vanilla: here("index.html"), react: here("react.html"),
      sandbox: here("sandbox.html"), reactSandbox: here("react-sandbox.html"),
    } },
  },
});
