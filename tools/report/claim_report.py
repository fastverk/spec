#!/usr/bin/env python3
"""Assemble the claim report (`spec.claim_report.v1`) from ARQ query results.

Called by `//rdf/report:report.bzl`'s `spec_claim_report`, never by hand: the
inputs are TSVs the build produced by running `rdf/report/claims.rq` and the
gate and population queries CI enforces, under the same toolchain. This script
asks the graph nothing; it joins, counts and attributes.

## What a reader gets, and what it must not read into it

Per claim: rung, stall, modality, section, document, lineage, and the gates
whose result rows name it. Per gate: the population it examined, how many rows
it returned, and a status.

* `status: "vacuous"` — the gate returned no rows over an EMPTY population. It
  examined nothing, so it proved nothing. Never read it as a pass.
* `status: "pass"` for a consistency gate means zero rows; those gates have no
  population query, and `population` is `null` rather than a guessed number.
* A claim with no violations is not a verified claim. Nothing here is evidence
  of implementation; the rung and stall say how far the claim actually is.
* SHACL conformance is pass/fail with no rows to attribute and is not reported.

## Matching a source criterion

When a key ledger (`keys.tsv`, from tools/import/scope_to_ttl.py) is given, each
claim carries `text_sha256`: sha256 of the criterion text's UTF-8 bytes after
collapsing whitespace runs to one space, trimming, and removing one leading
task-list box (`[ ]`, `[x]`). A consumer such as Scope can hash its own bullet
the same way and look the claim up by (document, text_sha256), without parsing
any RDF.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, os.pardir, "readmodel"))
# The read model's ARQ TSV decoder and read point, shared rather than copied:
# the decoder carries hard-won fixes for ARQ's abbreviated literals.
from assemble import corpus_version, read_tsv  # noqa: E402

SCHEMA = "spec.claim_report.v1"
BINDING_RUNG = 4  # R4: the rung below which a claim is "dark" (au:R4, authoring.ttl)


def local(iri):
    """The fragment of an ontology IRI (au:R0 -> "R0"); other values unchanged."""
    if isinstance(iri, str) and "#" in iri:
        return iri.rsplit("#", 1)[1]
    return iri


def rung_number(rung):
    m = re.fullmatch(r"R(\d+)", rung or "")
    return int(m.group(1)) if m else None


def natural(label):
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", label or "")]


def read_keys(path):
    keys = {}
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    if not lines or lines[0].split("\t")[:3] != ["key", "document", "text_sha256"]:
        sys.exit(f"claim_report: {path} is not a key ledger")
    for line in lines[1:]:
        cols = line.split("\t")
        if len(cols) < 3:
            sys.exit(f"claim_report: {path}: malformed row {line!r}")
        keys[cols[0]] = {"document": cols[1], "text_sha256": cols[2]}
    return keys


def parse_check(spec):
    parts = spec.split("=")
    if len(parts) not in (3, 4):
        sys.exit(f"claim_report: --check expects name=kind=rows[=population], got {spec!r}")
    name, kind, rows = parts[:3]
    return name, kind, rows, (parts[3] if len(parts) == 4 else None)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corpus", required=True, help="the corpus package, e.g. corpus/scope")
    ap.add_argument("--claims", required=True, help="TSV from rdf/report/claims.rq")
    ap.add_argument("--check", action="append", default=[], help="name=kind=rows.tsv[=population.tsv]")
    ap.add_argument("--keys", help="a scope_to_ttl key ledger (keys.tsv)")
    ap.add_argument("--ttl", nargs="+", required=True, help="the dataset's srcs, for corpus_version")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    # ── claims ────────────────────────────────────────────────────────────────
    claims: dict[str, dict] = {}
    for row in read_tsv(args.claims):
        iri = row.claim
        c = claims.setdefault(iri, {
            "iri": iri, "label": None, "rung": None, "stalled_on": None, "modality": None,
            "predicate": None, "proven_by": None, "demoted": False,
            "sections": set(), "replaces": set(), "replaced_by": set(),
        })
        for field, value in (("label", row.label), ("rung", local(row.rung)),
                             ("stalled_on", row.stalledOn), ("modality", local(row.modality)),
                             ("predicate", row.predicate), ("proven_by", row.provenBy)):
            if value is not None and c[field] is None:
                c[field] = value
        if row.demotedBy is not None:
            c["demoted"] = True
        if row.document is not None or row.section is not None:
            c["sections"].add((row.document, row.section))
        if row.replaces is not None:
            c["replaces"].add(row.replaces)
        if row.replacedBy is not None:
            c["replaced_by"].add(row.replacedBy)
    if not claims:
        sys.exit("claim_report: the claims query returned no claims. A report over nothing "
                 "is not a report; check the dataset's deps include authoring_vocab.")
    label_of = {iri: c["label"] or iri for iri, c in claims.items()}

    # ── keys ──────────────────────────────────────────────────────────────────
    keys = read_keys(args.keys) if args.keys else None
    if keys is not None:
        labels = {c["label"] for c in claims.values()}
        missing = sorted(set(keys) - labels, key=natural)
        if missing:
            sys.exit(f"claim_report: {len(missing)} ledger keys have no claim in the corpus "
                     f"(first: {missing[0]}). The corpus and keys.tsv are out of step; re-import.")

    # ── checks ────────────────────────────────────────────────────────────────
    hits: dict[str, list[str]] = {iri: [] for iri in claims}
    checks = []
    for spec in args.check:
        name, kind, rows_path, pop_path = parse_check(spec)
        rows = read_tsv(rows_path)
        population = len(read_tsv(pop_path)) if pop_path else None
        unattributed = 0
        for row in rows:
            named = {v for v in row._v.values() if isinstance(v, str) and v in claims}
            for iri in named:
                if name not in hits[iri]:
                    hits[iri].append(name)
            if not named:
                unattributed += 1
        if rows:
            status = "fail"
        elif population == 0:
            status = "vacuous"
        else:
            status = "pass"
        checks.append({
            "name": name, "kind": kind, "status": status,
            "population": population, "violations": len(rows),
            "violations_not_naming_a_claim": unattributed,
        })
    if not checks:
        sys.exit("claim_report: no --check given; a report with no gates attributes nothing")

    # ── assemble ──────────────────────────────────────────────────────────────
    out_claims = []
    for iri, c in sorted(claims.items(), key=lambda kv: natural(kv[1]["label"])):
        sections = sorted(c["sections"], key=lambda s: (s[0] or "", s[1] or ""))
        entry = {
            "key": c["label"],
            "state": "demoted" if c["demoted"] else "live",
            "rung": c["rung"],
            "stalled_on": c["stalled_on"],
            "modality": c["modality"],
            "text": c["predicate"],
            "proven_by": c["proven_by"],
            "locations": [{"document": d, "section": s} for d, s in sections],
            "replaces": sorted((label_of.get(i, i) for i in c["replaces"]), key=natural),
            "replaced_by": sorted((label_of.get(i, i) for i in c["replaced_by"]), key=natural),
            "violations": sorted(hits[iri]),
            "iri": iri,
        }
        if keys is not None and c["label"] in keys:
            entry["ledger"] = keys[c["label"]]
        out_claims.append(entry)

    live = [c for c in out_claims if c["state"] == "live"]
    by_rung: dict[str, int] = {}
    for c in live:
        by_rung[c["rung"] or "none"] = by_rung.get(c["rung"] or "none", 0) + 1
    dark = sum(1 for c in live if (rung_number(c["rung"]) or 0) < BINDING_RUNG)

    report = {
        "schema": SCHEMA,
        "corpus": args.corpus,
        "corpus_version": corpus_version(args.ttl),
        "not_reported": ["SHACL conformance (pass/fail only; see the corpus's *_gates_shacl test)"],
        "summary": {
            "claims": len(out_claims),
            "live": len(live),
            "demoted": len(out_claims) - len(live),
            "by_rung": dict(sorted(by_rung.items())),
            "dark_live": dark,
            "live_with_violations": sum(1 for c in live if c["violations"]),
            "checks_failing": sum(1 for k in checks if k["status"] == "fail"),
            "checks_vacuous": sum(1 for k in checks if k["status"] == "vacuous"),
        },
        "checks": sorted(checks, key=lambda k: (k["kind"], k["name"])),
        "claims": out_claims,
    }
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
