# T21 — First complete ICUAS 2027 draft (`paper/icuas2027.tex`)

- Spec, draft, scripts and tests: Claude (user permission in chat) · Review: Codex, then the authors
- Tests: `tests/test_t21_icuas_draft.py`
- Done when: `scripts/check_latex.py paper/icuas2027.tex` reports no problem, the abstract has
  at most 180 words and the body at most 4300, every number in the draft has a row in §6,
  and the full test suite and ruff are green.

## 1. Scope and constraints

New file `paper/icuas2027.tex`, class `IEEEtran` `[conference]`, 8 pages assumed. New entries
in `paper/references.bib`. New scripts `scripts/paper_margins.py` and `scripts/check_latex.py`.
Unchanged: `paper/main.tex`, `src/`, every config, `paper/tables`, `paper/figures`. No
simulation. `paper_margins.py` only generates S1 scenarios (no integration) and refuses seeds
≥ 1000; it uses development seeds 0–99.

Floats: the inputs `tables/main`, `tables/tests`, `tables/ablation`, `figures/trajectories`,
`figures/amax`, plus one inline table of frozen parameters. The amax, scale and secondary
results appear in sentences only. Compile from `paper/` (the floats use paths relative to it).

## 2. Outline and word budget (body ≤ 4300 words, abstract ≤ 180)

| Section | Content | Words |
|---|---|---:|
| Abstract | problem, C1–C3 in one sentence each, primary result, cost, N10 failure | ≤ 180 |
| I Introduction | setting; what is known; exactly four contributions C1–C4 | 600 |
| II Related work | classical APF and GNRON; gyroscopic forces; potential-rate damping; flocking; CBF-QP. What each cited paper does, then what differs | 550 |
| III Problem | double integrator with norm saturation; spheres and vertical cylinders; slots on c(t) that stops at T; free set | 350 |
| IV Controller | apf-13-cap exactly as in `src/uavapf/control/{apf,tracking,reset}.py` and `experiments/runner.py`; frozen parameter table | 700 |
| V Analysis | Prop. 1 (T13f), S1 N5 margin, why the absolute frame; Prop. 2 (T13h). Proofs; scope after each | 850 |
| VI Protocol | scenarios; tuning budget and seed split; metrics; D021/D022 plan; baselines | 500 |
| VII Results | primary and cost; open vs closed S4; low a_max; ablation; N20; "Where the method loses" | 600 |
| VIII Limitations and conclusion | | 250 |

Three title options in a comment. Authors and affiliations TODO. Acknowledgment: TODO for the
IEEE AI-use disclosure (tools, sections, level of use).

## 3. Formulas (checked against `src/` at c7b4e17)

x_i = p_i − p_i*(t), e_i = v_i − ċ, g_i = ‖p_i − p_i^g‖ to the final slot (D010).
U_a = k_a ℓ²(√(1+‖x‖²/ℓ²) − 1), ℓ = F/k_a (D015). U_r = Σ φ(ρ_ik) h(g_i), φ = (η/m)(1/ρ − 1/ρ₀)^m,
h = gⁿ/(1 + (g/R)ⁿ) (D013). Pair: Morse on edges plus barrier on all pairs. Damping
d_i = H_a e_i + Σ_k [Q_ik]₊ v_i + Σ_j [G_ij]₊ (v_i − v_j) (D012). ω_i = k_g Σ β(ρ_ik)
[(p_i* − p_i) × n_ik + μ e_z], capped at Ω = k_g(1 + μ), term ω̄_i × v_i (D014, D019). Command
u_i = c̈ − ∇U − K_d e_i − K_r d_i + ω̄_i × v_i with T_i = c̈ − ∇U_a + K_d ċ + K_r H_a ċ replaced by
sat_S(T_i); S(a_max) from `safe_push_cap`; caps off at a_max = ∞. Stall reset of `reset.py`.

## 4. Claims (D025, literal)

