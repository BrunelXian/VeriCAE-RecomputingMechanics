# VeriCAE · Recomputing Mechanics

**Agent-led reproduction and verification in computational mechanics** · [简体中文](README.zh-CN.md)

[![Plate study](docs/figures/nav-plate.svg)](docs/case-studies/plate.md) [![Beam data](docs/figures/nav-beam.svg)](reports/run001/frequencies.csv) [![Workflow](docs/figures/nav-workflow.svg)](#how-agents-test-a-claim) [![Reproduce](docs/figures/nav-reproduce.svg)](#reproduce)

## Does a closer match to the paper mean a better simulation?

In a post-reveal check of a plate with a circular hole, CST triangles differed from the printed stress concentration factor by 0.25% and refined Q8 quadrilaterals by 2.02%. **The ranking reversed** against the continuum estimate for the same idealised model.

[![Plate in tension. At d/W = 0.7, the CST and Q8 differences are 0.24949% and 2.01834% against print, then 2.21301% and 0.01018% against the continuum estimate.](docs/figures/plate-ranking.svg)](docs/figures/plate-ranking.svg)

*We held the symmetric end tractions fixed. Both mesh and stress recovery changed, so we cannot isolate the effect of element order.* [Plate study and calculations](docs/case-studies/plate.md)

**Initial predictions · partial support.** Modelling agents froze predictions before seeing the seven targets. Six met the 2% criterion. Five stayed inside when we varied both predictions and printed values. Changing the end restraint could also change the verdict. The authors’ exact constraints remain unknown.

## Six beam frequencies remain unexplained

For a uniform cantilever with a rigid tip body, agents reconstructed the vibration model and checked selected *Present* columns mode by mode. The lead reader had seen the targets.

[![Of 24 dimensionless frequencies, all 9 in Table 1 are within the print window. In Table 2, 9 of 15 are inside, 5 below and 1 above.](docs/figures/beam-residuals.svg)](docs/figures/beam-residuals.svg)

*Each point is one mode. The shaded band spans ±0.0000005 in λ = √Ω, half the last printed place.* [24 rows of data](reports/run001/frequencies.csv) · [Parameters and method](reports/run001/REPORT.md)

**Partial support.** All 9 selected Table 1 values agree at n = 30. In Table 2, 9 of 15 agree, five are low and one is high. Without the authors’ stopping history for each mode, we cannot attribute those differences to a particular error.

## How agents test a claim

Researchers set the question and limits. A host assigns work to AI agents. They identify the physical quantity, reconstruct the model and challenge their assumptions. Numerical programs compute predictions. Independent reviewers check source material, inputs and results.

[![Claim, observable, model, frozen prediction, comparison and assessment. The plate targets were held separately. Disagreements trigger competing explanations and new checks.](docs/figures/investigation.svg)](docs/figures/investigation.svg)

*The plate team kept targets separate by agreement. The beam study used visible references. In both studies a discrepancy can remain open.* [How comparisons are assessed](docs/evolution/EC001/science.md)

One test of the plate result changed only the model length from 200 to 300 mm. The continuum estimate then fell inside the 2% window. That explains why agreement alone cannot identify the authors’ model. [See the counterexample](docs/case-studies/plate.md#what-can-change-the-verdict)

## Evidence

| Access | What you can check |
|---|---|
| Read now | [Beam report](reports/run001/REPORT.md) · [Model](inputs/P01.json) · [Comparison records](reports/run001/checks.json) · [Evidence index](reports/run001/claims.json) |
| Run locally | [Solver-free handoff](docs/evolution/EC001/README.md) · [Numerical beam demo and tests](docs/reproduction/README.md) |
| Summary only | [Plate study](docs/case-studies/plate.md). The full model, meshes and execution records are outside this release. Neither study establishes whole-paper replication. |

## Reproduce

For a solver-free check, set `$py` to a verified Python 3.12 executable’s absolute path. Run this in PowerShell at the repository root.

```powershell
& $py -I -B -X utf8 tools/ec001.py
```

Open the printed path to `decision.json` to see how a revised input invalidates an accepted result. This synthetic example exercises one handoff. The [full guide](docs/reproduction/README.md) separates it from numerical solves and explains which decisions still require a host.

[Plate paper · Fethallah & Deghboudj (2022)](https://doi.org/10.18280/rcma.320503) · [Beam paper · Lai, Chen & Hsu (2008)](https://doi.org/10.3970/cmes.2008.034.087)

Related work · [VeriCAE research framework](https://github.com/BrunelXian/VeriCAE) · [RL-LAM-ScanOpt for additive manufacturing](https://github.com/BrunelXian/RL-LAM-ScanOpt)
