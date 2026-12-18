# Working on spec

`fastverk/spec` is the spec / corpus spine vehicle: Lean proofs, RDF ontology
and SPARQL gates, flagship corpora, the grounding console, and the Eve markup
assistant. It publishes one Bazel module, `spec`. Read
[the development rules](.agents/rules/development.md) before changing anything,
and [LEDGER.md](LEDGER.md) before adding or moving a top-level directory.

Reusable workflows live in `.agents/skills/`; `.agents` is also the portable
`spec` plugin root (same layout as [mattmarshall/scope](https://github.com/mattmarshall/scope)).
`.agents/` configures coding agents working on this repo. It is unrelated to
`agent/` (the Eve markup assistant product) and to the excluded `agents/` fleet.

| Path | What it is |
| --- | --- |
| `lean/` | Lean spec libraries and the sorry/axiom ratchet |
| `rdf/` | ontology, SPARQL gates (`gates.bzl`, `authoring_gates.bzl`), read-model queries |
| `corpus/` | corpora (`ampere`, `lending`, `scope`, …) and measures |
| `grounding/`, `java/` | Jena tooling: `grounding_verified`, adversarial gate, `kg.*` |
| `services/spec/` | Rust spec plugin (gRPC + HTTP facade) and read-model payloads |
| `console/` | authoring console (Next.js). Production runs on Cloudflare Workers + Access + D1 via vinext (`console/CLOUDFLARE.md`); Vercel + Neon is the legacy path (`console/DEPLOY.md`) |
| `agent/` | Eve markup assistant |
| `conformance/` | cases every Rust/TS implementation of a safety rule executes |
| `tools/` | import, decomposition, proposals/promotion, read model, evidence, definition proofs |
| `openspec/` | reviewed change proposals (e.g. the consumer Console contract) |
| `smoke/consumer/` | unpublished module that resolves `spec` the way consumers do |
| `docs/` | RFCs, runtime notes, releasing, onboarding |

Apply the relevant workflow:

- `spec-gates`: pick, run and interpret the gates for a change.
- `spec-corpus`: import, decompose, propose and materialize requirements without
  inventing evidence.
- `spec-consumer`: wire another repository's corpus to spec's gates.
- `spec-console`: develop, build and deploy the console (Workers, Access, D1;
  flagship or consumer mode).
- `spec-release`: cut a `spec` module release end to end.

Quick checks without Bazel:

```sh
bash tools/ledger-check.sh
bash tools/agents-check.sh
python3 conformance/check_conformance.py
python3 tools/readmodel/check_wiring.py
python3 tools/readmodel/compile_panels.py
python3 console/db/d1/verify.py
```

Full CI is `.github/workflows/ci.yml` (Bazel with `--nohome_rc`).

**Merging to `main` publishes.** A push to `main` runs the gate-image job and
the console's Git-triggered deploy. For a validation-only change, put
`[no-deploy]` in every commit and in the merge commit
([docs/validation-only-ci.md](docs/validation-only-ci.md)). The Workers
production deploy is a manual `wrangler deploy`; see `spec-console`.

Install the plugin in Codex from any directory:

```sh
codex plugin marketplace add /absolute/path/to/spec
codex plugin add spec@spec-local
```