- May claim: S4-closed N5 success far above every baseline at a_max 2, 3, 5; zero Proposed
  collisions in 2100 runs; zero collisions of the uncapped law at unlimited a_max; the cap
  removes the uncapped collisions at a_max 2 and 3 and raises S4-closed success; obstacle
  damping needs the absolute velocity; Hessian damping lowers jerk.
- May not claim: better than CBF-QP in general; proven swarm safety under saturation; a
  general escape from local minima; a success gain from Hessian damping.
- Must disclose (all in the text): failed 5-point criterion (D020: −6.25 in validation;
  −6.75 in the main run); S4-closed failure at N10/N20 and open-S4 N10 failure of the APF
  methods; the open-S4 loophole found after round one; the cap added after tuning and round
  two (seeds 36–47, check 48–59); tuning at a_max 5 only; B4 centralised, knows a_max, untuned
  limits; 9 B4 solver failures; B2 tuned after the others were frozen, on used validation
  seeds; trajectory figure illustrative at development seed 32; ablations not retuned; the
  cap raised median formation error in five of six holdout cells; success is the first
  arrival (3 Khatib runs ended outside a slot); the code review was not independent. The
  stall reset was not ablated. No "outperforms" without the scenario. Gyroscopic force,
  potential-rate damping and goal-scaled repulsion are not presented as new.

## 5. Checks

`scripts/check_latex.py FILE` (exit 1 on any problem; also prints word counts):
1. Every `\begin{x}` has a matching `\end{x}` in order; braces balance (ignoring `\{`, `\}`
   and comments), in FILE and in every `\input` file.
2. Every `\input{...}` and `\includegraphics{...}` file exists, relative to FILE's folder.
3. Every `\ref`, `\eqref`, `\label` target is defined exactly once (FILE plus inputs).
4. Every `\cite` key is in `references.bib` next to FILE.
5. Word counts outside comments, math, floats and the bibliography: abstract ≤ 180, body
   (after the abstract, to the bibliography) ≤ 4300.
6. Every decimal number and every integer ≥ 10 in the text, including inline math, appears
   in a source file (§6 list) or in the derived set of `paper_margins.py`.

`scripts/paper_margins.py`: Prop. 1 terms for S1-medium N5 wedge with the frozen apf-13 gains
(W(0) over seeds 0–99, A_F, W̄, pair and obstacle margins) and Prop. 2 values (S, ρ*, ρ**)
at a_max 2, 3, 5. Tests: formulas invert; S solves eq. (cap); D019 values reproduced at their
printed precision (S to 3 decimals, clearances ≈ 0.028/0.027/0.025); the draft's rounded
numbers are rounded in the safe direction (upper bounds up, lower bounds down) and equal the
checker's derived set; the rate bound of Prop. 1 holds on random states with the frozen gains,
and relative obstacle damping breaks it at a constructed state (negative control); seeds
≥ 1000 are refused; the checker catches each defect on synthetic files and passes on the
draft; every number of the draft occurs in the §6 table; every D025 disclosure, the four
contributions, the TODO(Han) markers and the author/AI-use TODOs are present.

## 6. Numbers in the draft and their sources

Source files for check 6: `paper/tables/*.tex`, `paper/figures/*.tex`, `docs/decisions.md`,
`docs/paper-notes.md`, `configs/experiments/main-*.yaml`, `configs/tuning/search*.yaml`,
`src/uavapf/scenarios/generate.py`, `src/uavapf/control/{apf,reset,reference}.py`,
`src/uavapf/experiments/runner.py`, `src/uavapf/baselines/hocbf.py`.

