# Notes for paper/main.tex (proposals, not applied)

## Remark 2 (Moving formation), after D010 — proposed wording

> For a moving centre c(t), the slots p_i*(t) = c(t) + δ_i are tracked by the attraction
> and the gyroscopic goal term, while the goal factor of the obstacle potential keeps the
> final slots, g_i = ‖p_i − p_i^goal‖. The law becomes
> u_i = p̈_i* − ∇_{p_i}U − K_d e_i − K_r [D e]_i + ω_i × e_i with e_i = v_i − ṗ_i*.
> U_r is then time-invariant; with V = ½‖e‖² + U the only cross term is
> Σ_i ∇_{p_i}U_r · ċ, which vanishes outside obstacle influence regions and once the
> reference stops (t ≥ T), after which the closed loop is exactly the static controller
> and Theorems 1–2 apply from the state reached at T.

Why (simulation evidence, docs/pilot-2026-10-11.md §Tracking): with g_i measured to the
moving slot, an agent riding its slot has g_i ≈ 0, which switches T1 off, so it followed
its slot through an obstacle; agents held back by an obstacle saw g_i^n grow without bound.

## Remark 2 (Moving formation), after D010 + D012 (T13c) — proposed wording, supersedes the above

> For a moving centre c(t), the slots p_i*(t) = c(t) + δ_i are tracked by the attraction
> and the gyroscopic goal term, while the goal factor of the obstacle potential keeps the
> final slots, g_i = ‖p_i − p_i^goal‖. With e_i = v_i − ṗ_i*, the law becomes
>
>   u_i = p̈_i* − ∇_{p_i}U − K_d e_i − K_r ( k_a e_i + Σ_k [Q_ik]_+ v_i + [D_pair e]_i ) + ω_i × e_i .
>
> The obstacle block of D acts on the absolute velocity v_i because the obstacles are
> static: it dissipates motion relative to the obstacle exactly as in the static case and
> vanishes for an agent at rest. The pair block depends only on v_i − v_j, so it is the
> same for e and v. U_r is time-invariant. With V = ½‖e‖² + U, the damping contributes
> −K_r k_a ‖e‖² − K_r eᵀ D_pair e − K_r Σ_{i,k} v_iᵀ[Q_ik]_+ v_i + K_r Σ_{i,k} ċᵀ[Q_ik]_+ v_i;
> the last term and the cross term Σ_i ∇_{p_i}U_r · ċ are nonzero only inside obstacle
> influence regions and vanish once the reference stops (t ≥ T), after which the closed
> loop is exactly the static controller and Theorems 1–2 apply from the state reached at T.

Why the change (T13c, `docs/specs/T13c-damping-frame.md`): multiplying the whole of D by e,
as the current Remark does, gives an agent at rest in front of an obstacle the term
+K_r [Q]_+ ċ, which points into the obstacle and grows like ρ^−(m+2), faster than the
repulsion ~ρ^−(m+1). With default gains (sphere R = 1 m, ċ = 1.5 m/s, slot 20 m beyond)
the net obstacle acceleration along the outward normal was +5.3 m/s² at ρ = 0.8 m but
−61.6, −352, −1597 and −46795 m/s² at ρ = 0.7, 0.6, 0.5 and 0.3 m. The old law remains in
the code as an ablation (`TrackingController(..., obstacle_damping="relative")`).

Open for the paper owner: ω_i × e_i (unchanged in T13c) is work-free in the e-frame,
not for the absolute velocity; decide whether the analysis needs ω_i × v_i near obstacles.

## PROPOSED Proposition "Safety under a moving centre" (T13d; not in main.tex)

Status: derivation checked term by term and numerically (`tests/test_t13d_tracking_energy.py`:
identity vs central differences of W along the closed loop on 3000 states, worst relative
error 1.7e-7; each sign flip is detected). Not reviewed by the paper owner.

