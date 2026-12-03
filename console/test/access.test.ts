import { generateKeyPair, SignJWT } from "jose";
import { expect, it } from "vitest";

import { verifyAccessIdentity } from "../lib/auth/access";

it("admits signed Access users for this application and Workspace only", async () => {
  const { privateKey, publicKey } = await generateKeyPair("RS256");
  const policy = {
    issuer: "https://orchard.cloudflareaccess.com",
    audience: "orchard-console",
    domain: "orchard.example",
  };
  const keys = async () => publicKey;
  const token = (email: string, audience = policy.audience, type = "app") =>
    new SignJWT({ email, type }).setProtectedHeader({ alg: "RS256" })
      .setIssuer(policy.issuer).setAudience(audience).setSubject("reviewer")
      .setExpirationTime("5m").sign(privateKey);

  expect(await verifyAccessIdentity(await token("reviewer@orchard.example"), policy, keys))
    .toEqual({ sub: "access:reviewer", email: "reviewer@orchard.example" });
  expect(await verifyAccessIdentity(await token("reviewer@foreign.example"), policy, keys)).toBeNull();
  expect(await verifyAccessIdentity(await token("reviewer@orchard.example", "different-app"), policy, keys)).toBeNull();
  expect(await verifyAccessIdentity(await token("reviewer@orchard.example", policy.audience, "service"), policy, keys)).toBeNull();
});