Abbreviations. Tm, Tt, Ta, Tx, Ts, Tsec: `paper/tables/{main,tests,ablation,amax,scale,secondary}.tex`.
Fa, Ft: `paper/figures/{amax,trajectories}.tex`. PM: output of `scripts/paper_margins.py`
(frozen apf-13 gains; S1-medium N5 wedge, seeds 0–99; no integration). gen:
`GeneratorParams` in `src/uavapf/scenarios/generate.py`. Counts are success/collision per
100 runs at a_max 5 m/s² unless stated. Constants inside formulas (2, √2, m + 2, …) come from
the formulas of §3 and `docs/paper-notes.md` (T13f, T13h) and are not listed.

| # | Draft sentence (section) | Numbers | Source |
|---|---|---|---|
| A1 | relative obstacle damping "collided, without retuning, in 95 of 100 forest runs" (Abstract; T22 wording) | 95, 100 | Ta, Proposed w/o cap, relative obstacle damping, S1 N10: 5/95; D025 |
| A2 | "succeeded in 88 of 100 runs through a closed narrow corridor with five UAVs, against 12" (Abstract) | 88, 100, 5, 12 | Tm, S4 closed N5; Tt primary; D025 |
| A3 | "trailed the CBF-QP by 6.75 percentage points" (Abstract) | 6.75 | Tt cost row; D025 |
| A4 | "with ten or more UAVs no method ... more than 6 of 100 runs" (Abstract) | 10, 6, 100 | Tm, S4 closed N10 (largest 6/0); Ts, S4 closed N20 (all 0); D025 |
| I1 | C1: relative obstacle damping, "without retuning, collided in 95 and 100 of 100 runs" (Intro; T22 wording) | 95, 100 | Ta, S1 N10 5/95 and S4 closed N5 0/100; D025 |
| R0 | flocking "adapts Algorithm 3 of [olfati2006]" (Related work, Protocol) | 3 | D023 |
| C1 | Table II tuned values F 2.621, η 0.1537, ρ0 2.723, R 2.216, K_d 1.69, K_r 0.07063, k_g 0.4496 | as listed | `configs/experiments/main-core.yaml`, apf-13-cap (hash 69716de551560b20, D024) |
| C2 | Table II defaults k_a 1, m 3, n 2, D_e 1, α 1, k_b 0.5, d_min 0.5, d_s 1.2, μ 0.2, ρ1 0.5 | as listed | `APFConfig` defaults, `src/uavapf/control/apf.py` |
| C3 | Table II push cap S = 2.027, 2.432, 3.060 at a_max 2, 3, 5 | as listed | D019; PM (2.026969, 2.432179, 3.059532) |
| C4 | Table II reset ε_v 0.05, ε_p 0.3, Δ 0.5, T_s 1, τ_d 2, K_max 5 | as listed | `ResetConfig` defaults, `src/uavapf/control/reset.py` |
| N1 | "The simulator clamps clearances at 1 mm" (Prop. 1 scope); flocking "clamped at 1 mm" (Protocol) | 1 | D005 (`contact_eps` 1e-3 m); D023 |
| N2 | S1 margin: v̄ 1.5 m/s, ā 0.5 m/s² | 1.5, 0.5 | gen `ref_speed`, `ref_accel` (D009) |
| N3 | S1 margin: T = 28.5 s, L(T) = 22.8 m | 28.5, 22.8 | `docs/paper-notes.md` (T13f); PM (28.5355, 22.8284) |
| N4 | S1 margin: A_F = 7.30 m²/s³ | 7.30 | PM 7.2970, rounded up (derived set) |
| N5 | "On development seeds 0–99, W(0) ≤ 1.69" | 0, 99, 1.69 | D018 (development seeds); PM max W(0) = 1.6844, rounded up (derived set) |
| N6 | "W̄ ≤ 509.1" | 509.1 | PM 509.0745, rounded up (derived set) |
| N7 | "r_ij ≥ 0.562 m against d_min = 0.5 m" | 0.562, 0.5 | PM 0.56274, rounded down (derived set); `APFConfig.d_min` |
| N8 | "ρ_ik ≥ 0.054 m" | 0.054 | PM 0.05488, rounded down (derived set) |
| N9 | "smallest slot clearance that S1 allows, 1 m, ... 0.042 m" | 1, 0.042 | gen `keep_clear`; PM 0.04203, rounded down (derived set) |
| N10 | Prop. 2: clearance 0.0275, 0.0265 and 0.0253 m at a_max 2, 3 and 5 | as listed | PM 0.027509, 0.026546, 0.025365, rounded down (derived set); D019 (≈0.028, 0.027, 0.025) |
| P1 | RK4 at a fixed step of 0.01 s (T22 wording); collision at r_ij ≤ d_min = 0.5 m | 0.01, 0.5 | gen `dt`; D002; `APFConfig.d_min` |
| P2 | success within ε_p = 0.3 m before T_max = T + 20 s | 0.3, 20 | `src/uavapf/experiments/runner.py`; gen `ref_settle` |
| P3 | "in the main experiment this happened in 3 runs, all of Khatib APF" | 3 | D025 (D024 count) |
| P4 | v̄ 1.5 m/s, ā 0.5 m/s², free distance 20 m, wedge with 2 m spacing, noise 0.2 m per axis | as listed | gen `ref_speed`, `ref_accel`, `length`, `spacing`, `start_noise`; main-*.yaml (wedge) |
| P5 | S1: radii 0.3–0.6 m, 6 per 100 m², at least 1 m from starts and slots, one straight path blocked | 0.3, 0.6, 6, 100, 1 | gen `tree_radius`, `densities["medium"]`, `keep_clear`; `_s1` (blocked path) |
| P6 | S2: half of the slots (rounded up), radius 0.4–0.8 m, clearance 0.4–1.5 m | 0.4, 0.8, 1.5 | gen `_s2` (ceil(n/2)), `s2_radius`, `s2_clearance` |
| P7 | S3: one sphere of radius 1–2 m | 1, 2 | gen `rg_sphere_radius` (D016) |
| P8 | S4: width between max{3 m, 0.5W} and 0.8W, length 4–10 m; wall ends 6 m (open) or 30 m (closed) beyond | 3, 0.5, 0.8, 4, 10, 6, 30 | gen `corridor_min_width`, docstring (0.5 W), `rg_corridor_ratio_max`, `rg_corridor_length`, `wall_extent`, `closed_wall_extent`; D020 |
| P9 | CBF-QP: 8 nearest obstacles; octagon 0.878 a_max, vertical 0.3 a_max, braking 0.85 a_max | 8, 0.878, 0.3, 0.85 | D024; `src/uavapf/baselines/hocbf.py` (`n_obstacles`, `vertical_ratio`, `brake_ratio`) |
| P10 | budget: 64 sets (default + 63 Sobol points), 4 seeds per cell, best 8 on 12 seeds, best set on 32 seeds per cell | 64, 63, 4, 8, 12, 32 | D018; `configs/tuning/search*.yaml` |
| P11 | "The second round used 8 cells for tuning and 9 for validation" | 8, 9 | `configs/tuning/search2.yaml` (8 `cells` + 1 `validation_extra_cells`); D020 (9 cells) |
| P12 | score −1 for collision or runner error, else ½ success + ½ arrived fraction | 1 | D018 |
| P13 | "All tuning used a_max = 5" | 5 | `configs/tuning/search*.yaml` (a_max: 5); D025 |
| P14 | seeds 0–99, 100–131, 200–231, 300–331, 1000–1099 | as listed | D018 (0–99, 100–115, 200–231); D020 (116–131, 300–331); D024 (1000–1099) |
| P15 | "none of these three methods completed open S4 with N = 10 through the entrance" | 10 | D021 |
| P16 | cap motivated by development seeds 36–47 and checked once on 48–59 | 36, 47, 48, 59 | D022; D019 |
| P17 | primary cell S4 closed N5 at a_max 5; pooled S1+S2 with N 5, 10; 95% bootstrap | 5, 10, 95 | D021; D022 |
| P18 | 5-point criterion failed on validation (−6.25 for Proposed w/o cap) | 5, 6.25 | D020 |
| P19 | "16000 runs at one code version, seeds 1000–1099 (100 per cell), with no runner errors" | 16000, 1000, 1099, 100 | D025; D024 |
| R1 | Table main gives counts at a_max = 5 | 5 | Tm caption |
| R2 | primary: 88 of 100 vs 12; 76 discordant; p = 2.6×10⁻²³ | 88, 100, 12, 76, 2.6, 23 | Tt; D025 |
| R3 | cost: 373 of 400 vs all 400; −6.75 (95% interval −9.25 to −4.25); 5-point limit | 373, 400, 6.75, 95, 9.25, 4.25, 5 | Tt; D025; D020 |
| R4 | secondary: 67 vs 12; 58 and 3 discordant; p = 3.3×10⁻¹⁴ | 67, 12, 58, 3, 3.3, 14 | Tt; D025 |
| R5 | 373 pairs: formation error 0.092 vs 0.333 m; effort 13.3 vs 32.0; jerk 0.93 vs 1.88; clearance 0.471 vs 0.190; times 30.8 and 30.4 s | as listed | Tsec |
| R6 | "no collision in its 2100 distinct runs"; uncapped law "none in 500 runs without saturation" | 2100, 500 | D025 |
| R7 | open S4: CBF-QP 100 of 100 (N5), 97 (N10); 103 of 500 and 252 of 1000 UAVs around | as listed | Tm; D025 |
| R8 | S4 closed: CBF-QP 12 runs with N5 | 12 | Tm |
| R9 | APF open and closed identical (88 and 6 for Proposed) | 88, 6 | Tm |
| R10 | trajectory figure at development seed 32 | 32 | Ft; D025 |
| R11 | N10: no method above 6 of 100 in S4 closed; APF methods at most 6 in open S4 | 10, 6, 100 | Tm |
| R12 | a_max 2 (400 runs per method): 372/0, 293/61, 313/0, 97/268, 113/239; a_max 3: 377/0, 348/8, 312/0, 168/113, 204/88 | as listed | Tx totals; D025 |
| R13 | cap removed 61 and 8 collisions; S4-closed 64 → 100 and 66 → 98 | as listed | Tx (Total row; S4 closed N5 row) |
| R14 | S4 closed N5: Proposed 100, 98, 88 at a_max 2, 3, 5; CBF-QP 13, 12, 12 | as listed | Tx; Tm; Fa |
| R15 | S1 N10: CBF-QP every run at every limit; Proposed 81 and 88 at a_max 2 and 3 | 10, 81, 88 | Tx; Tm; Ta |
| R16 | relative obstacle damping: 5 successes, 95 collisions (S1 N10) vs 99; all 100 S4-closed runs collided | 5, 95, 99, 100 | Ta |
| R17 | relative gyro frame: no success in S4 closed vs 67 | 67 | Ta |
| R18 | Proposed without gyro: S4 closed 88 → 44 | 88, 44 | Ta; D025 |
| R19 | K_r = 0: 97 → 95 (S1), 88 → 91 (S4 closed) | as listed | Ta; D025 |
| R20 | 95 S1 N10 pairs: median RMS jerk 2.80 → 4.14 m/s³, higher without in all 95 | 95, 2.80, 4.14 | D025 |
| R21 | uncapped goal factor: 19 instead of 99 (S1), 92 instead of 67 (S4 closed) | as listed | Ta |
| R22 | uncapped attraction collided in 6, 21, 58 S1 runs at a_max 5, 3, 2 | as listed | Ta |
| R23 | N20 totals over four cells: 277/0, 283/0, 300/0, 252/4, 239/43; no success in S4 closed | as listed | Ts |
| R24 | 9 QP solver failures, 3 with N10 and 6 with N20 | 9, 3, 6, 10, 20 | D025 |
| R25 | loses: CBF-QP every S1/S2 run; 709 of 900 vs 661; 300 of 400 vs 277 (N20) | as listed | Tm, Ts, Tx; D025 |
| R26 | pooled deficit 6.75 points broke the 5-point criterion | 6.75, 5 | Tt; D020; D025 |
| R27 | S2 N5: Khatib APF 93 vs Proposed 85 | 93, 85 | Tm |
| R28 | cap cost in S1: 97 vs 99 (N10), 93 vs 99 (N20) | as listed | Tm; Ts |
| R29 | holdout: cap raised median formation error in five of six cells | 5, 6 | D022; D019 |
| R30 | "advantage ... confined to the closed corridor with five UAVs ... at all three acceleration limits" | 5, 3 | Tx; Tm |
| K1 | conclusion: "no collision in 2100 runs"; ten or more UAVs unsolved | 2100, 10 | D025; Tm; Ts |
| T22-1 | CBF-QP perturbation: input rotated by 90° to the left, weight 2.882 at rest, decay exp(−(‖v_i‖/0.3 m/s)²), weight tuned in [0, 3] (Protocol) | 90, 2.882, 0.3, 0, 3 | `hocbf.py` `nominal` (rotation (−u_y, u_x, 0), `deadlock_speed` default 0.3); main-core.yaml b4-17 `deadlock_gain: 2.882`; `configs/tuning/search*.yaml` (`deadlock_gain` 0.0–3.0) |
| T22-2 | "Size of the effect": reference at 1.5 m/s, ρ_c = 0.4677 m (Analysis) | 1.5, 0.4677 | gen `ref_speed`; PM `damping_crossover` 0.467724, rounded down (derived set); D026 |
| T22-3 | "88 of its 100 S1 runs with N = 10 at a_max = 5 came closer ... than ρ_c = 0.4677 m" (Results, ablation) | 88, 100, 10, 5, 0.4677 | PM `count_below` on main-core.jsonl (apf-13, S1-medium/N10/wedge/a5): 88 of 100; D026 |
| T23-1 | controller time inside closed-loop S1 runs, N 5 to 40, seeds 0–4; i9-14900K, Python 3.12; median 0.29–0.38 ms (Proposed), 0.28–1.78 ms (CBF-QP); 95th percentile at most 0.54 and 3.22 ms; no solver failure (Results; replaces T22-4 and T22-5, withdrawn) | 5, 40, 0, 4, 3.12, 0.29, 0.38, 0.28, 1.78, 0.54, 3.22 | `scripts/bench_methods.py` output; D026 |