**Setting and assumptions.**
(A1) Model ṗ_i = v_i, v̇_i = u_i, **no saturation**.
(A2) Admissible formation (Assumption `as:formation`) for the **final** slots p_i^goal:
ρ_ik(p_i^goal) > 0 and d_min < d_s < min d_ij*. The moving slots p_i*(t) = c(t) + δ_i may
cross obstacles; nothing below needs them to be free.
(A3) Static obstacles; spheres and infinite vertical cylinders (so ρ, n are smooth on the
free set and the closed loop is locally Lipschitz, Lemmas `lem:potential`, `lem:psd`).
(A4) Reference c ∈ C², ċ, c̈ continuous, ‖ċ‖ ≤ v̄, ‖c̈‖ ≤ ā, and **finite T** with
ċ(t) = c̈(t) = 0 and c(t) = goal for t ≥ T (true for `StraightPath`: v̄ = v_ref, ā = a_ref).
(A5) The T13c law (D012), **without the T11b clamp** (exact continuous time) and without
resets (resets: see the last paragraph):
u_i = c̈ − ∇_{p_i}U − K_d e_i − K_r(k_a e_i + Σ_k[Q_ik]_+ v_i + [D_pair e]_i) + ω_i × e_i,
e_i = v_i − ċ, x_i = p_i − p_i*(t), U = ½k_a‖x‖² + U_r + U_pair, U_r with g_i = ‖p_i − p_i^goal‖ (D010).
(A6) p(0) ∈ Free. K = largest number of obstacles whose influence region (ρ ≤ ρ0) one agent
can be in at once (K ≤ number of obstacles).

**Energy.** W = ½‖v‖² + ½k_a‖x‖² + U_r(p) + U_pair(p). U_r and U_pair do not depend on t
(D010; Morse desired distances are those of the final slots). Using ẋ_i = v_i − ċ = e_i:

dW/dt = Σ v_i·u_i + k_a Σ x_i·e_i + Σ ∇_{p_i}(U_r + U_pair)·v_i.

Insert u_i. The force −k_a x_i − ∇_{p_i}(U_r + U_pair) gives −k_a Σ v_i·x_i − Σ ∇(U_r+U_pair)·v_i;
the second cancels the last sum, and −k_a Σ v_i·x_i + k_a Σ x_i·(v_i − ċ) = −k_a Σ x_i·ċ.
The damping gives −(K_d + K_r k_a) Σ v_i·e_i − K_r vᵀ[Q]_+v − K_r vᵀD_pair e, and
D_pair e = D_pair v because the pair block acts on v_i − v_j and e_i − e_j = v_i − v_j.
The gyro gives v_i·(ω_i × e_i) = v_i·(ω_i × v_i) − v_i·(ω_i × ċ) = −v_i·(ω_i × ċ). Hence

dW/dt = Σ v_i·c̈ − (K_d + K_r k_a) Σ v_i·e_i − K_r vᵀ[Q]_+v − K_r vᵀD_pair v
        − Σ v_i·(ω_i × ċ) − k_a Σ x_i·ċ.                                  (✓ as in the T13d prompt)

**Bound.** [Q]_+ and D_pair are PSD (Lemma `lem:psd`), so both damping terms are ≤ 0 and
can be dropped. U_r, U_pair ≥ 0 give ½‖v‖² ≤ W and ½‖x‖² ≤ W/k_a. From eq. (13),
ω_i = k_g Σ_k β_ik((−x_i) × n_ik + μ e_z) with 0 ≤ β ≤ 1 and ‖n‖ = 1, so
‖ω_i‖ ≤ k_g K(‖x_i‖ + μ). With 2ab ≤ a² + b² and −s² + v̄s ≤ v̄²/4:
- Σ v_i·c̈ ≤ ā Σ‖v_i‖ ≤ ā(N/2 + W);
- −(K_d + K_r k_a) Σ(‖v_i‖² − v_i·ċ) ≤ (K_d + K_r k_a) N v̄²/4;
- −Σ v_i·(ω_i × ċ) ≤ v̄ k_g K Σ‖v_i‖(‖x_i‖ + μ) ≤ v̄ k_g K[(1 + μ)W + W/k_a + Nμ/2];
- −k_a Σ x_i·ċ ≤ k_a v̄ Σ‖x_i‖ ≤ k_a v̄ N/2 + v̄ W.

