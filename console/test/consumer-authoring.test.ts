import { existsSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

const jar = vi.hoisted(() => ({ token: undefined as string | undefined }));
vi.mock("next/headers", () => ({ cookies: async () => ({ get: () => ({ value: jar.token }) }) }));

const point = "corpus:1234567890abcdef";
const reviewer = { sub: "reviewer-id", email: "reviewer@orchard.example" };
const log = "proposals.jsonl";
let dir: string;

beforeEach(() => {
  vi.resetModules();
  jar.token = undefined;
  dir = mkdtempSync(join(tmpdir(), "spec-consumer-authoring-"));
  for (const [name, value] of Object.entries({
    DATABASE_URL: "",
    SPEC_PROPOSAL_LOG: join(dir, log),
    SPEC_VERIFIED_CONSUMER_ID: "orchard",
    SPEC_VERIFIED_CONSUMER_READ_POINT: point,
    SPEC_VERIFIED_CONSUMER_AUTHORING: "enabled",
    SPEC_VERIFIED_CONSUMER_PROVENANCE: '{"unavailableFacets":["terms"]}',
    GOOGLE_CLIENT_ID: "orchard-console",
    GOOGLE_ALLOWED_DOMAIN: "orchard.example",
    SESSION_SECRET: "fixture-secret-used-only-with-disposable-logs",
  })) vi.stubEnv(name, value);
});

afterEach(() => {
  vi.unstubAllEnvs();
  rmSync(dir, { recursive: true, force: true });
});

async function sign(hd = "orchard.example") {
  const { checkClaims } = await import("../lib/auth/google");
  const result = checkClaims(
    { ...reviewer, hd, email_verified: true, nonce: "nonce" },
    { clientId: "orchard-console", clientSecret: "", redirectUri: "", allowedDomain: "orchard.example" },
    "nonce",
  );
  if (result.ok) {
    const { sealSession } = await import("../lib/auth/session");
    jar.token = await sealSession(result.session);
  }
  return result.ok;
}

const op = { op: "amendNS", subject: "ORCH-001", text: "Record the temperature every shift." };
const revise = (parent = point) => ({ parent, ops: [op] });
const request = (body: unknown) =>
  new Request("http://localhost/api/proposal", { method: "POST", body: JSON.stringify(body) });

it("refuses read-only writes with a valid session and configured storage", async () => {
  vi.stubEnv("SPEC_VERIFIED_CONSUMER_AUTHORING", "read-only");
  expect(await sign()).toBe(true);
  const { POST } = await import("../app/api/proposal/route");
  expect((await POST(request(revise()))).status).toBe(503);
  const flat = await import("../app/api/proposal/op/route");
  expect((await flat.POST(request({ parent: point, ...op }))).status).toBe(503);
  expect(existsSync(join(dir, log))).toBe(false);
});

it("refuses a wrong Workspace before storage, even with a matching email suffix", async () => {
  expect(await sign("elsewhere.example")).toBe(false);
  const { POST } = await import("../app/api/proposal/route");
  expect((await POST(request(revise()))).status).toBe(401);
  expect(existsSync(join(dir, log))).toBe(false);
});

it("binds the session to its deployment and current Workspace policy", async () => {
  expect(await sign()).toBe(true);
  const { openSession } = await import("../lib/auth/session");
  expect(await openSession(jar.token)).toMatchObject(reviewer);
  vi.stubEnv("GOOGLE_ALLOWED_DOMAIN", "elsewhere.example");
  expect(await openSession(jar.token)).toBeNull();
  vi.stubEnv("GOOGLE_ALLOWED_DOMAIN", "orchard.example");
  vi.stubEnv("SPEC_VERIFIED_CONSUMER_ID", "second-consumer");
  vi.resetModules();
  expect(await (await import("../lib/auth/session")).openSession(jar.token)).toBeNull();
});

it("refuses stale, foreign, and unsupported proposals before appending", async () => {
  expect(await sign()).toBe(true);
  const { POST } = await import("../app/api/proposal/route");
  expect((await POST(request(revise("corpus:0000000000000000")))).status).toBe(409);
  expect((await POST(request({
    parent: point,
    ops: [{ op: "assertNS", subject: "ORCH-002", text: "A rule", discipline: "packing", rung: "R0", project: "foreign" }],
  }))).status).toBe(403);
  expect((await POST(request({
    parent: point, ops: [{ op: "bindTerm", term: "shift", definition: "Eight hours" }],
  }))).status).toBe(422);
  expect(existsSync(join(dir, log))).toBe(false);
});

it("appends under the verified reviewer and reads the same records from isolated storage", async () => {
  expect(await sign()).toBe(true);
  const { POST } = await import("../app/api/proposal/route");
  const { proposalRecords } = await import("../lib/store");
  const source = new URL("../../smoke/consumer/consumer_console/corpus.ttl", import.meta.url);
  const before = readFileSync(source, "utf8");

  const response = await POST(request(revise()));
  expect(response.status).toBe(202);
  const { address } = await response.json();
  const [first] = await proposalRecords();
  expect(first).toMatchObject({ address, parent: point, author: "google:reviewer-id" });

  const prefix = readFileSync(join(dir, log), "utf8");
  const second = { ...op, text: "Record the temperature every day." };
  expect((await POST(request({ parent: point, ops: [second] }))).status).toBe(202);
  expect(readFileSync(join(dir, log), "utf8").startsWith(prefix)).toBe(true);
  expect(await proposalRecords()).toHaveLength(2);
  expect(readFileSync(source, "utf8")).toBe(before);

  vi.stubEnv("SPEC_PROPOSAL_LOG", join(dir, "other-consumer.jsonl"));
  expect(await proposalRecords()).toEqual([]);
});