## T22 — First revision of the draft

- Spec, revision, scripts and tests: Claude (user permission in chat) · Review: Codex, then the authors
- Start: main at 5e743ad. Unchanged: `src/`, every config, the stored results (read only). No
  swarm experiment; the only runs are single controller calls in the timing script.
- Done when: the items below are in the draft, `check_latex.py` reports no problem with the
  abstract ≤ 180 and the body ≤ 4500 words (new limit), every number has a row in §6 (T22
  rows added at the end), and the full tests and ruff are green.

### T22.1 Changes to the text

1. CBF-QP: its nominal input carries a tuned deadlock perturbation (`HOCBFController.nominal`):
   u ← u + w R u with R the 90° left rotation in the horizontal plane and
   w = deadlock_gain · exp(−(‖v_i‖/deadlock_speed)²); frozen b4-17: deadlock_gain 2.882 (tuned
   in 0–3), deadlock_speed 0.3 m/s (default, not tuned). Say it again at open S4, without
   claiming it is the only cause of the detours.
2. C1 strength: "should" instead of "must" in the abstract and C1; with the relative velocity
   our energy argument no longer applies (no claim that no bound exists); in the introduction
   the choice decides whether our energy argument gives a bound; 95/100 and 100/100 carry
   "without retuning".
3. After "Why the absolute velocity": with constant h, the frozen gains and the reference moving
   at 1.5 m/s straight at the obstacle, relative obstacle damping at a waiting UAV,
   K_r ‖ċ‖ h φ″(ρ), exceeds the repulsion h |φ′(ρ)| for ρ < ρ_c. In Results: the number of
   Proposed w/o cap runs in S1 N10 at a_max 5 (main-core, seeds 1000–1099) whose
   `min_clearance` is below ρ_c, called descriptive and post hoc.