So dW/dt ≤ a + bW with
a = N[ā/2 + (K_d + K_r k_a) v̄²/4 + v̄ k_g K μ/2 + k_a v̄/2],
b = ā + v̄ + v̄ k_g K(1 + μ + 1/k_a).

**Conclusion on [0, T].** By Grönwall, W(t) ≤ W̄ := (W(0) + a/b)e^{bT} − a/b while the solution
exists. On {W ≤ W̄}: ‖x‖ is bounded and p*(t) is bounded on [0, T], so p is bounded;
ψ_b(r_ij) ≤ W̄ gives the margin of eq. (`eq:margin`) with c = W̄; φ(ρ_ik) g_i^n ≤ W̄ with
g_i ≥ ρ_ik(p_i^goal) − ρ_ik(p_i) (1-Lipschitz, Lemma `lem:potential`(iv)) keeps ρ_ik ≥ ρ̲(W̄) > 0.
The set is compact in the open domain, so the solution exists on [0, T] and **no collision
occurs on [0, T]**.

**For t ≥ T.** ċ = c̈ = 0, p* = p^goal, e = v, and the new law is exactly eq. (`eq:control`)
(`TrackingController` ≡ `APFController`, tested in T13b/T13c). W(T) = V(p(T), v(T)), so
Theorem `thm:safety` applies from (p(T), v(T)) ∈ Free × R^{3N} with c = W(T) ≤ W̄: no
collision for all t ≥ 0, with margin (iii) for c = W(T).

**Honest limits.** (1) The bound is qualitative: with defaults (v̄ = 1.5, ā = 0.5, k_g = 1,
μ = 0.2, k_a = 1) b = 2 + 3.3K, so even K = 3 and T = 28.5 s give e^{bT} ≈ e^{340}; the
margin from W̄ is useless numerically. A usable margin is the a-posteriori one, Theorem
`thm:safety`(iii) with c = W(T) measured in simulation. (2) The code clamps ρ and r − d_min at
contact_eps = 1 mm (D005); the result is for the exact law and says nothing about samples
of an RK4 run (T13b: dt and sampling still matter). (3) Saturation is excluded; with a_max
the force can be cut and nothing above survives (Prop. `prop:sat` needs W̄ small, which it
is not). (4) Not a convergence result: W can grow on [0, T], and after T Theorem `thm:convergence`
only gives convergence to critical points (S1/S3-U stalls are consistent with this).

**Resets.** A reset fires only when ‖v_i‖ ≤ ε_v (absolute speed, `reset.py`), so W jumps by at
most Δε_v + Δ²/2 (same computation as Prop. `prop:hybrid`, since W contains ½‖v‖²). With at
most N K_max resets, apply Grönwall on each flow interval: W̄ is replaced by a finite bound
built from W(0) + N K_max(Δε_v + Δ²/2); the conclusion is unchanged.

**Where it fails for obstacle_damping="relative" (main.tex Remark as written).** The obstacle
damping becomes −K_r Σ v_iᵀ[Q_ik]_+ e_i = −K_r vᵀ[Q]_+v + K_r Σ v_iᵀ[Q_ik]_+ ċ. Even after
absorbing it into −K_r vᵀ[Q]_+v (completing the square on the PSD form) the excess is up to
(K_r/4) ċᵀ[Q]_+ċ ≤ (K_r v̄²/4)‖[Q]_+‖. Near an obstacle ‖[Q]_+‖ ~ g^n φ''(ρ) ~ ρ^−(m+2) while
U_r ~ ρ^−m, so ‖[Q]_+‖ grows like W^{(m+2)/m} = W^{5/3} (m = 3): **dW/dt ≤ a + bW fails** and
Grönwall gives no bound (the comparison ODE ẇ = C w^{5/3} blows up in finite time). This
removes the proof, it does not by itself prove a collision; numerically the relative law
exceeds the bound B on 172/3000 test states, by up to 3.1e7 m²/s³, and it produced the
T13b collision (S1, N = 10, seed 0).

## PROPOSED refinement: absolute-frame gyro, usable energy bound (T13e; not in main.tex)

