---
name: spec-console
description: Develop, build, verify and deploy the spec console — Next.js built for Cloudflare Workers with vinext, Cloudflare Access identity, D1 append-only logs, in flagship or pinned consumer mode.
---

# Work on the console

Read `console/CLOUDFLARE.md` first. `console/DEPLOY.md` covers the legacy
Vercel + Neon deployment and machine credentials; Neon is retired.

## Shape

- **One codebase, two builds.** `pnpm exec next build` (Vercel, legacy and local
  dev) and `pnpm build:workers` (vinext + `@cloudflare/vite-plugin`, config in
  `vite.workers.config.mts`). On Workers, `./d1-binding` is swapped for
  `lib/d1-binding.workers.ts`.
- **Identity.** On Workers (`SPEC_DEPLOYMENT_STAGE` set) a principal exists only
  when the `cf-access-jwt-assertion` token verifies against `SPEC_ACCESS_TEAM`,
  `SPEC_ACCESS_AUD` and `SPEC_ACCESS_EMAIL_DOMAIN`; authors are `access:…`.
  Missing config fails closed. Local dev uses `SPEC_AUTHOR`, never in a
  deployment.
- **Log backend** (`lib/store.ts`): `d1` on Workers (binding `SPEC_LOG`,
  migrations in `db/d1/`), `jsonl` locally, `neon` only for the legacy build.
  `/api/health` reports `log_backend` and `write_enabled`.
- **Targets.** `wrangler.jsonc` is the Orchard *staging* Worker and D1;
  `wrangler.production.jsonc` is production (`spec.marsh.build`), selected with
  `SPEC_WRANGLER_CONFIG`. The default Workers build refuses any corpus other
  than the reviewed Orchard fixture.

## Local loop

```sh
cd console && pnpm install --frozen-lockfile
pnpm exec tsc --noEmit && pnpm exec vitest run
python3 db/d1/verify.py
pnpm dev                      # Next dev server on :5175; see docs/running-locally.md
```

To exercise the Workers build exactly as CI does, build the Orchard fixture
(`smoke/consumer`, `//consumer_console:readmodel_test`), export
`SPEC_CONSOLE_MODE=consumer`, `SPEC_CONSUMER_ID=orchard`, `SPEC_READMODEL_DIR`,
`SPEC_PROVENANCE_SHA256` (sha256 of its `provenance.json`) and
`SPEC_BUILD_COMMIT`, then:

```sh
pnpm build:workers
pnpm exec wrangler d1 migrations apply SPEC_LOG --local --persist-to .wrangler/orchard
pnpm exec wrangler dev --config dist/server/wrangler.json --persist-to .wrangler/orchard --port 8788
node tools/verify-workers.mjs http://127.0.0.1:8788 "$SPEC_READMODEL_DIR"
```

`verify-workers.mjs` asserts the health payload (consumer ID, manifest digest,
read point, `log_backend: d1`, writes off), a redirect to `/signin` for
protected pages, served client assets, 503 on `/api/overlay` and 401 on
`POST /api/proposal` without Access.

## Deploying

Deploys are manual and outward-facing: confirm with the user first.

1. Build with the target's environment (`SPEC_WRANGLER_CONFIG` for
   production), then `pnpm exec wrangler d1 migrations apply SPEC_LOG --remote`.
2. `pnpm exec wrangler deploy --config dist/server/wrangler.json`.
3. Check the Access application and policy cover HTML and RSC, direct origin
   requests fail closed, and preview URLs stay off.
4. Verify `/api/health`: build commit, corpus read point, `log_backend: d1`, the
   expected write policy. For authoring, check in disposable storage: a stale
   proposal gets 409, a current one 202 and reads back through the overlay.

Never test writes against a log you intend to keep: it is append-only. Never
let a reviewed consumer corpus reach `dist/client`; CI greps for it.
