## Context

The Console imports eight generated payloads through `SPEC_READMODEL_DIR`. The consumer onboarding contract already recommends the ARQ build path and one deployment, corpus, proposal log, and Workspace gate per consumer. Keep those boundaries.

## Decisions

- Bind the configured consumer identity, source commit, complete queried dataset digest, adapter/query revisions, and common payload read point in build provenance. Use a protobuf contract for cross-process evidence. Make the running build expose enough nonsecret identity to compare with reviewed provenance.
- Validate consumer configuration at build time. Explicitly distinguish the flagship configuration from consumer mode. In consumer mode, absent input, mismatched payloads, duplicate IDs, or an unexpected consumer fail the build.
- Start with a fixture that exercises a non-native requirement namespace. Preserve source identity across builds and wording changes. Track an unsupported facet as unavailable until it has a source mapping and a checked population.
- Keep proposals scoped to the consumer's read point and identity. The authenticated write path appends a proposal without editing source. Read-only deployment must reject writes independently of UI controls.

## Verification

Run the existing Console tests and a reference consumer build. Plant wrong-tenant input, mixed read points, duplicate identities, and missing input. Verify wrong-Workspace and stale proposal rejection before storage. Verify successful append and readback against disposable consumer storage.

## Open Questions

Which existing protobuf best carries consumer provenance, and which native identifier should adapters use for source claims without a declared ID? Resolve these before implementing the contract.
