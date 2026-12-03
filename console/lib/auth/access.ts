import { createRemoteJWKSet, jwtVerify, type JWTVerifyGetKey } from "jose";

export const usesAccess = () => Boolean(process.env.SPEC_DEPLOYMENT_STAGE);

function config() {
  const team = process.env.SPEC_ACCESS_TEAM?.trim().toLowerCase();
  const audience = process.env.SPEC_ACCESS_AUD?.trim();
  const domain = process.env.SPEC_ACCESS_EMAIL_DOMAIN?.trim().toLowerCase();
  if (!team || !/^[a-z0-9][a-z0-9-]*$/.test(team) || !audience || !domain) return null;
  return { issuer: `https://${team}.cloudflareaccess.com`, audience, domain };
}

export const accessConfigured = () => config() !== null;
let cached: { issuer: string; keys: JWTVerifyGetKey } | undefined;

export async function accessIdentity(token: string | null) {
  const policy = config();
  if (!policy || !token) return null;
  if (cached?.issuer !== policy.issuer) {
    cached = {
      issuer: policy.issuer,
      keys: createRemoteJWKSet(new URL("/cdn-cgi/access/certs", policy.issuer)),
    };
  }
  return verifyAccessIdentity(token, policy, cached.keys);
}

export async function verifyAccessIdentity(
  token: string,
  { issuer, audience, domain }: { issuer: string; audience: string; domain: string },
  keys: JWTVerifyGetKey,
) {
  try {
    const { payload } = await jwtVerify(token, keys, {
      algorithms: ["RS256"],
      issuer,
      audience,
      requiredClaims: ["exp", "sub", "email"],
    });
    const email = typeof payload.email === "string" ? payload.email.toLowerCase() : "";
    if (payload.type !== "app" || !payload.sub || !email.endsWith(`@${domain}`)) return null;
    return { sub: `access:${payload.sub}`, email };
  } catch {
    return null;
  }
}
