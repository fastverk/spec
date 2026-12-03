import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const [origin, fixtureDirectory] = process.argv.slice(2);
assert.ok(origin && fixtureDirectory, "Usage: node tools/verify-workers.mjs ORIGIN READMODEL_DIR");
const manifest = readFileSync(join(fixtureDirectory, "provenance.json"));
const provenance = JSON.parse(manifest);
const digest = createHash("sha256").update(manifest).digest("hex");

const read = (path, options) =>
  fetch(new URL(path, origin), { redirect: "manual", ...options });

const response = await read("/api/health");
assert.equal(response.status, 200);
const health = await response.json();
assert.equal(health.consumer_provenance.consumerId, provenance.consumerId);
assert.equal(health.consumer_provenance.manifestSha256, digest);
assert.equal(health.corpus_version, provenance.readPoint);
assert.equal(health.rows.requirements, 1);
assert.equal(health.rows.conflicts, 0);
assert.equal(health.rows.terms, null);
assert.equal(health.write_enabled, false);
assert.equal(health.log_backend, "d1");
assert.equal(health.log_error, "");

for (const [query, headers] of [["", {}], ["?_rsc", { RSC: "1" }]]) {
  const result = await read(`/requirements/ORCH-001${query}`, { headers });
  assert.ok([302, 303, 307, 308].includes(result.status), "Protected corpus should require sign-in");
  assert.equal(new URL(result.headers.get("location"), origin).pathname, "/signin");
}
const signIn = await read("/signin");
assert.equal(signIn.status, 200);
const html = await signIn.text();
const chunks = [...html.matchAll(/<script[^>]+src="(\/_next\/static\/[^"]+\.js)"/g)].map((match) => match[1]);
assert.ok(chunks.length, "Sign-in must reference a browser bundle");
for (const chunk of chunks) {
  const asset = await read(chunk);
  assert.equal(asset.status, 200, `Missing client asset ${chunk}`);
  assert.match(asset.headers.get("content-type") || "", /javascript/);
}
assert.equal((await read("/api/overlay")).status, 503);
assert.equal((await read("/api/proposal", { method: "POST" })).status, 401);
console.log("Orchard Worker serves the reviewed read point and refuses unauthenticated corpus and proposal requests.");
