# Design decisions

3–5 lines per entry, newest on top.

## 2026-12-25 · D026 · Controller timing and crossover clearance for the paper (T22, timing redone in T23)

[T22](specs/T21-icuas-draft.md) adds two descriptive results to `paper/icuas2027.tex`; the
stored results were only read. T23 replaced the timing with closed-loop runs at development
seeds 0–4 (no main seed).

- Crossover (`scripts/paper_margins.py`, spec T22.2): with constant h, the frozen apf-13 gains
  and the reference at 1.5 m/s straight at an obstacle, relative obstacle damping
  K_r‖ċ‖hφ″ exceeds the repulsion h|φ′| for ρ < ρ_c = 0.467724 m (paper: 0.4677) and for
  ρ > 2.467166 m (thin layer below ρ0 = 2.723). In main-core, apf-13 in S1-medium N10 a5 has
  88 of 100 runs with min_clearance < ρ_c (89 below 0.468 m, 90 below 0.47 m). Descriptive
  and post hoc.
- Timing, first version (T22, spec T22.3): **withdrawn in T23.** It timed single calls at
  random open-loop states near the reference. On those states OSQP hit its iteration limit
  (4000, "maximum iterations reached") in 17–25% of the CBF-QP calls (68 to 100 of 400 per N),
  which never happened in the S1 main runs, and jumping between unrelated states broke its
  warm start. Its CBF-QP 95th percentile (91 ms at N = 40) measured that, not the controller
  in a run, so the comparison was unfair to CBF-QP.
- Timing (T23, `scripts/bench_methods.py`, spec T23.1), 2026-12-25 23:25–23:37 +07, PC idle
  (total CPU load 3–7% just before). Intel Core i9-14900K, Windows 11 (10.0.26300), CPython
  3.12 (3.12.14), NumPy 2.5.3, SciPy 1.18.1, OSQP 1.1.3, one thread. Each run is
  `runner.simulate_job` in S1-medium, wedge, a_max 5, development seeds 0–4, with every
  whole-swarm controller call timed; the first 100 calls of each run are discarded. Median /
  95th / 99th percentile in ms over the pooled calls of the five runs per method and N:

| Method | N = 5 | N = 10 | N = 20 | N = 40 |
|---|---|---|---|---|
| Proposed (apf-13-cap) | 0.290 / 0.416 / 0.568 | 0.296 / 0.433 / 0.708 | 0.305 / 0.441 / 0.742 | 0.376 / 0.544 / 0.879 |
| CBF-QP (b4-17) | 0.282 / 0.436 / 0.651 | 0.375 / 0.562 / 0.804 | 0.655 / 1.052 / 1.478 | 1.781 / 3.217 / 4.092 |
| Flocking (b2-28) | 0.152 / 0.231 / 0.390 | 0.171 / 0.274 / 0.453 | 0.226 / 0.351 / 0.585 | 0.565 / 0.775 / 1.239 |
| Khatib APF (b1-48) | 0.080 / 0.150 / 0.265 | 0.089 / 0.149 / 0.273 | 0.104 / 0.223 / 0.336 | 0.220 / 0.329 / 0.528 |

  Timed calls per method and N: 52745 to 123749 (7329 to 32045 per run, 1266448 in all).
  Successes of 5 at N = 5, 10, 20, 40: Proposed 4 (1 timeout), 5, 5, 4 (1 timeout); CBF-QP
  5, 5, 5, 5 with 0 solver failures; flocking 5, 5, 5, 5; Khatib APF 4, 4, 3, 1 (the rest
  collisions).
  Identity check (N = 5, seed 0, every method): the timed row equals the untimed
  `simulate_job` row in every field except `wall_s` and `call_ms_swarm`. Rounded in the paper:
  medians Proposed 0.29–0.38 ms and CBF-QP 0.28–1.78 ms for N = 5 to 40; 95th percentile at
  most 0.54 and 3.22 ms; no solver failure. For orientation, the user's slower machine gave the
  same pattern (CBF-QP about 6 times its N = 5 median at N = 40, Proposed nearly flat, no
  solver failure) with medians 1.4–1.8 (Proposed) and 2.1–2.5 (CBF-QP) times ours.

## 2026-12-25 · D025 (ACCEPTED) · Main results and what the paper may claim

