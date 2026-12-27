"""Build public tables and reader pages from a checked demo without copying raw run history."""
import argparse
import csv
from decimal import Decimal
from html import escape
from io import StringIO
import json
from pathlib import Path

from check_public import ROOT, STUDY_ID, digest, read, validate
from src.edition import REPORT_DIR

DEST = ROOT / REPORT_DIR
PAPER = read(ROOT / "inputs/P01.json")
FIELDS = ("claim", "mu", "gamma", "delta", "n", "mode", "extension", "reference",
          "estimate", "lower", "upper", "signed_difference", "decision")


def observations(batch):
    for key in ("C1", "C2"):
        for r in batch["modal"][key]["measures"]:
            estimate = Decimal(r["estimate"])
            reference = Decimal(str(r["reference"]))
            yield dict(claim=key, **{k: r[k] for k in ("mu", "gamma", "delta", "n", "mode", "extension")},
                       reference=f"{reference:.6f}", estimate=str(estimate),
                       lower=r["certificate"]["lo"], upper=r["certificate"]["hi"],
                       signed_difference=str(estimate-reference), decision=r["decision"])


def table(rows):
    buf = StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def fixed(s):
    beam = s["beam"]
    ctrl = beam["control"]
    return {
        "study_id": STUDY_ID,
        "scope": "Fixed observations only. Batch IDs, random cases and process IDs remain with each rerun.",
        "B01": {"normal": beam["normal"]["measures"], "injected": ctrl["measures"],
                "corrected": ctrl["corrected"], "first_status": ctrl["status"]["compare"],
                "recheck": ctrl["status"]["recheck"], "inferred_EI_ratio": ctrl["diagnosis"]["inferred_EI_ratio"],
                "tasks": {k: len(beam[k]["status"]) for k in ("normal", "control", "changed")}},
        "B02": s["heat"]["measures"],
        "recovery": {k: s["recovery"][k] for k in
                     ("before", "interrupted", "after", "attempts", "first_receipt_unchanged",
                      "recomputed_same_values", "late_rejected")},
        "C3_print_intervals": s["C3_print_intervals"],
        "C2_comparison": s["modal"]["C2"]["status"]["compare"],
    }


def index(outputs):
    records = []
    files = {}
    for key, title, status, scope, meaning, limits in (
        ("C1", "Table 1, n=30", "supported", "Two primary groups plus one extension",
         "All nine selected frequencies are compatible at the displayed precision.",
         "Only three modes per group. The lead reader saw the table."),
        ("C2", "Table 2, three parameter groups", "partial", "Five modes per group",
         "Nine of fifteen frequencies are compatible. Six differ.",
         "The authors’ per-mode stopping trace is unavailable."),
        ("B01", "Static beam", "tested", "Known section swap",
         "Tip deflection quadruples while force and moment balance. A separate correction passes.",
         "Linear Euler–Bernoulli bending with a prescribed uniform load."),
        ("B02", "Steady conduction", "tested", "One-dimensional steady heat transfer",
         "The computed right temperature matches 330 K. Heat fluxes balance the source.",
         "Constant conductivity and a prescribed convection boundary."),
        ("REC", "Restart before submission", "tested", "Local worker exit",
         "Reference accepted once. Only the solver retries, and a late delivery is rejected.",
         "This tests process loss. Power failure and media damage are outside scope."),
    ):
        paper = key in ("C1", "C2")
        case = "B01" if key == "REC" else key
        protocol = "inputs/" + case + ".json"
        program = "src/" + ("modal" if paper else {"B01": "beam", "B02": "heat", "REC": "interruption"}[key]) + ".py"
        output = REPORT_DIR + ("/frequencies.csv" if paper else "/checks.json")
        chain = {"source": ["inputs/P01.json" if paper else protocol],
                 "protocol": [protocol], "inputs": [protocol],
                 "program": [program, "src/study.py", "src/demo.py"],
                 "run": [], "raw": [], "comparison": [output, "tools/check_public.py"], "review": []}
        missing = {"run": "Run the local demo to create a fresh batch.",
                   "raw": "Raw receipts are generated under the new batch. Only selected outputs are published.",
                   "review": "No independent scientific sign-off is claimed for this public edition."}
        records.append(dict(key=key, title=title, status=status, domain="paper" if paper else
                            "workflow" if key == "REC" else "benchmark",
                            location="Lai et al. (2008), p. 105, Present" if paper else protocol,
                            scope=scope, interpretation=meaning, limits=limits, chain=chain, missing=missing))
        for paths in chain.values():
            for rel in paths:
                if rel in outputs:
                    from hashlib import sha256
                    files[rel] = sha256(outputs[rel]).hexdigest()
                else:
                    files[rel] = digest(ROOT/rel)
    return dict(schema=1, study_id=STUDY_ID, claims=records, files=files)


