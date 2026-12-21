#!/usr/bin/env python3
"""claim_report.py against TSVs written the way ARQ writes them."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
SCRIPT = HERE / "claim_report.py"

AU = "https://gnomon.sh/ontology/authoring#"
RFC = "https://gnomon.sh/ontology/rfc#"
S = "https://gnomon.sh/corpus/scope#"

CLAIMS_HEADER = ("?claim\t?label\t?rung\t?stalledOn\t?modality\t?predicate\t?provenBy\t"
                 "?document\t?section\t?demotedBy\t?replaces\t?replacedBy")


def iri(x):
    return f"<{x}>"


def lit(x):
    return '"' + x.replace("\\", "\\\\").replace('"', '\\"') + '"'


def claim_row(key, rung="R0", stall="not-decomposed", doc="specs/a.md", section="Success Criteria",
              demoted=None, replaces=None, replaced_by=None, text="The export writes rows."):
    cells = [iri(S + key.lower()), lit(key), iri(AU + rung), lit(stall), iri(RFC + "MUST"), lit(text),
             "", lit(doc) if doc else "", lit(section) if section else "",
             iri(S + demoted) if demoted else "", iri(S + replaces.lower()) if replaces else "",
             iri(S + replaced_by.lower()) if replaced_by else ""]
    # ARQ can end a row early when the trailing variables are unbound.
    while cells and cells[-1] == "":
        cells.pop()
    return "\t".join(cells)


class ClaimReport(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        (self.tmp / "corpus.ttl").write_text("# a corpus\n")

    def write(self, name, lines):
        p = self.tmp / name
        p.write_text("\n".join(lines) + "\n")
        return str(p)

    def run_report(self, claims, checks, keys=None, check=True):
        args = [sys.executable, str(SCRIPT), "--corpus", "corpus/scope", "--claims", claims,
                "--ttl", str(self.tmp / "corpus.ttl"), "--out", str(self.tmp / "out.json")]
        for c in checks:
            args += ["--check", c]
        if keys:
            args += ["--keys", keys]
        result = subprocess.run(args, capture_output=True, text=True)
        if check:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads((self.tmp / "out.json").read_text())
        return result

    def basic(self):
        claims = self.write("claims.tsv", [
            CLAIMS_HEADER,
            claim_row("SC-0002", replaces="SC-0001"),
            claim_row("SC-0001", stall="retired: reworded", demoted="retirement",
                      replaced_by="SC-0002", doc=None, section=None),
            claim_row("SC-0010", section="Requirements"),
            claim_row("SC-0010", doc="specs/b.md", section="Desired Behavior"),
        ])
        ladder = self.write("ladder.tsv", ["?claim\t?rung\t?defect\t?detail",
                                           f"{iri(S + 'sc-0010')}\t{iri(AU + 'R0')}\tUNNAMED-STALL\tfalse"])
        ladder_pop = self.write("ladder_pop.tsv", ["?claim"] + [iri(S + k) for k in ("sc-0002", "sc-0010")])
        vacuous = self.write("vac.tsv", ["?evaluation"])
        vacuous_pop = self.write("vac_pop.tsv", ["?evaluation"])
        dangling = self.write("dangling.tsv", ["?fromId\t?relation\t?targetUri",
                                               f'"specs/a.md"\t{iri(RFC + "references")}\t"x"'])
        untyped = self.write("untyped.tsv", ["?doc\t?signals"])
        checks = [f"ladder_integrity=authoring={ladder}={ladder_pop}",
                  f"vacuous_invariant=authoring={vacuous}={vacuous_pop}",
                  f"dangling=consistency={dangling}",
                  f"untyped_documents=consistency={untyped}"]
        return claims, checks

    def test_folds_rows_and_attributes_violations(self):
        report = self.run_report(*self.basic())
        self.assertEqual(report["schema"], "spec.claim_report.v1")
        self.assertTrue(report["corpus_version"].startswith("corpus:"))
        claims = {c["key"]: c for c in report["claims"]}
        self.assertEqual([c["key"] for c in report["claims"]], ["SC-0001", "SC-0002", "SC-0010"])
        self.assertEqual(claims["SC-0010"]["locations"],
                         [{"document": "specs/a.md", "section": "Requirements"},
                          {"document": "specs/b.md", "section": "Desired Behavior"}])
        self.assertEqual(claims["SC-0010"]["violations"], ["ladder_integrity"])
        self.assertEqual(claims["SC-0002"]["violations"], [])
        self.assertEqual(claims["SC-0001"]["state"], "demoted")
        self.assertEqual(claims["SC-0001"]["replaced_by"], ["SC-0002"])
        self.assertEqual(claims["SC-0002"]["replaces"], ["SC-0001"])
        self.assertEqual(claims["SC-0002"]["rung"], "R0")
        self.assertEqual(claims["SC-0002"]["modality"], "MUST")

        checks = {k["name"]: k for k in report["checks"]}
        self.assertEqual(checks["ladder_integrity"], {
            "name": "ladder_integrity", "kind": "authoring", "status": "fail",
            "population": 2, "violations": 1, "violations_not_naming_a_claim": 0})
        # Zero rows over an empty population is not a pass.
        self.assertEqual(checks["vacuous_invariant"]["status"], "vacuous")
        self.assertEqual(checks["vacuous_invariant"]["population"], 0)
        # Consistency gates have no population query: null, never a guess.
        self.assertIsNone(checks["untyped_documents"]["population"])
        self.assertEqual(checks["untyped_documents"]["status"], "pass")
        self.assertEqual(checks["dangling"]["violations_not_naming_a_claim"], 1)

        s = report["summary"]
        self.assertEqual((s["claims"], s["live"], s["demoted"]), (3, 2, 1))
        self.assertEqual(s["by_rung"], {"R0": 2})
        self.assertEqual(s["dark_live"], 2)
        self.assertEqual(s["live_with_violations"], 1)
        self.assertEqual((s["checks_failing"], s["checks_vacuous"]), (2, 1))

    def test_ledger_adds_text_sha256_and_refuses_a_mismatch(self):
        claims, checks = self.basic()
        keys = self.write("keys.tsv", [
            "key\tdocument\ttext_sha256\tfirst_seen",
            "SC-0001\tspecs/a.md\taaa\ttree:1",
            "SC-0002\tspecs/a.md\tbbb\ttree:1",
            "SC-0010\tspecs/a.md\tccc\ttree:1",
        ])
        report = self.run_report(claims, checks, keys)
        by_key = {c["key"]: c for c in report["claims"]}
        self.assertEqual(by_key["SC-0002"]["ledger"], {"document": "specs/a.md", "text_sha256": "bbb"})

        extra = self.write("keys2.tsv", ["key\tdocument\ttext_sha256\tfirst_seen",
                                         "SC-0099\tspecs/a.md\tzzz\ttree:1"])
        result = self.run_report(claims, checks, extra, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("out of step", result.stderr)

    def test_refuses_an_empty_claims_result(self):
        _, checks = self.basic()
        empty = self.write("empty.tsv", [CLAIMS_HEADER])
        result = self.run_report(empty, checks, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no claims", result.stderr)

    def test_output_is_deterministic(self):
        claims, checks = self.basic()
        first = self.run_report(claims, checks)
        second = self.run_report(claims, list(reversed(checks)))
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