The main run of D024 finished once at commit c7b4e17: 16000 rows from a clean tree, no runner
errors. [T20](specs/T20-paper-results.md): `scripts/make_paper_results.py` validates the five
files and writes `paper/tables` and `paper/figures`; a second run gives identical bytes.
Counts are success/collision; seeds 1000–1099; a_max 5 m/s² unless stated.

- Primary (D022), S4-closed N5: Proposed 88/100 vs CBF-QP 12/100, discordant 76 and 0, raw
  two-sided exact McNemar p = 2.6e-23.
- Cost (D022), S1+S2 N5/N10: 373/400 vs 400/400, −6.75 percentage points, seed-bootstrap
  95% CI −9.25 to −4.25.
- Secondary (D021), S4-closed N5: Proposed w/o cap 67 vs CBF-QP 12, discordant 58 and 3
  (p = 3.3e-14).
- Core totals of 900: Proposed 661/0, Proposed w/o cap 611/0, CBF-QP 709/0, Flocking (b2-28)
  449/3, Khatib APF (b1-48) 450/35.
- Totals of 400, same order: a_max 2: 372/0, 293/61, 313/0, 97/268, 113/239;
  a_max 3: 377/0, 348/8, 312/0, 168/113, 204/88.
- Ablation, S1 N10 / S4-closed N5: relative obstacle damping 5/95 and 0/100;
  apf-13-cap-no-gyro 98/0 and 44/0; apf-13-cap-no-hessian-damping 95/0 and 91/0 (Proposed:
  97/0 and 88/0). RMS jerk in S1 N10 over the 95 pairs where both succeed: median 2.80 m/s³
  with and 4.14 m/s³ without Hessian damping, lower with it in 95 of 95.
- main-unsat: 0 collisions in 500. Proposed: 0 collisions in 2100 distinct runs.
- Open S4: CBF-QP succeeds 100/100 (N5) and 97/100 (N10) by sending 103 of 500 and 252 of
  1000 UAVs around the wall. No UAV of any method goes around in S4-closed, and the APF
  methods never do.
- D024 count: 3 successful runs ended with an agent outside its slot, all Khatib APF (S2 N10,
  seed 1044, at a_max 2, 3 and 5).

**The paper may claim:** in the closed narrow corridor with N5, Proposed succeeds far more
often than every baseline at a_max 2, 3 and 5; Proposed had zero collisions in 2100 runs, and
the uncapped law had zero at unlimited acceleration; the cap removes the collisions of the
uncapped law at a_max 2 and 3 (61 and 8 of 400 to 0) and raises S4-closed success; obstacle
damping needs the absolute velocity (relative velocity collides in 95/100 and 100/100 runs);
Hessian damping lowers jerk.

**The paper may not claim:** that Proposed is better than the CBF-QP in general (CBF-QP
leads in S1 N10, S2 and the core totals); proven swarm safety under saturation (the T13h bound
covers one obstacle with fixed h, D019); a general escape from local minima; a success gain
from Hessian damping in the final method (95 vs 97 and 91 vs 88).

**The paper must disclose:** criterion 3 of D020 failed (6.75 points behind CBF-QP in S1+S2,
more than 5); with N10 and N20 every method fails in S4-closed (at most 6/100 at N10, 0 at
N20), and the APF methods fail in open S4 N10 too; the open-S4 loophole and its history
(found after round one, S4-closed added in T17, D020); the cap was added after tuning and
after round two (D022); all methods were tuned only at a_max 5; B4 is a centralised QP that
knows a_max, with fixed untuned limits (D024); B4 had 9 QP solver failures, all in
S4-closed N10 (3) and N20 (6); B2 was tuned after the others were frozen (D023); the
trajectory figure is illustrative, at development seed 32. The disclosures of D021–D024
still apply.

## 2026-12-24 · D024 (ACCEPTED) · Final main experiment: methods, files and counts

[T19](specs/T19-final-main-files.md) is the last change to the main experiment. The methods
are apf-13-cap (`69716de551560b20`, the paper method, D022), apf-13 (`c85adca1ad9f0842`, the
no-cap ablation), b1-48 (`19de63396dc55949`), b2-28 (`4129e57011f9bfcb`) and b4-17
(`74667b54203b58f9`). Seeds are 1000–1099, and the cells are those of D021.

