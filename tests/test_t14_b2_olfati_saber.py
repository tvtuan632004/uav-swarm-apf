"""T14 acceptance tests: baseline B2, Olfati-Saber flocking on assigned slots.

Spec: docs/specs/T14-b2-olfati-saber.md. Source: Olfati-Saber, IEEE TAC 51(3), 2006,
Algorithm 3; equation numbers of the public version, Caltech CDS TR 2004-005.
The loop reference below is written from the spec formulas, not from the module.
"""

from __future__ import annotations

import dataclasses
import math
from pathlib import Path

import numpy as np
import pytest
import yaml
from scipy.integrate import quad

from uavapf.baselines import OlfatiSaberConfig, OlfatiSaberController
from uavapf.baselines import olfati_saber as b2
from uavapf.control import StraightPath
from uavapf.experiments import ExperimentError, load_experiment, make_config
from uavapf.experiments import runner as runner_mod
from uavapf.experiments.spec import METHODS, method_defaults, parse_cell
from uavapf.experiments.tuning import load_search, stage1
from uavapf.geometry import Cylinder, ObstacleSet, Sphere
from uavapf.scenarios.generate import formation_offsets
from uavapf.sim import SimConfig, simulate

ROOT = Path(__file__).resolve().parents[1]
EPS, A, B = 0.1, 5.0, 5.0
H_A, H_B = 0.2, 0.9
EPS_C = 1e-3
E_Z = np.array([0.0, 0.0, 1.0])
B2_DEFAULT_HASH = "db159baa6d77bd6c"  # default b2 config (T14)
GOAL = np.array([20.0, 0.0, 5.0])
PATH = StraightPath((0.0, 0.0, 5.0), tuple(GOAL), 1.5, 0.5)


def snorm(x: float) -> float:
    """σ-norm of a length (eq. (8))."""
    return (math.sqrt(1.0 + EPS * x * x) - 1.0) / EPS


def wedge(n: int, goal=GOAL) -> np.ndarray:
    off, _ = formation_offsets("wedge", n, 2.0)
    return goal + off


# ---------------------------------------------------------------- loop reference (spec §2-3)


def ref_bump(z: float, h: float) -> float:
    if 0.0 <= z < h:
        return 1.0
    if h <= z <= 1.0:
        return 0.5 * (1.0 + math.cos(math.pi * (z - h) / (1.0 - h)))
    return 0.0


def ref_s1(x: float) -> float:
    return x / math.sqrt(1.0 + x * x)


def ref_phi(z: float) -> float:
    c = abs(A - B) / math.sqrt(4.0 * A * B)
    return 0.5 * ((A + B) * ref_s1(z + c) + (A - B))


def ref_beta_agent(q, p, ob):
    """(q̂, p̂, ρ) of one agent and one obstacle with adaptations (c) and (d)."""
    if isinstance(ob, Sphere):
        y = np.array(ob.center)
        w = q - y
    else:
        y = np.array([ob.center_xy[0], ob.center_xy[1], q[2]])
        w = q - y
        w[2] = 0.0
    dist = float(np.linalg.norm(w))
    if dist > 0:
        nrm = w / dist
    else:
        nrm = E_Z.copy() if isinstance(ob, Sphere) else np.array([1.0, 0.0, 0.0])
    rho = dist - ob.radius
    rho_c = max(rho, EPS_C)
    mu = ob.radius / (ob.radius + rho_c)
    qhat = q - rho_c * nrm
    proj = np.eye(3) - np.outer(nrm, nrm)
    if isinstance(ob, Sphere):
        phat = mu * proj @ p
    else:
        phat = mu * (proj - np.outer(E_Z, E_Z)) @ p + E_Z * p[2]
    return qhat, phat, rho


