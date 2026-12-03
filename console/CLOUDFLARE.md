# Console on Cloudflare Workers

The Workers build uses vinext, Cloudflare Access, and D1. The Next.js build continues to support the existing Vercel deployment. Bazel and ARQ run before the Worker build. The verified payloads are server modules, and protected HTML and RSC responses render through middleware on every request.

## Orchard staging

Build the [synthetic Orchard fixture](../smoke/consumer/consumer_console/README.md), review the provenance, and run these commands from `console/`.

```sh
export SPEC_CONSOLE_MODE=consumer
export SPEC_CONSUMER_ID=orchard
export SPEC_READMODEL_DIR=/absolute/path/to/readmodel
export SPEC_PROVENANCE_SHA256='reviewed-manifest-sha256'
export SPEC_BUILD_COMMIT="$(git rev-parse HEAD)"
pnpm build:workers
pnpm exec wrangler d1 migrations apply SPEC_LOG --remote
pnpm exec wrangler deploy --config dist/server/wrangler.json
node tools/verify-workers.mjs "https://orchard-hostname" "$SPEC_READMODEL_DIR"
```

The checked-in Wrangler configuration names only the Orchard staging Worker and D1 database. The probe checks the default fail-closed setup before Access is configured.

Create a Cloudflare Access application for the staging hostname and attach the approved Allow policy (currently `Admins` for this rollout). Set the Worker variables `SPEC_ACCESS_TEAM` (the team name without the `.cloudflareaccess.com` suffix), `SPEC_ACCESS_AUD` (the staging application audience), and `SPEC_ACCESS_EMAIL_DOMAIN` (the email domain required by the approved policy). The Worker independently verifies the signed Access application token. Human author IDs carry the `access:` prefix. Update any `SPEC_KERNEL_SUBS` allowlist to use the newly verified IDs before cutover.

Check a Workspace reviewer can read the corpus and receives HTTP 503 on a read-only proposal. Then rebuild with `SPEC_CONSUMER_AUTHORING=enabled` and verify wrong-Workspace denial, HTTP 409 on stale proposals, HTTP 202 on a current proposal, and overlay readback from D1. Confirm the protected hostname covers HTML and RSC and that direct origin requests fail closed. Keep preview URLs off for production.

## Production cutover and Neon retirement

Use a separate production Worker, Access application, and D1 database for `spec.marsh.build`. Set `SPEC_WRANGLER_CONFIG` to the production configuration path when building. Preserve the existing Neon log history, including sequence numbers, timestamps, and exact stored JSON lines.

1. Stop production writers, including automation. Deploy the Vercel rollback build with `SPEC_CONSOLE_READ_ONLY=1` and confirm its health reports writes disabled. Use a read-only Neon connection to export a consistent snapshot with `node db/export-neon-for-d1.mjs`. Redirect stdout to a private SQL file.
2. Apply the D1 schema to an empty production database and import the SQL snapshot. Compare ordered sequence numbers, timestamps, and exact line bytes for both tables against the Neon snapshot before enabling writes. Set the promotion environment variables `CLOUDFLARE_ACCOUNT_ID` and `SPEC_D1_DATABASE_ID` and the `SPEC_D1_EXPORT_TOKEN` secret with D1 read access. Update any other backup jobs that still read Neon.
3. Move traffic to the production Worker and verify the build commit, corpus read point, authenticated overlay, and writer against D1. If a rollback becomes necessary after D1 accepts writes, reconcile the new records before enabling Vercel writes.
4. Retain Neon read-only until production verification and rollback coverage are complete, then retire it.
