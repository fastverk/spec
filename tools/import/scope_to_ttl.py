#!/usr/bin/env python3
"""Scope specifications → an au: corpus.

## What this reads

A checkout of a repository managed with Scope (mattmarshall/scope): Markdown
specifications under `specs/`, each with YAML frontmatter (`title`, `type`,
`status`, `owner`, `related`, …). Scope owns authoring and navigation; this
importer only READS those files and emits a corpus spec's gates can run over.
It never writes to the source checkout.

Each specification becomes an `rfc:Document` under the `rfc:PlainDocument`
profile. Its identifier is the repository-relative path, because that is the
identity Scope itself uses: `related:` entries name other specs by path.

Each bullet under a requirement-bearing heading (by default `Success Criteria`,
`Acceptance Criteria`, `Desired Behavior`, `Requirements`) becomes an
`rfc:NormativeStatement`. Other sections — Overview, Design, Goals, Timeline —
are context, not obligations, and are not imported.

## What it deliberately does NOT do

**It does not guess a rung above R0.** Every claim lands at R0 with a mandatory
`au:stalledOn`, exactly as `authreq_to_ttl.py` does, because that is the honest
posture for prose that has just been read in. A Scope spec marked
`status: implemented` is the author's statement, not evidence; it is recorded
verbatim on the document and maps to nothing on the ladder.

**It does not map Scope's statuses onto `rfc:status`.** That property has a
closed list (draft | experimental | stable | deprecated) and Scope uses
draft | review | approved | implemented | completed. Mapping one onto the other
would invent meaning, so the authored status is kept as `scs:authoredStatus`.

**It does not turn `related:` into `rfc:dependsOn`.** `related` says two specs
are related; `dependsOn` is a transitive prerequisite. They are emitted as the
weaker `rfc:references`. A `related` entry that names no imported spec is
recorded as `scs:unresolvedRelated` and reported, never emitted as an edge —
`//rdf/queries/consistency:dangling-references.rq` would rightly refuse it.

**It does not treat links to source files as evidence.** A Markdown link from a
spec to `src/…` or `tests/…` is recorded as `scs:implementationLink`, a
candidate for a later evidence check (docs/revision-bound-evidence.md), and
nothing more. Nothing here sets `rfc:provenBy` or promotes a claim.

## Keys: a durable ID is not the text

Scope gives criteria no identifiers. docs/revision-bound-evidence.md is explicit
that a durable requirement ID is not its current text or a file hash, and that
IDs are retired rather than reused. So the importer keeps a committed,
append-only key ledger beside the corpus (`keys.tsv`):

    key        document                       text_sha256        first_seen

A criterion whose (document, normalized text) is already in the ledger keeps its
key. A new one is appended with the next `SC-NNNN`. A key whose criterion is no
longer present is TOMBSTONED in corpus.ttl, never dropped and never reused.
Moving a criterion to another section of the same spec keeps its key; rewording
it, or renaming the spec file, retires the old key and mints a new one. That is
noisy but never wrong: carrying identity across a rewording is a human decision,
and the importer never makes it.

That decision is recorded, when a person makes it, in `aliases.tsv`:

    retired_key   successor_key   decided_by   reason

An alias never moves a key. The retired key stays tombstoned; the corpus gains
`dcterms:isReplacedBy` on it and `dcterms:replaces` on its successor, so history
reads both ways. The importer refuses an alias whose retired key is still live,
whose keys are not in the ledger, that names no person, or that gives one
retired key two successors.

## Content-addressed provenance

The corpus records the git tree id of the source's `specs/` directory and each
document's git blob id — content addresses anyone can verify against the source
repository with `git rev-parse <commit>:specs`. It does not record the commit, so
a source commit that touches nothing under `specs/` is not drift. A dirty
`specs/` directory is refused unless `--allow-dirty`, because the addresses would
then name content no commit contains.

## --check

Re-runs the import in memory and exits non-zero if the committed corpus or key
ledger no longer matches the source. Like `authreq_to_ttl.py --check`, it is not
a bazel test: it needs the source checkout.

Usage:
    python3 tools/import/scope_to_ttl.py --source /path/to/scope --out corpus/scope
    python3 tools/import/scope_to_ttl.py --source /path/to/scope --out corpus/scope --check
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import pathlib
import re
import subprocess
import sys

DEFAULT_SECTIONS = ("Success Criteria", "Acceptance Criteria", "Desired Behavior", "Requirements")
KEY_PREFIX = "SC-"
LEDGER_HEADER = "key\tdocument\ttext_sha256\tfirst_seen\n"
ALIAS_HEADER = "retired_key\tsuccessor_key\tdecided_by\treason"

# Same table, same order, as authreq_to_ttl.py: MUST NOT before MUST.
MODALITY_PATTERNS = [
    (re.compile(r"\b(MUST NOT|must never|may never|never|cannot|must not)\b", re.I), "MUST_NOT"),
    (re.compile(r"\b(MUST|are required to|is required to|requires)\b"), "MUST"),
    (re.compile(r"\b(SHOULD NOT)\b", re.I), "SHOULD_NOT"),
    (re.compile(r"\b(SHOULD)\b"), "SHOULD"),
    (re.compile(r"\b(MAY|may)\b"), "MAY"),
]

BULLET = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+(.*)$")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


CHECKBOX = re.compile(r"^\[([ xX])\]\s+")


@dataclasses.dataclass
class Criterion:
    section: str
    text: str
    checked: bool | None = None    # a task-list box, as the author ticked it

    def __post_init__(self):
        # The box is the author's statement about the criterion, not part of it:
        # ticking it must not change the text, and so must not retire the key.
        m = CHECKBOX.match(self.text)
        if m:
            self.checked = m.group(1) != " "
            self.text = self.text[m.end():]

    @property
    def sha(self) -> str:
        return hashlib.sha256(self.text.encode("utf-8")).hexdigest()


@dataclasses.dataclass
class Spec:
    path: str                      # repo-relative, e.g. specs/commands/porcelain/new.md
    blob: str                      # git blob id of the file's bytes
    meta: dict
    criteria: list[Criterion]
    links: list[str]               # repo-relative targets of Markdown links
    prose_sections: list[str]      # requirement-bearing headings with no bullets


# ── source access ─────────────────────────────────────────────────────────────

def git(source: pathlib.Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(source), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def blob_id(data: bytes) -> str:
    """git's own blob address: sha1("blob <len>\\0" + bytes)."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


