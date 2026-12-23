# T13e — Bounded goal factor, absolute-velocity gyro, usable energy bound

- Spec + tests + code: Claude (user authorization for this task only) · Review: Codex
- Tests: `tests/test_t13e_goal_cap_gyro.py`, `tests/test_t13e_energy_bound.py`.
  No default, gain, reset rule, existing test or `paper/main.tex` changes.
- Decisions: D013 (bounded goal factor), D014 (gyro in the absolute frame), both PROPOSED.
- Done when: all tests pass, ruff clean, and the pilot of §4 is reported per cell
  (seeds 0–7 and 8–15 separately) with every collision listed.

## 1. Bounded goal factor (`APFConfig.goal_cap`, D013)
`goal_cap: float = inf` (m, R > 0; NaN and R ≤ 0 → ValueError). T1 uses
h(g) = gⁿ / (1 + (g/R)ⁿ) in place of gⁿ, g = ‖p_i − p_i^goal‖ (final slot, D010), in the
potential φ h, the force −(h∇φ + φ∇h) and the obstacle Hessian used by the PSD damping
∇²(φh) = hφ''nnᵀ + hφ'∇²ρ + φ∇²h + ∇φ∇hᵀ + ∇h∇φᵀ. With s = (g/R)ⁿ, d = p − p^goal:

    h' = n g^(n−1)/(1+s)²,  h'' = n g^(n−2)((n−1) − (n+1)s)/(1+s)³
    ∇h = a d,  ∇²h = a I + b d dᵀ,  a = h'/g = n g^(n−2)/(1+s)²,
    b = (h'' − h'/g)/g² = n g^(n−4)((n−2) − (n+2)s)/(1+s)³

Properties: h ≥ 0, h = 0 only at g = 0, h < Rⁿ, h increasing, h = gⁿ for R = ∞;
∇h = 0 at the slot (n ≥ 2), so the GNRON property is kept. `goal_cap = inf` runs the
unchanged code path (bit-for-bit). Public helper `uavapf.control.apf.goal_factor(g, n, cap)`
returns (h, a, b); b is set to 0 where g = 0 and it is singular (n = 3).

## 2. Gyro frame (`TrackingController(..., gyro_frame=...)`, D014)
`"relative"` (default): ω_i × e_i (Remark "Moving formation"). `"absolute"`: ω_i × v_i.
ω_i is unchanged. Unknown value → ValueError. Static path: both ≡ `APFController`.

## 3. Energy bound (proposed refinement, `docs/paper-notes.md`)
For gyro_frame = obstacle_damping = "absolute", no saturation, K = K_d + K_r k_a:
dW/dt ≤ Σ_i ‖Kċ + c̈‖²/(4K) − k_a Σ_i x_i·ċ for every velocity, with equality of the first
part at v_i = (Kċ + c̈)/(2K).

## 4. Pilot (`scripts/pilot.py`)
New flags: `--goal-cap R`, `--gyro-frame relative|absolute`, `--scenarios NAME…`,
`--methods apf b1`, `--a-max 5 inf`, `--tag`. Defaults reproduce the previous grid. CSV
gains `goal_cap`, `gyro_frame`. Runs (APF, a_max = 5, N = 5 and 10): S1-medium seeds 0–15
and S2, S3-line, S3-u, S4 seeds 0–2, each for (a) defaults and (b) R = 3 + absolute gyro.

## 5. Acceptance (tests)
1. h ≥ 0, h = 0 only at 0, increasing, h ≤ Rⁿ; h = gⁿ for R = ∞ (n = 2, 3; R = 1, 3, ∞).
2. h' and h'' against central differences.
3. Controller gradient against central differences of the potential (n = 2, 3; R = 1, 3, ∞).
4. One agent, one sphere or cylinder: damping − k_a v equals [∇²(φh)]_+ v with the Hessian
   from central differences of the gradient.
5. Force zero at the slots with a slot inside an influence region.
6. R = 1e9 matches R = ∞ (rtol 1e-9); default R = ∞; invalid R rejected.
7. Static path: both gyro frames ≡ `APFController` bit for bit.
8. "absolute": v_i·(gyro_i) = 0; "relative" does work on v when ċ ≠ 0; the two differ by
   ω × ċ.
9. On 3000 states (clearance 1.0–1.95 m, up to ~20 m behind the slot, R = ∞ and 3) the
   closed-loop dW/dt (central differences) never exceeds the bound of §3 for "absolute"
   (at both worst-case velocities and a random one); "relative" exceeds it at
   v_i = (Kċ + c̈ − ω_i × ċ)/(2K) on some states.