4. Controller time (`scripts/bench_methods.py`, §T22.3) in one or two sentences in Results,
   with its limits (our Python code, OSQP in C, a centralised QP over all pairs; a distributed
   QP would cost less). If the numbers do not support "cheap to evaluate", change the phrase.
5. Notation: one meaning per symbol. Formation width W → B; κ instead of β in the proof of
   Prop. 2; no bold a for a unit vector; also fix the other double uses found (speed s and
   smoothstep s, scalar G and matrix G_ij, x̂ for the pair direction, bold e for e_z,
   proof vector t and reset direction t, Δt and the reset Δ, β-agents).
6. Layout: split eq. (5) (eq:Ur) over two lines. Table main: S3 before S4, by reordering
   `CORE_CELLS` in `scripts/make_paper_results.py` and regenerating; only `paper/tables/main.tex`
   may change, and only in row order.
7. Baselines: every method feeds the reference acceleration c̈ forward (checked:
   `khatib.py` `__call__`, `olfati_saber.py` `gamma_term`, `hocbf.py` `nominal`, and the push
   T_i of Proposed).
8. Remove the code-review sentence from the limitations (it stays in D024).
9. Add a TODO line for a code and data availability statement.
10. Body ≤ 4500, abstract ≤ 180, all D025 rules; §6 rows for every new number.