def ref_control(q, p, slots_t, cdot, cddot, obstacles, cfg, d):
    """Eqs. (67)-(70) agent by agent."""
    n = len(q)
    u = np.zeros((n, 3))
    c2a, c2b, c2g = (2.0 * math.sqrt(c) for c in (cfg.c1_alpha, cfg.c1_beta, cfg.c1_gamma))
    d_b = snorm(cfg.d_obs)
    for i in range(n):
        if d is not None:
            d_a, r_a = snorm(d), snorm(1.2 * d)
            for j in range(n):
                if j == i:
                    continue
                z = q[j] - q[i]
                s = snorm(float(np.linalg.norm(z)))
                n_ij = z / math.sqrt(1.0 + EPS * float(z @ z))
                a_ij = ref_bump(s / r_a, H_A)
                u[i] += cfg.c1_alpha * a_ij * ref_phi(s - d_a) * n_ij  # φ_α uses the same bump
                u[i] += c2a * a_ij * (p[j] - p[i])
        for ob in obstacles:
            qhat, phat, _ = ref_beta_agent(q[i], p[i], ob)
            z = qhat - q[i]
            s = snorm(float(np.linalg.norm(z)))
            nhat = z / math.sqrt(1.0 + EPS * float(z @ z))
            b_ik = ref_bump(s / d_b, H_B)
            u[i] += cfg.c1_beta * b_ik * (ref_s1(s - d_b) - 1.0) * nhat
            u[i] += c2b * b_ik * (phat - p[i])
        e = q[i] - slots_t[i]
        u[i] += cddot - cfg.c1_gamma * e / math.sqrt(1.0 + float(e @ e)) - c2g * (p[i] - cdot)
    return u


def scene(seed=3, t=10.0):
    """Wedge of 6 on PATH at time t, noisy state, 2 spheres and 2 cylinders near the agents,
    agent 1 inside a sphere (contact clamp)."""
    rng = np.random.default_rng(seed)
    slots = wedge(6)
    ctrl0 = OlfatiSaberController(slots, [], path=PATH)
    q = ctrl0.slots_at(t) + rng.normal(0.0, 0.4, (6, 3))
    p = PATH.velocity(t) + rng.normal(0.0, 0.8, (6, 3))
    obstacles = [
        Sphere(tuple(q[0] + [0.0, 0.9, 0.2]), 0.5),  # agent 0 at clearance ~0.42 m
        Sphere(tuple(q[1] + [0.1, 0.0, 0.0]), 0.6),  # agent 1 inside
        Cylinder(tuple(q[2, :2] + [0.0, -0.8]), 0.45),  # agent 2 at clearance 0.35 m
        Cylinder(tuple(q[4, :2] + [0.7, 0.3]), 0.3),
    ]
    return slots, obstacles, q, p, t


# ---------------------------------------------------------------- 1-2. helpers and actions


def test_sigma_norm_and_gradient():
    z = np.array([[3.0, 4.0, 0.0], [0.0, 0.0, 0.0], [-1.0, 2.0, 0.5]])
    expected = [(math.sqrt(1 + EPS * 25) - 1) / EPS, 0.0, snorm(math.sqrt(5.25))]
    assert np.allclose(b2.sigma_norm(z), expected, rtol=1e-14, atol=0)
    rng = np.random.default_rng(0)
    for x in rng.normal(0.0, 2.0, (5, 3)):
        h = 1e-6
        fd = [(b2.sigma_norm(x + h * e) - b2.sigma_norm(x - h * e)) / (2 * h) for e in np.eye(3)]
        assert np.allclose(b2.sigma_eps(x), fd, rtol=1e-6, atol=1e-10)
        assert np.allclose(b2.sigma_eps(x), x / math.sqrt(1 + EPS * x @ x), rtol=1e-14)
    assert np.allclose(b2.sigma1(np.array([0.0, 1.0, -3.0])), [0, 1 / math.sqrt(2), -3 / 10**0.5])
    v = np.array([[1.0, 2.0, 2.0]])
    assert np.allclose(b2.sigma1_vector(v), v / math.sqrt(10.0), rtol=1e-14)


@pytest.mark.parametrize("h", [H_A, H_B])
def test_bump_values_and_continuity(h):
    z = np.array([0.0, 0.5 * h, h - 1e-12, (1 + h) / 2, 1.0, 1.5, -0.1, h, 1 - 1e-9])
    got = b2.bump(z, h)
    assert np.array_equal(got[:3], [1.0, 1.0, 1.0])
    assert got[3] == pytest.approx(0.5, abs=1e-15)
    assert np.array_equal(got[4:7], [0.0, 0.0, 0.0])
    assert got[7] == 1.0 and got[8] == pytest.approx(0.0, abs=1e-12)
    grid = np.linspace(-0.2, 1.2, 2801)
    assert np.allclose(b2.bump(grid, h), [ref_bump(x, h) for x in grid], rtol=0, atol=1e-15)
    pos = grid[grid >= 0]  # eq. (10) jumps only at z = 0 (0 for z < 0); continuous on [0, inf)
    assert np.max(np.abs(np.diff(b2.bump(pos, h)))) < 0.01


