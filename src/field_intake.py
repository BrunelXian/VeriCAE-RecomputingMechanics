"""Cooperative producer/receiver protocol for field_export_v1.

The operator controls the plan and the producer's two write-once records.
Workers may supply files only in their own output directory. A digest is not
authentication. Keep a trusted copy outside the worker's access boundary.
"""
import hashlib
import os
from uuid import uuid4

from .dispatch import now, parse_numeric, read_numeric
from .field_identity import Unverified, convention, enforce, require
from .hatchery import canonical
from .host import checked

RULE = "field_v1"
KIND = "field_export_v1"
IDENTITY = ("paper", "run", "claim", "task", "job", "instance", "attempt")


def sha(content):
    require(type(content) is bytes, "expected original bytes")
    return hashlib.sha256(content).hexdigest()


def _pin(obj):
    return sha(canonical(obj).encode("utf8"))


def _plan(h, ticket):
    require(ticket.get("receipt_check") == RULE and ticket["kind"] == KIND, "field ticket required")
    entry, = (i for i in ticket["inputs"] if i.get("name") == "field_plan")
    plan = h._verify(entry["path"], entry["sha256"], strict=True)
    require(type(plan) is dict and set(plan) == {
        "case", "model", "version", "source_sha256", "converted_sha256",
        "constraints", "loads", "field"}, "incomplete field plan")
    for key in ("case", "model", "version", "constraints", "loads"):
        require(type(plan[key]) is str and plan[key].strip(), "missing " + key)
    convention(plan["field"])
    return plan


def _folder(h, ticket):
    return h.base / "field-evidence" / _pin(ticket)


def producer_paths(ticket):
    folder = "field-evidence/" + _pin(ticket) + "/"
    return folder + "assignment.json", folder + "terminal.json"


def verify_archive(ticket, receipt, load):
    """Check even an obsolete field against the inputs from its own generation."""
    entry, = (i for i in ticket["inputs"] if i.get("name") == "field_plan")
    plan = load(entry["path"])
    binding, terminal = map(load, producer_paths(ticket))
    require(binding == _binding(ticket, plan) and terminal["assignment"] == _pin(binding),
            "wrong archived field assignment")
    require(terminal["exit"] == 0 and type(terminal["exit"]) is int and
            terminal["sha256"] == receipt["artifact_hashes"]["raw.json"], "invalid archived terminal")
    delivery = receipt["delivery"]
    values = load(ticket["write_scope"] + "/raw.json")
    report = enforce(plan["field"], terminal["reference"], values)
    require(canonical(values) == canonical(delivery["values"]) and delivery["status"] == "done"
            and values["header"]["units"] == delivery["units"]
            and delivery["evidence"]["field"] == {"terminal": _pin(terminal), "points": report},
            "wrong archived field evidence")


def _write_once(path, obj):
    """Install a fully written file. A crash before the link leaves only a private temp."""
    _write_bytes(path, canonical(obj).encode("utf8"))


def _write_bytes(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.parent.resolve() != path.parent or path.is_symlink():
        raise ValueError("unsafe evidence location")
    temp = path.with_name(".partial-" + uuid4().hex)
    with temp.open("xb") as f:
        f.write(body)
        f.flush()
        os.fsync(f.fileno())
    try:
        try:
            os.link(temp, path)
        except FileExistsError:
            require(path.read_bytes() == body, "different content under existing identity")
    finally:
        temp.unlink()


def _load(path):
    if not path.exists():
        raise Unverified("missing producer evidence: " + path.name)
    require(path.resolve() == path, "unexpected evidence location")
    return read_numeric(path)


def _binding(ticket, plan):
    return {"route": {k: ticket[k] for k in IDENTITY}, "ticket": _pin(ticket),
            "contract": _pin(plan), "inputs": ticket["inputs"]}


def prepare(h, ticket, source, converted):
    """Operator step before production. Both inputs must match the registered plan."""
    with h.tx():
        h.resolve(ticket)
        plan = _plan(h, ticket)
        require(sha(source) == plan["source_sha256"] and sha(converted) == plan["converted_sha256"],
                "original or converted input changed")
        binding = _binding(ticket, plan)
        _write_once(_folder(h, ticket) / "assignment.json", binding)
        return _pin(binding)


def complete(h, ticket, assignment, exported, independent, *, exit_code):
    """Trusted producer step at completion, before transferring exported bytes.

    The caller must observe the producing job and supply an independent recovery.
    Never issue this receipt retrospectively from files arriving at the receiver.
    """
    with h.tx():
        h.resolve(ticket)
        plan = _plan(h, ticket)
        folder = _folder(h, ticket)
        binding = _load(folder / "assignment.json")
        require(binding == _binding(ticket, plan) and _pin(binding) == assignment, "different assignment")
        require(type(exit_code) is int and exit_code == 0, "no successful terminal state")
        if independent is None:
            raise Unverified("no independent reference")
        terminal = {"assignment": assignment, "sha256": sha(exported),
                    "exit": exit_code, "reference": independent}
        _write_once(folder / "terminal.json", terminal)
        return _pin(terminal)


def _check(h, ticket, raw):
    plan = _plan(h, ticket)
    folder = _folder(h, ticket)
    binding = _load(folder / "assignment.json")
    terminal = _load(folder / "terminal.json")
    require(binding == _binding(ticket, plan) and terminal.get("assignment") == _pin(binding),
            "producer record belongs to another ticket or version")
    require(type(terminal.get("exit")) is int and terminal["exit"] == 0, "invalid producer status")
    require(sha(raw) == terminal.get("sha256"), "different result bytes")
    values = parse_numeric(raw.decode("utf-8-sig"))
    report = enforce(plan["field"], terminal.get("reference"), values)
    return values, {"terminal": _pin(terminal), "points": report}


def verify(h, ticket, delivery):
    """Called from the mandatory Hatchery.submit rule and downstream reads."""
    raw = checked(h.base, ticket["write_scope"] + "/raw.json").read_bytes()
    values, evidence = _check(h, ticket, raw)
    require(canonical(values) == canonical(delivery["values"]) and delivery["status"] == "done"
            and values["header"]["units"] == delivery["units"]
            and delivery["evidence"].get("field") == evidence, "field receipt differs from evidence")
    return RULE


def receive(h, ticket, exported):
    """Read an untrusted transport file as bytes. No trust is placed in its name.

    Raises Unverified for missing/ambiguous evidence and ValueError for conflicts.
    Only Hatchery.submit promotes an attempt. The ledger is the source of truth.
    """
    with h.tx():
        out = h.output_directory(ticket)
        values, evidence = _check(h, ticket, exported)
        delivery = dict({k: ticket[k] for k in IDENTITY}, at=now(), status="done", values=values,
                        units=values["header"]["units"], method=KIND, artifacts=["raw.json"],
                        gaps=[], anomalies=[], assumptions=["trusted producer and independent recovery"],
                        hypothesis="position-bound recovery", next="compare under the case protocol",
                        commands=[{"argv": ["src.field_intake.receive"], "exit_code": 0,
                                   "scope": "in-process field check"}],
                        evidence={"field": evidence, "raw_sha256": sha(exported), "inputs": ticket["inputs"]})
        _write_bytes(out / "raw.json", exported)
        if (out / "delivery.json").exists():
            previous = read_numeric(out / "delivery.json")
            delivery["at"] = previous.get("at")
        _write_once(out / "delivery.json", delivery)
    return h.submit(ticket["task"], ticket["instance"])
