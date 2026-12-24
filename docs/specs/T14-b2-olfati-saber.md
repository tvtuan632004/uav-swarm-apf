# T14 — Baseline B2: Olfati-Saber flocking on assigned slots, tuning file

- Spec + tests + code: Claude (the user asked for this in the chat, for this task only) ·
  Review: Codex
- Tests: `tests/test_t14_b2_olfati_saber.py`
- Files: `src/uavapf/baselines/olfati_saber.py`, `src/uavapf/baselines/__init__.py`;
  `src/uavapf/experiments/spec.py` and `runner.py` (method `b2`);
  `configs/tuning/search-b2.yaml`; `configs/experiments/t14-reproduction.yaml` (§7);
  `docs/decisions.md` (D023).
- Do not change: any other method, any frozen hash, `configs/experiments/main-*.yaml`,
  `configs/tuning/search*.yaml` other than the new file, `paper/main.tex`, `scripts/pilot.py`.
  Never run a seed ≥ 1000. Do not start the tuning; the user runs it.
- Done when: all tests pass, Ruff is clean, the six reference runs of §7 are reproduced and
  a stage-1 dry run of `tuning-b2` lists 2048 runs.

## 1. Source

Olfati-Saber, "Flocking for multi-agent dynamic systems: algorithms and theory", IEEE TAC
51(3), 401–420, 2006, Algorithm 3. The equation numbers below are those of the public
version, Caltech CDS TR 2004-005 (Secs. 2.4, 2.5, 3, 7, 8), checked against its PDF.
q is position (m) and p is velocity (m/s). As in the source, the formulas take SI numbers;
the σ-norm and the arguments of φ, φ_β and σ1 are plain numbers, and u is in m/s².

Fixed as in the source (Sec. 8; c2 rule in Secs. 8.4 and 8.5):
ε = 0.1, a = b = 5 (so c = |a − b|/√(4ab) = 0), h_α = 0.2, h_β = 0.9, r = 1.2 d,
c2^ν = 2√(c1^ν) for ν = α, β, γ.

The source also uses d′ = 0.6 d and orders the gains c1^α < c1^γ < c1^β. Neither is imposed
here: d_obs is a tuned length in m, and the three c1 gains are tuned independently (D023).

## 2. Formulas

Scalar and vector helpers:

| Name | Formula | TR eq. |
|---|---|---|
| σ-norm | ‖z‖_σ = (√(1 + ε‖z‖²) − 1)/ε | (8) |
| σ_ε | σ_ε(z) = z/√(1 + ε‖z‖²) = ∇‖z‖_σ | (9) |
| bump | ρ_h(z) = 1 on [0, h); ½(1 + cos(π(z − h)/(1 − h))) on [h, 1]; 0 otherwise | (10) |
| σ1 (scalar) | σ1(z) = z/√(1 + z²) | (15) |
| σ1 (vector) | σ1(z) = z/√(1 + ‖z‖²) | (70) |
| φ | φ(z) = ½[(a + b) σ1(z + c) + (a − b)] | (15) |
| φ_α | φ_α(z) = ρ_{h_α}(z/r_α) φ(z − d_α), d_α = ‖d‖_σ, r_α = ‖r‖_σ | (15) |
| φ_β | φ_β(z) = ρ_{h_β}(z/d_β)(σ1(z − d_β) − 1), d_β = ‖d_obs‖_σ | (65) |

Algorithm 3, eq. (67): u_i = u_i^α + u_i^β + u_i^γ, summed over all other agents j and all
obstacles k. The bump functions make every term zero beyond r (agents) or d_obs (obstacles),
so this equals the sums over the neighbour sets (55), (56).

- α term, eqs. (11), (25), (68):
  u_i^α = c1^α Σ_j φ_α(‖q_j − q_i‖_σ) n_ij + c2^α Σ_j a_ij (p_j − p_i), with
  n_ij = σ_ε(q_j − q_i) and a_ij = ρ_{h_α}(‖q_j − q_i‖_σ / r_α).
- β term, eqs. (64), (69) and the definition of n̂ after (70):
  u_i^β = c1^β Σ_k φ_β(‖q̂_ik − q_i‖_σ) n̂_ik + c2^β Σ_k b_ik (p̂_ik − p_i), with
  n̂_ik = σ_ε(q̂_ik − q_i) and b_ik = ρ_{h_β}(‖q̂_ik − q_i‖_σ / d_β).