def test_phi_alpha_sign_and_cutoff():
    d_a, r_a = snorm(2.0), snorm(2.4)
    assert b2.phi_alpha(np.array([d_a]), d_a, r_a)[0] == 0.0  # φ(0) = 0 with a = b
    below = np.linspace(0.0, d_a, 200, endpoint=False)
    above = np.linspace(d_a, r_a, 200)[1:-1]
    beyond = np.array([r_a, r_a + 1e-9, 2 * r_a, 100.0])
    assert np.all(b2.phi_alpha(below, d_a, r_a) < 0)
    assert np.all(b2.phi_alpha(above, d_a, r_a) > 0)
    assert np.all(b2.phi_alpha(beyond, d_a, r_a) == 0)
    z = np.linspace(0.0, 3.0, 301)
    expect = [ref_bump(s / r_a, H_A) * ref_phi(s - d_a) for s in z]
    assert np.allclose(b2.phi_alpha(z, d_a, r_a), expect, rtol=1e-14, atol=1e-15)


def test_phi_beta_is_repulsive_and_cut_off():
    d_b = snorm(0.6)
    z = np.linspace(0.0, 3.0 * d_b, 3001)
    phi = b2.phi_beta(z, d_b)
    assert np.all(phi <= 0) and np.all(phi > -2)
    assert np.all(phi[z >= d_b] == 0)
    assert np.all(phi[z < d_b] < 0)
    expect = [ref_bump(s / d_b, H_B) * (ref_s1(s - d_b) - 1.0) for s in z]
    assert np.allclose(phi, expect, rtol=1e-14, atol=1e-15)


# ---------------------------------------------------------------- 3. gradients


def fd_gradient(q, pair_z, action, c1):
    """−∇ of c1 Σ ψ(z) with ψ' = action, by central differences of the exact integral."""
    h = 1e-5
    grad = np.zeros_like(q)
    for i in range(q.shape[0]):
        for k in range(3):
            qp, qm = q.copy(), q.copy()
            qp[i, k] += h
            qm[i, k] -= h
            total = 0.0
            for zm, zp in zip(pair_z(qm), pair_z(qp), strict=True):
                total += quad(action, zm, zp, epsabs=1e-14, epsrel=1e-13)[0]
            grad[i, k] = -c1 * total / (2 * h)
    return grad


def test_alpha_position_term_is_a_gradient():
    rng = np.random.default_rng(1)
    q = rng.uniform(-1.3, 1.3, (5, 3))
    d, c1 = 2.0, 1.7
    d_a, r_a = snorm(d), snorm(1.2 * d)
    iu = np.triu_indices(5, 1)

    def pair_z(x):
        diff = x[iu[1]] - x[iu[0]]
        return [snorm(float(np.linalg.norm(w))) for w in diff]

    dists = np.array([np.linalg.norm(q[j] - q[i]) for i, j in zip(*iu, strict=True)])
    assert np.any(dists < d) and np.any((dists > d) & (dists < 1.2 * d))  # both branches
    assert np.any((dists > 1.2 * d * 0.9) & (dists < 1.2 * d))  # the taper of the bump
    expected = fd_gradient(q, pair_z, lambda s: ref_bump(s / r_a, H_A) * ref_phi(s - d_a), c1)
    got = b2.alpha_term(q, np.zeros_like(q), d, c1)
    assert np.allclose(got, expected, rtol=1e-6, atol=1e-8)


def test_beta_position_term_is_a_gradient():
    obstacles = [Sphere((0.0, 0.0, 5.0), 0.8), Cylinder((1.6, 0.2), 0.5)]
    q = np.array([[0.75, 0.3, 5.1], [1.2, 0.9, 4.0], [0.2, -1.1, 5.3], [3.0, 3.0, 5.0]])
    geo = ObstacleSet(obstacles)
    rho = geo.clearance(q)
    d_obs, c1 = 0.9, 7.0
    assert rho.min() > EPS_C and np.sum(rho < d_obs) >= 3  # several active pairs
    d_b = snorm(d_obs)

    def pair_z(x):
        return [snorm(float(r)) for r in geo.clearance(x).ravel()]  # ‖q̂ − q‖ = ρ

    expected = fd_gradient(
        q, pair_z, lambda s: ref_bump(s / d_b, H_B) * (ref_s1(s - d_b) - 1.0), c1
    )
    got = b2.beta_term(q, np.zeros_like(q), obstacles, d_obs, c1)
    assert np.allclose(got, expected, rtol=1e-6, atol=1e-8)


