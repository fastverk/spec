import hashlib
import json
import sys
from pathlib import Path


def read_model(manifest):
    return {path.name: path.read_bytes() for path in Path(manifest).parent.glob("*.json")}


original, rebuilt, reworded = map(read_model, sys.argv[1:4])
assert original == rebuilt, "independent builds disagreed"

manifest = json.loads(original["provenance.json"])
assert manifest["queriedInputSha256"] == hashlib.sha256(Path(sys.argv[4]).read_bytes()).hexdigest()
assert manifest["consumerId"] == "orchard"
assert "terms" in manifest["unavailableFacets"]
assert "conflicts" not in manifest["unavailableFacets"]
assert not json.loads(original["conflicts.json"])["conflicts"]
assert not json.loads(original["terms.json"])["terms"]

for route, digest in manifest["payloadSha256"].items():
    data = original[f"{route}.json"]
    assert hashlib.sha256(data).hexdigest() == digest, route
    assert json.loads(data)["corpus_version"] == manifest["readPoint"], route
assert set(original) == {"provenance.json"} | {f"{route}.json" for route in manifest["payloadSha256"]}

before, = json.loads(original["requirements.json"])["requirements"]
after, = json.loads(reworded["requirements.json"])["requirements"]
assert before["predicate"] != after["predicate"]
assert before["requirement_id"] == after["requirement_id"] == "ORCH-001"
assert json.loads(reworded["provenance.json"])["readPoint"] != manifest["readPoint"]