| File | Configurations | Runs |
|---|---|---:|
| main-core | apf-13-cap, apf-13, b1-48, b2-28, b4-17 | 4500 |
| main-amax | the same five | 4000 |
| main-scale | the same five | 2000 |
| main-ablation | apf-13-cap, apf-13, the six apf-13 ablations of D021, apf-13-cap-no-gyro (kg 0, `45040d3bc0ebe958`), apf-13-cap-no-hessian-damping (kr 0, `b28064149e87ccc3`) | 5000 |
| main-unsat | apf-13; the caps are off at unlimited a_max, so this also covers apf-13-cap | 500 |
| Total | | 16000 |

After the first run at a seed ≥ 1000, no method, parameter, scenario or criterion may change.
All five files run once at the same commit.

**B2 tuning.** b2-28 (base defaults) has c1_alpha 0.8136, c1_beta 258.8, c1_gamma 1.507
and d_obs 0.4413 m. It was selected with `search-b2.yaml` at commit 2b211c3 and validated on
seeds 300–331, 32 runs per cell. Successes: S1-medium N5/N10 32/31, S2 N5/N10 26/22,
S3-line N10 32, and 0 in each of the four S4 open and closed cells; 143 of 288, with 1
collision. c1_beta (range 3–300) and d_obs (range 0.4–2 m) lie close to the edges of their
ranges. The ranges were not extended.

**Analysis.** The primary test and the cost report are those of D022: apf-13-cap vs b4-17
success in S4-closed N5 at a_max = 5 m/s² (raw two-sided exact McNemar p), with the pooled
S1+S2 success difference and its seed-bootstrap 95% CI. Comparisons with B1, B2 and apf-13
are secondary and Holm-adjusted within their table (D021).

**From the code review.** Success is the first instant at which all agents are in their
slots (within ε_p, before T_max, no collision), so a successful run can end with an agent
outside its slot. 8 of 6044 earlier successful runs did, all B1 or B4. Report this count
(rows with outcome success and arrived_fraction < 1) for the main run. B4 has fixed limits
that are not tuned: a horizontal input octagon of 0.878 a_max, a vertical limit of
0.3 a_max, braking at 0.85 a_max, and the 8 nearest obstacles. The review was done by the
author of most of the code. The disclosures of D021–D023 still apply.

## 2026-12-24 · D023 (ACCEPTED) · Baseline B2: Olfati-Saber flocking on assigned slots

[T14](specs/T14-b2-olfati-saber.md): `baselines.OlfatiSaberController` is Algorithm 3 of
Olfati-Saber (IEEE TAC 2006). It keeps the source constants: ε 0.1, a = b = 5, h_α 0.2,
h_β 0.9, r = 1.2 d and c2 = 2√c1. Four adaptations: (a) each agent tracks its own moving slot,
u^γ = c̈ − c1^γ σ1(q − p_i*) − c2^γ (p − ċ), instead of one common γ-agent; (b) d is the
smallest distance between two final slots, so the formation is an equilibrium of the α term,
and a slot pair in (d, 1.2 d] is an error; (c) infinite vertical cylinders use the sphere
β-agent in the horizontal plane and keep z and p_z; (d) the obstacle distance is clamped at
1 mm, so the β term stays finite and points outward inside an obstacle (D005). No reset and
no gyro. Tuned fields: c1_alpha, c1_beta, c1_gamma and d_obs (defaults 2, 50, 2, 0.6 m).

B2 is tuned alone with [`search-b2.yaml`](../configs/tuning/search-b2.yaml). It uses the same
budget, Sobol seed, cells and seeds as round two (`search2.yaml`). apf-13, apf-13-cap, b1-48
and b4-17 stay frozen (D021, D022). Disclose that B2 was tuned after the other methods were
frozen, and that its validation seeds 300–331 were already used for them. The d_obs range came
from a development scan on seeds 32–33: 0 of 144 runs succeeded with d_obs 1–4 m, and 26 of
144 with 0.5–1.5 m. The source's d′ = 0.6 d (1.2 m here) is not used. The code reproduced the
user's six prototype runs on seeds 32–33 (T14 §7).

