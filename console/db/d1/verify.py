"""Exercise the append-only SQLite schema and the evaluation constraints."""

import json
import sqlite3
from pathlib import Path

db = sqlite3.connect(":memory:")
db.executescript(Path(__file__).with_name("0001_logs.sql").read_text())


def rejected(sql, params=()):
    try:
        db.execute(sql, params)
    except sqlite3.IntegrityError:
        return
    raise AssertionError(f"database admitted {sql}")


proposal = json.dumps({
    "author": "access:reviewer",
    "parent": "corpus:123",
    "surface": "Meridian",
    "canonical": "{}",
    "address": f"sha256:{'a' * 64}",
    "verdict": "Admitted",
})
insert = "INSERT INTO proposal_log(line) VALUES (?) RETURNING seq"
assert db.execute(insert, (proposal,)).fetchone() == (1,)
assert db.execute(insert, (proposal,)).fetchone() == (2,)
assert db.execute("SELECT line FROM proposal_log ORDER BY seq").fetchall() == [(proposal,), (proposal,)]
rejected("UPDATE proposal_log SET line = line")
rejected("DELETE FROM proposal_log")
rejected("INSERT OR REPLACE INTO proposal_log(seq,line) VALUES (1,?)", (proposal,))
rejected(insert, ('{"author":"reviewer"}',))

evaluation = {"claim": "ORCH-001", "implementation": "orchard", "author": "machine:orchard"}
insert = "INSERT INTO evaluation_log(line) VALUES (?) RETURNING seq"
for outcome, population in [("Passes", 1), ("Examined", 0), ("CannotBeGrounded", -1)]:
    rejected(insert, (json.dumps({**evaluation, "outcome": outcome, "population": population}),))
assert db.execute(insert, (json.dumps({**evaluation, "outcome": "Examined", "population": 1}),)).fetchone() == (1,)
rejected("UPDATE evaluation_log SET line = line")
rejected("DELETE FROM evaluation_log")
print("D1 schema preserves append-only records and rejects invalid evaluations.")
