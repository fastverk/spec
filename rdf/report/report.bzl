"""spec_claim_report — one JSON document saying, per claim, where it stands.

    load("@spec//rdf/report:report.bzl", "spec_claim_report")

    spec_claim_report(
        name = "claim_report",
        dataset = ":corpus",        # an rdf_dataset with authoring_vocab
        srcs = MY_CORPUS,           # the dataset's own srcs, hashed into corpus_version
        keys = "keys.tsv",          # optional: a scope_to_ttl key ledger
    )

produces `<name>.json` (schema `spec.claim_report.v1`, see
docs/claim-report.md): every claim's rung, stall, modality, section, document
and lineage, and for every gate the population it examined, its violation
count, and which claims its rows name.

The gates are not re-implemented here. The macro runs the SAME .rq files that
`spec_corpus_gates` and `spec_authoring_gates` run (their public
CONSISTENCY_GATE_QUERIES / AUTHORING_GATE_QUERIES), as `sparql_query` targets
under the same toolchain, and keeps their rows instead of only their pass/fail.
So the report and CI cannot disagree about what a gate found. SHACL conformance
is a pass/fail test with no rows to attribute and is not in the report; the
report says so.

⚠ `srcs` must be exactly the dataset's srcs, for the same reason as
`spec_readmodel`: it feeds `corpus_version`, the read point the report names.
"""

load("@rules_rdf//sparql:defs.bzl", "sparql_query")
load("//rdf:authoring_gates.bzl", "AUTHORING_GATE_QUERIES")
load("//rdf:gates.bzl", "CONSISTENCY_GATE_QUERIES")

_CLAIMS = Label("//rdf/report:claims.rq")
_ASSEMBLE = Label("//tools/report:assemble")

def _population(query):
    # Every authoring gate has a sibling <gate>.population.rq;
    # //rdf/lint/authoring:population_coverage_test enforces it.
    return Label(str(query).replace(".rq", ".population.rq"))

def spec_claim_report(name, dataset, srcs, keys = None, **kwargs):
    """Emit `<name>.json`, the per-claim report for `dataset`."""
    sparql_query(
        name = name + "_claims",
        dataset = dataset,
        query = _CLAIMS,
        out_format = "tsv",
        **kwargs
    )
    checks = []  # (check name, kind, has population)
    for gate, query in AUTHORING_GATE_QUERIES.items():
        checks.append((gate, "authoring", True))
        sparql_query(
            name = "%s_%s" % (name, gate),
            dataset = dataset,
            query = query,
            out_format = "tsv",
            **kwargs
        )
        sparql_query(
            name = "%s_%s_population" % (name, gate),
            dataset = dataset,
            query = _population(query),
            out_format = "tsv",
            **kwargs
        )
    for gate, query in CONSISTENCY_GATE_QUERIES.items():
        checks.append((gate, "consistency", False))
        sparql_query(
            name = "%s_%s" % (name, gate),
            dataset = dataset,
            query = query,
            out_format = "tsv",
            **kwargs
        )

    check_args = []
    check_srcs = []
    for gate, kind, has_population in checks:
        rows = ":%s_%s" % (name, gate)
        check_srcs.append(rows)
        arg = "--check %s=%s=$(execpath %s)" % (gate, kind, rows)
        if has_population:
            pop = ":%s_%s_population" % (name, gate)
            check_srcs.append(pop)
            arg += "=$(execpath %s)" % pop
        check_args.append(arg)

    native.genrule(
        name = name,
        srcs = [":%s_claims" % name] + check_srcs + srcs + ([keys] if keys else []),
        outs = [name + ".json"],
        cmd = ("$(execpath %s) " % _ASSEMBLE +
               "--corpus " + native.package_name() + " " +
               "--claims $(execpath :%s_claims) " % name +
               " ".join(check_args) + " " +
               ("--keys $(execpath %s) " % keys if keys else "") +
               "--ttl " + " ".join(["$(execpaths %s)" % s for s in srcs]) + " " +
               "--out $@"),
        tools = [_ASSEMBLE],
    )
