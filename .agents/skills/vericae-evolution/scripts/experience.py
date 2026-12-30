"""Offline evidence lookup. Only explicit private commands write files."""
import argparse
from datetime import datetime, timezone, date
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[4]
SOURCE = "docs/evolution/experience.json"
TEXT = "question trigger scope exclude check failure control review rollback open".split()
LINKS = ("depends", "replaces", "conflicts")
FIELDS = set(TEXT + list(LINKS) + "id rev aliases tech status evidence owner visibility valid_until".split())
STATES = {"limited", "approved", "hint", "candidate", "conflict", "expired", "refuted", "replaced"}
PRIVATE = {"question", "source", "scope", "failure", "control", "check", "result", "decision", "reason"}
BLIND = {"view": "blind", "status": "no_safe_hint", "hits": []}


def require(value, reason):
    if not value:
        raise ValueError(reason)


def unique(pairs):
    result = {}
    for name, value in pairs:
        require(name not in result, "duplicate JSON key")
        result[name] = value
    return result


def read(file):
    return json.loads(file.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def norm(s):
    return " ".join(unicodedata.normalize("NFKC", s).casefold().split())


def literal(s):
    return isinstance(s, str) and bool(s.strip())


def public(name):
    require(isinstance(name, str) and re.fullmatch(
        r"(?:docs/(?:evolution|case-studies|technology)|reports/run001|tests|tools|src)/"
        r"[A-Za-z0-9_./-]+\.(?:md|json|csv|py)", name), "unsafe evidence path")
    require(all(part not in ("", ".", "..") and not part.endswith(".")
                for part in name.split("/")), "invalid path segment")
    path = ROOT / name
    require(path.resolve() == path, "redirected evidence")
    return path


def verify(item):
    required = {"file", "anchor", "sha256", "version"}
    require(isinstance(item, dict) and item.keys() == required and
            all(literal(s) for s in item.values()), "bad evidence fields")
    require(re.fullmatch("[0-9a-f]{64}", item["sha256"]), "bad evidence digest")
    path = public(item["file"])
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return "missing"
    if digest(raw) != item["sha256"]:
        return "changed"
    if item["anchor"] not in raw.decode("utf-8"):
        return "anchor_missing"
    return None


def acyclic(graph):
    done = set()
    def visit(node, chain):
        require(node not in chain, "cycle at " + node)
        if node not in done:
            for other in graph[node]:
                visit(other, chain | {node})
            done.add(node)
    for node in graph:
        visit(node, set())


def catalogue():
    data = read(public(SOURCE))
    require(set(data) == {"schema", "version", "records"} and data["schema"] == 1
            and type(data["schema"]) is int and literal(data["version"])
            and isinstance(data["records"], list) and data["records"], "invalid catalogue")
    tech = {r["id"] for r in read(public("docs/technology/registry.json"))["records"]}
    rows, reasons, superseded, seen = {}, {}, {}, set()
    today = datetime.now(timezone.utc).date()
    for row in data["records"]:
        require(isinstance(row, dict) and row.keys() == FIELDS, "bad record fields")
        require(re.fullmatch(r"EX-[0-9]{3,}", row["id"]) and type(row["rev"]) is int
                and row["rev"] > 0, "bad id or revision")
        key = f"{row['id']}@{row['rev']}"
        require(key not in rows, "duplicate revision " + key)
        require(all(literal(row[f]) for f in TEXT) and row["status"] in STATES
                and row["visibility"] == "public" and row["owner"] == "evolution_chamber",
                "bad text, owner or state " + key)
        for field in (*LINKS, "aliases", "tech"):
            values = row[field]
            require(isinstance(values, list) and all(literal(v) for v in values)
                    and len(set(values)) == len(values), "bad list " + key + "/" + field)
        require(row["aliases"] and row["tech"] and set(row["tech"]) <= tech, "unknown TECH or no aliases " + key)
        # Search folding would conflate e.g. MPa/mPa, m²/m2 and spacing in units.
        signature = tuple(row[f] for f in ("question", "trigger", "scope", "exclude",
                                            "check", "failure", "control"))
        require((signature, row["rev"]) not in seen, "duplicate content " + key)
        seen.add((signature, row["rev"]))
        rows[key], reasons[key] = row, []
        if row["status"] not in ("limited", "approved", "hint"):
            reasons[key].append(row["status"])
        if row["valid_until"] is not None and date.fromisoformat(row["valid_until"]) < today:
            reasons[key].append("expired")
        require(isinstance(row["evidence"], list) and row["evidence"], "missing evidence " + key)
        for proof in row["evidence"]:
            issue = verify(proof)
            if issue:
                reasons[key].append(issue + ":" + proof["file"])
    graph = {}
    for key, row in rows.items():
        if row["rev"] > 1:
            require(f"{row['id']}@{row['rev']-1}" in row["replaces"], "missing prior revision " + key)
        targets = [v for field in LINKS for v in row[field]]
        require(len(set(targets)) == len(targets) and key not in targets and set(targets) <= rows.keys(),
                "invalid related revision " + key)
        graph[key] = row["depends"] + row["replaces"]
        for target in row["replaces"]:
            require(target not in superseded and rows[target]["status"] == "replaced",
                    "missing or ambiguous retirement " + target)
            superseded[target] = key
        for target in row["conflicts"]:
            reasons[key].append("conflict:" + target)
            reasons[target].append("conflict:" + key)
    acyclic(graph)
    for key, row in rows.items():
        require(row["status"] != "replaced" or key in superseded, "missing successor " + key)
    # A changed proof or a downgraded prerequisite invalidates every dependent recommendation.
    changed = True
    while changed:
        changed = False
        for key, row in rows.items():
            for target in row["depends"]:
                reason = "blocked_by:" + target
                if (reasons[target] or rows[target]["status"] == "hint") and reason not in reasons[key]:
                    reasons[key].append(reason)
                    changed = True
    return data["version"] + ":" + digest(canonical(data)), rows, reasons, superseded


def matches(text, phrase):
    term = norm(phrase)
    if term.isascii():
        return re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text) is not None
    return term in text