def delta(row):
    return Decimal(row["signed_difference"]) * 1_000_000


def markdown(data, rows):
    failed = [r for r in rows if r["decision"] != "inside"]
    lines = ["| μ | γ | Mode | Printed | Recomputed | Δ × 10⁶ |",
             "|---:|---:|---:|---:|---:|---:|"]
    for r in failed:
        lines.append(f"| {r['mu']} | {r['gamma']} | {r['mode']} | {r['reference']} | "
                     f"{float(r['estimate']):.12f} | {delta(r):+.6f} |")
    b = data["B01"]
    return f"""# {STUDY_ID} · Checking an end-loaded cantilever

**Partial support.** Table 1 agrees in 9 of 9 selected cells. Table 2 agrees in 9 of 15. The failed comparison remains visible in the [fixed checks](checks.json).

[Offline reader](index.html) · [24 observations](frequencies.csv) · [Evidence index](claims.json) · [Recompute](../../README.md) · [中文说明](../../README.zh-CN.md)

## Question and protocol

Can a continuous Euler–Bernoulli model with a rigid end body reproduce the printed dimensionless frequencies? {PAPER['authors']}, *{PAPER['title']}*, CMES 34(1), 2008, [DOI {PAPER['doi']}](https://doi.org/{PAPER['doi']}). The [source record](../../inputs/P01.json) gives the publisher, PDF digest, notation and boundary equations. Parameters and targets were transcribed with host assistance. The lead reader had seen the reference values.

- Page 105, Present column. [Table 1](../../inputs/C1.json) uses n = 30, μ = γ = 1 and three modes for each δ. The primary cases δ = 0.4 and 0.6 yield 6/6. The extension δ = 0.8 yields 3/3.
- [Table 2](../../inputs/C2.json) uses δ = 0 and the first five modes in each of three groups. μ is the tip mass ratio, γ the normalized gyration radius, δ the normalized offset. n labels the paper’s truncation, not a mesh count.
- [Spectral calculation](../../src/modal.py) compares λ = √Ω in ascending mode order. Δ is computed minus printed. The window is ±0.0000005 in λ, half the last printed place. Each reported interval lies wholly inside or outside its window. The stepwise convergence test on Ω in Eq. (57) is a different quantity.

## Six Table 2 discrepancies

{chr(10).join(lines)}

In a [truncation check](../../inputs/C3.json) on Table 1 at n = 10, degrees 9, 10 and 11 produce a single root in 0, 9 and 3 of the nine print windows respectively. Agreement depends on the meaning of the index. The original per-mode stopping, root selection and rounding trace remains unknown. The six discrepancies do not identify a programming error.

## Independent engineering controls

The [static beam](../../inputs/B01.json) uses N and mm. Swapping the 20 × 40 mm section dimensions reduces EI to one quarter. Tip deflection changes from {b['normal']['tip']['observed']:.6f} to {b['injected']['tip']['observed']:.6f} mm. Reaction magnitudes stay at 1,000 N and 500,000 N·mm. The first comparison fails, four follow-up tasks investigate and repair it, and a separate recheck returns {b['corrected']['tip']['observed']:.6f} mm. The normal and freshly generated controls each use three tasks. A separate [conduction case](../../inputs/B02.json) reaches {data['B02']['T_right']['observed']:.0f} K at the right end.

The worker exits after solving and before submission. The new process reuses the accepted reference. Attempt counts are 1, 2 and 1 for reference, solve and compare. The old worker’s delivery is rejected.

## What the release demonstrates

The research used 68 host-mediated assignments, 52 added after initial plans. These counts describe work orders. Concurrency and model-call totals cannot be inferred. The public demo runs local numerical jobs and a rule-based response to the known fault. Open-ended decisions, interpreting a paper and dispatching native agents still need a host.

A separate study checked 562 modal targets across 158 models against a continuous-beam error criterion. Those targets do not count as printed-table matches. This release makes no claim of whole-paper replication. The public tables omit private receipts, process identifiers and the randomly generated control. Each new run keeps its own evidence.
"""


STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f5f6f1;color:#182f36;font:16px/1.6 system-ui,sans-serif}
main,header>div{margin:auto;width:min(1100px,92%)}header{background:#112f38;color:#fff;padding:32px 0 42px}
header p{color:#c3dadd;max-width:740px}nav{display:flex;gap:20px;flex-wrap:wrap}
nav a{color:#bde7db}a{color:#006454;text-underline-offset:4px}h1,h2{line-height:1.12;letter-spacing:-.035em}
h1{font-size:clamp(32px,5vw,58px);max-width:830px;margin:.6em 0 .32em}h2{font-size:28px}
small,.label{font-size:13px;letter-spacing:.08em;font-weight:600}section{margin:28px 0;padding:24px;background:white;border:1px solid #d8e0dc;border-radius:12px}
.cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(295px,100%),1fr));gap:20px}
.cols section{margin:0}strong{font-variant-numeric:tabular-nums}b{font-size:30px}
.scroll{overflow:auto}table{font:14px/1.5 ui-monospace,monospace;border-collapse:collapse;width:100%;text-align:right}
td,th{padding:6px 10px;white-space:nowrap;border-bottom:1px solid #dde6e2}
th{color:#395861;font-size:13px}.fail{color:#9c3721;background:#fff1e9}.ok{color:#006453}
.axis{display:grid;grid-template-columns:120px 1fr 92px;align-items:center;gap:12px;font:14px/1.6 ui-monospace,monospace;margin:6px 0}
.rail{position:relative;height:26px;background:#eff3f3;border-radius:3px}
.window{position:absolute;left:45%;width:10%;height:100%;background:#d1e9df}
.zero{position:absolute;left:50%;width:1px;height:100%;background:#41575f}
.mark{position:absolute;top:7px;height:12px;background:#a83b26;border-radius:2px}
.val{text-align:right}footer{margin:34px 0 60px}p{max-width:86ch}
@media(max-width:600px){.axis{grid-template-columns:78px 1fr 64px;gap:5px;font-size:11px}section{padding:14px}}
@media print{body{background:white}header{color:#17343c;background:white}header p,nav a{color:#17343c}tr,.axis{break-inside:avoid}.scroll{overflow:visible}table{font-size:10px}td,th{padding:4px}}
"""


def reader(data, rows):
    def marks(r):
        amount = float(delta(r))
        start = 50 + min(amount, 0) * 10
        label = f'μ {r["mu"]} · {r["mode"]}'
        return (f'<div class="axis"><span>{label}</span><div class="rail" aria-hidden="true">'
                f'<span class="window"></span><span class="zero"></span>'
                f'<span class="mark" style="left:{start:.5f}%;width:{abs(amount)*10:.5f}%"></span>'
                f'</div><span class="val">{amount:+.4f}</span></div>')

    bad = [r for r in rows if r["decision"] != "inside"]
    def cells(r):
        style = "ok" if r["decision"] == "inside" else "fail"
        values = [r["mu"], r["gamma"], r["delta"], r["n"], r["mode"], r["reference"],
                  f'{float(r["estimate"]):.12f}', f'{delta(r):+.6f}', r["decision"]]
        return f'<tr class="{style}">' + "".join(f'<td>{escape(str(x))}</td>' for x in values) + "</tr>"

    def detail(k, label):
        group = [r for r in rows if r["claim"] == k]
        count = sum(r["decision"] == "inside" for r in group)
        return f"""<section id="{k}"><h2>{label} · {count}/{len(group)} inside</h2>
        <div class="scroll"><table><thead><tr><th>μ</th><th>γ</th><th>δ</th><th>n</th>
        <th>Mode</th><th>Printed</th><th>Computed</th><th>Δ × 10⁶</th><th>Window</th></tr></thead>
        <tbody>{''.join(map(cells, group))}</tbody></table></div>
        <p><a href="../../inputs/{k}.json">Protocol and values</a> ·
        <a href="frequencies.csv">Full precision and interval endpoints</a></p></section>"""
    b = data["B01"]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>VeriCAE · {STUDY_ID} · Beam frequencies</title><style>{STYLE}</style></head>
<body><header><div><small>VERICAE &nbsp; / &nbsp; {STUDY_ID} &nbsp; / &nbsp; COMPUTATIONAL MECHANICS</small>
<h1>Six frequencies fall outside the printed precision</h1>
<p>Independent calculation of a cantilever with a rigid end body. All nine selected Table 1 values agree.
Six of fifteen Table 2 values differ. The original stopping history is unknown.</p>
<nav><a href="#C2">Table 2</a><a href="#C1">Table 1</a><a href="#controls">Controls</a>
<a href="REPORT.md">Report</a><a href="../../README.zh-CN.md" lang="zh">中文复跑</a></nav></div></header>
<main><section><div class="label">P01 &nbsp; / &nbsp; TABLE 2</div><h2>Five below, one above</h2>
<p>Signed residuals for the six discrepancies in millionths of λ = √Ω. Each label gives μ and mode.
The pale green band spans the acceptable range of ±0.5. Full horizontal scale −5 to +5.</p>
{''.join(map(marks,bad))}
<p>At μ = 2, γ = 0.9, the first mode has the largest absolute residual. The error criterion
compares computed minus printed λ. It differs from the paper’s convergence test on Ω.</p></section>
{detail("C2", "Table 2")}{detail("C1", "Table 1 · n = 30")}
<div class="cols" id="controls"><section><div class="label">B01 &nbsp; / &nbsp; KNOWN FAULT</div><h2>Four times the deflection</h2>
<b>{b["normal"]["tip"]["observed"]:.6f} → {b["injected"]["tip"]["observed"]:.6f}</b> mm
<p>Exchanging section width and height reduces bending stiffness to one quarter.
Reaction force and moment stay at 1,000 N and 500,000 N·mm. The original comparison stays failed.
Investigation and repair increase the queue from three to seven tasks. The new check recovers {b["corrected"]["tip"]["observed"]:.6f} mm.</p></section>
<section><div class="label">REC &nbsp; / &nbsp; ACTUAL WORKER EXIT</div><h2>Only one task retried</h2>
<b>1 · 2 · 1</b> attempts<p>The worker exits before submission.
The restarted process reuses the reference, retries the solver and compares once.
It refuses the late delivery. A separate steady conduction case reaches 330 K at the right end.</p>
<a href="checks.json">Read checks and decisions</a></section></div>
<footer><p>Source · {escape(PAPER["authors"])}, CMES 34(1), 2008, p. 105, Present.
DOI {escape(PAPER["doi"])}. Table 1 includes three extension observations at δ = 0.8.</p>
<p><a href="../../inputs/P01.json">Model and provenance</a> · <a href="claims.json">Evidence map</a> ·
<a href="../../README.md">Run locally</a></p></footer></main></body></html>
"""


def build(s):
    rows = list(observations(s))
    data = fixed(s)
    encode = lambda obj: json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    texts = {"frequencies.csv": table(rows), "checks.json": encode(data),
             "REPORT.md": markdown(data, rows), "index.html": reader(data, rows)}
    outputs = {REPORT_DIR + "/" + name: text.encode("utf8") for name, text in texts.items()}
    outputs[REPORT_DIR + "/claims.json"] = encode(index(outputs)).encode("utf8")
    return outputs


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("summary", type=Path)
    p.add_argument("--write", action="store_true", help="update only the five public report files")
    args = p.parse_args()
    outputs = build(validate(args.summary))
    if args.write:
        DEST.mkdir(exist_ok=True, parents=True)
        for name, data in outputs.items():
            path = ROOT/name
            if not path.is_file() or path.read_bytes() != data:
                path.write_bytes(data)
    changes = [k for k, b in outputs.items() if not (ROOT/k).is_file() or (ROOT/k).read_bytes() != b]
    if changes:
        raise SystemExit("Report mismatch: " + ", ".join(changes))
    print(STUDY_ID, "report matches checked observations,", len(outputs), "files")


if __name__ == "__main__":
    main()
