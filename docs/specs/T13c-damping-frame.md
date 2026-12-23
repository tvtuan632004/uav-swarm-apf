# T13c — Obstacle damping in the absolute frame under tracking

- Spec + tests + implementation: Claude (user authorization for this task only) ·
  Review: Codex
- Tests: `tests/test_t13c_damping_frame.py`; one expected value updated in
  `tests/test_t13b_tracking.py::test_remark2_assembly` (old law, explicitly allowed).
- Done when: all tests pass (0 failed, 0 skipped), ruff clean, and the small pilot
  `scripts/pilot.py --seeds 3 --n 5 10` is reported old vs new per cell with the three
  outcomes success / collision / timeout.
- **Intentional difference from `paper/main.tex` Remark "Moving formation"** (D012,
  proposed): the code uses v, not e, in the obstacle block of D. Proposed Remark wording:
  `docs/paper-notes.md`. The paper is not edited in this task.

## 1. Scope
In: the velocity multiplying the obstacle Hessian block of D in `TrackingController`;
an explicit ablation switch that restores the old law; a three-way run outcome in the
pilot CSV and the `run_scenario` CLI.
Out: gains, T1 (incl. D010), the gyroscopic term (stays ω_i × e_i), the reset, the
attraction and pair damping, B1.

## 2. Formulas
D (eq. 12, main.tex) has three blocks: attraction k_a I, obstacles [Q_ik]_+ (PSD
projection of the Hessian of φ(ρ_ik) g_i^n), and pairs (PSD radial/tangential curvature).
Remark "Moving formation" multiplies the whole of D by e_i = v_i − ċ(t). Obstacles are
static, so their dissipation must act on the absolute velocity. New law:

    e_i = v_i − ċ(t)
    u_i = c̈ + F_i − K_d e_i
          − K_r ( k_a e_i + Σ_k [Q_ik]_+ v_i + [D_pair e]_i ) + ω_i × e_i

- Pair block: depends only on v_i − v_j, so e and v give the same value (common ċ).
- Why: an agent at rest (v = 0) in front of an obstacle while its slot moves on gets
  −K_r [Q]_+ e = +K_r [Q]_+ ċ under the old law: it points into the obstacle and grows
  like ρ^-(m+2), faster than the repulsion ~ρ^-(m+1). Measured on the pre-T13c code
  (sphere R = 1 m, slot (20,0,5), ċ = (1.5,0,0), default gains, net obstacle acceleration
  along the outward normal): 0.8 m → +5.3, 0.7 m → −61.6, 0.6 m → −352,
  0.5 m → −1597, 0.3 m → −46795 m/s² (negative = into the obstacle).
- Power: the obstacle damping does −K_r v_iᵀ [Q_ik]_+ v_i ≤ 0 on every agent (PSD).

## 3. Public API
```python
APFController.components(p, v, *, slots=None, v_obstacle=None) -> ControlComponents
#   v_obstacle: (N, 3) m/s, velocity multiplying the obstacle block of D.
#   Default None = v (every existing call unchanged). Force, potential and omega do not
#   depend on it; gyroscopic stays omega × v.

TrackingController(slots, edges, obstacles, path, config=None, *,
                   obstacle_damping: Literal["absolute", "relative"] = "absolute")
#   "absolute": the law above (default).
#   "relative": old Remark-2 law (D times e) - ablation only.
#   Any other value: ValueError. Stored as .obstacle_damping.

uavapf.metrics.run_outcome(m: RunMetrics) -> Literal["success", "collision", "timeout"]
#   "collision" if m.collided, else "success" if m.success, else "timeout".
```
`RunMetrics.as_dict()` is not changed (its key set is tested in T12).

Outcome definition (unchanged from paper Table metrics): success = every agent within
ε_p = 0.3 m of its FINAL slot before T_max with no collision, position only (no speed
threshold; matches the usual convention in the multi-robot literature). The pilot CSV
gains a column `outcome`; the pilot summary prints the three rates. The `run_scenario`
CLI prints `outcome` and returns 0 = success, 1 = collision, 2 = timeout.

## 4. Edge cases
- Static path (ċ = 0): e = v, both modes ≡ `APFController` bit for bit.
- ρ ≥ ρ0: obstacle block, repulsion and β are zero; obstacle contribution is exactly 0.
- ρ ≤ contact_eps: clamped as in T11b (unchanged).
- N = 1, no edges: allowed (as today).

## 5. Acceptance criteria
1. One agent at rest, sphere (0,0,5) R = 1 m, final slot (20,0,5), path (−10,0,5) →
   (20,0,5), v_ref = 1.5, a_ref = 0.5, t = T/2 (ċ = (1.5,0,0), c̈ = 0). The obstacle
   contribution (controller with the sphere minus without) has a positive component along
   the outward normal at clearances 0.8, 0.7, 0.6, 0.5, 0.3 m. With
   `obstacle_damping="relative"` it is negative at 0.7 m and below (bug reproduced).
2. At ρ = ρ0 and beyond the obstacle contribution is exactly 0 in both modes.
3. Obstacle damping power ≤ 0 per agent on 2000 random states (k_g = 0 isolates it);
   the relative mode violates this on some of the same states.
4. Static path: output identical to `APFController` in both modes.
5. Attraction damping uses e (no obstacles, no active pairs: closed form).
6. Pair damping is unchanged by a common velocity offset and enters through e = v.
7. Vectorised vs loop: the obstacle contribution of each of N agents equals that of a
   single-agent controller with the same slot trajectory.
8. Unknown `obstacle_damping` raises ValueError.
9. `run_outcome` maps collision / success / timeout; CLI exit codes 0 / 1 / 2.

## 6. Notes for the reviewer
- Sign: the damping enters as −K_r D(·); check v (not e) reaches only the obstacle block.
- The Lyapunov argument of the Remark no longer has −K_r eᵀ D e ≤ 0 for the obstacle
  block (it is −K_r eᵀ[Q]_+ v); the proposed Remark wording states this.
- ω_i × e_i is not work-free in the absolute frame; unchanged here by instruction.
