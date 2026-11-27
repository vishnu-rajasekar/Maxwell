# Rotated-grid torus benchmark

**Specification with numerical fixture checks.** This benchmark asks whether Cobra can keep the supplied quad connectivity under a movement cap. The whole-surface sweep tests the designer's situation. The three paired cases test the solver against known answers. Both use closed, coherent grids on the same torus. No Cobra solve has been run under this specification.

## Reference and units

Use the analytic ring torus with major radius 6 m and minor radius 2 m,

```text
T(u,v) = ((6 + 2 cos v) cos u, (6 + 2 cos v) sin u, 2 sin v)
```

Both parameters have period $2π$. At $(u,v)=(0,0)$, the reference frame is positive world Y along the equator and positive world Z along the meridian. The positive X axis locates the test point. Here the metric scales are 8 m/rad and 2 m/rad. The reference mesh for coverage starts at 256 × 64 torus vertices and doubles in each direction for sampling refinement. Use double precision for the analysis files and an absolute unit conversion for Rhino. Each input has 1,024 indexed vertices and 1,024 quad faces. Define $h$ separately for each input as the median length of its unique 3D edges. Report all normalised distances and their values in metres.

## A. Whole-surface sweep

Make a periodic quadrilateral lattice with integer period matrix $P$ with columns $p$ and $q$ and determinant 1,024. Its columns give the two torus periods as walks on the square lattice. The parameter coordinates of a lattice point $k$ are $2π P^{-1}k$ modulo $2π$. A direct implementation uses keys $\operatorname{adj}(P)k \bmod 1024$, starting at $(0,0)$ and walking along both lattice increments until all 1,024 keys have been visited. A face is the four keys at $k,k+e_1,k+e_1+e_2,k+e_2$ under this mapping. Keep the short lifted intervals for winding and UV metrics. This gives a welded closed mesh without seam vertices to merge.

| Requested turn | Rows of $P$ | Actual step directions at outer equator | $h$, m | Largest exact-flatness movement lower bound, % of $h$ |
|---:|---|---:|---:|---:|
| 0° | (64, 0), (0, 16) | 0°, 90° | 0.780 | 0 |
| 15° | (56, 4), (−18, 17) | 14.83°, 105.95° | 0.698 | 3.07 |
| 30° | (51, 7), (−37, 15) | 31.66°, 118.77° | 0.682 | 5.75 |
| 45° | (38, 10), (−53, 13) | 45.55°, 136.47° | 0.699 | 6.09 |
| 60° | (37, 15), (−51, 7) | 61.23°, 148.34° | 0.682 | 5.75 |
| 75° | (18, 17), (−56, 4) | 74.05°, 165.17° | 0.698 | 3.07 |
| 90° | (0, 16), (−64, 0) | 90°, 180° | 0.780 | 0 |

The angles are differential directions obtained from the columns of $\operatorname{diag}(8,2)P^{-1}$. Width, angle and winding vary among the layouts. The 0° and 90° entries are the same geometric control with relabelled families. The 15°/75° and 30°/60° cases are reflection-related in this construction and should count as paired checks, with any unexplained solver asymmetry reported. Report field angle and crossing-angle distributions on the whole mesh. The raw 3D corner angles in the fixture probe were between 54° and 126° across this sweep. The imported median edge length varies by about 14% from largest to smallest, so also report absolute distances. Treat this as sensitivity to rotated layouts at equal panel count. Rotation, winding and edge shape are coupled in these inputs.

Run each with caps of **$0.02h$** and **$0.25h$**. Both are proposed study settings to freeze before running. At 2%, expect both aligned controls to pass and all five interior layouts to have a valid obstruction, using the tolerance-aware bound below. At 25%, the aligned controls still pass. The interior cases are open questions. A verified repair is a positive result and an exhausted search records uncertainty. The solver gets the reference and supplied layout, with no repair witness, fresh starting grid or altered connectivity.

## B. Three paired cases with independently known answers

Begin with the aligned 64 × 16 indexing. Set $H=π/4$ m and give vertex $(i,j)$ the wrapped coordinates $x=iH$ in $[-32H,32H)$ and $y=jH$ in $[-8H,8H)$. Let $r=\sqrt{x^2+y^2}$, $s=\operatorname{clamp}((r/H-1.5)/2.5,0,1)$, and rotate $(x,y)$ about the origin by $\alpha(1-3s^2+2s^3)$, where $\alpha$ is the target angle in radians. Call the result $(x',y')$. The supplied vertex is $T(x'/8,y'/2)$, with the original indexed faces. This smooth twist has the exact target differential direction at the outer equator, fades to zero by $4H$, and is periodic because its support avoids the UV cut. It produces a deliberately rotated neighbourhood rather than changing the winding of the grid. Expose the affected area in the preview and report both the local and whole-model scores.

The independent witness on each case is $T(x/8,y/2)$ with the original indexed faces. On an aligned cell, each constant-$v$ edge is a chord between the same two meridians, so the pair of chords is parallel and the four corners lie in one plane. The witness has full torus coverage. For each cell, bilinear interpolation of its four corners covers the convex quad. The pointwise error from the torus patch is bounded by