def test_gamma_position_term_is_a_gradient():
    rng = np.random.default_rng(2)
    q, ref = rng.normal(0, 2, (4, 3)), rng.normal(0, 2, (4, 3))
    c1, h = 1.3, 1e-6

    def pot(x):
        e = x - ref
        return c1 * float(np.sum(np.sqrt(1.0 + np.einsum("ij,ij->i", e, e)) - 1.0))  # eq. (63)

    fd = np.zeros_like(q)
    for i in range(4):
        for k in range(3):
            qp, qm = q.copy(), q.copy()
            qp[i, k] += h
            qm[i, k] -= h
            fd[i, k] = -(pot(qp) - pot(qm)) / (2 * h)
    zero = np.zeros(3)
    got = b2.gamma_term(q, np.zeros_like(q), ref, zero, zero, c1)
    assert np.allclose(got, fd, rtol=1e-6, atol=1e-9)
    # velocity and feed-forward parts: a_ref − 2√c1 (p − p_ref)
    p, p_ref, a_ref = rng.normal(0, 1, (4, 3)), rng.normal(0, 1, 3), rng.normal(0, 1, 3)
    full = b2.gamma_term(q, p, ref, p_ref, a_ref, c1)
    assert np.allclose(full - got, a_ref - 2 * math.sqrt(c1) * (p - p_ref), rtol=1e-13)


# ---------------------------------------------------------------- 4. beta agents


def test_beta_agents_on_surface_and_tangent():
    sph, cyl = Sphere((1.0, 2.0, 3.0), 0.8), Cylinder((-1.0, 0.5), 0.6)
    rng = np.random.default_rng(4)
    q = rng.uniform(-3, 4, (40, 3))
    q = q[ObstacleSet([sph, cyl]).clearance(q).min(axis=1) > 0.01]
    p = rng.normal(0, 1, q.shape)
    qhat, phat = b2.beta_agents(q, p, [sph, cyl])
    assert qhat.shape == phat.shape == (len(q), 2, 3)
    assert np.allclose(np.linalg.norm(qhat[:, 0] - sph.center, axis=1), 0.8, rtol=1e-13)
    assert np.allclose(np.linalg.norm(qhat[:, 1, :2] - cyl.center_xy, axis=1), 0.6, rtol=1e-13)
    assert np.array_equal(qhat[:, 1, 2], q[:, 2])  # z kept
    assert np.array_equal(phat[:, 1, 2], p[:, 2])  # p_z kept, not μ p_z
    n_s = (qhat[:, 0] - sph.center) / 0.8
    n_c = np.c_[(qhat[:, 1, :2] - cyl.center_xy) / 0.6, np.zeros(len(q))]
    assert np.allclose(np.einsum("ij,ij->i", n_s, phat[:, 0]), 0, atol=1e-13)
    assert np.allclose(np.einsum("ij,ij->i", n_c, phat[:, 1]), 0, atol=1e-13)
    for k, ob in enumerate([sph, cyl]):
        for i in range(len(q)):
            qh, ph, _ = ref_beta_agent(q[i], p[i], ob)
            assert np.allclose(qhat[i, k], qh, rtol=1e-13, atol=1e-14)
            assert np.allclose(phat[i, k], ph, rtol=1e-13, atol=1e-14)
    empty_q, empty_p = b2.beta_agents(q, p, [])
    assert empty_q.shape == empty_p.shape == (len(q), 0, 3)


@pytest.mark.parametrize("ob", [Sphere((1.0, 2.0, 3.0), 0.8), Cylinder((-1.0, 0.5), 0.6)])
def test_phat_is_the_time_derivative_of_qhat(ob):
    rng = np.random.default_rng(5)
    h = 1e-6
    checked = 0
    for _ in range(30):
        q0 = rng.uniform(-3, 4, (1, 3))
        p = rng.normal(0, 1.5, (1, 3))
        if ObstacleSet([ob]).clearance(q0 + np.array([[-1], [1]]) * 1e-3 * p).min() < 0.01:
            continue
        qp, _ = b2.beta_agents(q0 + h * p, p, [ob])
        qm, _ = b2.beta_agents(q0 - h * p, p, [ob])
        _, phat = b2.beta_agents(q0, p, [ob])
        assert np.allclose((qp - qm) / (2 * h), phat, rtol=1e-6, atol=1e-8)
        checked += 1
    assert checked >= 20