- β-agent of a sphere (centre y, radius R), Lemma 3 ii, eqs. (73), (74):
  μ = R/‖q − y‖, a_k = (q − y)/‖q − y‖, P = I − a_k a_kᵀ, q̂ = μ q + (1 − μ) y, p̂ = μ P p.
- γ term, eq. (70), changed by adaptation (a): see §3.

Gradient form (used by the tests). With ψ_α(z) = ∫_{d_α}^{z} φ_α(s) ds, eq. (16), the α
position term of agent i is −∇_{q_i} of c1^α Σ_{i<j} ψ_α(‖q_j − q_i‖_σ). With
ψ_β(z) = ∫_{d_β}^{z} φ_β(s) ds, eq. (66), the β position term is −∇_{q_i} of
c1^β Σ_k ψ_β(‖q̂_ik − q_i‖_σ), where q̂ depends on q_i. The γ position term is −∇ of
c1^γ (√(1 + ‖q_i − p_i*‖²) − 1), eq. (63).

## 3. Adaptations (in the module docstring too)

a. **Own moving slot instead of one γ-agent.** Each agent tracks its own slot on the
   reference path (D009): p_i*(t) = slot_i + c(t) − goal, as `control.tracking.moving_slots`.
   u_i^γ = c̈(t) − c1^γ σ1(q_i − p_i*(t)) − c2^γ (p_i − ċ(t)). Without a path:
   p_i* = slot_i and ċ = c̈ = 0.
b. **Lattice distance from the slots.** d is the smallest distance between two final slots,
   so the slot formation is an equilibrium of the α term (φ_α(d_α) = 0, and a_ij multiplies
   equal velocities). A pair at distance in (d, 1.2 d] would feel a nonzero α force at the
   slots, so the constructor raises `ValueError` if any pair lies in (d(1 + 10⁻⁹), 1.2 d].
   The factor 1 + 10⁻⁹ only absorbs rounding: pairs that are "at d" up to rounding are
   treated as at d. For the default formations with spacing 2 m, d = 2 m and the next
   pair distance is 2√2 m > 2.4 m.
c. **Infinite vertical cylinder.** Use the sphere construction in the horizontal plane:
   axis point y = (x_c, y_c, ·), radius R, a_k = ((q − y)_x, (q − y)_y, 0)/‖(q − y)_xy‖,
   q̂ = (μ q_xy + (1 − μ) y_xy, q_z), p̂ = (μ P_xy p_xy, p_z), with μ = R/‖(q − y)_xy‖ and
   P_xy = I₂ − a a ᵀ (horizontal parts). The vertical position and velocity are kept, so
   q̂ − q is horizontal and the β damping has no vertical part. Capped cylinders (finite
   z_min or z_max) raise `ValueError`, as in B4.
d. **Contact (D005).** With signed distance ρ and outward normal n from `uavapf.geometry`
   (n = +e_z at a sphere centre, +e_x on a cylinder axis), let ρ_c = max(ρ, ε_c) with
   ε_c = 10⁻³ m. For both shapes, q̂ = q − ρ_c n and μ = R/(R + ρ_c), and p̂ is the
   formula above with this μ and with a_k = n. For ρ ≥ ε_c this is exactly the source
   construction (and its cylinder analogue). For ρ < ε_c (contact or inside), the β-agent is
   placed as if the agent were ε_c outside along n. The term stays finite, and at zero
   velocity it points along +n (outward), because φ_β < 0 and n̂ is along −n.

No reset and no gyroscopic term. The controller does not limit u; the plant saturates it
(D004), as for B1.

## 4. Public API (`uavapf.baselines.olfati_saber`, exported from `uavapf.baselines`)

