# Orchard consumer fixture

Orchard is a synthetic packing policy corpus. Its RDF source uses
`https://example.test/orchard/policy#`. Jena ARQ runs `adapter.rq` to translate
the source into the read model's native vocabulary. The adapter preserves the
immutable suffix in each source requirement IRI. For example, the source IRI
ending in `/ORCH-001` maps to the Console ID `ORCH-001`. Changing the sentence
does not change that ID.

The fixture maps optional source disputes to the conflicts facet, whose query
returns zero rows. The terms facet has no mapping and is unavailable. The
source and adapter revisions in the fixture BUILD file are synthetic commit
IDs. Real builds supply their pinned Git commits.

From `smoke/consumer`, run:

```sh
bazel --nohome_rc test //consumer_console:readmodel_test \
  --override_module=spec="$PWD/../.."
```

The test uses independently assembled builds, verifies each payload digest,
and checks ID stability after rewording the source. The Console CI job bundles
the resulting reference payloads and reads the live health endpoint.