Law: obstacle_damping = "absolute" (D012), gyro_frame = "absolute" (D014), goal factor
h(g) = gⁿ/(1 + (g/R)ⁿ) with R ∈ (0, ∞] (D013; R = ∞ is gⁿ):
u_i = c̈ − ∇_{p_i}U − K_d e_i − K_r(k_a e_i + Σ_k[Q_ik]_+ v_i + [D_pair e]_i) + ω_i × v_i,
Q_ik = ∇²(φ(ρ_ik) h(g_i)). Assumptions: A1–A6 of the proposition above (no saturation, exact
law without the T11b clamp, admissible final slots, finite T, static obstacles, p(0) ∈ Free),
plus R > 0. W = ½‖v‖² + ½k_a‖x‖² + U_r + U_pair with h in U_r; K := K_d + K_r k_a;
v̄ ≥ ‖ċ‖, ā ≥ ‖c̈‖; L(t) = ∫₀ᵗ‖ċ‖ ds (for `StraightPath`, L(T) = ‖goal − start‖).

What carries over with h (checked, not yet reviewed): h ≥ 0, h(0) = 0, ∇h(0) = 0, ∇²h(0) = 2I
(n = 2) or 0 (n > 2), h increasing and C² with locally Lipschitz Hessian (n ≥ 2), so Lemma
`lem:potential` (i)–(iv) holds with h in place of gⁿ; (iv) uses h(g_i) ≥ h(σ_ik − ρ_ik) > 0 with
σ_ik = ρ_ik(p_i^goal). [Q_ik]_+ and D_pair stay PSD (Lemma `lem:psd`). Hence Theorem
`thm:safety` holds for the static law with h.

**Step 1 (identity).** As in the proposition above, with the gyro term
v_i·(ω_i × v_i) = 0 (Lemma `lem:gyro`) instead of −v_i·(ω_i × ċ):
dW/dt = Σ v_i·c̈ − K Σ v_i·e_i − K_r vᵀ[Q]_+v − K_r vᵀD_pair v − k_a Σ x_i·ċ.   ✓
**Step 2.** Drop the two damping terms (≤ 0) and write −K v_i·e_i = −K‖v_i‖² + K v_i·ċ:
dW/dt ≤ Σ_i(−K‖v_i‖² + v_i·w) − k_a Σ x_i·ċ, w = Kċ + c̈. Completing the square,
−K‖v_i‖² + v_i·w = −K‖v_i − w/(2K)‖² + ‖w‖²/(4K) ≤ ‖w‖²/(4K), with equality at
v_i = w/(2K) (the worst case used in the test). With ‖w‖ ≤ K v̄ + ā:
dW/dt ≤ N‖Kċ + c̈‖²/(4K) − k_a Σ x_i·ċ ≤ A − k_a Σ x_i·ċ,  A = N(K v̄ + ā)²/(4K).   ✓
**Step 3.** −k_a Σ x_i·ċ ≤ k_a‖ċ‖Σ‖x_i‖ ≤ k_a‖ċ‖√N‖x‖ (Cauchy–Schwarz), and ½k_a‖x‖² ≤ W
(U_r, U_pair ≥ 0), so ‖x‖ ≤ √(2W/k_a) and
dW/dt ≤ A + ‖ċ‖√(2Nk_a W).   ✓ (as in the T13e prompt)
**Step 4 (comparison).** Let β = √(Nk_a/2) (so 2β = √(2Nk_a)) and, for ε > 0,
z_ε = √(W(0) + ε + (A + ε)t) + βL(t), Z_ε = z_ε². Since z_ε ≥ √(W(0) + ε + (A + ε)t),
Ż_ε = 2z_ε[(A + ε)/(2√(W(0) + ε + (A + ε)t)) + β‖ċ‖] ≥ A + ε + ‖ċ‖√(2Nk_a Z_ε).
W(0) < Z_ε(0). If τ were the first time with W(τ) = Z_ε(τ), then Ẇ(τ) ≥ Ż_ε(τ), but
Ẇ(τ) ≤ A + ‖ċ‖√(2Nk_a W(τ)) = A + ‖ċ‖√(2Nk_a Z_ε(τ)) < Ż_ε(τ): contradiction. So W < Z_ε
while the solution exists (W is C¹ along a flow interval); ε → 0 gives
√W(t) ≤ √(W(0) + A t) + √(Nk_a/2) L(t).   ✓ (as in the T13e prompt)
**Step 5.** On [0, T] W ≤ W̄ := (√(W(0) + AT) + √(Nk_a/2) L(T))². The compactness argument of
the proposition above gives existence and no collision on [0, T]. For t ≥ T, ċ = c̈ = 0, so
e = v and both gyro frames coincide: the law is the static law (with h), Theorem
`thm:safety` applies with c = W(T) ≤ W̄, and W stays ≤ W̄ for all t ≥ 0.

