"""Check the fixed public observations, then optionally exercise one changed reference."""
from __future__ import annotations

import argparse
from decimal import Decimal
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.edition import STUDY_ID
from src.scientific import spectral_assessment


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def validate(summary):
    """Reconcile the batch summary with the receipt, reference and exit evidence."""
    file = Path(summary).resolve()
    s = read(file)
    path = file.parent
    require(s["study_id"] == STUDY_ID and s["batch"] == path.name, "study or batch mismatch")
    require(s["workflow_ok"] is True, "workflow incomplete")
    require(s["source"] == {f.name: digest(f) for f in (ROOT/"src").glob("*.py")}, "wrong source version")
    checks = read(path/"input-check.json")
    require(not checks["changed"] and len(checks["files"]) == 6, "missing input checks")
    for key, value in checks["files"].items():
        require(value["matched"] and value["bytes_sha256"] == digest(ROOT/"inputs"/(key+".json")),
                "input mismatch " + key)
    require(s["input_check"]["sha256"] == digest(path/"input-check.json"), "changed input receipt")

    def receipt(folder, task):
        files = list((path/folder/"results"/task).glob("*.json"))
        require(len(files) == 1, "expected one receipt for " + task)
        return read(files[0])["delivery"]

    b = s["beam"]
    for label, group, expected in [("normal", "normal", False), ("control", "control", True),
                                    ("changed", "variant", False)]:
        row = b[label]
        compare = receipt("B01/"+group, "compare")
        require(row["measures"] == compare["values"] and row["trigger"] is expected, group)
        require(compare["status"] == row["status"]["compare"] == ("failed" if expected else "done"),
                group + " first comparison")
        require(row["measures"]["force"]["ok"] and row["measures"]["moment"]["ok"], "equilibrium")
        require(row["measures"]["tip"]["ok"] is (not expected), "tip decision")
        require(len(row["status"]) == (7 if expected else 3), group + " task count")
    normal = b["normal"]["measures"]["tip"]["observed"]
    control = b["control"]
    swapped = control["measures"]["tip"]["observed"]
    corrected = control["corrected"]["tip"]["observed"]
    require(math.isclose(normal, 5.580357142857143) and math.isclose(swapped, 4*normal)
            and math.isclose(corrected, normal), "B01 tip values")
    fixed = receipt("B01/control", "recheck")
    require(fixed["status"] == control["status"]["recheck"] == "done" and
            fixed["values"] == control["corrected"], "repair must use a new receipt")
    require(s["heat"]["status"]["compare"] == "done" and
            s["heat"]["measures"] == receipt("B02/heat", "compare")["values"], "heat balance")
    require(all(q["ok"] for q in s["heat"]["measures"].values()), "failed heat observation")
    require(s["heat"]["measures"]["T_right"]["observed"] == 330, "B02 temperature")

    for claim, expected in (("C1", 9), ("C2", 9)):
        actual = s["modal"][claim]
        first = receipt("P01/"+claim, "compare")
        require(actual["status"]["compare"] == first["status"] ==
                ("done" if claim == "C1" else "failed"), "numerical status " + claim)
        require(actual["measures"] == first["values"], "unmatched observation")
        protocol = read(ROOT/"inputs"/(claim+".json"))
        finding = spectral_assessment(first["values"], protocol)
        require(first["assessment"] == finding and first["next"] == finding["next"],
                "assessment differs from certified observations")
        target = [(group, i, x) for group in protocol["rows"]
                  for i, x in enumerate(group["target"], 1)]
        require(len(target) == actual["total"] == (9 if claim == "C1" else 15), "coverage")
        count = 0
        for (group, mode, reference), row in zip(target, first["values"], strict=True):
            require(all(group[k] == row[k] for k in ("mu", "gamma", "delta", "n")) and
                    mode == row["mode"] and reference == row["reference"], "wrong table cell")
            center = Decimal(str(reference))
            tol = Decimal("0.0000005")
            require(Decimal(str(protocol["atol"])) == tol and protocol["rtol"] == 0, "tolerance")
            cert = row["certificate"]
            lo, hi = Decimal(cert["lo"]), Decimal(cert["hi"])
            require(cert["certified"] and lo <= Decimal(str(row["observed"])) <= hi, "bracket")
            if center - tol <= lo <= hi <= center + tol:
                side = "inside"
            elif hi < center - tol:
                side = "below"
            elif lo > center + tol:
                side = "above"
            else:
                raise ValueError("unresolved print window")
            require(row["decision"] == side and row["ok"] is (side == "inside"), "wrong verdict")
            count += side == "inside"
        require(count == actual["passed"] == expected, "incorrect compatibility count")
    require(s["C3_print_intervals"] == [[0, 9, 3], [9, 9, 9], [9, 9, 9]], "truncation check")

    rec = s["recovery"]
    base = path/"B01/recovery"
    barrier = read(base/"barrier.json")
    exit_info = read(base/"confirmed-exit.json")
    require(rec == read(base/"recovery.json") and rec["ok"], "missing recovery receipt")
    require(exit_info["pid"] == barrier["pid"] != rec["restart_pid"] and
            exit_info["returncode"] == 73 and read(base/"restart-process.json")["exit_code"] == 0,
            "worker exit and restart")
    require(rec["attempts"] == {"reference": 1, "solve": 2, "compare": 1}, "duplicate work")
    require(rec["late_rejected"] and rec["recomputed_same_values"] and rec["first_receipt_unchanged"],
            "late delivery or changed receipt")
    ref, old, retry, compare = read(base/rec["snapshot"])["attempts"]
    require(barrier["before"]["attempts"][0] == ref and digest(base/ref["artifact"]) ==
            rec["first_receipt_hash"] == ref["digest"], "reference changed")
    require(old["instance"] == barrier["instance"] != retry["instance"] and old["obsolete"]
            and old["artifact"] is None and old["status"] == "interrupted"
            and retry["status"] == compare["status"] == "done", "incorrect recovery history")
    return s


