# VeriCAE-Recomputing-Mechanics

A long-term research initiative using AI agents to independently reproduce and verify key numerical results from selected computational mechanics papers, building a growing library of reproducible models and scientific evidence.

[中文快速开始](README.zh-CN.md) · [run001 report](reports/run001/REPORT.md) · [Technology catalog](docs/technology/README.md) · [Maintenance](docs/maintenance/izsha.md)

## EC001 · Try an offline handoff

From the repository root run `& $py -I -B -X utf8 tools/ec001.py` in PowerShell, with `$py` set to the absolute path of a verified CPython 3.12. This small example uses only the standard library and synthetic data. It rejects a swapped delivery, checks a position-bound field, accepts the original once, then invalidates it on an input revision. Open the printed `decision.json` for the prior comparison, ticket and current state.

[Procedure and release notes](docs/evolution/EC001/README.md) · [Ledger](docs/evolution/EC001/ledger.md) · [Assess a comparison](docs/evolution/EC001/science.md) · [One Overlord thread per paper](docs/maintenance/paper-start.md)

The EC001 entry point does not run a solver. The separate run001 demo and full historical suite below include numerical solves. A discrepancy now prompts a source, version, unit and observable check before investigating convergence. The six open differences remain unresolved.

## run001 · Which frequencies agree with the printed tables?

Our first study examines [Lai, Chen and Hsu (2008)](https://doi.org/10.3970/cmes.2008.034.087), a paper on non-uniform Euler–Bernoulli beams. The quick demo uses the uniform cantilever limit with a rigid end body. We transcribed selected Present columns on page 105 and independently solved the model. The lead reader had seen the printed targets.

| Observation | Recomputed result | Evidence |
|---|---|---|
| Table 1, n = 30 | 6/6 primary cells and 3/3 extension cells inside ±0.0000005 in √Ω | [Protocol](inputs/C1.json) |
| Table 2, first five modes in each of three groups | 9/15 inside. Five below and one above. Maximum absolute difference ≈ 4.413 × 10⁻⁶ | [All 24 rows](reports/run001/frequencies.csv) |
| Static benchmark, known width/height swap | 5.580357 → 22.321429 mm. Force and moment still balance. Repair returns 5.580357 mm | [Fixed checks](reports/run001/checks.json) |
| Worker exits before submitting a solution | One reference, two solve attempts and one comparison. The stale worker cannot submit | [Recovery implementation](src/interruption.py) |

**Partial support.** The authors’ per-mode stopping history is unavailable. The six discrepancies remain open. The separate frequency check of 562 modal targets across 158 models uses a continuous-beam tolerance and cannot be counted as matches to the paper’s last printed digit.

## Recompute on Windows

Clone or download the complete repository. Open PowerShell at its root. Use a verified CPython 3.12 with the standard library, including SQLite and venv. No packages, API keys, paper download or network are needed to run the demo. On first use, paste the absolute path to the Python executable when prompted.

```powershell
$env:VERICAE_PYTHON = (Resolve-Path -LiteralPath (Read-Host "Full path to a verified Python 3.12 executable")).Path
& $env:VERICAE_PYTHON -B -I -c "import sys, venv, sqlite3, fractions, hashlib; print(sys.executable, sys.version)"
if ($LASTEXITCODE -ne 0) { throw "Interpreter check failed" }
.\RUN_DEMO.cmd
if ($LASTEXITCODE -ne 0) { throw "Demo failed" }
```

The launcher creates a project-only environment without pip. An existing environment takes priority. It leaves an incomplete environment untouched. If that check fails, use a fresh checkout and an intact Python installation. For later runs use `.\RUN_DEMO.cmd`.

Each launch prints the new batch directory under `runs/`. Open its `index.html` for fresh results or open [reports/run001/index.html](reports/run001/index.html) from a local checkout for the fixed offline report. On GitHub use [the Markdown report](reports/run001/REPORT.md). The study stays `run001` while each batch gets a new ID. The control generated after the first solve varies on purpose.

## Check the evidence

Run the commands below after a successful demo. If several launches overlap, set `$summary` to the file named by the desired batch. Stop on unexpected errors.

```powershell
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py -B -I -c "import sys, sqlite3, tomllib, unittest; print(sys.executable, sys.version)"
$batch = Get-ChildItem -Directory -Path .\runs -Filter 'demo-*' | Sort-Object Name -Descending | Select-Object -First 1
$summary = Join-Path $batch.FullName 'summary.json'
& $py -B -E -s -X utf8 tools/check_public.py $summary --probe
& $py -B -E -s -X utf8 tools/render_report.py $summary
& $py -B -E -s -X utf8 -m unittest discover -s tests -v
& $py -B -E -s -X utf8 tools/check_registry.py
& $py -B -E -s -X utf8 -m src.catalog
& $py -B -E -s -X utf8 -m src.offline
```

- The probe changes only the first Table 1 reference in a fresh copy. Look for one failed mode, its investigation recommendation and the comparison receipt. It never edits the locked inputs.
- The report command compares five generated files with the checkout. Add `--write` only to regenerate the published projection after review. It excludes volatile execution metadata and the random control.
- The default suite covers public inputs and isolated fixtures. Checks requiring private databases, historical assignments, archived bundles or independent review attachments belong to a separate local suite. Historical review opinions apply only to their original versions.
- A passing workflow preserves the failed injected comparison and Table 2 discrepancies. Open `summary.json` and inspect `beam.control.status`, `modal.C2.status` and `recovery`. The fresh run also contains per-task input snapshots, raw numerical output and receipts.

## Scope and reuse

The original study involved 68 host-mediated research assignments including 52 additions to initial plans. Model-call counts and concurrency cannot be inferred from these work orders. The scripts implement a persistent queue, deterministic numerical work, an evidence-triggered benchmark investigation and controlled restart. A host still reads papers, evaluates ambiguities and coordinates native agents.

Start with the [model record](inputs/P01.json), [evidence map](reports/run001/claims.json) and [structured technology registry](docs/technology/registry.json). The [project rules](AGENTS.md) separate maintenance from independent review. The public tree omits the paper itself, conversation records, private case histories and raw execution logs. Some locked protocols retain relative citations to historical material. The [public replay inputs](inputs/replay/guard.json) specify the corresponding portable datasets. The fixed reports document a single study. Transfer to a different paper requires a new model, provenance review and comparison protocol.
