# Reproduce the public checks

[Home](../../README.md) · [简体中文](README.zh-CN.md) · [Beam report](../../reports/run001/REPORT.md) · [Plate summary](../case-studies/plate.md)

Use a complete checkout. Run all PowerShell commands from the **repository root** on Windows. Use a verified CPython 3.12 with the standard library, including SQLite and venv. The examples run offline without API keys, extra packages or a copy of the paper. Stop if any command fails.

## Solver-free handoff

```powershell
$py = (Resolve-Path -LiteralPath (Read-Host "Full path to a verified Python 3.12 executable")).Path
& $py -B -I -c "import sys, sqlite3, fractions, hashlib, venv, tomllib, unittest; print(sys.executable, sys.version); assert sys.version_info[:2] == (3, 12)"
if ($LASTEXITCODE -ne 0) { throw "Interpreter check failed" }
& $py -I -B -X utf8 tools/ec001.py
```

The synthetic example rejects a swapped delivery, checks where a field belongs, accepts the original once and invalidates it when an input changes. Open the printed path to `decision.json` for the earlier comparison, work order and current state. This example uses no solver. For a discrepancy, check source, transcription, version, units and observable before investigating convergence.

[EC001 procedure and changes](../evolution/EC001/README.md) · [Ledger recovery](../evolution/EC001/ledger.md) · [Scientific checks](../evolution/EC001/science.md)

## Beam demonstration with numerical solves

The launcher and the historical test suite below run numerical calculations, including finite-element checks. The public demo covers selected parts of run001. The plate study is available as a summary only.

```powershell
$env:VERICAE_PYTHON = (Resolve-Path -LiteralPath (Read-Host "Full path to a verified Python 3.12 executable")).Path
& $env:VERICAE_PYTHON -B -I -c "import sys, venv, sqlite3, fractions, hashlib; print(sys.executable, sys.version)"
if ($LASTEXITCODE -ne 0) { throw "Interpreter check failed" }
.\RUN_DEMO.cmd
if ($LASTEXITCODE -ne 0) { throw "Demo failed" }
```

The launcher creates a project-only environment without pip. A pre-existing project environment takes priority. If it is incomplete, the launcher preserves it. Use a fresh checkout with an intact Python installation. For later runs use `.\RUN_DEMO.cmd`.

Each run prints a new directory under `runs/`. Open its `index.html` for the new batch. The [fixed offline reader](../../reports/run001/index.html) works from a local checkout. The study stays run001 while batch IDs and the random control generated after the first solve vary.

## Check a completed batch

After a successful demo, run these commands one at a time. If several batches overlap, set `$summary` to the intended batch’s file before checking it.

```powershell
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py -B -I -c "import sys, sqlite3, tomllib, unittest; print(sys.executable, sys.version)"
if ($LASTEXITCODE -ne 0) { throw "Interpreter check failed" }
$batch = Get-ChildItem -Directory -Path .\runs -Filter 'demo-*' | Sort-Object Name -Descending | Select-Object -First 1
$summary = Join-Path $batch.FullName 'summary.json'
& $py -B -E -s -X utf8 tools/check_public.py $summary --probe
& $py -B -E -s -X utf8 tools/render_report.py $summary
& $py -B -E -s -X utf8 -m unittest discover -s tests -v
& $py -B -E -s -X utf8 tools/check_registry.py
& $py -B -E -s -X utf8 -m src.catalog
& $py -B -E -s -X utf8 -m src.offline
```

- The probe changes only the first Table 1 reference in a fresh copy. Look for the failed mode, the recommendation and the comparison record. The locked inputs stay intact.
- The report command compares five regenerated files in memory. Volatile execution metadata and the random control are excluded. The last three commands check the technology registry, claim catalogue and offline links.
- Inspect `beam.control.status`, `modal.C2.status` and `recovery` in `summary.json`. An operationally successful run retains both the deliberately failed comparison and the six unresolved Table 2 differences. The batch also contains input snapshots, numerical outputs and receipts.
- Public tests use distributable inputs and isolated fixtures. Checks tied to private databases, historical assignments, bundles and independent reviews are separate. Each review applies only to its specific version.

## Read the evidence

The [model](../../inputs/P01.json) and [Table 1](../../inputs/C1.json) and [Table 2](../../inputs/C2.json) protocols specify the beam. Table 1 consists of six primary and three extension values. The largest absolute Table 2 difference is about 4.413 × 10⁻⁶ in λ. A separate set of 562 modal targets across 158 models uses a continuous-beam criterion and is excluded from the printed-cell counts.

In a **separate static benchmark**, swapping section width and height changes the tip deflection from 5.580357 to 22.321429 mm while force and moment still balance. Four follow-up tasks expand the original three tasks to seven. A separate recheck restores 5.580357 mm. A conduction control checks steady heat flow. In the [restart test](../../src/interruption.py), a worker exits before submission. One reference, two solve attempts and one comparison remain. The late submission is rejected. [Recorded outcomes](../../reports/run001/checks.json)

The original beam investigation used 68 host-mediated assignments, 52 added after initial plans. These counts give no model-call or concurrency totals. Public scripts provide a persistent queue, numerical calculations, rule-based investigation and controlled restart. Interpreting papers, resolving ambiguities and scheduling native agents still require a host. A new paper needs its own model, source review and comparison protocol.

Some locked protocols cite historical material. The [portable inputs](../../inputs/replay/guard.json) support the public route. The papers, conversations, private case histories and raw execution logs are excluded.

[Evidence map](../../reports/run001/claims.json) · [Technology catalogue](../technology/README.md) · [Registry](../technology/registry.json) · [Maintenance](../maintenance/izsha.md) · [Paper setup](../maintenance/paper-start.md) · [Project rules](../../AGENTS.md)