def probe(s):
    """Change a copy of C1 after the baseline. Keep the new comparison under ignored runs/."""
    work = ROOT/"runs"/("probe-"+uuid4().hex[:12])
    work.mkdir(parents=True)
    spec = read(ROOT/"inputs/C1.json")
    before = spec["rows"][0]["target"][0]
    spec["rows"][0]["target"][0] = round(before + 0.001, 6)
    tmp = work/"probe.json"
    tmp.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf8")

    def cli(*args):
        cmd = [sys.executable, "-B", "-E", "-s", "-X", "utf8", "-m", "src.cli", *map(str, args)]
        return subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True,
                              encoding="utf8", timeout=90).stdout.strip()

    folder = Path(cli("import", "spectrum", tmp, "--root", work))
    require(folder.resolve().is_relative_to(work), "unexpected probe location")
    cli("run", folder)
    test = json.loads(cli("result", folder, "compare"))
    require(test["status"] == "failed" and test["next"] and len(test["anomalies"]) == 1,
            "single-mode alert absent")
    baseline = s["modal"]["C1"]["measures"]
    changed = test["values"]
    require([i for i, r in enumerate(changed) if r["ok"] is not True] == [0]
            and changed[1:] == baseline[1:] and changed[0]["mode"] == 1
            and changed[0]["observed"] == baseline[0]["observed"]
            and changed[0]["reference"] == spec["rows"][0]["target"][0]
            and test["anomalies"][0]["mode"] == 1, "perturbation was not isolated")
    receipt, = (folder/"results/compare").glob("*.json")
    require(read(receipt)["delivery"] == test, "probe receipt")
    finding = test["assessment"]
    require(finding == spectral_assessment(changed, spec) and
            finding["facts"]["different"] == 1 and finding["cause"] == "undetermined" and
            finding["next"] == test["next"] and "转录" in test["next"],
            "probe assigned a cause without independent evidence")
    # Only this controlled pair identifies a changed reference. A lone
    # comparison would not show whether the reference or prediction changed.
    investigation = dict(finding, changed="one_reference", same_observations=True,
                         excluded=finding["excluded"] + ["本次对照中各阶计算读数均未改变。"],
                         next="先核对被改动的参考格及转录版本，原文正误仍需独立核读。")
    return {"from": before, "to": changed[0]["reference"], "decision": changed[0]["decision"],
            "status": test["status"], "anomalies": test["anomalies"], "investigate": test["next"],
            "controlled_comparison": investigation,
            "receipt": receipt.relative_to(ROOT).as_posix()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    parser.add_argument("--probe", action="store_true", help="perturb one printed value in a fresh case")
    args = parser.parse_args()
    s = validate(args.summary)
    report = {"study": STUDY_ID, "batch": s["batch"], "workflow": "pass",
              "C1": "9/9", "C2": "9/15", "C2_comparison": "failed",
              "injected_comparison": "failed", "recovery": s["recovery"]["attempts"]}
    if args.probe:
        report["probe"] = probe(s)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
