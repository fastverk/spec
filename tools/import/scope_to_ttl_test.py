#!/usr/bin/env python3
"""scope_to_ttl: the key ledger keeps identity honest across re-imports.

Each case builds a throwaway git repository shaped like a Scope checkout, runs
the real importer against it, edits a spec, and runs it again. What is under
test is the contract in the importer's docstring: a key survives a re-import, a
ticked box and a section move; a rewording retires the old key and mints a new
one; nothing is dropped or reused; a broken `related:` never becomes an edge;
`--check` notices drift; a dirty source is refused.
"""

import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
IMPORTER = HERE / "scope_to_ttl.py"

SPEC_A = """---
title: "Export report"
type: feature
status: implemented
owner: "Scope maintainers"
related:
  - specs/b.md
  - specs/gone.md  # moved away
---

# Export report

## Overview

Context that is not an obligation.

- not a criterion

## Success Criteria

- [ ] The export writes one row per record.
- The command MUST NOT overwrite an existing file
  without `--force`.
  - nested detail folds into its parent

See [the implementation](../src/export.rs).
"""

SPEC_B = """---
title: Import
type: feature
---

## Acceptance Criteria

1. Import reads the file it is given.
"""


def run(cwd, *args, check=True):
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.test",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.test"}
    return subprocess.run(args, cwd=cwd, env=env, check=check, capture_output=True, text=True)


