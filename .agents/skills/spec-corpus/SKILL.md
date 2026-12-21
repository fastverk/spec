---
name: spec-corpus
description: Import, decompose, propose and promote requirements in a spec corpus without inventing evidence — R0 import with stalls, markup-based term extraction, the proposal door, and materialization.
---

# Author a corpus honestly

A corpus is a directory of TTL files under `corpus/<name>/` (or a consumer's
equivalent), one file per act: imported claims (`corpus.ttl`), disciplines,
named holes from decomposition (`terms.ttl`), promoted proposals
(`proposals.ttl`). Read `docs/rfc-002-authoring-plane.md` and an existing corpus
(`corpus/lending/`, `corpus/ampere/`) before writing a new one.

## The ladder

1. **Import (R0).** Parse the source document; do not transcribe it by hand.
   An importer records the source fingerprint, lands every claim at R0 with a
   mandatory `au:stalledOn`, marks modality as machine-proposed, and keeps
   retired ids as tombstones (`corpus/lending/corpus.ttl` shows the shape). For a
   repository managed with Scope, `tools/import/scope_to_ttl.py --source <checkout>
   --out corpus/<name>` imports its `specs/` (`corpus/scope` is scope's own). Its
   `keys.tsv` is an append-only key ledger: never edit or reorder it, and run
   `--check` to detect drift. A rewording retires its key; only a person may
   record the successor, as a row in `aliases.tsv` naming who decided and why.
2. **Decompose (R0 → R2).** `python3 tools/import/decompose.py --corpus <dir>`
   extracts terms from the author's own markup (`code` spans, **emphasis**).
   Unmarked claims stay at R0 — that is a finding, not a gap to paper over. An
   LLM decomposer (see `fastverk/decomposer`) may *suggest* holes for review; it
   must never promote a rung or bind a term.
3. **Propose.** Changes go through the door: the console's `POST` routes append
   to the proposal log. In production that log is D1 behind Cloudflare Access
   (authors are `access:…`); locally it is a scratch JSONL file with
   `SPEC_AUTHOR` set (`docs/running-locally.md`; never point it at
   `logs/proposals.jsonl`). A stale read point gets HTTP 409. Never edit the log
   or the corpus in place to "fix" a proposal; write another proposal.
4. **Promote.** `tools/proposals/promote.sh` exports the logs from D1
   (`CLOUDFLARE_ACCOUNT_ID`, `SPEC_D1_DATABASE_ID`, and a read-only
   `SPEC_D1_EXPORT_TOKEN`) into `logs/*.jsonl`, pinned by `THROUGH_PROPOSAL` /
   `THROUGH_EVALUATION`. It then materializes `proposals.ttl` and regenerates
   the read model. `.github/workflows/promote.yml` runs the same script behind a
   reviewer and opens a PR. Add a project to `PROJECTS` in the script when its
   console writes start landing in the log.
5. **Materialize and check.** `tools/proposals/materialize.py` turns admitted
   proposals into TTL; `tools/proposals/check_materialized.sh`, `replay_test.sh`
   and `//corpus/lending:proposals_ttl_matches_the_log` prove the committed TTL
   equals a replay of the committed log.

## Rules

- Never hand-set `au:rung`; promotion carries `au:promotedBy` and is checked by
  `ladder-integrity.rq`.
- Binding a term is a person confirming a referent against a population. A
  machine may name holes; it may not fill them.
- Keep the corpus directory pure: fixtures and overlays go in a subdirectory.
- Wire every new corpus into an `rdf_dataset` with `deps = ["//rdf:authoring_vocab"]`
  (consumers: `@spec//rdf:authoring_vocab`) and the gate macros, else the
  authoring gates pass vacuously.
- Regenerate the read model after corpus changes and run `spec-gates`.

Report: claims per rung before/after, stalls introduced or cleared, proposals
written, and any claim left at R0 with the reason.
