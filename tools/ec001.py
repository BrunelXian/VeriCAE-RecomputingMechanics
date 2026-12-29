"""Small off-line handoff: a new directory, synthetic data and no numerical solver."""
import argparse
import copy
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from src import field_intake as intake
from src.dispatch import write
from src.hatchery import Hatchery
from src.scientific import assess


def specimen():
    source = b"plate;left=fixed;edge=3 N"
    encoded = b"mesh version one"
    header = dict(part="flat", step="tension", frame="last", solver="synthetic",
                  exporter="lab-v1", element_type="two-point",
                  components=["axial", "shear"], units={"axial": "MPa", "shear": "MPa"})
    field = dict(header=header, elements=[17], points={"1": [-0.5], "2": [0.5]},
                 atol=1.e-8, rtol=0)
    plan = dict(case="example", model="plane", version="v1", loads="edge=3 N",
                constraints="left=fixed", source_sha256=intake.sha(source),
                converted_sha256=intake.sha(encoded), field=field)
    # The witness and measured export have different order and precision.
    witness = dict(header=copy.deepcopy(header), rows=[[17, 1, [-0.5], [6, 2]],
                                                     [17, 2, [0.5], [9, 3]]])
    observed = dict(header=copy.deepcopy(header), rows=[[17, 2, [0.5], [9.000000001, 3]],
                                                       [17, 1, [-0.5], [6, 2]]])
    return plan, source, encoded, witness, observed


def run(root):
    plan, source, encoded, witness, observed = specimen()
    export = json.dumps(observed, allow_nan=False).encode()
    with Hatchery.create(root, "Sample", "offline", "axial") as h:
        h.put("field_plan", plan)
        h.plan([dict(id="field", kind=intake.KIND, objective="check the last frame",
                     uses=["field_plan"], receipt_check=intake.RULE)], "synthetic handoff")
        ticket = h.claim("field")
        assignment = intake.prepare(h, ticket, source, encoded)
        terminal = intake.complete(h, ticket, assignment, export, witness, exit_code=0)
        wrong = export.replace(b"9.000000001", b"8.000000001")
        try:
            intake.receive(h, ticket, wrong)
        except ValueError as error:
            rejection = str(error)
            if rejection != "different result bytes":
                raise
        else:
            raise RuntimeError("wrong delivery admitted")
        official = intake.receive(h, ticket, export)
        record = h.result("field")
        peak = max(row[3][0] for row in record["values"]["rows"])
        decision = assess(prediction=str(peak), reference="9", observable="maximum axial stress",
                          unit="MPa", tolerance="0.001", scale="absolute", provenance="verified",
                          source="synthetic control, before change")
        if decision["comparison"] != "compatible":
            raise RuntimeError("unexpected comparison")
        before = h.snapshot()
        write(root/"before.json", before)
        updated = dict(plan, version="v2", loads="edge=4 N",
                       source_sha256=intake.sha(b"plate;left=fixed;edge=4 N"),
                       converted_sha256=intake.sha(b"mesh version two"))
        h.put("field_plan", updated, "edge load changed")
        try:
            h.result("field")
        except ValueError as error:
            if str(error) != "no current result":
                raise
        else:
            raise RuntimeError("superseded result still visible")
        errors = h.verify()
        if errors:
            raise RuntimeError(errors)
        write(root/"after.json", h.snapshot())
        result = dict(assignment=assignment, terminal=terminal, original_receipt=official,
                      ticket=ticket["ticket_path"], input_version=ticket["inputs"][0]["version"],
                      rejected=rejection, prior_decision=decision, current_result=None,
                      after_change=h.snapshot()["status"]["field"], replay_errors=errors)
        write(root/"decision.json", result)
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="new directory, must not exist")
    args = parser.parse_args()
    parent = ROOT / "runs"
    if args.out is None:
        parent.mkdir(exist_ok=True)
        folder = Path(tempfile.mkdtemp(prefix="handoff-", dir=parent))
    else:
        folder = args.out.resolve()
        folder.mkdir(parents=True, exist_ok=False)
    summary = run(folder)
    print("Prior decision:", summary["prior_decision"]["comparison"])
    print("Rejected:", summary["rejected"])
    print("After revision:", summary["after_change"], "current result:", summary["current_result"])
    print(folder / "decision.json")
