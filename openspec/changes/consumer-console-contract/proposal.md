## Why

The hosted Console already accepts a consumer-built read model. A consumer with a different RDF vocabulary and its own deployment still needs a precise input contract and a way to prove which corpus the running Console loaded. A wrong-corpus build can succeed and present the flagship requirements as the consumer's.

## What Changes

- Define a provenance contract for a per-consumer Console build, covering the source revision, corpus inputs, adapter and query revision, and read point.
- Require the supported adapter path to preserve stable requirement identifiers and state which authoring facets have source support.
- Verify read-only and authenticated authoring deployments with one reference consumer fixture. Keep the existing flagship deployment and one-Console-per-consumer model.

## Capabilities

### New Capabilities

- `consumer-console`: Reproducible, isolated consumer Console builds.

## Impact

Affects the [consumer onboarding guide](../../../docs/consumer-onboarding.md), the Console read-model loader, read-model build tools, and consumer smoke tests. This is a proposal. It does not introduce a shared tenant database or migrate a hosting provider.
