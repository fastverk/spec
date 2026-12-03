import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { PHASE_PRODUCTION_SERVER } from "next/constants.js";

import { consumerBuild } from "./lib/consumer-build.mjs";

export default function config(phase) {
  // A built deployment already contains its verified corpus and policy.
  const consumer = phase === PHASE_PRODUCTION_SERVER ? null : consumerBuild(process.env);

  /** @type {import('next').NextConfig} */
  return {
    env: {
      SPEC_VERIFIED_CONSUMER_ID: consumer?.provenance.consumerId ?? "",
      SPEC_VERIFIED_CONSUMER_READ_POINT: consumer?.provenance.readPoint ?? "",
      SPEC_VERIFIED_CONSUMER_PROVENANCE: consumer ? JSON.stringify(consumer.provenance) : "",
      SPEC_VERIFIED_CONSUMER_AUTHORING: consumer?.authoring ? "enabled" : "read-only",
    },
    // The read model lives above this directory until the console is extracted
    // into its own repo. Tracing from the repo root so the imported payloads are
    // bundled rather than resolved at runtime.
    outputFileTracingRoot: new URL("..", import.meta.url).pathname,

    // A self-contained server bundle, for the container image. Harmless on
    // Vercel, which ignores it and does its own tracing.
    output: "standalone",

    // Keep this alias out of tsconfig paths. Next's paths resolver runs before
    // webpack aliases, so a paths entry would shadow the reviewed input.
    webpack: (config) => {
      const dir = consumer?.directory;
      config.resolve.alias["@readmodel"] = dir
        ? resolve(dir)
        : fileURLToPath(new URL("../services/spec/readmodel", import.meta.url));
      return config;
    },
  };
}
