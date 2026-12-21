#!/usr/bin/env python3
"""Read a built claim report back and assert it describes what was queried.

Invariants that hold for any import-only corpus with a key ledger, so the test
does not go stale when the source specs change:
  * every ledger key is a claim, and every live claim is in the ledger;
  * ladder_integrity examined every live claim (a population that does not match
    is a report over the wrong dataset, or a decoder that dropped rows);
  * no check fails or is vacuous where it must not be;
  * every live claim names its rung, stall and a document location.
"""
import json
import sys


def main(report_path, keys_path):
    report = json.load(open(report_path, encoding="utf-8"))
    keys = [l.split("\t")[0] for l in open(keys_path, encoding="utf-8").read().splitlines()[1:] if l]
    errors = []

    def need(cond, msg):
        if not cond:
            errors.append(msg)

    need(report["schema"] == "spec.claim_report.v1", f"schema {report['schema']!r}")
    need(report["corpus_version"].startswith("corpus:"), "corpus_version missing")
    claims = {c["key"]: c for c in report["claims"]}
    live = [c for c in report["claims"] if c["state"] == "live"]
    need(len(claims) == len(keys), f"{len(claims)} claims for {len(keys)} ledger keys")
    need(set(claims) == set(keys), "claim keys differ from the ledger")
    need(len(live) > 0, "no live claims: a report over nothing")

    checks = {k["name"]: k for k in report["checks"]}
    ladder = checks.get("ladder_integrity")
    need(ladder is not None, "ladder_integrity missing from the report")
    if ladder:
        need(ladder["population"] == len(live),
             f"ladder_integrity examined {ladder['population']}, but there are {len(live)} live claims")
        need(ladder["status"] == "pass", f"ladder_integrity is {ladder['status']}")
    for k in report["checks"]:
        need(k["status"] != "fail", f"{k['name']} fails with {k['violations']} rows")
    for c in live:
        need(c["rung"] and c["stalled_on"], f"{c['key']} has no rung or stall")
        need(any(l["document"] for l in c["locations"]), f"{c['key']} has no document")
        need(c.get("ledger", {}).get("text_sha256"), f"{c['key']} has no text_sha256")

    if errors:
        print(f"FAIL: {len(errors)} problem(s) in {report_path}", file=sys.stderr)
        for e in errors[:20]:
            print("  - " + e, file=sys.stderr)
        return 1
    s = report["summary"]
    print(f"ok    {s['claims']} claims ({s['live']} live, {s['dark_live']} dark); "
          f"{len(report['checks'])} checks, ladder_integrity examined {ladder['population']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
