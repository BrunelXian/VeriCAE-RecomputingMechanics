# run001 · Checking an end-loaded cantilever

**Partial support.** Table 1 agrees in 9 of 9 selected cells. Table 2 agrees in 9 of 15. The failed comparison remains visible in the [fixed checks](checks.json).

[Offline reader](index.html) · [24 observations](frequencies.csv) · [Evidence index](claims.json) · [Recompute](../../README.md) · [中文说明](../../README.zh-CN.md)

## Question and protocol

Can a continuous Euler–Bernoulli model with a rigid end body reproduce the printed dimensionless frequencies? Hsin-Yi Lai, C. K. Chen, Jung-Chang Hsu, *Free Vibration of Non-Uniform Euler-Bernoulli Beams by the Adomian Modified Decomposition Method*, CMES 34(1), 2008, [DOI 10.3970/cmes.2008.034.087](https://doi.org/10.3970/cmes.2008.034.087). The [source record](../../inputs/P01.json) gives the publisher, PDF digest, notation and boundary equations. Parameters and targets were transcribed with host assistance. The lead reader had seen the reference values.

- Page 105, Present column. [Table 1](../../inputs/C1.json) uses n = 30, μ = γ = 1 and three modes for each δ. The primary cases δ = 0.4 and 0.6 yield 6/6. The extension δ = 0.8 yields 3/3.
- [Table 2](../../inputs/C2.json) uses δ = 0 and the first five modes in each of three groups. μ is the tip mass ratio, γ the normalized gyration radius, δ the normalized offset. n labels the paper’s truncation, not a mesh count.
- [Spectral calculation](../../src/modal.py) compares λ = √Ω in ascending mode order. Δ is computed minus printed. The window is ±0.0000005 in λ, half the last printed place. Each reported interval lies wholly inside or outside its window. The stepwise convergence test on Ω in Eq. (57) is a different quantity.

## Six Table 2 discrepancies

| μ | γ | Mode | Printed | Recomputed | Δ × 10⁶ |
|---:|---:|---:|---:|---:|---:|
| 0.2 | 0 | 1 | 1.616402 | 1.616399660156 | -2.339844 |
| 0.4 | 0.3 | 2 | 3.036912 | 3.036910888297 | -1.111703 |
| 0.4 | 0.3 | 3 | 5.234071 | 5.234071590516 | +0.590516 |
| 2 | 0.9 | 1 | 0.818981 | 0.818976587464 | -4.412536 |
| 2 | 0.9 | 2 | 1.620778 | 1.620777309150 | -0.690850 |
| 2 | 0.9 | 3 | 4.826015 | 4.826013619235 | -1.380765 |

In a [truncation check](../../inputs/C3.json) on Table 1 at n = 10, degrees 9, 10 and 11 produce a single root in 0, 9 and 3 of the nine print windows respectively. Agreement depends on the meaning of the index. The original per-mode stopping, root selection and rounding trace remains unknown. The six discrepancies do not identify a programming error.

## Independent engineering controls

The [static beam](../../inputs/B01.json) uses N and mm. Swapping the 20 × 40 mm section dimensions reduces EI to one quarter. Tip deflection changes from 5.580357 to 22.321429 mm. Reaction magnitudes stay at 1,000 N and 500,000 N·mm. The first comparison fails, four follow-up tasks investigate and repair it, and a separate recheck returns 5.580357 mm. The normal and freshly generated controls each use three tasks. A separate [conduction case](../../inputs/B02.json) reaches 330 K at the right end.

The worker exits after solving and before submission. The new process reuses the accepted reference. Attempt counts are 1, 2 and 1 for reference, solve and compare. The old worker’s delivery is rejected.

## What the release demonstrates

The research used 68 host-mediated assignments, 52 added after initial plans. These counts describe work orders. Concurrency and model-call totals cannot be inferred. The public demo runs local numerical jobs and a rule-based response to the known fault. Open-ended decisions, interpreting a paper and dispatching native agents still need a host.

A separate study checked 562 modal targets across 158 models against a continuous-beam error criterion. Those targets do not count as printed-table matches. This release makes no claim of whole-paper replication. The public tables omit private receipts, process identifiers and the randomly generated control. Each new run keeps its own evidence.