class ScopeImport(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.src = self.tmp / "scope"
        (self.src / "specs").mkdir(parents=True)
        (self.src / "src").mkdir()
        (self.src / "src" / "export.rs").write_text("// impl\n")
        (self.src / "specs" / "a.md").write_text(SPEC_A)
        (self.src / "specs" / "b.md").write_text(SPEC_B)
        run(self.src, "git", "init", "-q")
        self.commit()
        self.out = self.tmp / "corpus"

    def commit(self):
        run(self.src, "git", "add", "-A")
        run(self.src, "git", "commit", "-q", "-m", "c", "--allow-empty")

    def edit(self, name, old, new):
        p = self.src / "specs" / name
        text = p.read_text()
        self.assertIn(old, text)
        p.write_text(text.replace(old, new))
        self.commit()

    def importer(self, *extra, check=True):
        return run(HERE, sys.executable, str(IMPORTER), "--source", str(self.src),
                   "--out", str(self.out), *extra, check=check)

    def corpus(self):
        return (self.out / "corpus.ttl").read_text()

    def claims(self):
        """label -> predicate, for live (non-retired) claims."""
        out = {}
        for key, pred in re.findall(r'scs:(sc-\d+) a rfc:NormativeStatement ;\n'
                                    r'    rfc:modality rfc:\w+ ;\n'
                                    r'    rfc:predicate "((?:[^"\\]|\\.)*)"', self.corpus()):
            if not pred.startswith("RETIRED"):
                out[key.upper()] = pred
        return out

    def retired(self):
        return {k.upper() for k, p in re.findall(r'scs:(sc-\d+) a rfc:NormativeStatement ;\n'
                                                 r'    rfc:modality rfc:\w+ ;\n'
                                                 r'    rfc:predicate "(RETIRED[^"]*)"',
                                                 self.corpus())}

    def test_first_import(self):
        self.importer()
        claims = self.claims()
        self.assertEqual(sorted(claims), ["SC-0001", "SC-0002", "SC-0003"])
        self.assertEqual(claims["SC-0001"], "The export writes one row per record.")
        self.assertIn("nested detail folds into its parent", claims["SC-0002"])
        self.assertNotIn("not a criterion", self.corpus())
        text = self.corpus()
        self.assertIn("rfc:modality rfc:MUST_NOT", text)
        self.assertIn("scs:authoredChecked false", text)
        self.assertIn('scs:authoredStatus "implemented"', text)
        self.assertIn("rfc:references scs:doc-specs-b", text)
        self.assertIn('scs:unresolvedRelated "specs/gone.md"', text)
        self.assertNotIn("scs:doc-specs-gone", text)
        self.assertIn('scs:implementationLink "src/export.rs"', text)
        triples = "\n".join(l for l in text.splitlines() if not l.startswith("#"))
        self.assertNotIn("rfc:provenBy", triples)
        blob = run(self.src, "git", "hash-object", "specs/a.md").stdout.strip()
        self.assertIn(f'scs:gitBlob "{blob}"', text)
        tree = run(self.src, "git", "rev-parse", "HEAD:specs").stdout.strip()
        self.assertIn(f"git tree {tree}", text)
        self.assertEqual(text.count("au:rung au:R0"), 3)

    def test_reimport_is_stable_and_check_passes(self):
        self.importer()
        before = self.corpus(), (self.out / "keys.tsv").read_text()
        self.importer()
        self.assertEqual((self.corpus(), (self.out / "keys.tsv").read_text()), before)
        self.assertEqual(self.importer("--check").returncode, 0)

    def test_ticking_a_box_keeps_the_key(self):
        self.importer()
        self.edit("a.md", "- [ ] The export", "- [x] The export")
        self.importer()
        self.assertEqual(self.claims()["SC-0001"], "The export writes one row per record.")
        self.assertIn("scs:authoredChecked true", self.corpus())
        self.assertEqual(self.retired(), set())

    def test_moving_a_criterion_between_sections_keeps_the_key(self):
        self.importer()
        self.edit("a.md", "## Success Criteria\n\n- [ ] The export writes one row per record.\n",
                  "## Success Criteria\n\n")
        self.edit("a.md", "## Overview\n",
                  "## Requirements\n\n- [ ] The export writes one row per record.\n\n## Overview\n")
        self.importer()
        self.assertEqual(self.claims()["SC-0001"], "The export writes one row per record.")
        self.assertEqual(self.retired(), set())

    def test_rewording_retires_and_mints_never_reuses(self):
        self.importer()
        self.edit("a.md", "one row per record", "exactly one row per record")
        self.importer()
        claims = self.claims()
        self.assertNotIn("SC-0001", claims)
        self.assertEqual(self.retired(), {"SC-0001"})
        self.assertEqual(claims["SC-0004"], "The export writes exactly one row per record.")
        ledger = (self.out / "keys.tsv").read_text().splitlines()
        self.assertEqual([row.split("\t")[0] for row in ledger[1:]],
                         ["SC-0001", "SC-0002", "SC-0003", "SC-0004"])
        # Rewording it back revives the original key, because its row is still there.
        self.edit("a.md", "exactly one row per record", "one row per record")
        self.importer()
        self.assertIn("SC-0001", self.claims())
        self.assertEqual(self.retired(), {"SC-0004"})

    def write_aliases(self, *rows):
        (self.out / "aliases.tsv").write_text(
            "retired_key\tsuccessor_key\tdecided_by\treason\n" + "".join(r + "\n" for r in rows))

    def test_alias_links_a_rewording_without_moving_the_key(self):
        self.importer()
        self.edit("a.md", "one row per record", "exactly one row per record")
        self.importer()
        self.write_aliases("SC-0001\tSC-0004\tmatt\tsame obligation, tightened wording")
        self.importer()
        text = self.corpus()
        self.assertEqual(self.retired(), {"SC-0001"})  # still tombstoned, key not moved
        self.assertIn("SC-0004", self.claims())
        self.assertRegex(text, r"scs:sc-0004 a rfc:NormativeStatement ;(?:\n.*)*?\n    dcterms:replaces scs:sc-0001 ;")
        self.assertRegex(text, r"scs:sc-0001 a rfc:NormativeStatement ;(?:\n.*)*?\n    dcterms:isReplacedBy scs:sc-0004 ;")
        self.assertIn("matt recorded SC-0004 as its successor", text)
        self.assertEqual(self.importer("--check").returncode, 0)

    def test_alias_refuses_a_live_key_an_unknown_key_and_no_decider(self):
        self.importer()
        self.edit("a.md", "one row per record", "exactly one row per record")
        self.importer()
        for row, why in (("SC-0002\tSC-0004\tmatt\tx", "still live"),
                         ("SC-0001\tSC-0099\tmatt\tx", "not in keys.tsv"),
                         ("SC-0001\tSC-0004\t\tx", "who decided")):
            self.write_aliases(row)
            result = self.importer(check=False)
            self.assertNotEqual(result.returncode, 0, row)
            self.assertIn(why, result.stderr)
        self.write_aliases("SC-0001\tSC-0004\tmatt\tx", "SC-0001\tSC-0003\tmatt\ty")
        self.assertIn("already has a successor", self.importer(check=False).stderr)

    def test_check_reports_drift(self):
        self.importer()
        self.edit("b.md", "1. Import reads", "1. Import validates and reads")
        result = self.importer("--check", check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("DRIFT", result.stderr)

    def test_dirty_source_is_refused(self):
        (self.src / "specs" / "b.md").write_text(SPEC_B + "\n- uncommitted\n")
        result = self.importer(check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("uncommitted", result.stderr)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