### T22.2 Crossover clearance (`scripts/paper_margins.py`)

With u = 1/ρ − 1/ρ₀: φ′(ρ) = −η u^{m−1}/ρ², φ″(ρ) = η((m−1)u^{m−2}/ρ⁴ + 2u^{m−1}/ρ³). h and η
cancel, so K_r v φ″ > |φ′| ⇔ K_r v((m−1)ρ₀/(ρ(ρ₀−ρ)) + 2/ρ) > 1. The left side tends to ∞ at
both ends of (0, ρ₀) and has one minimum, so there are two roots ρ_c < ρ_c′: the damping wins
for ρ < ρ_c and in a thin layer ρ > ρ_c′ near ρ₀, where both terms are small. Functions:
`damping_crossover(cfg, speed) -> (rho_c, rho_c2)` and
`count_below(rows, threshold, config, cell) -> (count, total)`; the CLI reads
`DIR/main-core.jsonl` only when `--results DIR` is given. Tests: both roots solve the equation
(also against φ′, φ″ by central differences), the damping exceeds the repulsion just below
ρ_c and not just above, the count on synthetic rows (strict <, only the named config and
cell), and ρ_c rounds to the value in the draft.

### T22.3 Controller timing (`scripts/bench_methods.py`) — withdrawn, replaced by T23

