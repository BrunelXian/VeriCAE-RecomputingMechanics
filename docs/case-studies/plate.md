# A closer match can hide a larger discretisation error

[Home](../../README.md) · [简体中文](plate.zh-CN.md) · [Fethallah & Deghboudj (2022)](https://doi.org/10.18280/rcma.320503) · run002

**Partial support.** We checked the seven gross-section stress concentration factors in *FEM present* on page 234, Table 2, column 8. The text describes diameter ratios through 0.6. We retained the table’s extra row at 0.7. This public summary gives the numbers needed to check the ranking. The full field data, models and solver runs are unavailable here.

## What was predicted

A 200 × 100 × 1 mm plate has a free circular hole of diameter d at its centre. The width W is 100 mm. Under uniform 100 MPa axial traction at both ends, we assumed two planes of symmetry and small-strain linear elasticity in plane stress. The dimensionless quantity Kt is the peak axial stress at the hole edge divided by the gross nominal stress of 100 MPa.

A separate reader held the printed targets while the modelling agents worked from physical inputs. The first predictions were frozen before release of the targets. This separation relied on cooperation. Abaqus was used for one benchmark and the smallest hole. The remaining first predictions came from our own finite-element solver.

- At a = d/W from 0.1 through 0.7, **6 of 7** predictions met the predefined 2% engineering tolerance.
- We varied each printed Kt by ±0.005 and each prediction by ±0.2%. **5 of 7** stayed inside for all combinations. At 0.1 and 0.7 the ranges straddled the limit. These are sensitivity tests without a statistical confidence interpretation.
- At a = 0.7 the frozen prediction was **7.060509** (J10). Later refinements left that score unchanged.

## Which reference is closer

[![Post-reveal comparison. The triangle gives the smaller difference from print. The quadrilateral gives the smaller difference from the continuum estimate.](../figures/plate-ranking.svg)](../figures/plate-ranking.svg)

*After reveal, a = 0.7. Both comparisons use the same plate and loading. Smaller percentages mean closer agreement with the reference named in that column.*

| Discretisation | Kt | vs printed 6.92 | vs continuum estimate |
|---|---:|---:|---:|
| Three-node constant-strain triangles (CST, J20) | 6.9027353188 | 0.24949% | 2.21301% |
| Refined eight-node quadrilaterals (Q8, J14) | 7.0596691895 | 2.01834% | 0.01018% |

For each prediction p and reference r, the absolute relative difference in percent is **100 × abs(p/r − 1)**. We used unrounded values for the percentages. An independent elasticity calculation using an Airy stress function for the finite rectangle gave an estimated Kt of **7.058950796270661** within the interval **[7.0588841612, 7.0590174313]**. The percentages use this estimate. The interval applies only to the idealised smooth-hole model. It establishes neither the physical stress in a specimen nor the authors’ numerical result.

The triangles give constant element stresses next to a polygonal hole. The Q8 calculation samples stresses from one-sided displacement gradients along the hole edge. Mesh, geometry representation and stress extraction all vary. This comparison cannot isolate the effect of element order.

## What can change the verdict

The upper limit from print is 6.92 × 1.02 = 7.0584. The entire continuum interval lies just above it. But shifting the printed reference by half its last place can move the limit by 0.0051, enough to change the outcome.

With width and loading fixed, lengthening the plate from 200 to 300 mm brings Kt to about **6.98719**, roughly 0.97% from print. Clamping the left end in a separate check also brought the finite-element result within tolerance. The paper does not give enough constraint, mesh or extraction detail to identify the original setup from agreement alone.

## One interpolation check

We held out a = 0.65 and interpolated between the first predictions at 0.6 and 0.7. Direct linear interpolation of Kt gave 6.211704. Interpolating the net-section coefficient Kn = (1 − a)Kt and dividing by 1 − a at the query point gave 6.090446. Against a separate refined finite-element result of about 6.087115, the differences were **2.047%** and **0.055%** respectively. This is a single check within the same model family. Its reference differs from the printed values used in the seven-point comparison.

[Return to the findings](../../README.md) · [Public reproduction guide](../reproduction/README.md)
