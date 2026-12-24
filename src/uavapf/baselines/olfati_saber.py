"""Baseline B2: Olfati-Saber flocking (Algorithm 3) adapted to assigned formation slots.

Spec: docs/specs/T14-b2-olfati-saber.md; main.tex §6.3 (B2); decision D023. Source:
R. Olfati-Saber, "Flocking for multi-agent dynamic systems: algorithms and theory",
IEEE TAC 51(3), 401-420, 2006, Algorithm 3. Equation numbers below are those of the public
version, Caltech CDS TR 2004-005 (Secs. 2.4, 2.5, 3, 7, 8).

In the module functions q is position (m) and p is velocity (m/s), as in the source; the
controller keeps the package convention ``u(t, p, v)``. The source formulas take SI numbers
and are not dimensionally homogeneous: only q, p and u carry units (m, m/s, m/s²).

u_i = u_i^α + u_i^β + u_i^γ (eq. (67)). Fixed as in the source (Sec. 8): ε = 0.1,
a = b = 5, h_α = 0.2, h_β = 0.9, r = 1.2 d, and c2 = 2√c1 for every term (Secs. 8.4, 8.5).

Adaptations (spec §3):

a. Each agent tracks its own slot on the reference path instead of one common γ-agent:
   u_i^γ = c̈ − c1^γ σ1(q_i − p_i*(t)) − c2^γ (p_i − ċ).
b. d is the smallest distance between two final slots, so the slots are an equilibrium of
   the α term; a slot pair in (d, 1.2 d] raises ValueError.
c. Infinite vertical cylinders use the sphere construction in the horizontal plane; the
   β-agent keeps the agent's z and p_z. Capped cylinders raise ValueError.
d. Contact (D005): the obstacle distance is clamped at ``CONTACT_EPS``, so the β term stays
   finite and, at zero velocity, points outward inside an obstacle.

No reset and no gyroscopic term. The plant saturates u (D004).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

from uavapf.control.reference import StraightPath
from uavapf.control.tracking import moving_slot_velocity, moving_slots
from uavapf.geometry import Cylinder, ObstacleSet, Sphere

FloatArray = NDArray[np.float64]

EPS = 0.1  # σ-norm parameter ε, Sec. 8
A = 5.0  # φ parameter a, Sec. 8
B = 5.0  # φ parameter b, Sec. 8
C = abs(A - B) / math.sqrt(4.0 * A * B)  # eq. (15): φ(0) = 0
H_ALPHA = 0.2  # bump of φ_α and a_ij, Sec. 8
H_BETA = 0.9  # bump of φ_β and b_ik, Sec. 8
RANGE_RATIO = 1.2  # r = 1.2 d, Sec. 8
CONTACT_EPS = 1e-3  # m, distance clamp of adaptation (d), D005
PAIR_RTOL = 1e-9  # adaptation (b): pairs within d (1 + PAIR_RTOL) count as at d (rounding)


# --------------------------------------------------------------------------- #
# Scalar and vector helpers
# --------------------------------------------------------------------------- #
def _length_sigma_norm(x: float) -> float:
    return (math.sqrt(1.0 + EPS * x * x) - 1.0) / EPS  # eq. (8) of a length


def sigma_norm(z: ArrayLike) -> FloatArray:
    """σ-norm ‖z‖_σ = (√(1 + ε‖z‖²) − 1)/ε over the last axis, eq. (8)."""
    z = np.asarray(z, dtype=np.float64)
    return (np.sqrt(1.0 + EPS * np.einsum("...k,...k->...", z, z)) - 1.0) / EPS


def sigma_eps(z: ArrayLike) -> FloatArray:
    """σ_ε(z) = z/√(1 + ε‖z‖²) = ∇‖z‖_σ over the last axis, eq. (9)."""
    z = np.asarray(z, dtype=np.float64)
    return z / np.sqrt(1.0 + EPS * np.einsum("...k,...k->...", z, z))[..., None]


def sigma1(z: ArrayLike) -> FloatArray:
    """σ1(z) = z/√(1 + z²), elementwise, eq. (15)."""
    z = np.asarray(z, dtype=np.float64)
    return z / np.sqrt(1.0 + z * z)


def sigma1_vector(z: ArrayLike) -> FloatArray:
    """σ1(z) = z/√(1 + ‖z‖²) over the last axis, eq. (70)."""
    z = np.asarray(z, dtype=np.float64)
    return z / np.sqrt(1.0 + np.einsum("...k,...k->...", z, z))[..., None]


def bump(z: ArrayLike, h: float) -> FloatArray:
    """Bump ρ_h(z): 1 on [0, h), ½(1 + cos(π(z − h)/(1 − h))) on [h, 1], else 0, eq. (10)."""
    if not 0.0 < h < 1.0:
        raise ValueError("need 0 < h < 1")
    z = np.asarray(z, dtype=np.float64)
    taper = 0.5 * (1.0 + np.cos(np.pi * (z - h) / (1.0 - h)))
    return np.where((z >= 0.0) & (z <= 1.0), np.where(z < h, 1.0, taper), 0.0)


def _phi(z: FloatArray) -> FloatArray:
    return 0.5 * ((A + B) * sigma1(z + C) + (A - B))  # eq. (15)


def phi_alpha(z: ArrayLike, d_alpha: float, r_alpha: float) -> FloatArray:
    """Action φ_α(z) = ρ_{h_α}(z/r_α) φ(z − d_α), eq. (15); z, d_α, r_α are σ-norms."""
    z = np.asarray(z, dtype=np.float64)
    return bump(z / r_alpha, H_ALPHA) * _phi(z - d_alpha)


def phi_beta(z: ArrayLike, d_beta: float) -> FloatArray:
    """Repulsive action φ_β(z) = ρ_{h_β}(z/d_β)(σ1(z − d_β) − 1) ≤ 0, eq. (65)."""
    z = np.asarray(z, dtype=np.float64)
    return bump(z / d_beta, H_BETA) * (sigma1(z - d_beta) - 1.0)


# --------------------------------------------------------------------------- #
# Lattice distance and β-agents
# --------------------------------------------------------------------------- #
def _as_states(q: ArrayLike, name: str, shape: tuple[int, ...] | None = None) -> FloatArray:
    q = np.asarray(q, dtype=np.float64)
    if q.ndim != 2 or q.shape[1] != 3 or q.shape[0] < 1 or not np.isfinite(q).all():
        raise ValueError(f"{name} must be finite with shape (N, 3), N >= 1")
    if shape is not None and q.shape != shape:
        raise ValueError(f"{name} must have shape {shape}, got {q.shape}")
    return q


def lattice_distance(slots: ArrayLike) -> float | None:
    """Lattice distance d in m: the smallest distance between two slots (adaptation b).

    Parameters
    ----------
    slots : array_like, shape (N, 3)
        Final formation slots in m.

    Returns
    -------
    float or None
        d in m; None for a single slot.

    Raises
    ------
    ValueError
        Two equal slots, or a pair at a distance in (d (1 + PAIR_RTOL), 1.2 d], which would
        feel a nonzero α force at the slots.
    """
    q = _as_states(slots, "slots")
    if len(q) == 1:
        return None
    ii, jj = np.triu_indices(len(q), k=1)
    dist = np.linalg.norm(q[jj] - q[ii], axis=1)
    d = float(dist.min())
    if not d > 0.0:
        raise ValueError("two slots coincide (lattice distance d = 0)")
    bad = np.flatnonzero((dist > d * (1.0 + PAIR_RTOL)) & (dist <= RANGE_RATIO * d))
    if bad.size:
        k = bad[0]
        raise ValueError(
            f"slots {ii[k]} and {jj[k]} are {dist[k]:.6g} m apart, in (d, 1.2 d] with "
            f"d = {d:.6g} m: the slots would not be an equilibrium of the alpha term"
        )
    return d


@dataclass(frozen=True, slots=True)
class _Obstacles:
    geometry: ObstacleSet
    radii: FloatArray  # (M,) m
    vertical: NDArray[np.bool_]  # (M,) True for an infinite vertical cylinder


def _obstacle_data(obstacles: Sequence[Sphere | Cylinder]) -> _Obstacles:
    obstacles = tuple(obstacles)
    for ob in obstacles:
        if not isinstance(ob, Sphere | Cylinder):
            raise TypeError(f"unsupported obstacle type: {type(ob).__name__}")
        if isinstance(ob, Cylinder) and (math.isfinite(ob.z_min) or math.isfinite(ob.z_max)):
            raise ValueError("B2 supports spheres and infinite vertical cylinders only")
    return _Obstacles(
        ObstacleSet(obstacles),
        np.array([ob.radius for ob in obstacles], dtype=np.float64),
        np.array([isinstance(ob, Cylinder) for ob in obstacles], dtype=bool),
    )


def _beta_agents(q: FloatArray, p: FloatArray, obs: _Obstacles) -> tuple[FloatArray, FloatArray]:
    rho, n = obs.geometry.distance(q)  # signed distance (N, M), outward normal (N, M, 3)
    rho_c = np.maximum(rho, CONTACT_EPS)  # adaptation (d), D005
    qhat = q[:, None, :] - rho_c[..., None] * n  # eq. (74): projection on the surface
    mu = obs.radii / (obs.radii + rho_c)  # eq. (73)
    tangent = p[:, None, :] - np.einsum("nmk,nk->nm", n, p)[..., None] * n  # P p, P = I − aaᵀ
    phat = mu[..., None] * tangent  # Lemma 3 ii: p̂ = μ P p
    # adaptation (c): a vertical cylinder keeps the agent's p_z (n has no z part there)
    phat[..., 2] = np.where(obs.vertical, p[:, None, 2], phat[..., 2])
    return qhat, phat


def beta_agents(
    q: ArrayLike, p: ArrayLike, obstacles: Sequence[Sphere | Cylinder]
) -> tuple[FloatArray, FloatArray]:
    """Positions and velocities of the β-agents, Lemma 3 ii with adaptations (c), (d).

    Parameters
    ----------
    q, p : array_like, shape (N, 3)
        Agent positions in m and velocities in m/s.
    obstacles : sequence of Sphere or Cylinder
        Spheres and infinite vertical cylinders.

    Returns
    -------
    qhat : ndarray, shape (N, M, 3)
        β-agent positions in m (on the surface when the clearance is >= CONTACT_EPS).
    phat : ndarray, shape (N, M, 3)
        β-agent velocities in m/s.
    """
    q = _as_states(q, "q")
    p = _as_states(p, "p", q.shape)
    return _beta_agents(q, p, _obstacle_data(obstacles))


# --------------------------------------------------------------------------- #
# The three terms of Algorithm 3
# --------------------------------------------------------------------------- #
def alpha_term(q: ArrayLike, p: ArrayLike, d: float | None, c1_alpha: float) -> FloatArray:
    """(α, α) term u^α in m/s², eq. (68), over all other agents.

    Parameters
    ----------
    q, p : array_like, shape (N, 3)
        Positions in m and velocities in m/s.
    d : float or None
        Lattice distance in m (r = 1.2 d); None gives zeros.
    c1_alpha : float
        Gain c1^α; c2^α = 2√c1^α.
    """
    q = _as_states(q, "q")
    p = _as_states(p, "p", q.shape)
    if d is None:
        return np.zeros_like(q)
    d_alpha = _length_sigma_norm(d)
    r_alpha = _length_sigma_norm(RANGE_RATIO * d)
    z = q[None, :, :] - q[:, None, :]  # z[i, j] = q_j − q_i
    s = sigma_norm(z)
    a = bump(s / r_alpha, H_ALPHA)  # eq. (11)
    np.fill_diagonal(a, 0.0)  # a_ii = 0
    act = a * _phi(s - d_alpha)  # φ_α(‖q_j − q_i‖_σ), eq. (15); zero on the diagonal
    gradient = np.einsum("ij,ijk->ik", act, sigma_eps(z))  # n_ij = σ_ε(q_j − q_i), eq. (25)
    consensus = np.einsum("ij,ijk->ik", a, p[None, :, :] - p[:, None, :])
    return c1_alpha * gradient + 2.0 * math.sqrt(c1_alpha) * consensus  # eq. (68)


def _beta_term(
    q: FloatArray, p: FloatArray, obs: _Obstacles, d_obs: float, c1_beta: float
) -> FloatArray:
    qhat, phat = _beta_agents(q, p, obs)
    z = qhat - q[:, None, :]
    s = sigma_norm(z)
    d_beta = _length_sigma_norm(d_obs)
    b = bump(s / d_beta, H_BETA)  # eq. (64)
    gradient = np.einsum("nm,nmk->nk", phi_beta(s, d_beta), sigma_eps(z))  # n̂_ik = σ_ε(q̂ − q)
    damping = np.einsum("nm,nmk->nk", b, phat - p[:, None, :])
    return c1_beta * gradient + 2.0 * math.sqrt(c1_beta) * damping  # eq. (69)


def beta_term(
    q: ArrayLike,
    p: ArrayLike,
    obstacles: Sequence[Sphere | Cylinder],
    d_obs: float,
    c1_beta: float,
) -> FloatArray:
    """(α, β) term u^β in m/s², eq. (69), over all obstacles.

    Parameters
    ----------
    q, p : array_like, shape (N, 3)
        Positions in m and velocities in m/s.
    obstacles : sequence of Sphere or Cylinder
        Spheres and infinite vertical cylinders.
    d_obs : float
        Obstacle distance d′ in m (d_β = ‖d′‖_σ); the term is zero beyond it.
    c1_beta : float
        Gain c1^β; c2^β = 2√c1^β.
    """
    q = _as_states(q, "q")
    p = _as_states(p, "p", q.shape)
    return _beta_term(q, p, _obstacle_data(obstacles), d_obs, c1_beta)


def gamma_term(
    q: ArrayLike,
    p: ArrayLike,
    q_ref: ArrayLike,
    p_ref: ArrayLike,
    a_ref: ArrayLike,
    c1_gamma: float,
) -> FloatArray:
    """Navigational term in m/s², eq. (70) with adaptation (a).

    u^γ = a_ref − c1^γ σ1(q − q_ref) − c2^γ (p − p_ref), c2^γ = 2√c1^γ.

    Parameters
    ----------
    q, p : array_like, shape (N, 3)
        Positions in m and velocities in m/s.
    q_ref : array_like, shape (N, 3)
        Each agent's slot in m.
    p_ref, a_ref : array_like, shape (3,) or (N, 3)
        Slot velocity in m/s and acceleration in m/s².
    """
    q = _as_states(q, "q")
    p = _as_states(p, "p", q.shape)
    q_ref = _as_states(q_ref, "q_ref", q.shape)
    p_ref = np.asarray(p_ref, dtype=np.float64)
    a_ref = np.asarray(a_ref, dtype=np.float64)
    return a_ref - c1_gamma * sigma1_vector(q - q_ref) - 2.0 * math.sqrt(c1_gamma) * (p - p_ref)


# --------------------------------------------------------------------------- #
# Configuration and controller
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class OlfatiSaberConfig:
    """Tuned gains of B2 (D023); every other constant is fixed as in the source.

    ``c1_alpha``, ``c1_beta``, ``c1_gamma``: gains c1 of eqs. (68)-(70), with c2 = 2√c1
    (source units); ``d_obs``: obstacle distance d′ in m.
    """

    c1_alpha: float = 2.0
    c1_beta: float = 50.0
    c1_gamma: float = 2.0
    d_obs: float = 0.6

    def __post_init__(self) -> None:
        for name in ("c1_alpha", "c1_beta", "c1_gamma", "d_obs"):
            value = getattr(self, name)
            if not (math.isfinite(value) and value > 0):
                raise ValueError(f"{name} must be positive and finite")


class OlfatiSaberController:
    """Callable B2 controller ``u = u^α + u^β + u^γ`` in m/s² (Algorithm 3, eq. (67)).

    Parameters
    ----------
    slots : array_like, shape (N, 3)
        Final formation slots in m; they set the lattice distance d (adaptation b).
    obstacles : sequence of Sphere or Cylinder
        Spheres and infinite vertical cylinders.
    config : OlfatiSaberConfig, optional
    path : StraightPath, optional
        Moving formation centre (D009): agent i tracks p_i*(t) = slot_i + c(t) − goal
        (adaptation a). Static slots without a path.
    """

    def __init__(
        self,
        slots: ArrayLike,
        obstacles: Sequence[Sphere | Cylinder],
        config: OlfatiSaberConfig | None = None,
        path: StraightPath | None = None,
    ) -> None:
        self.config = OlfatiSaberConfig() if config is None else config
        self.path = path
        q = np.array(_as_states(slots, "slots"), dtype=np.float64, copy=True)
        q.flags.writeable = False
        self.slots = q
        self.obstacles = tuple(obstacles)
        self._obs = _obstacle_data(self.obstacles)
        self.geometry = self._obs.geometry
        if len(self.obstacles) and np.any(self.geometry.clearance(q) <= 0):
            raise ValueError("each slot must lie outside every obstacle")
        self.d = lattice_distance(q)

    def slots_at(self, t: float | ArrayLike) -> FloatArray:
        """Slots p*(t) in m at time ``t`` in s (static without a path)."""
        if self.path is None:
            return self.slots
        return moving_slots(self.slots, self.path, t)

    def slot_velocity(self, t: float | ArrayLike) -> FloatArray:
        """Slot velocities ṗ*(t) in m/s at time ``t`` in s."""
        if self.path is None:
            return np.zeros_like(self.slots)
        return moving_slot_velocity(len(self.slots), self.path, t)

    def terms(
        self, t: float, p: ArrayLike, v: ArrayLike
    ) -> tuple[FloatArray, FloatArray, FloatArray]:
        """(u^α, u^β, u^γ) in m/s², each (N, 3), at time ``t`` in s.

        ``p`` are positions in m and ``v`` velocities in m/s (package convention).
        """
        q = _as_states(p, "p", self.slots.shape)
        vel = _as_states(v, "v", self.slots.shape)
        c = self.config
        if self.path is None:
            zero = np.zeros(3)
            ref_q, ref_v, ref_a = self.slots, zero, zero
        else:
            ref_q = moving_slots(self.slots, self.path, t)
            ref_v, ref_a = self.path.velocity(t), self.path.acceleration(t)
        alpha = alpha_term(q, vel, self.d, c.c1_alpha)
        beta = _beta_term(q, vel, self._obs, c.d_obs, c.c1_beta)
        gamma = gamma_term(q, vel, ref_q, ref_v, ref_a, c.c1_gamma)
        return alpha, beta, gamma

    def __call__(self, t: float, p: ArrayLike, v: ArrayLike) -> FloatArray:
        """Acceleration command in m/s² at time ``t`` in s (before plant saturation)."""
        alpha, beta, gamma = self.terms(t, p, v)
        return alpha + beta + gamma
