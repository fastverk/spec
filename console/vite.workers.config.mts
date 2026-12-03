import { fileURLToPath } from "node:url";
import { resolve } from "node:path";
import { cloudflare } from "@cloudflare/vite-plugin";
import { defineConfig } from "vite";
import vinext from "vinext";

import { consumerBuild } from "./lib/consumer-build.mjs";

const consumer = consumerBuild(process.env);
const configPath = process.env.SPEC_WRANGLER_CONFIG?.trim();
if (!configPath && consumer?.provenance.consumerId !== "orchard") {
  throw new Error("The default Workers target requires the reviewed Orchard staging corpus.");
}
const corpusDirectory = consumer
  ? resolve(consumer.directory)
  : fileURLToPath(new URL("../services/spec/readmodel", import.meta.url));

export default defineConfig({
  resolve: {
    alias: {
      "@readmodel": corpusDirectory,
      "./d1-binding": fileURLToPath(new URL("./lib/d1-binding.workers.ts", import.meta.url)),
    },
  },
  plugins: [
    // Render protected HTML and RSC through middleware on every request.
    vinext({
      nextConfig: {
        env: {
          SPEC_VERIFIED_CONSUMER_ID: consumer?.provenance.consumerId ?? "",
          SPEC_VERIFIED_CONSUMER_READ_POINT: consumer?.provenance.readPoint ?? "",
          SPEC_VERIFIED_CONSUMER_PROVENANCE: consumer ? JSON.stringify(consumer.provenance) : "",
          SPEC_VERIFIED_CONSUMER_AUTHORING: consumer?.authoring ? "enabled" : "read-only",
          SPEC_BUILD_COMMIT: process.env.SPEC_BUILD_COMMIT ?? "",
        },
      },
    }),
    cloudflare({
      configPath,
      viteEnvironment: { name: "rsc", childEnvironments: ["ssr"] },
    }),
  ],
});
