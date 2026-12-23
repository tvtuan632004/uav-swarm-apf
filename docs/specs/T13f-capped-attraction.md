# T13f — Capped attraction, linear energy bound, corrected escape barrier

- Spec + tests + code: Claude (user authorization for this task only) · Review: Codex
- Tests: `tests/test_t13f_capped_attraction.py`. No default, gain, reset rule, existing test
  or `paper/main.tex` changes. Decision: D015 (PROPOSED).
- Done when: all tests pass, ruff clean, the diagnosis and pilots below are reported.

## 1. Capped attraction (`APFConfig.attraction_cap = F`, m/s², default inf)
l = F/k_a, x = p − p*(t), q = √(1 + ‖x‖²/l²):

    U_a = k_a l²(q − 1) = k_a‖x‖²/(q + 1)        (m²/s²; the second form is used)
    force = −k_a x/q,  ‖force‖ < F               (m/s²)
    attraction block of D = ∇²U_a = (k_a/q)(I − x xᵀ/(l²q²)),  eig ∈ {k_a/q³, k_a/q} ⊂ (0, k_a]

F = inf runs the unchanged code path (bit-for-bit). F ≤ 0 or NaN → ValueError. Under
tracking x uses the moving slot (as the current attraction does); the block multiplies e.

## 2. Energy bound (PROPOSED, `docs/paper-notes.md`)
obstacle_damping = gyro_frame = "absolute", no saturation:
dW/dt ≤ N((K_d + K_r k_a)v̄ + ā)²/(4K_d) + N F‖ċ‖, W(t) ≤ W(0) + that·t-integral.

## 3. Escape barrier (`scripts/diagnose_stuck.py`)
The line columns of T13d are replaced by: `escape_barrier` = min over paths of
max U − U(p_i) from the stuck point to the first point with U < U(p_i), on a horizontal
4 cm grid within ±5 m (251 × 251) at the agent's height, other agents fixed, 8-connected
(bottleneck Dijkstra); `escape_dist`, `escape_dx`, `escape_dy` locate that point;
`grid_dU_min` is the lowest ΔU on the grid; inf / NaN if no lower point exists. The
vectorised agent potential is checked against `APFController.components` at 8 random grid
points per agent (relative 1e-7).

## 4. Pilot
New flags `--attraction-cap F`, `--seed-start S`, `--dt` (step-size override, used for the
step-size check). CSV gains `attraction_cap`, `dt`.

## 5. Acceptance (tests)
1. Default F = inf; invalid F rejected; F = 1e12 matches F = inf (rtol 1e-9).
2. ‖force‖ < F for ‖x‖ up to 1e6 m, force points to the slot.
3. U_a(slot) = 0, force 0 at the slot, U_a strictly increasing along every ray.
4. ‖x‖ = 1e-6 l: force = −k_a x, damping = k_a v, U_a = ½k_a‖x‖² (1e-9).
5. Single agent: damping(v) = Hessian from central differences of the gradient; symmetric;
   0 < eig ≤ k_a.
6. Gradient against central differences with obstacles, pairs, goal_cap and moving slots.
7. Rate bound of §2 on 3000 states (clearance 0.05–1.95 m, up to ~20 m behind), at the exact
   maximiser of the non-obstacle part, at the scalar-bound maximiser and at a random velocity,
   for R = ∞ and 1.5; the bound is reached to more than 50 % somewhere (not vacuous).
8. For t ≥ T, dW/dt ≤ 0.
