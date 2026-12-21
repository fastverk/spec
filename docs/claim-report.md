# The claim report (`spec.claim_report.v1`)

One JSON document per corpus that says, for every claim, where it stands on the
ladder and what the gates found about it. It is built by
`spec_claim_report` (`rdf/report/report.bzl`), so a consumer such as Scope can
show a criterion's status next to the criterion without running SPARQL itself.

```sh
bazel build //corpus/scope:claim_report
cat bazel-bin/corpus/scope/claim_report.json
```

## Where the numbers come from

The macro runs `rdf/report/claims.rq` and the **same** gate and population
queries that `spec_corpus_gates` and `spec_authoring_gates` run in CI (their
public `CONSISTENCY_GATE_QUERIES` / `AUTHORING_GATE_QUERIES`), as `sparql_query`
targets under the same toolchain, Jena ARQ, the engine of record.
`tools/report/claim_report.py` only joins, counts and attributes; it asks the
graph nothing. So the report cannot disagree with CI about what a gate found.

SHACL conformance is a pass/fail test with no rows to attribute, so it is listed
under `not_reported` instead of being summarized as something it is not.

## Shape

```jsonc
{
  "schema": "spec.claim_report.v1",
  "corpus": "corpus/scope",
  "corpus_version": "corpus:1a2b…",      // same read point as the read model
  "not_reported": ["SHACL conformance (…)"],
  "summary": {
    "claims": 406, "live": 406, "demoted": 0,
    "by_rung": {"R0": 406},              // live claims only
    "dark_live": 406,                    // live claims below R4
    "live_with_violations": 0,
    "checks_failing": 0, "checks_vacuous": 4
  },
  "checks": [{
    "name": "ladder_integrity",
    "kind": "authoring",                 // or "consistency"
    "status": "pass",                    // "pass" | "fail" | "vacuous"
    "population": 406,                   // null where the gate has no population query
    "violations": 0,                     // result rows
    "violations_not_naming_a_claim": 0   // rows attributed to no claim (e.g. document-level)
  }],
  "claims": [{
    "key": "SC-0001",                    // rdfs:label: the durable key
    "state": "live",                     // or "demoted" (a tombstone, au:demotedBy)
    "rung": "R0", "stalled_on": "…", "modality": "MUST",
    "text": "Accept and validate the specified arguments",
    "proven_by": null,
    "locations": [{"document": "specs/…/x.md", "section": "Desired Behavior"}],
    "replaces": [], "replaced_by": [],   // explicit aliases (aliases.tsv)
    "violations": [],                    // names of checks whose rows name this claim
    "iri": "https://gnomon.sh/corpus/scope#sc-0001",
    "ledger": {"document": "specs/…/x.md", "text_sha256": "d807…"}  // only with a key ledger
  }]
}
```

## Reading it honestly

- **`vacuous` is not `pass`.** It means the gate returned no rows over an empty
  population: it examined nothing. An import-only corpus is vacuous on the
  conflict, envelope, evaluation and tier gates because it records none of
  those things yet.
- **No violations is not verified.** A claim at R0 with no violations is
  coherent and unstarted. Its rung and stall say how far it actually is.
- **`population: null`** on consistency gates is the absence of a population
  query, not zero.
- **The report describes `corpus_version`.** A report from an older build
  describes an older corpus; compare read points before comparing claims.

## Finding the claim for a source criterion

When the corpus has a key ledger (`keys.tsv`, from
`tools/import/scope_to_ttl.py`), every claim carries `ledger.document` and
`ledger.text_sha256`. To find the claim for a bullet in a Scope spec:

1. Take the bullet's text, with nested bullets joined to it by single spaces.
2. Collapse every whitespace run to one space and trim.
3. Remove one leading task-list box (`[ ]`, `[x]` or `[X]` plus the spaces after it).
4. sha256 the UTF-8 bytes; look up `(document, text_sha256)`.

No match means the bullet is newer than the report's corpus (re-import), or is
not under a requirement-bearing heading.

## Compatibility

Fields are only ever added within `v1`; a consumer must ignore fields it does
not know. Renaming or removing a field, or changing a meaning, is `v2`.