Methods from `configs/experiments/main-core.yaml` with their frozen hashes: Proposed
(apf-13-cap, caps at a_max 5), CBF-QP (b4-17, a_max 5), flocking (b2-28), Khatib APF (b1-48),
built as `experiments/runner.py::simulate_job` builds them. Scenes: S1-medium wedge,
N = 5, 10, 20, 40, development seeds 0–4 (seeds ≥ 1000 refused). States: at 0.2, 0.4, 0.6
and 0.8 of the reference duration, p = p*(t) + 𝒩(0, 0.3² I), v = ċ + 𝒩(0, 0.3² I), redrawn
until clearance > 0.05 m and separations > d_min + 0.05 m; from each state 10 consecutive
states 2.5 ms apart (one RK4 stage at dt 0.01 s), so warm starts see nearby states as in a
run. One call = one command for the whole swarm. Single thread (BLAS/OpenMP variables set
to 1 before NumPy is imported); one untimed warm-up pass, then 2 timed passes (400 calls per
method and N); median and 95th percentile in ms. The script prints the CPU, OS, Python,
NumPy, SciPy and OSQP versions; the result is recorded in D026 with the machine and date.
Run when the PC is idle (load checked before the run). Tests: statistics on known data,
hashes and caps of the built controllers, refusal of seeds ≥ 1000, and a tiny run.