## 2026-12-24 · D022 (ACCEPTED) · Capped tracking becomes the paper method

The user made this decision before any run at seed ≥ 1000. The paper method is
apf-13-cap (apf-13 with `saturation_cap: auto`). apf-13 becomes the no-cap ablation
and remains in every main file. Update the main files once, together with B2.

The primary test is apf-13-cap vs b4-17 success in S4-closed N5 at a_max = 5 m/s²,
using the raw two-sided exact McNemar p-value. Always report the pooled S1+S2
success difference alongside it (N5/N10, a_max = 5 m/s²), with a 95% bootstrap CI
resampling whole seeds across all four cells. Report the D021 comparison of apf-13
vs b4-17 as secondary.

Disclose that the cap was added after tuning and after round two, motivated by
development seeds 36–47 and checked once on seeds 48–59. The cap level is computed
from the frozen gains. D020's tuning criteria were evaluated on apf-13, before
the cap was added. The cap increased median formation error in five of the six
holdout cells. The other analysis and disclosure rules in D021 still apply.

## 2026-12-24 · D019 (ACCEPTED) · Saturation-aware tracking cap

The optional `saturation_cap: auto` caps the velocity-independent tracking vector at
S and the total gyro vector at Ω = kg(1 + μ). It requires absolute gyro and obstacle
damping and finite attraction. For bounded acceleration the calculation uses h = Rⁿ,
V = S/kd, K = kd + kr ka and G = ΩV. Solve M(ρ*) = 2S + 2G + KV and
V² = √2 a_max ρ* at the limiting S. For apf-13, S is 2.027, 2.432 and 3.060 m/s² at
a_max 2, 3 and 5 m/s². Unlimited acceleration disables the caps. The default `none`
preserves the frozen parameters and hashes.