**Margins (all t ≥ 0).**
- Pairs: ψ_b(r_ij) ≤ U_pair ≤ W̄ ⇒ r_ij ≥ d_min + [(m W̄/k_b)^{1/m} + 1/(d_s − d_min)]^{−1}.
- Obstacles: φ(ρ_ik)h(g_i) ≤ U_r ≤ W̄, g_i ≥ σ_ik − ρ_ik and h increasing ⇒ ρ_ik ≥ ρ̲_ik,
  the root in (0, min(σ_ik, ρ0)) of φ(ρ)h(σ_ik − ρ) = W̄ (the left side decreases from ∞).
  Explicit: for ρ ≤ σ/2, h(σ − ρ) ≥ h(σ/2), so ρ_ik ≥ min(σ_ik/2, [(m W̄/(η h(σ_ik/2)))^{1/m}
  + 1/ρ0]^{−1}).
- With goal_cap R: h ≤ gⁿ, so for the same W̄ the obstacle margin is smaller; if σ/2 ≥ R,
  h(σ/2) ≥ Rⁿ/2 and the margin is at least [(2m W̄/(η Rⁿ))^{1/m} + 1/ρ0]^{−1}, independent of
  how far the slot is. W̄ itself does not depend on R except through W(0).
- S1-medium (default gains, v̄ = 1.5, ā = 0.5, K = 1.6), from the generated scenarios:
  N = 5: T = 28.5 s, L = 22.8 m, A = 6.57, W(0) = 0.4–0.7, W̄ ≈ 2.48e3 m²/s²,
  r_ij ≥ 0.538 m, ρ ≥ 0.072–0.130 m (R = ∞) and 0.065–0.090 m (R = 3);
  N = 10: T = 33.8 s, L = 27.1 m, A = 13.1, W(0) = 0.9–1.5, W̄ ≈ 6.67e3, r_ij ≥ 0.528 m,
  ρ ≥ 0.055–0.083 m (R = ∞) and 0.049–0.062 m (R = 3) (seeds 0–2, 8, 15). Compare e^{340}
  in the proposition above.

**Limits.** No saturation: the pilot runs at a_max = 5 m/s² are outside this result, so a
collision there does not contradict it. The T11b clamp (1 mm) is below every margin above,
so it is inactive on the guaranteed set. Not a convergence result (stalls remain possible).
Resets add at most Δε_v + Δ²/2 to W each (W contains ½‖v‖²); with them, replace W(0) + At
by W(0) + At + (resets so far)(Δε_v + Δ²/2) in Step 4 (each flow interval restarts the
comparison from the post-reset value).

**Why gyro_frame = "relative" breaks Step 3.** It adds −Σ v_i·(ω_i × ċ) with
‖ω_i‖ ≤ k_g K_obs(‖x_i‖ + μ) (K_obs obstacles in range): a term of size ‖v‖‖x‖ ~ W, which the
square-root bound cannot absorb (Grönwall then gives e^{bT}, as in the proposition above).
At v_i = (Kċ + c̈ − ω_i × ċ)/(2K) the excess over the Step-2 bound before damping is
(‖ω_i × ċ‖² − 2c̈·(ω_i × ċ))/(4K) per agent. Test (3000 states, clearance 1.0–1.95 m, up to
~20 m behind the slot): "relative" exceeds the bound on 216/3000 (R = ∞) and 2831/3000
(R = 3) states at that velocity, at most by 6.25 and 56.5 m²/s³; at random velocities only
0/3000 and 5/3000. "absolute" never exceeds it.

## PROPOSED bound with capped attraction (T13f; not in main.tex)

