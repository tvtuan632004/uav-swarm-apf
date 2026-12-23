# Design decisions

3–5 lines per entry, newest on top.

## 2026-12-23 · D020 (PROPOSED) · S4 closed, second and last tuning round, criteria vs B4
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

## 2026-12-23 · D018 (PROPOSED) · Seed split, equal tuning budget, ranges, score
Seeds: 0–99 pilots and trials; 100–115 tuning (stage 1: 100–103, stage 2: 104–115); 200–231
validation; ≥ 1000 only for the main experiment (runner flag `--final`). Budget per method: 64
scrambled-Sobol configs (00 = current default) × 6 cells × 4 seeds, then the best 8 × 12 seeds;
validation of the best 1 plus the defaults on 7 cells × 32 seeds. Ranges and cells:
`configs/tuning/search.yaml`. Score, fixed in advance and the same for every method: per run −1
for collision or error, else 0.5·success + 0.5·arrived_fraction; per config the mean over cells
of the mean over seeds; ties: lower median formation error, then config order (T16).

## 2026-12-23 · D017 (PROPOSED) · Baseline B4: centralised HOCBF-QP with OSQP
`baselines.HOCBFController`: capped-attraction tracking (k_a 1, F 2, K 1.6; no T1–T4) filtered
by one QP per call, min ½‖u − u_nom‖² + ½·1e4‖s‖², rows b̈ + 3ḃ + 2b ≥ −slack (8 nearest
obstacles, all pairs, margins 0.1 m), input octagon inside ‖u_i‖ ≤ a_max. Options: "braking"
barrier (Wang et al. 2017, eqs. (3), (6)), smooth left deadlock perturbation k_p. A failed
solve brakes at a_max. No reset; every gain is a config field (T17, same budget).

## 2026-12-23 · D016 (PROPOSED) · Seeded random S3/S4 geometry; law preset "proposed"
`GeneratorParams.random_geometry` (default False: every scenario bit-for-bit unchanged) draws
from the scenario rng, before the start noise: S3-line radius U(1, 2), shift U(±3)×U(±1) m;
S3-u depth U(3, 5), extra width U(2, 4), shift U(±2)×U(±0.5); S4 corridor U(max(3, 0.5W), 0.8W),
length U(4, 10), shift U(±2)×U(±1). S3 is redrawn until a nominal straight path is blocked.
S1, S2, S5 unchanged. Preset "proposed" (D012–D015 options) lives only in `control/presets.py`.

## 2026-12-23 · D015 (PROPOSED) · Capped attraction
`APFConfig.attraction_cap = F`: U_a = k_a l²(√(1 + ‖x‖²/l²) − 1), l = F/k_a, so the attraction
force stays below F and its damping block is the exact Hessian (0 ≺ H_a ⪯ k_a I). With the
absolute-frame gyro and obstacle damping the unsaturated energy grows at most linearly,
W(t) ≤ W(0) + A_F t + N F L(t) (paper-notes, T13f). Pilot S1 seeds 16–31: F = 2 with R = 1.5
vs R = 3 without cap gave collisions 5 → 1 (a_max 3), 3 → 0 (a_max 5), slower arrival; two
options changed at once, so the cap alone is not isolated (T13g review).
Default F = ∞ (unchanged) until decided.

## 2026-12-23 · D014 (PROPOSED) · Gyroscopic force on the absolute velocity under tracking
Option `TrackingController(..., gyro_frame="absolute")`: ω_i × v_i instead of ω_i × e_i (ω_i
unchanged). It does no work on v, which removes the W-linear term of the T13d bound and gives
√W ≤ √(W0 + A t) + √(N k_a/2)·(path length) (paper-notes, T13e). Default stays "relative"
(Remark 2) until the pilot and the paper owner decide.

## 2026-12-23 · D013 (PROPOSED) · Bounded goal factor in T1
`APFConfig.goal_cap = R`: h(g) = gⁿ/(1 + (g/R)ⁿ) replaces gⁿ (g to the final slot, D010).
Near the slot h ≈ gⁿ (GNRON fix kept); far away h < Rⁿ, so the repulsion is no longer
inflated by gⁿ (T13d stall diagnosis). Cost: a smaller guaranteed obstacle margin for the
same energy. Default R = ∞ (unchanged) until decided.

## 2026-12-23 · D012 (PROPOSED) · Obstacle damping uses v under tracking; three-way outcome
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
