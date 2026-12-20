import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const here = path => fileURLToPath(new URL(path, import.meta.url));
function workspaceNotices() {
  return {
    name: "workspace-third-party-notices",
    generateBundle() {
      const notices = ["react", "react-dom", "scheduler", "vite"].map(name => {
        const base = "./node_modules/" + name + "/";
        const pkg = JSON.parse(readFileSync(here(base + "package.json"), "utf8"));
        const license = readFileSync(here(base + (name === "vite" ? "LICENSE.md" : "LICENSE")), "utf8");
        return name + " " + pkg.version + "\n\n" + license;
      });
      const generatorLicense = readFileSync(here("../../third_party/12-lead-generator/LICENSE"), "utf8");
      notices.push("12-Lead Generator 0db754d5a30e826d7662d1ba76961e088a315a91\n\n" + generatorLicense);
      this.emitFile({ type: "asset", fileName: "workspace-third-party-notices.txt", source: notices.join("\n\n---\n\n") });
    },
  };
}
export default defineConfig({
  base: "./",
  plugins: [react(), workspaceNotices()],
  server: { fs: { allow: [here("../../")] } },
  build: {
    rollupOptions: { input: {
      vanilla: here("index.html"), react: here("react.html"),
      sandbox: here("sandbox.html"), reactSandbox: here("react-sandbox.html"),
      workspace: here("workspace.html"),
    } },
  },
});
