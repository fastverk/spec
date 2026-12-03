import { createHash } from "node:crypto";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { consumerBuild } from "../lib/consumer-build.mjs";
import { PAYLOAD_FIELDS } from "../lib/readmodel";

const sha = (value: string) => createHash("sha256").update(value).digest("hex");
const point = "corpus:1234567890abcdef";
let dir: string;
let env: Record<string, string>;
let digests: Record<string, string>;

function payload(route: keyof typeof PAYLOAD_FIELDS, rows: unknown[], version = point) {
  const body = JSON.stringify({ [PAYLOAD_FIELDS[route]]: rows, corpus_version: version });
  writeFileSync(join(dir, `${route}.json`), body);
  digests[route] = sha(body);
}

function review(consumerId = "orchard") {
  const body = JSON.stringify({
    consumerId,
    sourceRevision: "1".repeat(40),
    adapterRevision: "2".repeat(40),
    queryRevision: "3".repeat(64),
    queriedInputSha256: "4".repeat(64),
    readPoint: point,
    unavailableFacets: ["terms"],
    payloadSha256: digests,
  });
  writeFileSync(join(dir, "provenance.json"), body);
  env.SPEC_PROVENANCE_SHA256 = sha(body);
}

const requirement = { project: "orchard", requirement_id: "ORCH-001" };

beforeEach(() => {
  dir = mkdtempSync(join(tmpdir(), "spec-consumer-build-"));
  env = { SPEC_CONSOLE_MODE: "consumer", SPEC_CONSUMER_ID: "orchard", SPEC_READMODEL_DIR: dir };
  digests = {};
  for (const route of Object.keys(PAYLOAD_FIELDS) as (keyof typeof PAYLOAD_FIELDS)[]) {
    payload(route, route === "requirements" ? [requirement] : []);
  }
  review();
});

afterEach(() => rmSync(dir, { recursive: true, force: true }));

describe("reviewed consumer builds", () => {
  it("loads the reviewed consumer and defaults to read-only", () => {
    expect(consumerBuild(env)).toMatchObject({
      authoring: false, provenance: { consumerId: "orchard", readPoint: point, unavailableFacets: ["terms"] },
    });
    expect(consumerBuild({})).toBeNull();
  });

  it("requires an explicit mode and payload directory", () => {
    expect(() => consumerBuild({ ...env, SPEC_CONSOLE_MODE: "" })).toThrow("SPEC_CONSOLE_MODE");
    expect(() => consumerBuild({ ...env, SPEC_READMODEL_DIR: "" })).toThrow("SPEC_READMODEL_DIR");
  });

  it("refuses a missing payload", () => {
    rmSync(join(dir, "claims.json"));
    expect(() => consumerBuild(env)).toThrow("cannot read claims.json");
  });

  it("refuses stale provenance and changed payload bytes", () => {
    expect(() => consumerBuild({ ...env, SPEC_PROVENANCE_SHA256: "0".repeat(64) }))
      .toThrow("provenance.json does not match");
    payload("requirements", [{ ...requirement, predicate: "New prose" }]);
    expect(() => consumerBuild(env)).toThrow("requirements.json does not match");
  });

  it("refuses a foreign manifest or foreign rows", () => {
    review("elsewhere");
    expect(() => consumerBuild(env)).toThrow("consumerId differs");
    payload("requirements", [{ ...requirement, project: "elsewhere" }]);
    review();
    expect(() => consumerBuild(env)).toThrow("foreign rows");
  });

  it("refuses a mixed read point, duplicate requirement ID, or unavailable facet with rows", () => {
    payload("witness", [], "corpus:0000000000000000");
    review();
    expect(() => consumerBuild(env)).toThrow("witness.json read point differs");
    payload("witness", []);
    payload("requirements", [requirement, requirement]);
    review();
    expect(() => consumerBuild(env)).toThrow("duplicate requirement identifiers");
    payload("requirements", [requirement]);
    payload("terms", [{ project: "orchard" }]);
    review();
    expect(() => consumerBuild(env)).toThrow("unavailable facet terms contains rows");
  });
});