def lookup(args, version, rows, reasons, successors):
    text = norm(args.question)
    require(text, "empty question")
    hits = {}
    for key, row in rows.items():
        words = [key, row["id"], row["question"], *row["tech"], *row["aliases"]]
        found = [w for w in words if matches(text, w)]
        if found:
            hits[key] = found
    # Keep a dissenting record visible even when it uses a different vocabulary.
    for key, row in rows.items():
        for target in row["conflicts"]:
            if key in hits or target in hits:
                hits.setdefault(key, ["conflict"])
                hits.setdefault(target, ["conflict"])
    results = []
    for key in sorted(hits, key=lambda k: (-len(hits[k]), k)):
        row = rows[key]
        use = "withheld" if reasons[key] else row["status"]
        results.append(dict(row, key=key, matched=hits[key], use=use, issues=reasons[key],
                            successor=successors.get(key)))
    pending = []
    if args.view == "internal":
        for ident, record in private_records(storage(args)).items():
            if record["state"] == "withdrawn":
                continue
            if any(matches(text, word) for word in [ident, record["entry"]["question"]]):
                pending.append(record)
    elif args.store:
        raise ValueError("private store requires internal view")
    state = "hit" if results or pending else "no_match"
    receipt = dict(stage=args.stage, view=args.view, index=version, status=state,
                   hits=[r["key"] for r in results] + [p["id"] for p in pending],
                   adopt=args.adopt, decline=args.decline, plan=args.plan)
    return dict(status=state, receipt=receipt, hits=results, private=pending,
                next="核对适用域和禁用条件，先跑最小对照。" if state == "hit" else
                "缺可核条目。补观测量、单位与前提，只改一个输入做正反对照。")


def storage(args):
    require(args.store, "an explicit private directory is required")
    path = Path(args.store)
    require(path.is_absolute() and path.resolve() == path and not path.is_relative_to(ROOT)
            and path.is_dir(), "use an existing absolute private directory outside this clone")
    return path


def entry_id(entry, *, legacy=False):
    require(isinstance(entry, dict) and entry.keys() == PRIVATE
            and all(literal(value) for value in entry.values()), "invalid candidate fields")
    if legacy:
        # Only verify old filenames. This lossy format cannot establish original spelling.
        return "C-" + digest(canonical({k: norm(v) for k, v in entry.items()}))
    return "C-v2-" + digest(canonical(entry))