Law: obstacle_damping = gyro_frame = "absolute", goal factor h (any R ∈ (0, ∞]), attraction
cap F < ∞ (D015): U_a(x) = k_a l²(q − 1) = k_a‖x‖²/(q + 1), q = √(1 + ‖x‖²/l²), l = F/k_a,
∇U_a = k_a x/q (‖∇U_a‖ < F), H_a := ∇²U_a = (k_a/q)(I − x xᵀ/(l²q²)) with eigenvalues
k_a/q³ (along x) and k_a/q (across), so 0 ≺ H_a ⪯ k_a I. The attraction block of D is H_a
(already PSD):
u_i = c̈ − ∇U_a(x_i) − ∇_{p_i}(U_r + U_pair) − K_d e_i − K_r(H_a(x_i)e_i + Σ_k[Q_ik]_+v_i
      + [D_pair e]_i) + ω_i × v_i.
Assumptions: A1–A6 of the T13d proposition (no saturation, exact law without the clamp,
admissible final slots, finite T, static obstacles, p(0) ∈ Free), F < ∞, v̄ ≥ ‖ċ‖, ā ≥ ‖c̈‖.
W = ½‖v‖² + Σ_i U_a(x_i) + U_r + U_pair.

**Step 1 (identity).** d/dt U_a(x_i) = ∇U_a(x_i)·(v_i − ċ). Inserting u_i, the force terms
cancel against ∇U_a·v_i and ∇(U_r + U_pair)·v_i, the gyro does no work (ω_i × v_i), and
D_pair e = D_pair v:
dW/dt = Σ v_i·c̈ − K_d Σ v_i·e_i − K_r Σ v_iᵀH_a(x_i)e_i − K_r vᵀ[Q]_+v − K_r vᵀD_pair v
        − Σ ∇U_a(x_i)·ċ.   ✓
**Step 2.** −K_r v_iᵀH_a e_i = −K_r v_iᵀH_a v_i + K_r v_iᵀH_a ċ ≤ K_r k_a‖v_i‖‖ċ‖ (drop the
first term, ⪰ 0; ‖H_a‖ ≤ k_a). Drop the two other damping terms (≤ 0). Per agent, with
−K_d v_i·e_i = −K_d‖v_i‖² + K_d v_i·ċ:
v_i·c̈ − K_d‖v_i‖² + K_d v_i·ċ + K_r k_a‖v_i‖‖ċ‖ ≤ −K_d s² + ((K_d + K_r k_a)v̄ + ā)s,
s = ‖v_i‖, whose maximum over s is ((K_d + K_r k_a)v̄ + ā)²/(4K_d).   ✓
(A slightly tighter alternative completes the square in the H_a-norm:
−K_r vᵀH_a v + K_r vᵀH_a ċ ≤ K_r ċᵀH_a ċ/4 ≤ K_r k_a v̄²/4, giving (K_d v̄ + ā)²/(4K_d) +
K_r k_a v̄²/4 per agent: 1.317 instead of 1.402 m²/s³ with default gains.)
**Step 3.** −Σ ∇U_a(x_i)·ċ ≤ Σ‖∇U_a(x_i)‖‖ċ‖ < N F‖ċ‖. Hence
dW/dt ≤ A_F + N F‖ċ(t)‖,  A_F = N((K_d + K_r k_a)v̄ + ā)²/(4K_d),
W(t) ≤ W(0) + A_F t + N F L(t)   (plain integration; no comparison lemma needed).   ✓
(as in the T13f prompt). The test (`tests/test_t13f_capped_attraction.py`, 3000 states,
clearance 0.05–1.95 m, up to ~20 m behind) reaches 78–85 % of the rate bound at the
worst-case velocities and never exceeds it.