# ---------------------------------------------------------------- 5-6. loop reference, order


def test_controller_equals_loop_reference_and_module_functions():
    slots, obstacles, q, p, t = scene()
    cfg = OlfatiSaberConfig(c1_alpha=1.3, c1_beta=40.0, c1_gamma=2.5, d_obs=0.9)
    ctrl = OlfatiSaberController(slots, obstacles, cfg, path=PATH)
    assert ctrl.d == pytest.approx(2.0, rel=1e-12)
    rho = ObstacleSet(obstacles).clearance(q)
    assert rho[1, 1] < 0 and np.sum((rho > 0) & (rho < 0.9)) >= 2  # inside and active pairs
    u = ctrl(t, q, p)
    ref = ref_control(
        q, p, ctrl.slots_at(t), PATH.velocity(t), PATH.acceleration(t), obstacles, cfg, ctrl.d
    )
    assert np.allclose(u, ref, rtol=1e-12, atol=1e-12)
    alpha, beta, gamma = ctrl.terms(t, q, p)
    assert np.allclose(alpha + beta + gamma, u, rtol=1e-14, atol=1e-14)
    parts = (
        b2.alpha_term(q, p, ctrl.d, cfg.c1_alpha),
        b2.beta_term(q, p, obstacles, cfg.d_obs, cfg.c1_beta),
        b2.gamma_term(q, p, ctrl.slots_at(t), PATH.velocity(t), PATH.acceleration(t), cfg.c1_gamma),
    )
    for got, want in zip((alpha, beta, gamma), parts, strict=True):
        assert np.allclose(got, want, rtol=1e-13, atol=1e-13)
    assert np.abs(alpha).max() > 0.01 and np.abs(beta).max() > 0.1


def test_static_reference_without_path():
    slots, obstacles, q, p, _ = scene()
    cfg = OlfatiSaberConfig()
    ctrl = OlfatiSaberController(slots, obstacles, cfg)
    zero = np.zeros(3)
    ref = ref_control(q, p, slots, zero, zero, obstacles, cfg, ctrl.d)
    assert np.allclose(ctrl(3.0, q, p), ref, rtol=1e-12, atol=1e-12)
    assert np.array_equal(ctrl.slots_at(7.0), slots)
    assert np.array_equal(ctrl.slot_velocity(7.0), np.zeros_like(slots))


def test_output_independent_of_agent_order():
    slots, obstacles, q, p, t = scene(seed=8)
    perm = np.random.default_rng(9).permutation(len(slots))
    u = OlfatiSaberController(slots, obstacles, path=PATH)(t, q, p)
    u_perm = OlfatiSaberController(slots[perm], obstacles, path=PATH)(t, q[perm], p[perm])
    assert np.allclose(u_perm, u[perm], rtol=1e-12, atol=1e-12)


# ---------------------------------------------------------------- 7-8. equilibrium, lattice


@pytest.mark.parametrize("kind", ["wedge", "line", "grid"])
def test_slots_are_an_equilibrium(kind):
    off, _ = formation_offsets(kind, 9, 2.0)
    slots = GOAL + off
    still = OlfatiSaberController(slots, [])
    assert still.d == pytest.approx(2.0, rel=1e-12)
    assert np.abs(still(0.0, slots, np.zeros_like(slots))).max() < 1e-12
    moving = OlfatiSaberController(slots, [], path=PATH)
    for t in (0.0, 4.0, 12.5, 19.0, 40.0):
        u = moving(t, moving.slots_at(t), moving.slot_velocity(t))
        assert np.allclose(u, PATH.acceleration(t), rtol=0, atol=1e-12)


@pytest.mark.parametrize("n", [5, 10])
def test_agents_converge_to_static_slots(n):
    slots = wedge(n)
    ctrl = OlfatiSaberController(slots, [])
    p0 = slots + np.random.default_rng(n).normal(0.0, 0.3, slots.shape)
    traj = simulate(ctrl, p0, np.zeros_like(p0), SimConfig(0.02, 60.0))
    assert np.linalg.norm(traj.p[-1] - slots, axis=1).max() < 1e-3
    assert np.linalg.norm(traj.v[-1], axis=1).max() < 1e-3