def private_records(path):
    result = {}
    for file in sorted(path.glob("C-*.json")):
        require(file.resolve() == file, "redirected candidate")
        ident, *suffix = file.stem.split(".")
        require(re.fullmatch("C-(v2-)?[0-9a-f]{64}", ident), "invalid file id")
        data = read(file)
        if not suffix:
            legacy = not ident.startswith("C-v2-")
            require(entry_id(data, legacy=legacy) == ident, "candidate mismatch")
            result[ident] = dict(id=ident, state="candidate", entry=data,
                                 identity="legacy_lossy" if legacy else "exact_v2")
        else:
            require(ident in result and suffix in (["review"], ["withdraw"])
                    and set(data) == {"by", "reason"} and all(literal(v) for v in data.values()),
                    "invalid event")
            result[ident][suffix[0]] = data
            result[ident]["state"] = "withdrawn" if suffix == ["withdraw"] else "reviewed_hint"
    return result


def record_event(args):
    path = storage(args)
    records = private_records(path)
    if args.command == "submit":
        file = Path(args.file)
        require(file.is_absolute() and file.resolve() == file and file.parent == path, "use an input in the store")
        payload = read(file)
        ident = stem = entry_id(payload)
        # A true retry may already be logged under a v1 key, including after withdrawal.
        for previous, record in records.items():
            if record["entry"] == payload:
                return dict(id=previous, created=False, state=record["state"],
                            identity=record["identity"])
    else:
        ident = args.id
        require(ident in records and literal(args.by) and literal(args.reason), "bad event")
        stem = ident + "." + args.command
        payload = dict(by=args.by, reason=args.reason)
        require(args.command != "review" or records[ident]["state"] != "withdrawn", "withdrawn")
    file = path / (stem + ".json")
    try:
        with file.open("xb") as stream:
            stream.write(canonical(payload) + b"\n")
        created = True
    except FileExistsError:
        require(file.resolve() == file and read(file) == payload, "event already sealed")
        created = False
    saved = private_records(path)[ident]
    return dict(id=ident, created=created, state=saved["state"], identity=saved["identity"])


def main(argv):
    # Route before parsing questions, validating arguments or looking up any files.
    if any(x in ("blind", "--view=blind", "--stage=blind", "prefreeze", "--stage=prefreeze")
           for x in argv):
        return BLIND, 0
    parser = argparse.ArgumentParser(allow_abbrev=False)
    subs = parser.add_subparsers(dest="command", required=True)
    subs.add_parser("check")
    subs.add_parser("index")
    q = subs.add_parser("query", allow_abbrev=False)
    q.add_argument("question")
    q.add_argument("--view", choices=["public", "internal", "blind"], default="public")
    q.add_argument("--stage", choices=["selection", "diagnosis", "review", "close", "release",
                                       "prefreeze", "blind"], default="diagnosis")
    q.add_argument("--store")
    for option in ("adopt", "decline", "plan"):
        q.add_argument("--" + option, default="待填写")
    for op in ("submit", "review", "withdraw"):
        cmd = subs.add_parser(op, allow_abbrev=False)
        cmd.add_argument("--store", required=True)
        cmd.add_argument("file" if op == "submit" else "id")
        if op != "submit":
            cmd.add_argument("--by", required=True)
            cmd.add_argument("--reason", required=True)
    args = parser.parse_args(argv)
    if args.command in {"submit", "review", "withdraw"}:
        return record_event(args), 0
    version, rows, reasons, successors = catalogue()
    if args.command == "query":
        return lookup(args, version, rows, reasons, successors), 0
    issues = {k: v for k, v in reasons.items() if v}
    drift = any(s.startswith(("missing:", "changed:", "anchor_missing:"))
                for problems in issues.values() for s in problems)
    out = dict(index=version, count=len(rows), withheld=issues, successors=successors)
    if args.command == "index":
        out["summary"] = [dict(key=k, question=r["question"], trigger=r["trigger"],
                               use="withheld" if reasons[k] else r["status"]) for k, r in rows.items()]
    return out, 1 if drift else 0


if __name__ == "__main__":
    try:
        result, code = main(sys.argv[1:])
    except (ValueError, KeyError, OSError, TypeError, RecursionError) as exc:
        result, code = {"status": "invalid", "error": str(exc)}, 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(code)
