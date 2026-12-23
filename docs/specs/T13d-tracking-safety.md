# T13d — Tracking energy identity and stuck-agent diagnosis

- Spec + tests + code: Claude (user authorization for this task only) · Review: Codex
- Tests: `tests/test_t13d_tracking_energy.py`. No controller, gain, reset rule or existing
  test changes; `paper/main.tex` untouched.
- Done when: all tests pass, ruff clean, the diagnosis for S1-medium (N = 5, 10; seeds 0–2;
  a_max = 5 m/s²) is reported in the handoff.

## 1. Energy identity (proposed proposition, `docs/paper-notes.md`)
x = p − p*(t), e = v − ċ, W = ½‖v‖² + ½k_a‖x‖² + U_r + U_pair (m²/s²). For the T13c law
(`obstacle_damping="absolute"`):

    dW/dt = Σ v·c̈ − (K_d + K_r k_a) Σ v·e − K_r vᵀ[Q]_+v − K_r vᵀD_pair v
            − Σ v·(ω × ċ) − k_a Σ x·ċ                                   (m²/s³)

B := the same without the two damping terms; dW/dt ≤ B.

Acceptance:
1. On 3000 random states (3 agents, sphere + infinite cylinder, obstacle clearance
   0.05–1.6 m, pairs ≥ d_min + 0.05 m, t ∈ [0, T]) the central difference of W along the
   closed loop (t, v, u) equals the identity to 1e-6 relative to the cancelling pieces
   (Σ|v·u| + Σ|v·F| + k_a Σ|x·v| + 1).
2. The new law never exceeds B (same tolerance); the relative law exceeds B on some state.
3. Identity and bound also hold at clearances exactly 0.05 m and 1.6 m.
4. For t ≥ T both laws give ċ-terms exactly 0 and dW/dt ≤ 0.

## 2. `scripts/diagnose_stuck.py`
`uv run python scripts/diagnose_stuck.py --scenario S1 --variant medium --n 5 10
--seeds 0 1 2 [--a-max 5] [--obstacle-damping absolute|relative]`

Runs each case as `scripts/pilot.py` does (same generator, stop rule, StallReset), records
every reset time with a wrapper (the reset rule itself is unchanged), and writes one CSV
row per agent whose final distance to its FINAL slot exceeds ε_p = 0.3 m, to
`$UAVAPF_RESULTS/diagnose_stuck/<scenario>-<variant>_amax<a>_<mode>.csv` (never the repo).
Quantities at the final sample, U = full potential with final slots (m²/s²):

| column | meaning | unit |
|---|---|---|
| final_dist, final_speed | ‖p_i − p_i^goal‖, ‖v_i‖ | m, m/s |
| grad_norm | ‖∇_{p_i}U‖ | m/s² |
| hess_eig0..2 | eigenvalues (ascending) of ∂²U/∂p_i² (3×3, central differences of ∇U, h = 1e-5 m, symmetrised) | 1/s² |
| n_obst_rho0, min_clearance | obstacles with ρ_ik ≤ ρ0; min_k ρ_ik | –, m |
| n_resets, reset_times | count and times (`;`-separated) | –, s |
| disp_after_reset | max ‖p_i(t) − p_i(t_r)‖ for t ∈ [t_r, t_r + 1.9 s], per reset | m |
| kick_energy | ½Δ² (per reset) | m²/s² |
| line_dU_min, line_s_min, line_barrier_minus, line_barrier_plus, line_dU_m3, line_dU_p3 | U(p_i + s d) − U(p_i) on s ∈ [−3, 3] m (step 0.05 m), d = unit(e_z × n) horizontal and ⟂ to the nearest obstacle normal n (e_x if n ∥ e_z); min and its s, max on each side, ends | m²/s², m |

Points of the line inside an obstacle use the T11b clamp (very large U); this is reported
as-is.

**Superseded (T13f):** the `line_*` columns overstated the escape barrier (they took the max
over a whole half-line). They are replaced by the minimax escape barrier of
`docs/specs/T13f-capped-attraction.md` §3.