**Compactness re-check (U_a grows only linearly).** U_a(x) = k_a l²(q − 1) ≥ k_a l²(‖x‖/l − 1)
= F(‖x‖ − l), so W ≤ W̄ gives ‖x_i‖ ≤ l + W̄/F: still bounded (linear in W̄ instead of √W̄).
Lemma `lem:potential` with U_a: (i) U_a is smooth; (ii) is replaced by U ≥ U_a ≥ 0 with
equality only at x = 0 and U_a ≥ F(‖x‖ − l), which still makes every sublevel set bounded;
(iii) ∇²U_a(0) = k_a I; (iv) unchanged. So {W ≤ W̄} restricted to [0, T] is compact in the
open domain, the solution exists on [0, T] with no collision, and for t ≥ T (ċ = c̈ = 0,
static law with H_a in D) Theorem `thm:safety` holds with c = W(T) ≤ W̄ (its proof only
uses compact sublevel sets and D ⪰ 0).

**Margins for S1-medium** (default gains, F = 2 m/s², v̄ = 1.5, ā = 0.5; W(0) from the
generated scenarios, seeds 0–2 and 16–31): N = 5: T = 28.5 s, L = 22.8 m, A_F = 7.01,
W̄ ≈ 429 m²/s², r_ij ≥ 0.566 m, ρ ≥ 0.121–0.249 m (R = ∞) and 0.094–0.111 m (R = 1.5);
N = 10: T = 33.8 s, L = 27.1 m, A_F = 14.0, W̄ ≈ 1.02e3, r_ij ≥ 0.551 m, ρ ≥ 0.098–0.182 m
(R = ∞) and 0.074–0.084 m (R = 1.5). The T13e bound without the cap gave W̄ ≈ 2.48e3 / 6.67e3.

**Limits.** Unsaturated only (the pilots use a_max = 3 and 5). With gyro_frame = "relative"
the term −Σ v_i·(ω_i × ċ) with ‖ω_i‖ ≤ k_g K_obs(‖x_i‖ + μ) and ‖x_i‖ ≤ l + W/F is again of
size ~W, so the bound becomes exponential. Resets add at most Δε_v + Δ²/2 each to W.
Pilot evidence (T13f step 6): the five T13e collisions (S1, configs (a) and (b)) all
become timeouts with no collision at a_max = ∞, and all still collide at a_max = 5 with
dt = 0.0025 s. They come from saturation, not from the RK4 step, so this bound does not
cover the runs where the controller actually fails.

## Single-obstacle braking bound with the tracking cap (T13h, D019)

**Proposition.** For one inbound passage, let ρ* be the radius in the cap calculation
and ρ** the clearance where the repulsive magnitude reaches the larger of the two
braking thresholds below. If ρ** > ρ* and the speed at inward entry into ρ** is at most
V = S/kd, the clearance throughout that passage is at least ρ** − ρ* > 0.

Consider one agent outside a static sphere or infinite cylinder in continuous time.
Use a constant h > 0, no reset, and the exact clearance without the simulation clamp.
Let n be the outward unit normal, P the sphere or cylinder projector, and r_o the
obstacle radius. Then ∇²ρ = (P − nnᵀ)/(ρ + r_o) is PSD and annihilates n.
Within the influence region the obstacle potential is h φ(ρ), with φ′ ≤ 0 and φ″ ≥ 0.
Its Hessian has radial eigenvalue h φ″ and nonpositive tangent eigenvalues, including
zero along a cylinder axis. Hence [Q]_+ = h φ″ nnᵀ exactly. Outside ρ₀ both force
and obstacle damping vanish.

Write the command as u = T + M n − Dv − kr h φ″ n(n·v) + ω × v,
with ‖T‖ ≤ S, D = kd I + kr H_a, and M = −h φ′. Let V = S/kd,
K = kd + kr ka, Ω = kg(1 + μ), and G = ΩV. The applied acceleration
is σu, where σ = min(1, a_max/‖u‖) for nonzero u and σ = 1 at u = 0.

**(a) Speed during approach.** With n·v ≤ 0, v·u ≤ S‖v‖ − kd‖v‖².
The gyro does zero work, both damping Hessians are PSD, and the repulsion does
nonpositive work. Multiplication by σ preserves the sign. On any approaching
interval beginning at speed at most V the speed cannot cross upward through V.
This argument gives no invariant while receding, when the obstacle does positive work.