## T23 — Controller time inside closed-loop runs

- Spec, script, tests and the paragraph: Claude (user permission in chat) · Review: Codex
- Start: main at 9ac1c2c. Why: the T22 timing used random open-loop states; OSQP hit its
  iteration limit in 17–25% of those CBF-QP calls (never in the S1 main runs), and jumping
  between unrelated states broke its warm start. The T22 timing is withdrawn (D026).
- Unchanged: `src/`, configs, stored results; the paper changes only in "Controller time" and
  in sentences that depend on it.

### T23.1 Timing protocol (`scripts/bench_methods.py`)

- Methods: Proposed (apf-13-cap), CBF-QP (b4-17), flocking (b2-28), Khatib APF (b1-48) from
  `main-core.yaml`, hashes checked. Cells S1-medium, wedge, a_max 5, N = 5, 10, 20, 40;
  development seeds 0–4 (seeds ≥ 1000 refused). 80 closed-loop runs, one at a time.
- Each run is `experiments/runner.py::simulate_job` itself; only `runner.simulate` is
  replaced for the run by a wrapper that passes a timing proxy of the controller. The proxy
  times every whole-swarm call (`time.perf_counter_ns`) and forwards everything else, so the
  controllers, the reset, the stop rule and the metrics are those of the experiments. The
  original `simulate` is restored afterwards, also on error.
- Single thread (BLAS/OpenMP variables set to 1 before NumPy is imported). The first 100 calls
  of each run are discarded. Per run: outcome, timed calls, median, 95th and 99th percentile
  (ms), solver failures (CBF-QP). Per method and N: outcomes, pooled calls and the same
  percentiles over the pooled calls of the five runs.
- Identity check: for one run per method (N = 5, seed 0) the timed row equals an untimed
  `simulate_job` row in every field except `wall_s` and `call_ms_swarm`.
- Output: printed table with CPU, OS, Python, NumPy, SciPy, OSQP; optional JSON outside the
  repo (`--out`). Run when the PC is idle; record in D026, replacing the T22 table.
- The random-state code of T22 and its tests are removed.
- Tests: percentiles on known data; the random-state names are gone; the cells are
  S1-medium/N{5,10,20,40}/wedge/a5; the proxy returns the same commands and forwards
  attributes; `runner.simulate` is restored after an error; seeds ≥ 1000 refused (function and
  command line); the proxied controllers are those `simulate_job` builds (caps of Proposed,
  a_max and deadlock gain of CBF-QP; checked with a stand-in `simulate` that stops the job);
  a timed Khatib APF run (N = 5, seed 0) equals the untimed run and `measure` discards the
  first 100 calls; `same_row` ignores only `wall_s` and `call_ms_swarm`; `main` pools the
  runs per method and N and returns 1 when an identity check differs.

### T23.2 Paper and table script

- "Controller time" is rewritten with the closed-loop numbers in at most 70 words, keeping the
  limits (Python against OSQP in C, centralised QP over all pairs, a distributed QP would cost
  less); the 91 ms and the non-convergence sentence are removed.
- `scripts/make_paper_results.py`: the trajectory simulation runs only with `--trajectories`;
  the default rebuild never simulates and leaves the trajectory figure as it is;
  `--skip-trajectories` is removed. Test: the default `main` never calls `trajectory_panels`,
  `--trajectories` calls it once.
