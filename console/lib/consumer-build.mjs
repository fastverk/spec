import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const sha256 = (bytes) => createHash("sha256").update(bytes).digest("hex");
const digestPattern = /^[0-9a-f]{64}$/;
const revisionPattern = /^(?:[0-9a-f]{40}|[0-9a-f]{64})$/;

const payloadFields = {
  claims: "claims",
  conflicts: "conflicts",
  disciplines: "disciplines",
  envelopes: "envelopes",
  frontier: "stalls",
  requirements: "requirements",
  terms: "terms",
  witness: "parties",
};

function read(dir, file) {
  try {
    return readFileSync(join(dir, file));
  } catch {
    throw new Error(`consumer Console: cannot read ${file} in SPEC_READMODEL_DIR`);
  }
}

function decode(bytes, file) {
  try {
    const value = JSON.parse(bytes.toString("utf8"));
    if (value && typeof value === "object" && !Array.isArray(value)) return value;
  } catch {
    // Report the artifact without including corpus data in build logs.
  }
  throw new Error(`consumer Console: invalid object in ${file}`);
}

export function consumerBuild(env) {
  const mode = env.SPEC_CONSOLE_MODE?.trim() ?? "";
  const directory = env.SPEC_READMODEL_DIR?.trim();
  const consumer = env.SPEC_CONSUMER_ID?.trim();
  const pin = env.SPEC_PROVENANCE_SHA256?.trim();
  const authoring = env.SPEC_CONSUMER_AUTHORING?.trim() ?? "";

  if (mode === "" || mode === "flagship") {
    if (directory || consumer || pin || authoring) {
      throw new Error("consumer Console: consumer inputs require SPEC_CONSOLE_MODE=consumer");
    }
    return null;
  }
  if (mode !== "consumer") throw new Error("consumer Console: invalid SPEC_CONSOLE_MODE");
  if (!directory) throw new Error("consumer Console: SPEC_READMODEL_DIR is required");
  if (!consumer || !/^[a-z0-9][a-z0-9-]*$/.test(consumer)) {
    throw new Error("consumer Console: SPEC_CONSUMER_ID must be a lowercase slug");
  }
  if (!pin || !digestPattern.test(pin)) {
    throw new Error("consumer Console: SPEC_PROVENANCE_SHA256 must pin the reviewed provenance");
  }
  if (authoring !== "" && authoring !== "read-only" && authoring !== "enabled") {
    throw new Error("consumer Console: SPEC_CONSUMER_AUTHORING must be read-only or enabled");
  }

  const manifest = read(directory, "provenance.json");
  if (sha256(manifest) !== pin) {
    throw new Error("consumer Console: provenance.json does not match SPEC_PROVENANCE_SHA256");
  }
  const provenance = decode(manifest, "provenance.json");
  if (provenance.consumerId !== consumer) {
    throw new Error("consumer Console: provenance consumerId differs from SPEC_CONSUMER_ID");
  }
  for (const [key, pattern] of Object.entries({
    sourceRevision: revisionPattern,
    adapterRevision: revisionPattern,
    queriedInputSha256: digestPattern,
    queryRevision: digestPattern,
    readPoint: /^corpus:[0-9a-f]{16}$/,
  })) {
    if (typeof provenance[key] !== "string" || !pattern.test(provenance[key])) {
      throw new Error(`consumer Console: missing or invalid provenance ${key}`);
    }
  }
  const { payloadSha256, unavailableFacets = [] } = provenance;
  if (!Array.isArray(unavailableFacets) || new Set(unavailableFacets).size !== unavailableFacets.length ||
      unavailableFacets.some((facet) => facet === "requirements" || !Object.hasOwn(payloadFields, facet))) {
    throw new Error("consumer Console: invalid unavailableFacets");
  }
  if (!payloadSha256 || Object.keys(payloadSha256).length !== Object.keys(payloadFields).length) {
    throw new Error("consumer Console: provenance must cover all eight payloads");
  }

  for (const [route, field] of Object.entries(payloadFields)) {
    const file = `${route}.json`;
    const bytes = read(directory, file);
    if (sha256(bytes) !== payloadSha256[route]) {
      throw new Error(`consumer Console: ${file} does not match its reviewed digest`);
    }
    const payload = decode(bytes, file);
    if (payload.corpus_version !== provenance.readPoint) {
      throw new Error(`consumer Console: ${file} read point differs from reviewed provenance`);
    }
    const rows = payload[field];
    if (!Array.isArray(rows) || rows.some((row) => row?.project !== consumer)) {
      throw new Error(`consumer Console: invalid or foreign rows in ${file}`);
    }
    if (unavailableFacets.includes(route) && rows.length) {
      throw new Error(`consumer Console: unavailable facet ${route} contains rows`);
    }
    if (route === "requirements") {
      const ids = rows.map((row) => row.requirement_id);
      if (!ids.length || ids.some((id) => typeof id !== "string" || !id.trim()) ||
          new Set(ids).size !== ids.length) {
        throw new Error("consumer Console: missing or duplicate requirement identifiers");
      }
    }
  }
  const { sourceRevision, queriedInputSha256, adapterRevision, queryRevision, readPoint } = provenance;
  return {
    directory,
    authoring: authoring === "enabled",
    provenance: { consumerId: consumer, sourceRevision, queriedInputSha256, adapterRevision, queryRevision,
      readPoint, unavailableFacets, manifestSha256: pin },
  };
}