def two_agents_alpha_only(start: float, d: float = 2.0):
    p0 = np.array([[0.0, 0.0, 5.0], [start, 0.0, 5.0]])

    def alpha_only(t, p, v):
        return b2.alpha_term(p, v, d, 2.0)

    traj = simulate(alpha_only, p0, np.zeros_like(p0), SimConfig(0.01, 60.0))
    return p0, traj, np.linalg.norm(traj.p[:, 1] - traj.p[:, 0], axis=1)


@pytest.mark.parametrize("start", [1.8, 2.2, 2.39])
def test_two_agents_alpha_only_settle_at_d(start):
    p0, traj, gap = two_agents_alpha_only(start)
    assert gap.max() < 2.4  # stays inside r = 1.2 d
    assert abs(gap[-1] - 2.0) < 1e-3
    assert np.linalg.norm(traj.v[-1], axis=1).max() < 1e-3
    assert np.allclose(traj.p[-1].mean(axis=0), p0.mean(axis=0), atol=1e-9)  # no net force


def test_two_agents_alpha_only_escape_from_a_close_start():
    """Source behaviour, not a defect: from 1.0 m the repulsion carries the pair beyond r,
    where the α term (and its consensus damping) is zero, so they never return (free-space
    fragmentation of Algorithm 1, TR Sec. 3). In B2 the γ term holds each agent on its slot."""
    _, traj, gap = two_agents_alpha_only(1.0)
    assert gap[-1] > 10.0 and np.linalg.norm(traj.v[-1], axis=1).min() > 0.1


# ---------------------------------------------------------------- 9. contact (D005)

SPHERE = Sphere((0.0, 0.0, 5.0), 1.0)
CYL = Cylinder((5.0, 0.0), 0.5)
CONTACT = [
    (SPHERE, [1.0, 0.0, 5.0], [1.0, 0.0, 0.0]),  # on the surface
    (SPHERE, [0.0, 0.5, 5.0], [0.0, 1.0, 0.0]),  # inside
    (SPHERE, [0.0, 0.0, 5.0], [0.0, 0.0, 1.0]),  # centre: +e_z
    (CYL, [5.5, 0.0, 2.0], [1.0, 0.0, 0.0]),  # on the surface
    (CYL, [5.0, -0.2, 7.0], [0.0, -1.0, 0.0]),  # inside
    (CYL, [5.0, 0.0, 5.0], [1.0, 0.0, 0.0]),  # axis: +e_x
]


@pytest.mark.parametrize(("ob", "q", "n_out"), CONTACT)
def test_finite_and_outward_at_contact(ob, q, n_out):
    q = np.array([q])
    beta = b2.beta_term(q, np.zeros_like(q), [ob], 0.6, 50.0)
    assert np.isfinite(beta).all()
    assert float(beta[0] @ n_out) > 0
    assert np.allclose(beta[0], (beta[0] @ n_out) * np.array(n_out), atol=1e-15)
    moving = b2.beta_term(q, np.array([[-3.0, 1.0, 2.0]]), [ob], 0.6, 50.0)
    assert np.isfinite(moving).all()
    slots = np.array([[30.0, 0.0, 5.0], [32.0, 0.0, 5.0]])
    ctrl = OlfatiSaberController(slots, [ob], path=PATH)
    state = np.vstack([q, q + [0.0, 0.0, 0.0]])  # two coincident agents in contact
    u = ctrl(3.0, state, np.array([[1.0, -2.0, 0.5], [0.0, 3.0, 0.0]]))
    assert np.isfinite(u).all()


def test_coincident_agents_are_finite():
    q = np.array([[0.0, 0.0, 5.0], [0.0, 0.0, 5.0], [1.0, 0.0, 5.0]])
    out = b2.alpha_term(q, np.ones_like(q), 2.0, 2.0)
    assert np.isfinite(out).all()


@pytest.mark.parametrize("ob", [SPHERE, CYL])
def test_beta_continuous_at_contact_clamp(ob):
    if isinstance(ob, Sphere):
        base, n_out = np.array(ob.center), np.array([0.6, 0.8, 0.0])
    else:
        base, n_out = np.array([*ob.center_xy, 4.0]), np.array([0.6, -0.8, 0.0])
    vals = []
    for rho in (EPS_C * (1 - 1e-9), EPS_C * (1 + 1e-9)):
        q = (base + (ob.radius + rho) * n_out)[None]
        vals.append(b2.beta_term(q, np.array([[0.3, 0.1, -0.2]]), [ob], 0.6, 50.0)[0])
    assert np.allclose(vals[0], vals[1], rtol=0, atol=1e-9)