```python
EPS = 0.1            # σ-norm parameter, Sec. 8
A = B = 5.0          # φ parameters, Sec. 8
H_ALPHA = 0.2        # bump of φ_α and a_ij
H_BETA = 0.9         # bump of φ_β and b_ik
RANGE_RATIO = 1.2    # r = 1.2 d
CONTACT_EPS = 1e-3   # m, ε_c of adaptation (d)
PAIR_RTOL = 1e-9     # rounding tolerance of adaptation (b)

def sigma_norm(z: ArrayLike) -> FloatArray        # (..., 3) -> (...)
def sigma_eps(z: ArrayLike) -> FloatArray         # (..., 3) -> (..., 3)
def sigma1(z: ArrayLike) -> FloatArray            # elementwise, scalar formula
def sigma1_vector(z: ArrayLike) -> FloatArray     # (..., 3) -> (..., 3)
def bump(z: ArrayLike, h: float) -> FloatArray    # elementwise, 0 < h < 1
def phi_alpha(z: ArrayLike, d_alpha: float, r_alpha: float) -> FloatArray
def phi_beta(z: ArrayLike, d_beta: float) -> FloatArray

def lattice_distance(slots: ArrayLike) -> float | None
    # d in m (smallest pair distance), None for N = 1; raises ValueError for d = 0 or a
    # pair in (d(1 + PAIR_RTOL), RANGE_RATIO d].
def beta_agents(q: ArrayLike, p: ArrayLike, obstacles: Sequence[Sphere | Cylinder]
                ) -> tuple[FloatArray, FloatArray]
    # q̂ in m and p̂ in m/s, each (N, M, 3), adaptations (c) and (d); M = 0 gives (N, 0, 3).
def alpha_term(q: ArrayLike, p: ArrayLike, d: float | None, c1_alpha: float) -> FloatArray
    # (N, 3) in m/s²; zeros when d is None.
def beta_term(q: ArrayLike, p: ArrayLike, obstacles: Sequence[Sphere | Cylinder],
              d_obs: float, c1_beta: float) -> FloatArray            # (N, 3) in m/s²
def gamma_term(q: ArrayLike, p: ArrayLike, q_ref: ArrayLike, p_ref: ArrayLike,
               a_ref: ArrayLike, c1_gamma: float) -> FloatArray      # (N, 3) in m/s²
    # a_ref − c1γ σ1(q − q_ref) − 2√c1γ (p − p_ref); q_ref (N, 3), p_ref, a_ref (3,) or (N, 3)

@dataclass(frozen=True, slots=True)
class OlfatiSaberConfig:
    c1_alpha: float = 2.0
    c1_beta: float = 50.0
    c1_gamma: float = 2.0
    d_obs: float = 0.6   # m
    # every field positive and finite, else ValueError

class OlfatiSaberController:
    def __init__(self, slots: ArrayLike, obstacles: Sequence[Sphere | Cylinder],
                 config: OlfatiSaberConfig | None = None,
                 path: StraightPath | None = None) -> None
    slots: FloatArray            # (N, 3) final slots in m, read-only
    obstacles: tuple[Sphere | Cylinder, ...]
    config: OlfatiSaberConfig
    path: StraightPath | None
    d: float | None              # lattice distance in m (adaptation b)
    def slots_at(self, t: float | ArrayLike) -> FloatArray       # p*(t), as B1
    def slot_velocity(self, t: float | ArrayLike) -> FloatArray  # ṗ*(t), as B1
    def terms(self, t: float, p: ArrayLike, v: ArrayLike
              ) -> tuple[FloatArray, FloatArray, FloatArray]     # (u^α, u^β, u^γ)
    def __call__(self, t: float, p: ArrayLike, v: ArrayLike) -> FloatArray
```

`__call__` returns u^α + u^β + u^γ, equal to the three module functions applied to the
same state. The controller may cache obstacle data, but it must give the same numbers.

## 5. Edge cases

- N = 1: `d` is None and u^α = 0. The β and γ terms work as usual.
- Two coincident agents: n_ij = 0, so their pair force is zero; the output is finite.
- Agent on a surface (ρ = 0), inside (ρ < 0), at a sphere centre or on a cylinder axis:
  finite output; at zero velocity u^β · n > 0.
- ρ = ε_c: u^β is continuous there (the clamp starts at ε_c).
- No obstacles: u^β = 0 and `beta_agents` returns (N, 0, 3) arrays.
- `ValueError`: slots not finite or not (N, 3), N ≥ 1; a slot with clearance ≤ 0; a capped
  cylinder; two equal slots (d = 0); a pair in (d(1 + 10⁻⁹), 1.2 d]; a config field that is
  not positive and finite; p or v of another shape or not finite.

## 6. Runner and experiment files

- `experiments.spec.METHODS = ("apf", "b1", "b2", "b4")`. Method `b2`: base "defaults" only;
  full parameters = every `OlfatiSaberConfig` field; hash as in T16 §1.
- Runner: `OlfatiSaberController(scn.slots, scn.obstacles, OlfatiSaberConfig(**params),
  path=scn.reference)`, no reset, same stop rule and metrics. The B4 fields are null, and
  the S4 passage columns behave as for every method.
