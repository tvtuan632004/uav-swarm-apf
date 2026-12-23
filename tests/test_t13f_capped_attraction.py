"""T13f: capped attraction U_a = k_a l² (sqrt(1 + |x|²/l²) − 1), l = F/k_a, and its energy bound.

Spec: docs/specs/T13f-capped-attraction.md (D015 proposed). With obstacle_damping =
gyro_frame = "absolute", no saturation, W = ½‖v‖² + U_a + U_r + U_pair satisfies

    dW/dt ≤ N((K_d + K_r k_a) v̄ + ā)²/(4K_d) + N F ‖ċ‖.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from uavapf.control import APFConfig, APFController, StraightPath, TrackingController
from uavapf.geometry import Cylinder, ObstacleSet, Sphere

CFG = APFConfig()
CAPS = [0.5, 2.0, 10.0]


def single(cap, slot=(0.0, 0.0, 5.0)):
    return APFController(np.array([slot]), [], [], APFConfig(attraction_cap=cap))


def directions(rng, n):
    d = rng.normal(size=(n, 3))
    return d / np.linalg.norm(d, axis=1, keepdims=True)


# --------------------------------------------------------------------------- #
# Properties of the capped attraction
# --------------------------------------------------------------------------- #
def test_default_inf_and_validation():
    assert math.isinf(APFConfig().attraction_cap)
    for bad in (0.0, -1.0, math.nan):
        with pytest.raises(ValueError):
            APFConfig(attraction_cap=bad)


@pytest.mark.parametrize("cap", CAPS)
def test_force_magnitude_below_cap(cap):
    apf = single(cap)
    rng = np.random.default_rng(1)
    for r in np.geomspace(1e-3, 1e6, 60):
        x = r * directions(rng, 1)
        f = apf.components(apf.slots + x, np.zeros((1, 3))).force[0]
        assert np.linalg.norm(f) < cap
        assert np.dot(f, x[0]) < 0  # points to the slot


@pytest.mark.parametrize("cap", CAPS)
def test_unique_minimum_at_slot(cap):
    apf = single(cap)
    assert apf.potential(apf.slots) == 0.0
    np.testing.assert_array_equal(apf.components(apf.slots, np.zeros((1, 3))).force, 0.0)
    rng = np.random.default_rng(2)
    radii = np.geomspace(1e-4, 1e3, 50)
    for d in directions(rng, 20):
        u = [apf.potential(apf.slots + r * d) for r in radii]
        assert u[0] > 0 and np.all(np.diff(u) > 0)  # strictly increasing along every ray


@pytest.mark.parametrize("cap", CAPS)
def test_near_slot_equals_quadratic(cap):
    apf = single(cap)
    ell = cap / CFG.ka
    rng = np.random.default_rng(3)
    for d in directions(rng, 10):
        x = 1e-6 * ell * d
        c = apf.components(apf.slots + x[None], d[None])
        # p = slot + x rounds x by ~1e-16 m: tolerance relative to |x|
        np.testing.assert_allclose(c.force[0], -CFG.ka * x, rtol=0, atol=1e-9 * np.linalg.norm(x))
        np.testing.assert_allclose(c.damping[0], CFG.ka * d, rtol=1e-9)
        assert c.potential == pytest.approx(0.5 * CFG.ka * float(x @ x), rel=1e-9)


@pytest.mark.parametrize("cap", CAPS)
def test_hessian_matches_central_differences_and_bounds(cap):
    """Single agent, no obstacles: damping(v) = ∇²U_a v exactly, 0 < eig ≤ k_a."""
    apf = single(cap)
    rng = np.random.default_rng(4)
    for r in np.geomspace(1e-2, 50.0, 25):
        p = apf.slots + r * directions(rng, 1)

        def grad(q):
            return -apf.components(q, np.zeros((1, 3))).force[0]

        step = 1e-5 * max(r, 1.0)
        fd = np.empty((3, 3))
        for a in range(3):
            dp = np.zeros((1, 3))
            dp[0, a] = step
            fd[:, a] = (grad(p + dp) - grad(p - dp)) / (2 * step)
        got = np.column_stack([apf.components(p, e[None]).damping[0] for e in np.eye(3)])
        np.testing.assert_allclose(got, got.T, rtol=0, atol=1e-15)
        np.testing.assert_allclose(got, 0.5 * (fd + fd.T), rtol=1e-6, atol=1e-9)
        eig = np.linalg.eigvalsh(got)
        assert eig.min() > 0 and eig.max() <= CFG.ka * (1 + 1e-12)


SLOTS = np.array([[6.0, -2.0, 5.0], [6.0, 0.0, 5.0], [6.0, 2.0, 5.0]])
EDGES = [(0, 1), (1, 2)]
OBS = [Sphere((2.0, 0.0, 5.0), 0.8), Cylinder((3.0, 3.0), 0.6)]


def near_states(rng, n, spread=8.0):
    geo = ObstacleSet(OBS)
    out = []
    while len(out) < n:
        p = SLOTS + rng.uniform(-spread, spread, size=SLOTS.shape)
        p[:, 2] = rng.uniform(3.0, 7.0, size=3)
        if geo.clearance(p).min() < 0.1:
            continue
        r = np.linalg.norm(p[:, None] - p[None], axis=-1)[np.triu_indices(3, 1)]
        if r.min() < 0.6:
            continue
        out.append(p)
    return out


@pytest.mark.parametrize("cap", CAPS)
def test_gradient_matches_central_differences(cap):
    apf = APFController(SLOTS, EDGES, OBS, APFConfig(attraction_cap=cap, goal_cap=1.5))
    rng = np.random.default_rng(5)
    for p in near_states(rng, 25):
        target = SLOTS + rng.uniform(-10.0, 10.0, size=SLOTS.shape)  # moving slots
        zero = np.zeros_like(p)
        grad = -apf.components(p, zero, slots=target).force
        step = 1e-6 * min(1.0, float(ObstacleSet(OBS).clearance(p).min()))
        fd = np.empty_like(p)
        for i in range(3):
            for a in range(3):
                dp = np.zeros_like(p)
                dp[i, a] = step
                up = apf.components(p + dp, zero, slots=target).potential
                dn = apf.components(p - dp, zero, slots=target).potential
                fd[i, a] = (up - dn) / (2 * step)
        np.testing.assert_allclose(grad, fd, rtol=1e-6, atol=1e-6 * np.abs(grad).max())


def test_large_cap_converges_to_quadratic():
    exact = APFController(SLOTS, EDGES, OBS)
    big = APFController(SLOTS, EDGES, OBS, APFConfig(attraction_cap=1e12))
    rng = np.random.default_rng(6)
    for p in near_states(rng, 30):
        v = rng.normal(size=p.shape)
        a, b = exact.components(p, v), big.components(p, v)
        np.testing.assert_allclose(b.force, a.force, rtol=1e-9, atol=1e-12)
        np.testing.assert_allclose(b.damping, a.damping, rtol=1e-9, atol=1e-12)
        assert b.potential == pytest.approx(a.potential, rel=1e-9)


# --------------------------------------------------------------------------- #
# Rate bound under tracking (gyro and obstacle damping in the absolute frame)
# --------------------------------------------------------------------------- #
TSLOTS = np.array([[40.0, -3.0, 5.0], [40.0, 0.0, 5.0], [40.0, 3.0, 5.0]])
GOAL = tuple(TSLOTS.mean(axis=0))
PATH = StraightPath((0.0, 0.0, 5.0), GOAL, 1.5, 0.5)
TOBS = [
    Sphere((6.0, 2.0, 5.0), 1.0),
    Cylinder((10.0, -2.5), 0.8),
    Sphere((15.0, -1.0, 4.0), 1.2),
    Cylinder((19.0, 2.0), 0.6),
    Sphere((24.0, 0.5, 6.0), 0.9),
    Cylinder((28.0, -3.0), 1.0),
    Sphere((33.0, 3.0, 5.0), 1.1),
]
TGEO = ObstacleSet(TOBS)
F_CAP = 2.0
K_BAR = CFG.kd + CFG.kr * CFG.ka
A_RATE = 3 * (K_BAR * PATH.v_ref + PATH.a_ref) ** 2 / (4 * CFG.kd)


def tracking(goal_cap):
    cfg = APFConfig(attraction_cap=F_CAP, goal_cap=goal_cap)
    return TrackingController(TSLOTS, EDGES, TOBS, PATH, cfg, gyro_frame="absolute")


def energy(trk, t, p, v):
    pot = trk.base.components(p, np.zeros_like(p), slots=trk.slots_at(t)).potential
    return 0.5 * float(np.sum(v * v)) + pot


def wdot_fd(trk, t, p, v):
    u = trk(t, p, v)
    h = 1e-6 * min(1.0, float(TGEO.clearance(p).min())) / (1.0 + float(np.abs(v).max()))
    w_up = energy(trk, t + h, p + h * v, v + h * u)
    w_dn = energy(trk, t - h, p - h * v, v - h * u)
    force = trk.base.components(p, v, slots=trk.slots_at(t)).force
    scale = float(np.sum(np.abs(v * u)) + np.sum(np.abs(v * force)) + 1.0)
    return (w_up - w_dn) / (2 * h), scale


def rate_bound(t):
    return A_RATE + 3 * F_CAP * float(np.linalg.norm(PATH.velocity(t)))


def velocities(trk, t, p, rng):
    """Exact maximiser of the non-obstacle part, the scalar-bound maximiser, a random one."""
    cd, cdd = PATH.velocity(t), PATH.acceleration(t)
    x = p - trk.slots_at(t)
    ell = F_CAP / CFG.ka
    v_star = np.empty_like(p)
    for i in range(3):
        q = math.sqrt(1.0 + float(x[i] @ x[i]) / ell**2)
        hess = (CFG.ka / q) * (np.eye(3) - np.outer(x[i], x[i]) / (ell * q) ** 2)
        m = CFG.kd * np.eye(3) + CFG.kr * hess
        v_star[i] = 0.5 * (np.linalg.solve(m, cdd) + cd)
    speed = (K_BAR * PATH.v_ref + PATH.a_ref) / (2 * CFG.kd)
    unit = cd / max(float(np.linalg.norm(cd)), 1e-12)
    return [
        v_star,
        np.broadcast_to(speed * unit, p.shape).copy(),
        rng.normal(scale=2.0, size=p.shape),
    ]


def states(rng, n):
    """Clearance 0.05-1.95 m, up to ~20 m behind the moving slots."""
    centres = np.array(
        [ob.center if isinstance(ob, Sphere) else (*ob.center_xy, 5.0) for ob in TOBS]
    )
    delta = TSLOTS - np.asarray(GOAL)
    out = []
    while len(out) < n:
        t = float(rng.uniform(0.05, 0.95) * PATH.duration)
        star = PATH.position(t) + delta
        p = np.empty((3, 3))
        ok = True
        for i in range(3):
            behind = np.flatnonzero(
                (centres[:, 0] < star[i, 0] - 1.0) & (centres[:, 0] > star[i, 0] - 19.0)
            )
            if behind.size == 0:
                ok = False
                break
            ob = TOBS[rng.choice(behind)]
            d = rng.normal(size=3)
            if isinstance(ob, Cylinder):
                d[2] = 0.0
                c = np.array([*ob.center_xy, rng.uniform(3.0, 7.0)])
            else:
                c = np.asarray(ob.center)
            d /= np.linalg.norm(d)
            p[i] = c + (ob.radius + rng.uniform(0.05, 1.95)) * d
        if not ok or TGEO.clearance(p).min() < 0.05:
            continue
        if np.any(np.linalg.norm(p - star, axis=1) > 21.0):
            continue
        r = np.linalg.norm(p[:, None] - p[None], axis=-1)[np.triu_indices(3, 1)]
        if r.min() < CFG.d_min + 0.05:
            continue
        out.append((t, p))
    return out


STATES = states(np.random.default_rng(1515), 3000)


@pytest.mark.parametrize("goal_cap", [math.inf, 1.5])
def test_rate_bound_holds(goal_cap):
    trk = tracking(goal_cap)
    rng = np.random.default_rng(8)
    ratio = 0.0
    for t, p in STATES:
        bound = rate_bound(t)
        for v in velocities(trk, t, p, rng):
            fd, scale = wdot_fd(trk, t, p, v)
            assert fd <= bound + 1e-6 * scale, (t, p, v, fd, bound)
            ratio = max(ratio, fd / bound)
    assert ratio > 0.5  # the bound is not vacuous on these states


def test_static_phase_dissipative_with_cap():
    trk = tracking(1.5)
    rng = np.random.default_rng(9)
    for t, p in STATES[:300]:
        v = rng.normal(scale=2.0, size=p.shape)
        fd, scale = wdot_fd(trk, PATH.duration + t, p, v)
        assert fd <= 1e-6 * scale