The [T13h analysis](paper-notes.md#single-obstacle-braking-bound-with-the-tracking-cap-t13h-d019)
gives a continuous-time clearance bound for one inbound passage past one obstacle with
fixed h and bounded entry speed. The wider braking layer gives positive clearance
margins of approximately 0.028, 0.027 and 0.025 m at the three limits. These hypotheses
do not extend to the swarm. D022 records the user's decision about the main experiment.

**Reproduction, seeds 36–47.** All 120 runs matched the supplied outcomes. The entries
are success / collision / timeout. At each S1 limit the cap traded collisions or
successes for additional timeouts. The capped run gained five successes in each S4-closed cell.

| Cell | apf-13 | apf-13-cap |
|---|---:|---:|
| S1-medium N10 a2 | 7/5/0 | 7/0/5 |
| S1-medium N10 a3 | 11/1/0 | 7/0/5 |
| S1-medium N10 a5 | 12/0/0 | 10/0/2 |
| S4-closed N5 a2 | 7/0/5 | 12/0/0 |
| S4-closed N5 a5 | 6/0/6 | 11/0/1 |

**Isolated cylinder checks.** At each limit all 60 constant-h approaches cleared the
cylinder at its calculated S. On the same cylinders, scanning integer S from 2 m/s²
in steps of 1 m/s² found the first contacts at S = 6, 7 and 9 m/s² for limits 2, 3 and
5 respectively (41, 29 and 35 contacts out of 60). These runs start at speed S/kd.

**Holdout, seeds 48–59.** The fixed 216-run trial completed with no runner errors
and no subsequent controller or configuration changes. Mean arrived fraction and
minimum clearance include all runs. Median formation error covers successes and
timeouts. B4 diagnostics are the maximum slack and sum of solver failures in each cell.

| Cell | Method | Success/collision/timeout | Mean arrived | Min clearance (m) | Median formation error (m) | B4 max slack | B4 failures |
|---|---|---:|---:|---:|---:|---:|---:|
| S1-medium N10 a2 | apf-13 | 8/4/0 | 0.667 | −0.0026 | 0.3445 | – | – |
| S1-medium N10 a2 | apf-13-cap | 11/0/1 | 0.992 | 0.3199 | 1.8468 | – | – |
| S1-medium N10 a2 | b4-17 | 12/0/0 | 1.000 | 0.2003 | 0.1403 | 0.000655614 | 0 |
| S1-medium N10 a3 | apf-13 | 12/0/0 | 1.000 | 0.0112 | 0.3728 | – | – |
| S1-medium N10 a3 | apf-13-cap | 11/0/1 | 0.992 | 0.3255 | 1.0546 | – | – |
| S1-medium N10 a3 | b4-17 | 12/0/0 | 1.000 | 0.1899 | 0.1227 | 0.000752147 | 0 |
| S1-medium N10 a5 | apf-13 | 12/0/0 | 1.000 | 0.2805 | 0.3592 | – | – |
| S1-medium N10 a5 | apf-13-cap | 11/0/1 | 0.992 | 0.3947 | 0.5093 | – | – |
| S1-medium N10 a5 | b4-17 | 12/0/0 | 1.000 | 0.1859 | 0.1201 | 0.000657100 | 0 |
| S4-closed N5 a2 | apf-13 | 5/0/7 | 0.883 | 0.3651 | 1.8358 | – | – |
| S4-closed N5 a2 | apf-13-cap | 12/0/0 | 1.000 | 0.5461 | 1.9982 | – | – |
| S4-closed N5 a2 | b4-17 | 0/0/12 | 0.767 | 0.1887 | 2.3097 | 0.000842228 | 0 |
| S4-closed N5 a5 | apf-13 | 5/0/7 | 0.883 | 0.5270 | 1.8290 | – | – |
| S4-closed N5 a5 | apf-13-cap | 9/0/3 | 0.950 | 0.5270 | 1.3613 | – | – |
| S4-closed N5 a5 | b4-17 | 0/0/12 | 0.750 | 0.1813 | 2.3366 | 0.000888872 | 0 |
| S2 N10 a2 | apf-13 | 10/0/2 | 0.967 | 0.4045 | 0.1051 | – | – |
| S2 N10 a2 | apf-13-cap | 10/0/2 | 0.967 | 0.3706 | 0.8401 | – | – |
| S2 N10 a2 | b4-17 | 12/0/0 | 1.000 | 0.1881 | 0.0584 | 0.000328290 | 0 |

Discordant successes for matched seeds, reported as first method only / second method only.

| Cell | apf-13 / apf-13-cap | apf-13 / b4-17 | apf-13-cap / b4-17 |
|---|---:|---:|---:|
| S1-medium N10 a2 | 1/4 | 0/4 | 0/1 |
| S1-medium N10 a3 | 1/0 | 0/0 | 0/1 |
| S1-medium N10 a5 | 1/0 | 0/0 | 0/1 |
| S4-closed N5 a2 | 0/7 | 5/0 | 12/0 |
| S4-closed N5 a5 | 0/4 | 5/0 | 9/0 |
| S2 N10 a2 | 0/0 | 0/2 | 0/2 |
| Total | 3/15 | 10/6 | 21/5 |

Totals are 52/4/16 for apf-13, 64/0/8 for apf-13-cap and 48/0/24 for b4-17.
The cap added one timeout at each S1 limit and raised median formation error in
five of six cells compared with apf-13. The largest B4 slack was 0.000888872,
with zero solver failures across all 72 B4 runs.

## 2026-12-23 · D021 (ACCEPTED) · Frozen methods and main experiment analysis
The paper method is apf-13 (preset `proposed`, hash `c85adca1ad9f0842`). The frozen
baselines are b1-48 (`19de63396dc55949`) and b4-17 (`74667b54203b58f9`). Their exact
parameters are copied from tuning2's validation file into
[`main-core.yaml`](../configs/experiments/main-core.yaml). Code defaults stay in place.

The five files in [T18](specs/T18-freeze-main-experiment.md) fix the wedge design at seeds
1000–1099, with random S3/S4 geometry. They cover the nine validation cells, six single-option
ablations, acceleration limits of 2 and 3 m/s², scaling to N20, and the unsaturated safety
check for apf-13. These parameters are final. A method or variant, including planned T13h
or B2, may be added only before the first run of any seed ≥ 1000. Run all five files once
at the same commit.

The primary comparison is apf-13 vs b4-17 success in S4-closed N5 at a_max = 5 m/s²,
using the raw two-sided exact McNemar p-value. Always present the pooled S1+S2 success
difference beside it (N5/N10, a_max = 5 m/s²), with a 95% bootstrap CI resampling whole
seeds across the four cells. Make no non-inferiority claim. Report collisions per method
and cell with 95% Wilson intervals, using completed non-error runs as the denominator
and showing errors separately. All other hypothesis tests are secondary and Holm-adjusted
within their table.

Always disclose the open-S4 outcome and through/around counts, the discovery of the
around-wall loophole after round one, and that ablations are not retuned. B4 is a centralised
all-pairs QP and uses a_max in its controller. The apf-13 controller is unaware of a_max. The tuning
validation found that all three frozen methods failed to complete S4 through the entrance
at N10. Report the open and closed results in the main experiment.

## 2026-12-23 · D020 (ACCEPTED) · S4 closed, second and last tuning round, criteria vs B4
Round one (D018, `search.yaml`) is finished; rows at commit efab609 (before T16a), rankings
recomputed with the T16a tie rule, same selection. Validation seeds 200–231, 32 runs per cell,
successes apf-13 / b4-17 / b1-59: S1 N5 32/32/30, S1 N10 32/32/24, S2 N5 31/32/32, S2 N10
28/32/32, S3-line N10 32/32/23, S4 N5 23/32/0, S4 N10 1/30/0; total of 224 179/222/141;
collisions 0/0/19. S4 N5, apf-13 vs b4-17: discordant pairs 0 and 9, exact McNemar p = 0.0039.
Only after seeing that result was it found that b4-17 reaches S4 success partly by flying
around the end of the entrance wall, which extends 6 m beyond the formation. Both S4 variants
are reported: S4 unchanged and S4-closed (wall 30 m beyond the outermost start or slot, T17).
Round two (`search2.yaml`: round one's methods, ranges, Sobol seed, budget and score; cells add
random S4-closed N = 5, 10; seeds 116–131, validation 300–331) is the last. Criteria for the
best apf against the best b4 on validation seeds 300–331 (9 cells, 288 pairs): (1) apf
collisions ≤ 2; (2) S4-closed N = 5: apf success higher than b4, exact McNemar p < 0.05, using
the raw p (one test fixed in advance, not Holm-adjusted); (3) pooled S1 and S2 success not more
than 5 percentage points below b4. Failing (1) or (2) means the paper does not claim an
advantage over b4. D019 stays reserved for T13h.

Round-two validation was run at commit `daa1027`, on seeds 300–331 (32 runs per cell).

| Cell | apf-13 | b4-17 | b1-48 |
|---|---:|---:|---:|
| S1 N5 | 32 | 32 | 24 |
| S1 N10 | 31 | 32 | 24 |
| S2 N5 | 29 | 32 | 32 |
| S2 N10 | 28 | 32 | 31 |
| S3-line N10 | 32 | 32 | 31 |
| S4 N5 | 23 | 32 | 0 |
| S4 N10 | 0 | 32 | 0 |
| S4-closed N5 | 23 | 5 | 0 |
| S4-closed N10 | 0 | 0 | 0 |
| Total successes / 288 | 198 | 229 | 142 |
| Collisions | 1 | 0 | 17 |

Criterion (1) passed (1 ≤ 2). Criterion (2) passed (21 apf-only vs 3 b4-only successes,
raw exact McNemar p = 0.00028). Criterion (3) failed: 120/128 vs 128/128, a difference of
−6.25 percentage points against the unchanged −5 point limit. D020 specified no consequence
for failing (3) alone. Apply the user's round-one roadmap rule to present this as a trade-off
and ask the advisor. The paper must not claim that the proposed method outperforms B4.

## 2026-12-23 · D018 (ACCEPTED) · Seed split, equal tuning budget, ranges, score
Seeds: 0–99 pilots and trials; 100–115 tuning (stage 1: 100–103, stage 2: 104–115); 200–231
validation; ≥ 1000 only for the main experiment (runner flag `--final`). Budget per method: 64
scrambled-Sobol configs (00 = current default) × 6 cells × 4 seeds, then the best 8 × 12 seeds;
validation of the best 1 plus the defaults on 7 cells × 32 seeds. Ranges and cells:
`configs/tuning/search.yaml`. Score, fixed in advance and the same for every method: per run −1
for collision or error, else 0.5·success + 0.5·arrived_fraction; per config the mean over cells
of the mean over seeds; ties: lower median formation error, then config order (T16).

## 2026-12-23 · D017 (ACCEPTED) · Baseline B4: centralised HOCBF-QP with OSQP
`baselines.HOCBFController`: capped-attraction tracking (k_a 1, F 2, K 1.6; no T1–T4) filtered
by one QP per call, min ½‖u − u_nom‖² + ½·1e4‖s‖², rows b̈ + 3ḃ + 2b ≥ −slack (8 nearest
obstacles, all pairs, margins 0.1 m), input octagon inside ‖u_i‖ ≤ a_max. Options: "braking"
barrier (Wang et al. 2017, eqs. (3), (6)), smooth left deadlock perturbation k_p. A failed
solve brakes at a_max. No reset; every gain is a config field (T17, same budget).

## 2026-12-23 · D016 (ACCEPTED) · Seeded random S3/S4 geometry; law preset "proposed"
`GeneratorParams.random_geometry` (default False: every scenario bit-for-bit unchanged) draws
from the scenario rng, before the start noise: S3-line radius U(1, 2), shift U(±3)×U(±1) m;
S3-u depth U(3, 5), extra width U(2, 4), shift U(±2)×U(±0.5); S4 corridor U(max(3, 0.5W), 0.8W),
length U(4, 10), shift U(±2)×U(±1). S3 is redrawn until a nominal straight path is blocked.
S1, S2, S5 unchanged. Preset "proposed" (D012–D015 options) lives only in `control/presets.py`.

## 2026-12-23 · D015 (ACCEPTED) · Capped attraction
`APFConfig.attraction_cap = F`: U_a = k_a l²(√(1 + ‖x‖²/l²) − 1), l = F/k_a, so the attraction
force stays below F and its damping block is the exact Hessian (0 ≺ H_a ⪯ k_a I). With the
absolute-frame gyro and obstacle damping the unsaturated energy grows at most linearly,
W(t) ≤ W(0) + A_F t + N F L(t) (paper-notes, T13f). Pilot S1 seeds 16–31: F = 2 with R = 1.5
vs R = 3 without cap gave collisions 5 → 1 (a_max 3), 3 → 0 (a_max 5), slower arrival; two
options changed at once, so the cap alone is not isolated (T13g review).
Default F = ∞ (unchanged) until decided.

## 2026-12-23 · D014 (ACCEPTED) · Gyroscopic force on the absolute velocity under tracking
Option `TrackingController(..., gyro_frame="absolute")`: ω_i × v_i instead of ω_i × e_i (ω_i
unchanged). It does no work on v, which removes the W-linear term of the T13d bound and gives
√W ≤ √(W0 + A t) + √(N k_a/2)·(path length) (paper-notes, T13e). Default stays "relative"
(Remark 2) until the pilot and the paper owner decide.

## 2026-12-23 · D013 (ACCEPTED) · Bounded goal factor in T1
`APFConfig.goal_cap = R`: h(g) = gⁿ/(1 + (g/R)ⁿ) replaces gⁿ (g to the final slot, D010).
Near the slot h ≈ gⁿ (GNRON fix kept); far away h < Rⁿ, so the repulsion is no longer
inflated by gⁿ (T13d stall diagnosis). Cost: a smaller guaranteed obstacle margin for the
same energy. Default R = ∞ (unchanged) until decided.

## 2026-12-23 · D012 (ACCEPTED) · Obstacle damping uses v under tracking; three-way outcome
Under tracking the obstacle block [Q_ik]_+ of D multiplies the absolute velocity v_i, not
e_i = v_i − ċ (obstacles are static); attraction and pair blocks keep e, the gyro keeps ω×e.
The old law put +K_r[Q]_+ċ into the obstacle for an agent at rest (T13c). It stays as the
ablation `obstacle_damping="relative"`. Each run is success | collision | timeout; success is
position-only against the final slots. Code now differs from Remark 2 (wording: paper-notes).

## 2026-11-11 · D011 · GitHub remote for project backup
The user explicitly requested an upload to `tvtuan632004/uav-swarm-apf`, superseding
D008's no-remote decision. The repository is public. Routine agent turns still leave
commits to the human unless the human explicitly requests a commit or push.

## 2026-10-11 · D010 · Under tracking, the T1 goal factor uses the final slot
With g_i measured to the moving slot p_i*(t), an agent riding its slot has g_i ≈ 0 and the
T1 repulsion vanishes (it followed a slot through an obstacle), and an agent held back
sees g_i^n explode (blow-ups also at dt = 0.001 s). g_i = ‖p_i − p_i^goal‖ keeps the GNRON
fix at the final formation and makes U_r time-invariant. Prototype: S1–S4 success 8 % → 75 %,
collisions 92 % → 0 %. Static case unchanged. Needs a matching edit of Remark 2 (paper).

## 2026-10-11 · D009 · Moving formation centre for the main experiments (user, Q1)
The centre follows a straight minimum-jerk reference (v_ref = 1.5 m/s, a_ref = 0.5 m/s²)
from the start to the goal centroid, with the Remark-2 law (feed-forward c̈, e = v − ċ).
S5 keeps static slots. B1 gets the same reference for a fair comparison (T13b).

## 2026-10-11 · D008 · No GitHub: local git only (superseded by D011)
The user does not want a remote. History lives in local git; the human commits between
agent turns. Verification = `scripts\setup.cmd` on Windows + Claude's Linux run.
`.github/workflows/ci.yml` stays in the repo (harmless, ready if a remote is added later).

## 2026-10-11 · D007 · Agents take turns; Codex runs in an isolated environment
Codex's Windows sandbox created a `.venv` and a `%TEMP%\pytest-of-Admin` that the user's
account could not use. Codex now sets `UV_PROJECT_ENVIRONMENT=.venv-codex` and
`PYTEST_DEBUG_TEMPROOT=.pytest_tmp/codex`. Only one agent works in the folder at a
time; every turn ends with a handoff entry and a git commit by the user.

## 2026-10-11 · D006 · Two saturation regimes in every experiment
Proposition 2 needs a_max ≥ ū(c̄); Table 4's a_max = 5 m/s² can violate it (head-on
swap). Layer-1 experiments run (a) unsaturated, to check the theory, and (b) with
a_max = 5 m/s², reporting the fraction of time saturated and collisions. An a_max
sweep {2, 5, 10, ∞} m/s² is added to the ablation table (T18).