# ---------------------------------------------------------------- 10. validation


def test_lattice_distance_rules():
    z = 5.0
    assert b2.lattice_distance([[0, 0, z]]) is None
    assert b2.lattice_distance([[0, 0, z], [2, 0, z], [0, 2.5, z]]) == 2.0
    assert b2.lattice_distance([[0, 0, z], [2, 0, z], [0, 2 * (1 + 1e-12), z]]) == 2.0
    with pytest.raises(ValueError, match="1.2"):
        b2.lattice_distance([[0, 0, z], [2, 0, z], [0, 2.2, z]])  # a pair in (d, 1.2 d]
    with pytest.raises(ValueError):
        b2.lattice_distance([[0, 0, z], [0, 0, z], [5, 0, z]])  # d = 0
    single = OlfatiSaberController([[0.0, 0.0, 5.0]], [Sphere((5.0, 5.0, 5.0), 1.0)])
    assert single.d is None
    q = np.array([[0.3, 0.1, 5.0]])
    alpha, beta, gamma = single.terms(0.0, q, np.zeros_like(q))
    assert np.array_equal(alpha, np.zeros((1, 3)))


@pytest.mark.parametrize(
    ("slots", "obstacles"),
    [
        ([[0.0, 0.0, 5.0], [2.0, 0.0, 5.0], [0.0, 2.2, 5.0]], []),  # pair in (d, 1.2 d]
        ([[0.0, 0.0, 5.0], [0.0, 0.0, 5.0]], []),  # equal slots
        ([[0.0, 0.0, 5.0], [2.0, 0.0, 5.0]], [Cylinder((9.0, 9.0), 0.5, 0.0, 10.0)]),  # capped
        ([[0.0, 0.0, 5.0], [2.0, 0.0, 5.0]], [Sphere((0.3, 0.0, 5.0), 0.5)]),  # slot inside
        ([[0.0, 0.0, 5.0], [2.0, 0.0, 5.0]], [Cylinder((2.5, 0.0), 0.5)]),  # slot on surface
        ([[0.0, 0.0, math.nan], [2.0, 0.0, 5.0]], []),
        ([[0.0, 0.0], [2.0, 0.0]], []),
    ],
)
def test_invalid_controllers_raise(slots, obstacles):
    with pytest.raises(ValueError):
        OlfatiSaberController(slots, obstacles)


@pytest.mark.parametrize("field", ["c1_alpha", "c1_beta", "c1_gamma", "d_obs"])
@pytest.mark.parametrize("value", [0.0, -1.0, math.inf, math.nan])
def test_invalid_config_raises(field, value):
    with pytest.raises(ValueError):
        OlfatiSaberConfig(**{field: value})


def test_bad_state_raises():
    ctrl = OlfatiSaberController(wedge(3), [])
    good = ctrl.slots_at(0.0)
    with pytest.raises(ValueError):
        ctrl(0.0, good[:2], np.zeros((2, 3)))
    with pytest.raises(ValueError):
        ctrl(0.0, good, np.zeros((3, 2)))
    with pytest.raises(ValueError):
        ctrl(0.0, good, np.full((3, 3), math.inf))


# ---------------------------------------------------------------- 11. runner


def test_b2_is_registered_with_defaults_only():
    assert METHODS == ("apf", "b1", "b2", "b4")
    cfg = make_config("x", "b2")
    assert cfg.params_dict() == dataclasses.asdict(OlfatiSaberConfig())
    assert method_defaults("b2") == {
        "c1_alpha": 2.0,
        "c1_beta": 50.0,
        "c1_gamma": 2.0,
        "d_obs": 0.6,
    }
    assert cfg.hash == B2_DEFAULT_HASH
    assert make_config("y", "b2", overrides={"d_obs": 0.6}).hash == B2_DEFAULT_HASH
    for bad in ({"base": "proposed"}, {"overrides": {"kd": 1.0}}, {"overrides": {"d_obs": 0}}):
        with pytest.raises(ExperimentError):
            make_config("x", "b2", **bad)