**(b) Braking cone.** Suppose n·v ≤ 0 and ‖v‖ ≤ V. Let t be any unit
tangent and w = n − t. Isotropic damping gives w·v ≤ V. A general PSD
contraction alone would give only √2 ka V for w·H_a v. The capped-attraction
Hessian has the stronger bound using its exact form from T13f.
Write H_a = (ka/q)(I − β eeᵀ) with e a unit vector along the tracking error,
q ≥ 1 and β = 1 − q⁻² (when the error is zero, β = 0).
For v ≠ 0, put x = v/‖v‖ and z = w·x ≤ 1. The smallest eigenvalue of
(wxᵀ + xwᵀ)/2 is (z − √2)/2, so

    w·H_a x ≤ (ka/q)[z + β(√2 − z)/2]
             ≤ (ka/q)[1 + β(√2 − 1)/2] ≤ ka.

The last inequality uses β ≤ 2(q − 1). It follows that w·Dv ≤ KV.
Obstacle damping points outward on approach. The push and gyro each contribute
at worst −√2 S and −√2 G to w·u, respectively. Therefore M ≥ √2(S + G) + KV
gives w·u ≥ 0 for every t. In the saturated branch this implies n·(σu) ≥ a_max/√2.
In the unsaturated branch,
−kd n·v ≥ 0 and −kr n·H_a v ≥ −kr ka V, giving
n·u ≥ M − S − G − kr ka V. Thus M ≥ S + G + kr ka V + a_max/√2
gives the same lower bound in the unsaturated branch.

**(c) Braking layer and stopping distance.** Define

    M(ρ**) = max(√2(S + G) + KV, S + G + kr ka V + a_max/√2).

The cone threshold is strictly below M(ρ*) = 2S + 2G + KV since S + G > 0.
The unsaturated threshold is strictly below M(ρ*) whenever
a_max/√2 < 2S + G, using kd V = S. This inequality holds for apf-13 at all
three limits below. Since M is strictly decreasing, ρ** > ρ* in those cases.

In 0 < ρ ≤ ρ**, convexity gives ρ̈ = n·(σu) + vᵀ∇²ρ v ≥ a_max/√2
while approaching. At inward entry, −ρ̇ ≤ ‖v‖ ≤ V, and (a) preserves the speed
bound through the passage. Integrating the bound on ρ̈ until ρ̇ reaches zero
limits the inward distance to V²/(√2 a_max) = ρ*. Hence the clearance is at
least ρ** − ρ*, even at equality in the original cap formula. For an approach
starting inside the layer, use its initial clearance and inward speed in the
stopping-distance comparison. A later inward passage needs its own entry condition.

**Cap calculation.** Substitute V² = √2 a_max ρ* and S = kd V into the force
balance. The left side M decreases strictly from infinity to zero on (0, ρ₀) and
the right side increases with √ρ*. The unique intersection gives the largest S
allowed by the weak stopping inequality. For apf-13 using the far-slot proxy
h = Rⁿ it yields S ≈ 2.026969, 2.432179 and 3.059532 m/s² at limits 2, 3 and
5 m/s², respectively. The proxy is the upper asymptote of the actual goal factor.

| a_max (m/s²) | ρ* (m) | ρ** (m) | Guaranteed clearance (m) |
|---:|---:|---:|---:|
| 2 | 0.508599 | 0.536108 | 0.027509 |
| 3 | 0.488182 | 0.514728 | 0.026546 |
| 5 | 0.463502 | 0.488867 | 0.025365 |

**Scope.** This calculation does not cover several obstacles, agent pairs, small h
near a slot, variable h and the resulting gradient/Hessian terms, resets, clamped
contact forces, or time discretisation. The actual swarm trials assess the capped
tracking variant empirically.

## Tried and rejected: safety-first allocation of the a_max budget (not implemented)

Idea: when ‖u_i‖ > a_max, scale only the nominal part (feed-forward, attraction, K_d term)
so that the repulsive part keeps the a_max budget. Reported to Claude by the user for this
task (not reproduced by Claude, code kept in a scratch copy, not in the repo): it raised
collisions from 8 to 18 of 32 runs at a_max = 3 m/s². Not implemented.

## Limitation sentence to keep honest
The safety theorem holds in continuous time; the RK4 simulation at dt = 0.01 s does not
resolve the barrier when two groups close at ~20 m/s (S5 two groups, static slots).