## 2026-10-11 · D005 · Contact is an outcome, not an exception
Inside a run the controller never raises on contact: it evaluates rho and r − d_min
clamped at `contact_eps` (default 1e-3 m) and stays finite. Collisions are detected
by `uavapf.metrics.safety` and end the run through a stop function, so one colliding
run cannot abort a Monte-Carlo batch. Construction-time checks stay strict (T11b).

## 2026-10-11 · D004 · Norm saturation for the plant
Use per-agent Euclidean-norm acceleration saturation, matching the existing
simulator, T03 spec, and README. The user delegated this choice after the PDF
draft used elementwise saturation. `paper/main.tex` now defines norm saturation
in (1) and uses the same norm in Proposition 2.

## 2026-10-11 · D003 · Obstacle primitives: sphere + vertical capped cylinder
Two primitives cover S1–S5 (trees/poles/buildings = cylinders, balloons/blobs =
spheres). Cylinders are z-aligned with optional infinite ends, and ρ is the exact
signed distance, so n̂ = ∇ρ is C¹ everywhere outside. Degenerate normals (centre,
axis) are fixed unit vectors (+e_z, +e_x) so repulsion never vanishes.

## 2026-10-11 · D002 · Fixed-step RK4, continuous-time control
The plant is integrated with fixed-step RK4 and the controller is evaluated at
every stage (no zero-order hold). Fixed steps keep Monte-Carlo runs comparable
and reproducible; adaptive stepping is out of scope unless T11 shows stiffness.
Speed limit is a post-step projection and is disabled in energy tests.

## 2026-10-11 · D001 · Results live outside the repo
Simulation output is large and machine-specific. All writers resolve their output
root through `uavapf.paths.results_root()`, controlled by env var `UAVAPF_RESULTS`
(point it at the HDD). Default `./results/`, which is git-ignored.

## 2026-10-11 · D000 · Single source of truth for formulas
`paper/main.tex` defines every equation. Code cites equation numbers; tests are
derived from the paper, not from the implementation. A mismatch is reported in
the handoff log, never silently "fixed" on one side.