def test_existing_hashes_unchanged():
    assert {m: make_config("x", m).hash for m in ("apf", "b1", "b4")} == {
        "apf": "c98c82737ff0f368",
        "b1": "a7ecc73c38abd900",
        "b4": "af81087c3d8b1555",
    }
    core = load_experiment(ROOT / "configs" / "experiments" / "main-core.yaml")
    assert {c.name: c.hash for c in core.configs} == {
        "apf-13-cap": "69716de551560b20",  # T19 (D024)
        "apf-13": "c85adca1ad9f0842",
        "b1-48": "19de63396dc55949",
        "b2-28": "4129e57011f9bfcb",  # T19 (D024)
        "b4-17": "74667b54203b58f9",
    }


class Stop(Exception):
    pass


def test_runner_builds_b2_controller(monkeypatch):
    params = {"c1_alpha": 0.7, "c1_beta": 12.0, "c1_gamma": 3.1, "d_obs": 1.1}
    cfg = make_config("b2-t", "b2", "defaults", params)
    cell = parse_cell({"scenario": "S2", "n": 2, "a_max": 5, "dt": 0.05})

    def fake_simulate(ctrl, p0, v0, sim, stop=None, reset=None):
        raise Stop(ctrl, reset)

    monkeypatch.setattr(runner_mod, "simulate", fake_simulate)
    with pytest.raises(Stop) as info:
        runner_mod.simulate_job(runner_mod.Job("x", cfg, cell, 3))
    ctrl, reset = info.value.args
    assert isinstance(ctrl, OlfatiSaberController)
    assert dataclasses.asdict(ctrl.config) == params
    assert ctrl.path is not None and reset is None


def test_runner_row_for_b2():
    cfg = make_config("b2-0", "b2")
    cell = parse_cell({"scenario": "S2", "n": 2, "a_max": 5, "dt": 0.05})
    row = runner_mod.run_job(runner_mod.Job("x", cfg, cell, 0))
    assert row["error"] == ""
    assert row["method"] == "b2" and row["config_hash"] == B2_DEFAULT_HASH
    assert row["outcome"] in ("success", "collision", "timeout")
    assert 0.0 <= row["arrived_fraction"] <= 1.0 and math.isfinite(row["min_clearance"])
    for key in runner_mod.B4_FIELDS + runner_mod.PASSAGE_FIELDS:
        assert row[key] is None, key
    assert row["params"] == dataclasses.asdict(OlfatiSaberConfig())


# ---------------------------------------------------------------- 12. tuning file


def test_search_b2_file():
    path_b2 = ROOT / "configs" / "tuning" / "search-b2.yaml"
    path_2 = ROOT / "configs" / "tuning" / "search2.yaml"
    raw_b2 = yaml.safe_load(path_b2.read_text(encoding="utf-8"))
    raw_2 = yaml.safe_load(path_2.read_text(encoding="utf-8"))
    assert raw_b2["name"] == "tuning-b2"
    assert list(raw_b2["methods"]) == ["b2"]
    for key in ("sobol_seed", "configs_per_method", "cells", "validation_extra_cells", "stages"):
        assert raw_b2[key] == raw_2[key], key
    assert set(raw_b2) <= set(raw_2)
    search = load_search(path_b2)
    (space,) = search.spaces
    assert (space.method, space.base, space.tied) == ("b2", "defaults", ())
    ranges = {d.name: (d.kind, d.low, d.high) for d in space.dims}
    assert ranges == {
        "c1_alpha": ("log", 0.3, 10.0),
        "c1_beta": ("log", 3.0, 300.0),
        "c1_gamma": ("log", 0.5, 12.0),
        "d_obs": ("log", 0.4, 2.0),
    }
    exp = stage1(search)
    assert exp.name == "tuning-b2-stage1" and exp.seeds == (116, 119)
    assert len(exp.configs) == 64 and len(exp.cells) == 8
    assert len(exp.configs) * len(exp.cells) * len(exp.seed_list) == 2048
    assert all(c.method == "b2" for c in exp.configs)
    assert exp.configs[0].name == "b2-00" and exp.configs[0].hash == B2_DEFAULT_HASH
    assert exp.configs[0].overrides == ()
    for cfg in exp.configs[1:]:
        values = cfg.params_dict()
        for name, (_, low, high) in ranges.items():
            assert low <= values[name] <= high
    assert len({c.hash for c in exp.configs}) == 64
