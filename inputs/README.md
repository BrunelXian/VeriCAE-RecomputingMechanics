# Numerical inputs for run001

[P01](P01.json) gives the source, DOI, physical conventions and page numbers. [C1](C1.json), [C2](C2.json) and [C3](C3.json) record selected columns in Tables 1–2. The engineering benchmarks [B01](B01.json) and [B02](B02.json) are independent of the paper. The demo verifies these five inputs plus [decisions.json](decisions.json) against frozen regression digests. Keep the JSON files byte-for-byte intact. Use a separate input for a changed reference.

## Parameter-only solve and comparison

The adaptive solver checks the original bytes of [CHANGE_auto.json](CHANGE_auto.json) and [BAND_models.json](BAND_models.json) before creating a queue. It takes the physical models and the requested ranks from those inputs. It reads no reference frequencies. The comparison runs separately after the queue closes.

| File | Purpose |
| --- | --- |
| [reference/penalty.csv](reference/penalty.csv) | Continuous-beam reference enclosures from the support sensitivity calculation. In the paired comparison, 68 entries reuse the primary result because no support changes. The adaptive cohort contains 158 distinct models and 562 ranks. |
| [reference/streak.json](reference/streak.json) | Independent second-mode reference intervals and first stopping points for the two controls. |
| [reference/bounds.json](reference/bounds.json) | Second-mode reference bounds for eight fixed mass samples. The comparison recomputes all ten finite-series cases, including the controls. |
| [reference/wedge_print.json](reference/wedge_print.json) | Transcribed equations and mode coefficients from printed pages 102–104. |
| [plot_points.json](plot_points.json) | Measured figure coordinates for the projective grid reconstruction. |

Some frozen protocols preserve historical relative names and digests of earlier investigations. The public calculations have separate input manifests under replay, pinned by [replay_inputs.py](../src/replay_inputs.py). They cover the numerical inputs for the declared experiment. They cannot establish the provenance of private receipts or reproduce host deliberations. The paper PDF, historical queues, host records and process logs stay outside this distribution.