- The hashes of all existing configurations stay the same. The ranking order of
  apf, b1 and b4 is unchanged. Adding b2 to METHODS changes no file that lacks b2.
- `configs/tuning/search-b2.yaml`, name `tuning-b2`: only method b2 (base defaults). Every
  other key is copied from `search2.yaml`: `sobol_seed`, `configs_per_method` (64), `cells`,
  `validation_extra_cells` and `stages` (seeds 116–119, 120–131 with keep 8, 300–331 with
  keep 1). Space: c1_alpha 0.3–10, c1_beta 3–300, c1_gamma 0.5–12 and d_obs 0.4–2.0 m,
  all log. Stage 1 = 64 × 8 × 4 = 2048 runs.

## 7. Reference runs (user's scratch prototype)

`configs/experiments/t14-reproduction.yaml`: one b2 config, wedge, a_max = 5 m/s²,
c1_alpha 2.096, c1_beta 49.989, c1_gamma 1.603, d_obs 0.534 m, seeds 32 and 33.

| Cell | seed 32 | seed 33 |
|---|---|---|
| S1-medium N10 | success, min clearance 0.253 m | success, 0.210 m |
| S2 N5 | success, 0.447 m | success, 0.457 m |
| S4-closed N5, random geometry | timeout, arrived 0.6 | timeout, arrived 0.6 |

All six must match (outcome, and clearance to 3 decimals). If one differs, find the reason
before going on.

## 8. Acceptance (tests)

1. Helpers: σ-norm values; σ_ε equals the central-difference gradient of the σ-norm; bump
   equals 1 on [0, h), 0 for z ≥ 1 and z < 0, ½ at the midpoint of [h, 1], and is continuous
   at h and 1; φ(0) = 0.
2. φ_α(d_α) = 0; φ_α < 0 on (0, d_α), > 0 on (d_α, r_α) and = 0 for z ≥ r_α.
   φ_β ≤ 0 everywhere, > −2, and = 0 for z ≥ d_β.
3. Gradients (central differences, rtol 1e-6): the α and β position terms equal −∇ of the
   potentials of §2 (ψ by numerical quadrature); the γ position term equals −∇ of the
   eq. (63) potential.
4. β-agents: q̂ lies on the surface (cylinder: horizontal radius R, same z); p̂ equals the
   central-difference time derivative of q̂ along q(t) = q₀ + p t, for a sphere and for a
   cylinder; n · p̂ = 0; for a cylinder p̂_z = p_z.
5. The controller equals a loop implementation of eqs. (67)–(70) with adaptations (a)–(d),
   with spheres, cylinders and a moving path (rtol 1e-12). It also equals the sum of the
   three module functions.
6. Output independent of agent order: permuting agents and slots permutes u.
7. No obstacles, static path: u(slots, 0) = 0, and from perturbed starts all agents converge
   to their slots. With a moving path, u(p*(t), ċ(t)) = c̈(t).
8. Two agents with only the α term settle at distance d.
9. Contact: finite output in the cases of §5, outward at zero velocity, continuous at ε_c.
10. Validation errors of §5.
11. Runner: `b2` parses with base defaults only; a row for b2 has method `b2`, a valid
    outcome and null B4 fields; the controller receives every config field; the default
    hash is pinned; the existing default and frozen hashes are unchanged.
12. `search-b2.yaml` parses, has name `tuning-b2` and only method b2, and has the other
    keys equal to `search2.yaml`. Stage 1 has 64 configs and 2048 runs; config 00 is the
    default; every value lies in its range.

## 9. Notes for the reviewer

- Signs: n_ij points from i to j, so φ_α > 0 (beyond d) attracts and φ_α < 0 repels.
  n̂_ik points from the agent to its β-agent, so φ_β < 0 pushes away from the obstacle.
  The velocity terms are (p_j − p_i) and (p̂ − p_i): damping, not anti-damping.
- The β position force is bounded and vanishes as ρ → 0, because |n̂| ≈ ρ. Near contact the
  radial damping c2^β b_ik (p̂ − p) does most of the work. This is the source design, not a
  bug.
- Units: the source formulas take SI numbers and are not dimensionally homogeneous; only
  q, p and u carry units (m, m/s, m/s²).
- For the cylinder, p̂_z = p_z, not μ p_z (adaptation c).
