# T15a — Baseline B4: centralised high-order CBF quadratic program (OSQP)

- Spec + tests + code: Claude (user authorization for this task only) · Review: Codex
- Tests: `tests/test_t15a_b4_hocbf.py`. Dependency: `osqp` (added with `uv add osqp`).
  No default, gain, existing test or `paper/main.tex` change. Decision: D017 (PROPOSED).
- Sources: Xiao and Belta 2022 (HOCBF, linear class-K functions); Wang, Ames, Egerstedt 2017,
  eqs. (3), (6), (7) (braking barrier; checked in the T-RO PDF, see §4), Sec. VII
  (deadlock perturbation).
- Done when: all tests pass, ruff clean, the 76-run pilot is reported.

## 1. Model and nominal input

Double integrator, u_i in m/s². Moving slots p*(t) = c(t) + δ_i (D009); static slots if no
path (ċ = c̈ = 0). With x_i = p_i − p_i*(t), l = F/k_a, q_i = √(1 + ‖x_i‖²/l²):

    u_nom,i = c̈ − k_a x_i / q_i − K (v_i − ċ)                 (capped attraction, D015 form)
    u_nom,i += k_p exp(−(‖v_i‖/v_p)²) (−u_nom,iy, u_nom,ix, 0)   (only if k_p > 0)

Defaults k_a = 1 1/s², F = 2 m/s², K = 1.6 1/s, k_p = 0, v_p = 0.3 m/s. The rotation is a
smooth form of the "normal perturbation to the left of û_i" of Wang et al. Sec. VII
(the paper applies it only in a detected deadlock). F = inf gives k_a x_i.

## 2. Quadratic program (one per call, whole swarm)

Variables z = (u ∈ R^{3N}, s ∈ R^N). Minimise ½‖u − u_nom‖² + ½ w ‖s‖², w = 1e4, subject to
s ≥ 0 and the rows below. Every row is written as A z ≥ lower (OSQP form l ≤ Az ≤ u).

Barriers (margins m_o = m_p = 0.1 m, d_min = 0.5 m):
- obstacles: for each agent the `n_obstacles` = 8 nearest obstacles by clearance (all if
  fewer), b = ρ_ik − m_o, ḃ = n_ikᵀv_i, b̈ = n_ikᵀu_i + v_iᵀ∇²ρ_ik v_i with
  ∇²ρ = (P − nnᵀ)/(ρ + R) (P = I sphere, diag(1, 1, 0) infinite cylinder; capped cylinders
  are rejected, as in `APFController`). Row coefficients: nᵀ on u_i, 1 on s_i.
- pairs (all i < j): b = r_ij − d_min − m_p, e = (p_i − p_j)/r_ij, ḃ = eᵀΔv,
  b̈ = eᵀ(u_i − u_j) + (‖Δv‖² − ḃ²)/r_ij. Coefficients eᵀ on u_i, −eᵀ on u_j, 1 on s_i and s_j.

Barrier condition (`barrier`):
- "hocbf" (default): b̈ + (k₁ + k₂)ḃ + k₁k₂ b ≥ −slack, k₁ = 1, k₂ = 2 1/s
  (ψ₁ = ḃ + k₁b, ψ₂ = ψ̇₁ + k₂ψ₁, Xiao and Belta 2022).
- "braking": h = √(2 a b) + ḃ, ḣ + γh³ ≥ −slack, γ = 1 s/m², a = a_b = 0.85 a_max for
  obstacles and a = 2 a_b for pairs (Wang et al. eqs. (3), (6)); ḣ = a ḃ / √(2ab) + b̈.
  √ and 1/√ use max(b, b_floor), b_floor = 1e-6 m. Needs a finite a_max (else ValueError).

Input limit (only if a_max is not None, hard rows, inside the ball ‖u_i‖ ≤ a_max):
d_mᵀu_i ≤ 0.95 cos(π/8) a_max for d_m = (cos mπ/4, sin mπ/4, 0), m = 0..7, and
|u_iz| ≤ 0.3 a_max. Then ‖u_i‖ ≤ √(0.95² + 0.3²) a_max = 0.9962 a_max.

The QP is always feasible (slacks absorb every barrier row; the input rows contain u = 0).

## 3. Solver

One sparsity pattern per controller (rows fixed by N, the number of obstacle rows and a_max;
structural zeros kept). Each call updates q, l, u and the values of A and warm-starts
(OSQP 1.x, eps_abs = eps_rel = 1e-5, max_iter = 4000, polishing off). A call **fails** when
the status is neither "solved" nor "solved inaccurate" or the solution is not finite; then
u_i = −a_brake v_i/‖v_i‖ (0 if v_i = 0), a_brake = a_max (or `fallback_accel` = 5 m/s² if
a_max is None), and the warm start is reset to zero. Counters: calls, failures, inaccurate,
max slack, total call time (build + solve, whole swarm). No reset rule.

## 4. Check against the papers

- Wang et al. 2017 (T-RO 33(3)), read in the PDF: eq. (6) h_ij = √(2(α_i + α_j)(‖Δp_ij‖ −
  D_s)) + Δp_ijᵀΔv_ij/‖Δp_ij‖; eq. (3) ḣ + γh³ ≥ 0 (κ(h) = γh³); eq. (7) is the same row
  multiplied by ‖Δp‖ (re-derived). Obstacles use 2α_i (h̄_ik, Sec. III). Their limit is
  ‖u_i‖_∞ ≤ α_i (planar); here a_b = 0.85 a_max is below the octagon inradius 0.878 a_max.
  Vertical braking is limited to 0.3 a_max (spheres seen from above or below).
- Sec. VII deadlock: δ⊥ = k_δ [0 1; −1 0] û_i, called "a normal perturbation to the left of
  û_i"; read row-major that matrix turns û to the right, but the text and the stated clockwise
  motion mean left, which is (−u_y, u_x) as used here.

## 5. API (`uavapf.baselines`)

```python
@dataclass(frozen=True, slots=True)
class HOCBFConfig: ...  # every gain above is a field (T17 tunes them with the same budget)


class HOCBFController:
    def __init__(self, slots, obstacles, config=None, path=None, *, a_max=None): ...
    def nominal(self, t, p, v) -> FloatArray: ...  # u_nom, (N, 3)
    def build_qp(self, t, p, v) -> QPData: ...  # P, q, A, l, u, row kind/agent/other
    def __call__(self, t, p, v) -> FloatArray: ...  # (N, 3) m/s²
    def slots_at(self, t), slot_velocity(self, t): ...
    stats: calls, failures, inaccurate, max_slack, call_time (s)
```

## 6. Acceptance (tests)

1. Far from everything (barriers inactive, nominal inside the input set): u = u_nom.
2. Every barrier row (spheres, cylinders, pairs; both barriers): A_row·u − lower equals the
   condition evaluated with finite-difference ḃ, b̈ (and ḣ) along p(t) = p + vt + ½ut².
3. KKT residuals of the returned primal-dual pair are small on random states, and the
   result matches an independent solver (SciPy SLSQP) on small problems.
4. ‖u_i‖ ≤ a_max on random states, including near obstacles and pairs.
5. Head-on against a sphere and head-on pair, a_max = 2 and 5: no collision.
6. Two fresh runs give the same trajectory. Invalid configs raise ValueError.
7. Pilot: method "b4", columns `solver_failures`, `solver_inaccurate`, `max_slack`,
   `call_ms_swarm` (mean time of one controller call for the whole swarm, ms).