# ── parsing ───────────────────────────────────────────────────────────────────

def frontmatter(text: str) -> tuple[dict, str] | None:
    """The LEADING frontmatter block only, as a flat dict plus the body.

    A deliberately small reader: scalar `key: value` lines and `key:` followed by
    `  - item` lists, which is all Scope's frontmatter uses. Frontmatter examples
    inside code fences further down a spec are body text and are never read.
    """
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end < 0:
        return None
    meta: dict = {}
    current_list: list | None = None
    for line in text[4:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        item = re.match(r"^\s+-\s+(.*)$", line)
        if item and current_list is not None:
            current_list.append(unquote(item.group(1)))
            continue
        kv = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if not kv:
            continue
        key, value = kv.group(1), kv.group(2).strip()
        if value == "":
            current_list = meta.setdefault(key, [])
        elif value.startswith("[") and value.endswith("]"):
            meta[key] = [unquote(v) for v in value[1:-1].split(",") if v.strip()]
            current_list = None
        else:
            meta[key] = unquote(value)
            current_list = None
    body = text[end + 4:].split("\n", 1)[1] if "\n" in text[end + 4:] else ""
    return meta, body


def unquote(v: str) -> str:
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    # YAML: in an unquoted scalar, " #" starts a comment.
    return re.sub(r"\s+#.*$", "", v)


def one_line(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def parse_body(body: str, wanted: set[str]) -> tuple[list[Criterion], list[str]]:
    """Top-level bullets under the wanted headings, nested bullets folded in."""
    criteria: list[Criterion] = []
    prose: list[str] = []
    section = None
    section_level = 0
    bullets_in_section = 0
    buf: list[str] | None = None
    in_fence = False

    def flush():
        nonlocal buf
        if buf is not None and section:
            text = one_line(" ".join(buf))
            if text:
                criteria.append(Criterion(section, text))
        buf = None

    def close_section():
        if section and bullets_in_section == 0:
            prose.append(section)

    for raw in body.splitlines():
        if raw.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            if buf is not None:
                flush()
            continue
        if in_fence:
            continue
        h = HEADING.match(raw)
        if h:
            level, title = len(h.group(1)), one_line(h.group(2))
            if section and level <= section_level:
                flush()
                close_section()
                section = None
            if section is None and title in wanted:
                section, section_level, bullets_in_section = title, level, 0
            elif section is not None:
                flush()  # a sub-heading inside a wanted section ends the bullet
            continue
        if section is None:
            continue
        b = BULLET.match(raw)
        if b and len(b.group(1)) == 0:
            flush()
            buf = [b.group(2)]
            bullets_in_section += 1
        elif buf is not None and raw.strip() and (raw.startswith((" ", "\t")) or b):
            buf.append(b.group(2) if b else raw.strip())
        elif buf is not None and raw.strip() == "":
            continue
        elif buf is not None:
            flush()  # an unindented paragraph ends the bullet
    flush()
    close_section()
    return criteria, prose


def links_of(body: str, spec_path: str, source: pathlib.Path) -> list[str]:
    """Repo-relative targets of relative Markdown links that resolve to a file."""
    base = pathlib.PurePosixPath(spec_path).parent
    out = set()
    for target in LINK.findall(body):
        if re.match(r"^[a-z]+:", target) or target.startswith("#"):
            continue
        target = target.split("#", 1)[0]
        if not target:
            continue
        parts = []
        for p in (base / target).parts:
            if p == "..":
                if parts:
                    parts.pop()
            elif p != ".":
                parts.append(p)
        rel = "/".join(parts)
        if (source / rel).is_file():
            out.add(rel)
    return sorted(out)


def read_specs(source: pathlib.Path, specs_dir: str, wanted: set[str]):
    specs: list[Spec] = []
    skipped: list[tuple[str, str]] = []
    for f in sorted((source / specs_dir).rglob("*.md")):
        rel = f.relative_to(source).as_posix()
        data = f.read_bytes()
        parsed = frontmatter(data.decode("utf-8"))
        if parsed is None:
            skipped.append((rel, "no leading frontmatter"))
            continue
        meta, body = parsed
        if not meta.get("title"):
            skipped.append((rel, "frontmatter has no title"))
            continue
        if any("{{" in str(v) for v in meta.values()):
            skipped.append((rel, "frontmatter holds template placeholders"))
            continue
        criteria, prose = parse_body(body, wanted)
        specs.append(Spec(rel, blob_id(data), meta, criteria, links_of(body, rel, source), prose))
    return specs, skipped


# ── keys ──────────────────────────────────────────────────────────────────────

def read_ledger(path: pathlib.Path) -> list[tuple[str, str, str, str]]:
    if not path.exists():
        return []
    rows = []
    for n, line in enumerate(path.read_text().splitlines()[1:], start=2):
        cols = line.split("\t")
        if len(cols) != 4 or not cols[0].startswith(KEY_PREFIX):
            sys.exit(f"scope_to_ttl: {path}:{n} is not a ledger row: {line!r}")
        rows.append(tuple(cols))
    keys = [r[0] for r in rows]
    if len(keys) != len(set(keys)):
        sys.exit(f"scope_to_ttl: {path} assigns a key twice — the ledger was edited by hand")
    return rows


def assign_keys(specs: list[Spec], ledger, first_seen: str):
    by_identity = {(doc, sha): key for key, doc, sha, _ in ledger}
    next_n = max((int(k[len(KEY_PREFIX):]) for k, *_ in ledger), default=0) + 1
    new_rows = []
    assigned: dict[tuple[str, str], str] = {}
    for spec in specs:
        for c in spec.criteria:
            ident = (spec.path, c.sha)
            if ident in assigned:
                continue  # the same sentence twice in one spec is one claim
            key = by_identity.get(ident)
            if key is None:
                key = f"{KEY_PREFIX}{next_n:04d}"
                next_n += 1
                new_rows.append((key, spec.path, c.sha, first_seen))
                by_identity[ident] = key
            assigned[ident] = key
    live = set(assigned.values())
    retired = [row for row in ledger if row[0] not in live]
    return assigned, new_rows, retired


def read_aliases(path: pathlib.Path, ledger, assigned) -> dict[str, tuple[str, str, str]]:
    """retired key -> (successor, decided_by, reason), refused unless coherent."""
    if not path.exists():
        return {}
    lines = path.read_text().splitlines()
    if not lines or lines[0] != ALIAS_HEADER:
        sys.exit(f"scope_to_ttl: {path} must start with the header {ALIAS_HEADER!r}")
    known = {row[0] for row in ledger}
    live = set(assigned.values())
    aliases: dict[str, tuple[str, str, str]] = {}
    for n, line in enumerate(lines[1:], start=2):
        if not line.strip():
            continue
        cols = line.split("\t")
        where = f"scope_to_ttl: {path}:{n}"
        if len(cols) != 4 or not all(c.strip() for c in cols):
            sys.exit(f"{where}: an alias needs a retired key, a successor, who decided, and why")
        old, new, by, reason = (c.strip() for c in cols)
        for k in (old, new):
            if k not in known:
                sys.exit(f"{where}: {k} is not in keys.tsv")
        if old == new:
            sys.exit(f"{where}: {old} cannot replace itself")
        if old in live:
            sys.exit(f"{where}: {old} is still live; only a retired key can be replaced")
        if old in aliases:
            sys.exit(f"{where}: {old} already has a successor ({aliases[old][0]})")
        aliases[old] = (new, by, reason)
    return aliases


# ── emitting ──────────────────────────────────────────────────────────────────

def esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "x"


def modality_of(text: str):
    for pat, mod in MODALITY_PATTERNS:
        if pat.search(text):
            return mod, True
    return "MUST", False


def emit(specs, skipped, assigned, retired, tree: str, repo: str, wanted, aliases=None):
    aliases = aliases or {}
    replaces: dict[str, list[str]] = {}
    for old, (new, _by, _why) in aliases.items():
        replaces.setdefault(new, []).append(old)

    def lineage(key: str) -> str:
        out = "".join(f"\n    dcterms:replaces scs:{o.lower()} ;" for o in sorted(replaces.get(key, [])))
        if key in aliases:
            out += f"\n    dcterms:isReplacedBy scs:{aliases[key][0].lower()} ;"
        return out
    disciplines = sorted({slug(s.meta.get("type", "") or "unassigned") for s in specs} | {"unassigned"})
    imported_paths = {s.path for s in specs}

    d = ["""# disciplines.ttl — GENERATED by tools/import/scope_to_ttl.py. Do not hand-edit.
#
# The specifications' own `type:` frontmatter, used verbatim as disciplines. A
# conflict is interesting when its parties differ here; inventing a taxonomy
# would produce cross-discipline conflicts that are artifacts of the importer.

@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix au:   <https://aion.savvi.io/ontology/authoring#> .
@prefix scs:  <https://aion.savvi.io/corpus/scope#> .
"""]
    for disc in disciplines:
        d.append(f'scs:discipline-{disc} a au:Discipline ; rdfs:label "{esc(disc)}" .')
    disciplines_text = "\n".join(d) + "\n"

    n_claims = len(set(assigned.values()))
    c = [f"""# corpus.ttl — GENERATED by tools/import/scope_to_ttl.py. Do not hand-edit.
#
# Scope specifications ({repo}) as claims.
#
# Source tree: git tree {tree} (`git rev-parse <commit>:specs` in the source)
#   Content-addressed on purpose: a source commit that does not touch specs/ is
#   not drift. Each document also carries its own git blob id.
#
# {len(specs)} specifications, {n_claims} criteria, {len(retired)} retired keys.
# Requirement-bearing headings: {", ".join(wanted)}.
#
# ⚠ EVERY claim here is at au:R0, and none carries rfc:provenBy. A spec marked
# `implemented` is its author's statement, recorded as scs:authoredStatus; it is
# not evidence and moves nothing on the ladder; so is a ticked task-list box
# (scs:authoredChecked). Implementation links are
# candidates for an evidence check, not evidence.
#
# Keys (SC-NNNN) come from keys.tsv, an append-only ledger: a durable ID is not
# the text. Retired keys are tombstoned below, never dropped or reused.

@prefix rdfs:    <http://www.w3.org/2000/01/rdf-schema#> .
@prefix rfc:     <https://aion.savvi.io/ontology/rfc#> .
@prefix au:      <https://aion.savvi.io/ontology/authoring#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix scs:     <https://aion.savvi.io/corpus/scope#> .
"""]

    n_unconfirmed = 0
    unresolved = 0
    for spec in specs:
        doc = f"scs:doc-{slug(spec.path.removesuffix('.md'))}"
        disc = slug(spec.meta.get("type", "") or "unassigned")
        lines = [
            f"{doc} a rfc:Document",
            "    rfc:documentProfile rfc:PlainDocument",
            f'    rfc:rfcId "{esc(spec.path)}"',
            f'    rfc:title "{esc(one_line(spec.meta["title"]))}"',
            f'    rdfs:label "{esc(one_line(spec.meta["title"]))}"',
            f'    dcterms:identifier "{esc(spec.path)}"',
            f'    dcterms:source "{esc(repo)}"',
            f'    scs:gitBlob "{spec.blob}"',
        ]
        for field, pred in (("status", "scs:authoredStatus"), ("type", "scs:authoredType"),
                            ("owner", "scs:authoredOwner"), ("updated", "scs:authoredUpdated")):
            if spec.meta.get(field) and isinstance(spec.meta[field], str):
                lines.append(f'    {pred} "{esc(spec.meta[field])}"')
        related = spec.meta.get("related") or []
        if isinstance(related, str):
            related = [related]
        for r in sorted(set(related)):
            r = r.strip()
            if r in imported_paths:
                lines.append(f"    rfc:references scs:doc-{slug(r.removesuffix('.md'))}")
            else:
                unresolved += 1
                lines.append(f'    scs:unresolvedRelated "{esc(r)}"')
        for link in spec.links:
            if link not in imported_paths and not link.startswith("specs/"):
                lines.append(f'    scs:implementationLink "{esc(link)}"')
        for p in spec.prose_sections:
            lines.append(f'    scs:proseOnlySection "{esc(p)}"')
        sections = []
        for c_ in spec.criteria:
            if c_.section not in sections:
                sections.append(c_.section)
        for i, title in enumerate(sections, start=1):
            lines.append(f"    rfc:hasSection {doc}--s{i}")
        c.append("\n" + " ;\n".join(lines) + " .")

        emitted = set()
        for i, title in enumerate(sections, start=1):
            keys = []
            for c_ in spec.criteria:
                if c_.section == title:
                    k = assigned[(spec.path, c_.sha)]
                    if k not in keys:
                        keys.append(k)
            members = " ,\n        ".join(f"scs:{k.lower()}" for k in keys)
            c.append(f"""
{doc}--s{i} a rfc:Section ;
    rfc:sectionNumber "{i}" ;
    rfc:title "{esc(title)}" ;
    rfc:containsRule {members} .""")
        for c_ in spec.criteria:
            k = assigned[(spec.path, c_.sha)]
            if k in emitted:
                continue
            emitted.add(k)
            mod, confirmed = modality_of(c_.text)
            ticked = ("" if c_.checked is None
                      else f"\n    scs:authoredChecked {'true' if c_.checked else 'false'} ;")
            if not confirmed:
                n_unconfirmed += 1
            stall = (
                "modality-unstated: the criterion states no modal verb, so rfc:MUST is a placeholder awaiting a person"
                if not confirmed
                else "not-decomposed: modality was pattern-matched from the criterion text and nobody has confirmed it; no terms grounded, so nothing can be checked yet"
            )
            c.append(f"""
scs:{k.lower()} a rfc:NormativeStatement ;
    rfc:modality rfc:{mod} ;
    rfc:predicate "{esc(c_.text)}" ;
    rdfs:label "{k}" ;{ticked}{lineage(k)}
    au:discipline scs:discipline-{disc} ;
    au:rung au:R0 ;
    au:stalledOn "{esc(stall)}" .""")

    for key, docpath, _sha, first_seen in retired:
        if key in aliases:
            succ, by, why = aliases[key]
            stall = f"retired: reworded; {by} recorded {succ} as its successor ({why})"
        else:
            stall = "retired: no current criterion in the source has this text at this path"
        c.append(f"""
scs:{key.lower()} a rfc:NormativeStatement ;
    rfc:modality rfc:MUST ;
    rfc:predicate "RETIRED — the criterion this key named (first seen at {esc(first_seen)}) is no longer present in {esc(docpath)}. Tombstoned so the key is never reused." ;
    rdfs:label "{key}" ;{lineage(key)}
    au:discipline scs:discipline-unassigned ;
    au:rung au:R0 ;
    au:demotedBy scs:retirement ;
    au:stalledOn "{esc(stall)}" .""")
    if retired:
        c.append("""
scs:retirement a au:Proposal ;
    au:proposalId "p:scope-import-retirements" ;
    au:surface au:Ingest ;
    au:intent "Tombstone keys whose criteria are no longer present in the source." ;
    au:verdict au:Admitted .""")

    corpus_text = "\n".join(c) + "\n"
    stats = {
        "specifications": len(specs),
        "criteria": n_claims,
        "retired keys": len(retired),
        "aliases": len(aliases),
        "modality unstated": n_unconfirmed,
        "unresolved related": unresolved,
        "skipped files": len(skipped),
        "specs without criteria": sum(1 for s in specs if not s.criteria),
        "prose-only criteria sections": sum(len(s.prose_sections) for s in specs),
    }
    return disciplines_text, corpus_text, stats


# ── main ──────────────────────────────────────────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", required=True, help="a local checkout of the Scope-managed repository")
    ap.add_argument("--out", required=True, help="the corpus directory to write, e.g. corpus/scope")
    ap.add_argument("--specs-dir", default="specs")
    ap.add_argument("--repo", default="github.com/mattmarshall/scope",
                    help="how the corpus names the source repository (never a credentialed URL)")
    ap.add_argument("--section", action="append",
                    help=f"a requirement-bearing heading (repeatable; default: {', '.join(DEFAULT_SECTIONS)})")
    ap.add_argument("--allow-dirty", action="store_true",
                    help="import uncommitted changes under specs/ (the tree id then names no commit)")
    ap.add_argument("--check", action="store_true",
                    help="do not write; exit non-zero if the committed corpus or keys have drifted")
    args = ap.parse_args()

    source = pathlib.Path(args.source).resolve()
    out = pathlib.Path(args.out)
    wanted = tuple(args.section or DEFAULT_SECTIONS)

    dirty = git(source, "status", "--porcelain", "--", args.specs_dir)
    if dirty and not args.allow_dirty:
        sys.exit(f"scope_to_ttl: {source}/{args.specs_dir} has uncommitted changes; "
                 "commit them or pass --allow-dirty")
    tree = git(source, "rev-parse", f"HEAD:{args.specs_dir}") + ("+dirty" if dirty else "")
    first_seen = f"tree:{tree}"

    specs, skipped = read_specs(source, args.specs_dir, set(wanted))
    if not specs:
        sys.exit("scope_to_ttl: no specifications with frontmatter under " + args.specs_dir)

    ledger_path = out / "keys.tsv"
    ledger = read_ledger(ledger_path)
    assigned, new_rows, retired = assign_keys(specs, ledger, first_seen)
    if not assigned:
        sys.exit("scope_to_ttl: parsed zero criteria — check --section against the specs' headings")

    aliases = read_aliases(out / "aliases.tsv", [*ledger, *new_rows], assigned)
    disciplines_text, corpus_text, stats = emit(specs, skipped, assigned, retired, tree,
                                                args.repo, wanted, aliases)
    ledger_text = LEDGER_HEADER + "".join("\t".join(r) + "\n" for r in [*ledger, *new_rows])

    if args.check:
        drift = []
        if new_rows:
            drift.append(f"keys.tsv: {len(new_rows)} criteria have no key yet")
        for name, fresh in (("disciplines.ttl", disciplines_text), ("corpus.ttl", corpus_text)):
            existing = out / name
            if not existing.exists():
                drift.append(f"{name}: missing")
            elif existing.read_text() != fresh:
                drift.append(f"{name}: differs from the source")
        if drift:
            for line in drift:
                print(f"DRIFT  {line}", file=sys.stderr)
            print("\nThe committed corpus no longer matches the source specifications. Re-run\n"
                  "without --check and review what changed: a criterion may have been added,\n"
                  "reworded (new key, old one retired) or removed.", file=sys.stderr)
            return 1
        print("ok    corpus matches the source specifications")
        return 0

    out.mkdir(parents=True, exist_ok=True)
    (out / "disciplines.ttl").write_text(disciplines_text)
    (out / "corpus.ttl").write_text(corpus_text)
    ledger_path.write_text(ledger_text)

    for k, v in stats.items():
        print(f"{k + ':':<30}{v}")
    print(f"{'new keys:':<30}{len(new_rows)}")
    print(f"{'source tree:':<30}{tree}")
    for path, why in skipped:
        print(f"skipped  {path}: {why}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