```text
[(6 + 2) (2π/64)² + 2 (2π/16)²] / 8 = 0.0482 m rounded up
```

This follows by applying the linear interpolation remainder bound in each parameter and using the suprema of the two pure second derivatives. The correspondence gives the same upper bound in both directions. It is below the proposed $0.15h$ fit allowance.

| Affected neighbourhood | Largest input lower bound, $h$ | Witness max movement, $h$ | Tight cap, $h$ | Loose cap, $h$ |
|---:|---:|---:|---:|---:|
| 15° | 0.02516 | 0.47044 | 0.020 | 0.50 |
| 30° | 0.05783 | 0.93067 | 0.040 | 1.00 |
| 45° | 0.09585 | 1.37172 | 0.070 | 1.45 |

The cap pairs are proposed from analytic geometry and a NumPy fixture probe. The witness movement column is rounded up. Actual movement and tolerance-aware bounds must be recomputed from the frozen inputs before case labels are issued. All three tight cases are expected to be certified infeasible and all three loose cases have an explicit feasible witness. The loose caps deliberately allow substantial change. These tests establish solver behaviour on known examples and do not imply that those cap values suit a facade. In particular, test-wise success at $1.45h$ says little about the same model at $0.25h$.

## Verification contract

1. **Freeze before running.** Record inputs and their hashes, face IDs, units, budgets, allowed changes, reference, settings, and numerical verification version. Independently validate the inputs, control and witnesses. Store the witnesses outside the runner inputs. Preregister a single attempt with a 300 s per-case limit and unchanged solver settings across each case family, apart from the declared cap and input scaling. Log setup and verifier time separately.
2. **Enforce the requested movement.** Verify $\max_i\lVert v_i-v_i^0\rVert \le d$ on reloaded indexed geometry. Check whether Cobra's chosen solver path supports a per-vertex cap. If it lacks this constraint, label the run as an uncapped search followed by a capped verdict and keep any qualifying result. A failed loose case effectively tests that particular search, with its recorded constraint capabilities.
3. **Check geometry.** Require identical indexed face lists, all quads, one connected orientable closed manifold, Euler characteristic zero, no duplicated faces, zero flipped, zero nonadjacent contacts or intersections, convex nondegenerate faces, corner angles between 20° and 160° and all edges at least $0.25h$. Require maximum absolute corner distance to the orthogonal best-fit plane divided by that face's maximum 3D diagonal to be at most $\varepsilon=10^{-10}$, and record the largest absolute error. Use canonical float64 coordinates and recheck visual exports before treating them as numerical evidence.
4. **Check fit and coverage.** Require maximum sampled two-way departure ≤ $0.15h$. Use analytic point-to-torus distance and an independent closest-point-to-triangles query. Include panel corners, boundary edges, and both panel triangle interiors. Subdivide each triangle barycentrically into 8 steps and repeat at 16. Sample the whole torus at the two frozen densities. Report both maxima, the witness region for each and sensitivity to refinement. For results within $0.005h$ of the limit, refine or report unresolved measurement. A sampled pass describes the sampling contract. A continuous bound can be used when available, as for the aligned witness. Check coverage over the full torus, including the closing seams.
5. **Verify the infeasibility certificate.** On each input face let $r_0=\sigma_{\min}/2$ for the centred 4×3 corner matrix and $D_0$ be the larger of the two input diagonal lengths. For any acceptable repaired face, the best-fit plane is at most $\varepsilon(D_0+2d)$ from each repaired corner. Each original corner is therefore at most $d+\varepsilon(D_0+2d)$ from that plane. The smallest achievable RMS original-corner distance is $r_0$. A verified strict inequality $r_0>d+\varepsilon(D_0+2d)$ proves infeasibility with the stated tolerance. Report one or more obstructing face IDs and the margin. Apply a numerical guard of $10^{-8}h$ to this strict comparison. If every panel falls short of this strict inequality, the feasibility question remains open.
6. **Report decisions case by case.** A passed witness establishes a feasible case, even if Cobra cannot find it. A certificate establishes a negative case before a solver call. A timeout or a planar mesh outside its limits is a search failure. Report preflight result, best feasible or failed attempt, worst cap excess, worst normalized flatness, worst absolute warp, sampled fit, bad face/edge IDs, coverage, stop reason, iterations and elapsed time. Review each grid in a preview and layered Rhino model with an optional linked OBJ for replay.

## Exit decision

The first checkpoint is the benchmark's integrity. Regenerate the fixtures from a clean folder, confirm the two controls and six independent labels, and reconcile the legacy warp and sampled-fit metrics with this contract before reporting results. The next checkpoint is whether Cobra recovers the loose-cap repairs and explains the tight-cap failures. A miss is evidence for improving repair search. A practical-cap sweep with few repairs is evidence for prioritising alternate layouts. A second independently labelled surface is needed before claiming performance beyond this torus.

Reuse the existing run and verification structures. The saved 216-face example is an additional historical case with its own geometry and tolerances. [Known-answer runner](scripts/increment10c_p1c.py) · [Independent verifier](scripts/increment09_preflight.py) · [Historical torus example](runs/critic_graphics_20261124_i1KCzR/diagrid/results.json)
