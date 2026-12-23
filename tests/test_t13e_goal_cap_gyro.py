"""T13e: bounded goal factor h(g) = g^n / (1 + (g/R)^n) and the gyro frame.

Spec: docs/specs/T13e-goal-cap-gyro.md (D013, D014 proposed).
"""

from __future__ import annotations

import dataclasses
import math

import numpy as np
import pytest

from uavapf.control import APFConfig, APFController, StraightPath, TrackingController
from uavapf.control.apf import goal_factor
from uavapf.geometry import Cylinder, ObstacleSet, Sphere

CAPS = [1.0, 3.0, math.inf]
NS = [2, 3]


# --------------------------------------------------------------------------- #
# h(g) itself
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("n", NS)
@pytest.mark.parametrize("cap", CAPS)
def test_goal_factor_properties(n, cap):
    g = np.concatenate([[0.0], np.geomspace(1e-6, 1e3, 400)])
    h, _, _ = goal_factor(g, n, cap)
    assert h[0] == 0.0 and np.all(h[1:] > 0)
    assert np.all(np.diff(h) > 0)  # increasing
    if math.isinf(cap):
        np.testing.assert_allclose(h, g**n, rtol=1e-15)
    else:
        assert np.all(h <= cap**n)


@pytest.mark.parametrize("n", NS)
@pytest.mark.parametrize("cap", CAPS)
def test_goal_factor_derivatives(n, cap):
    g = np.linspace(0.05, 30.0, 300)
    step = 1e-5 * g
    h, a, b = goal_factor(g, n, cap)
    hp = lambda x: goal_factor(x, n, cap)[1] * x  # noqa: E731  h'(g) = a g
    h_fd = (goal_factor(g + step, n, cap)[0] - goal_factor(g - step, n, cap)[0]) / (2 * step)
    np.testing.assert_allclose(a * g, h_fd, rtol=1e-7)
    hpp_fd = (hp(g + step) - hp(g - step)) / (2 * step)
    np.testing.assert_allclose(b * g**2 + a, hpp_fd, rtol=1e-6, atol=1e-9)


# --------------------------------------------------------------------------- #
# Controller: gradient and Hessian against central differences
# --------------------------------------------------------------------------- #
SLOTS = np.array([[6.0, -2.0, 5.0], [6.0, 0.0, 5.0], [6.0, 2.0, 5.0]])
EDGES = [(0, 1), (1, 2)]
OBS = [Sphere((2.0, 0.0, 5.0), 0.8), Cylinder((3.0, 3.0), 0.6)]
GEO = ObstacleSet(OBS)


def near_states(rng, n_states, slots=SLOTS, obstacles=OBS):
    geo = ObstacleSet(obstacles)
    out = []
    while len(out) < n_states:
        p = slots + rng.uniform(-5.0, 5.0, size=slots.shape)
        p[:, 2] = rng.uniform(3.0, 7.0, size=len(slots))
        if geo.clearance(p).min() < 0.1 or geo.clearance(p).min() > 1.8:
            continue
        if len(slots) > 1:
            r = np.linalg.norm(p[:, None] - p[None], axis=-1)[np.triu_indices(len(slots), 1)]
            if r.min() < 0.6:
                continue
        out.append(p)
    return out


@pytest.mark.parametrize("n", NS)
@pytest.mark.parametrize("cap", CAPS)
def test_gradient_matches_central_differences(n, cap):
    apf = APFController(SLOTS, EDGES, OBS, APFConfig(n=n, goal_cap=cap))
    for p in near_states(np.random.default_rng(10 * n + 1), 30):
        grad = -apf.components(p, np.zeros_like(p)).force
        step = 1e-6 * GEO.clearance(p).min()
        fd = np.empty_like(p)
        for i in range(3):
            for a in range(3):
                dp = np.zeros_like(p)
                dp[i, a] = step
                fd[i, a] = (apf.potential(p + dp) - apf.potential(p - dp)) / (2 * step)
        np.testing.assert_allclose(grad, fd, rtol=1e-6, atol=1e-6 * np.abs(grad).max())


def _psd(mat):
    w, u = np.linalg.eigh(mat)
    return (u * np.maximum(w, 0.0)) @ u.T


@pytest.mark.parametrize("obstacle", [Sphere((0.0, 0.0, 5.0), 1.0), Cylinder((0.0, 0.0), 1.0)])
@pytest.mark.parametrize("n", NS)
@pytest.mark.parametrize("cap", CAPS)
def test_projected_hessian_matches_central_differences(obstacle, n, cap):
    """One agent, one obstacle: damping − k_a v = [∇²(φ h)]_+ v (Lemma psd)."""
    slot = np.array([[4.0, 1.0, 5.0]])
    cfg = APFConfig(n=n, goal_cap=cap)
    apf = APFController(slot, [], [obstacle], cfg)
    rng = np.random.default_rng(n * 7 + int(min(cap, 9)))
    checked = 0
    while checked < 25:
        p = slot + rng.uniform(-6.0, 6.0, size=(1, 3))
        clear = float(ObstacleSet([obstacle]).clearance(p).min())
        if not 0.1 < clear < 1.9:
            continue
        checked += 1

        def grad_ur(q):
            return -apf.components(q, np.zeros_like(q)).force[0] - cfg.ka * (q - slot)[0]

        step = 1e-5 * clear
        hess = np.empty((3, 3))
        for a in range(3):
            dp = np.zeros((1, 3))
            dp[0, a] = step
            hess[:, a] = (grad_ur(p + dp) - grad_ur(p - dp)) / (2 * step)
        want = _psd(0.5 * (hess + hess.T))
        got = np.column_stack(
            [apf.components(p, e[None]).damping[0] - cfg.ka * e for e in np.eye(3)]
        )
        np.testing.assert_allclose(got, want, rtol=1e-5, atol=1e-6 * np.abs(want).max())


@pytest.mark.parametrize("n", NS)
@pytest.mark.parametrize("cap", CAPS)
def test_force_zero_at_slot_inside_influence(n, cap):
    slots = np.array([[1.5, -2.0, 5.0], [1.5, 0.0, 5.0], [1.5, 2.0, 5.0]])
    obs = [Sphere((0.0, 0.0, 5.0), 0.8)]  # middle slot at clearance 0.7 m (< rho0)
    apf = APFController(slots, EDGES, obs, APFConfig(n=n, goal_cap=cap))
    assert ObstacleSet(obs).clearance(slots).min() < APFConfig().rho0
    np.testing.assert_allclose(apf.components(slots, np.zeros_like(slots)).force, 0.0, atol=1e-12)


def test_large_cap_converges_to_uncapped():
    exact = APFController(SLOTS, EDGES, OBS)
    big = APFController(SLOTS, EDGES, OBS, APFConfig(goal_cap=1e9))
    rng = np.random.default_rng(3)
    for p in near_states(rng, 30):
        v = rng.normal(size=p.shape)
        a, b = exact.components(p, v), big.components(p, v)
        np.testing.assert_allclose(b.force, a.force, rtol=1e-9, atol=1e-12)
        np.testing.assert_allclose(b.damping, a.damping, rtol=1e-9, atol=1e-12)
        assert b.potential == pytest.approx(a.potential, rel=1e-9)


def test_default_cap_is_inf_and_validated():
    assert math.isinf(APFConfig().goal_cap)
    for bad in (0.0, -1.0, math.nan):
        with pytest.raises(ValueError):
            APFConfig(goal_cap=bad)


# --------------------------------------------------------------------------- #
# Gyro frame
# --------------------------------------------------------------------------- #
GOAL = tuple(SLOTS.mean(axis=0) + np.array([20.0, 0.0, 0.0]))
TSLOTS = SLOTS + np.array([20.0, 0.0, 0.0])
TOBS = [Sphere((14.0, 0.0, 5.0), 0.8), Cylinder((18.0, 3.0), 0.6)]
PATH = StraightPath((0.0, 0.0, 5.0), GOAL, 1.5, 0.5)


def tracking_states(rng, n_states):
    geo = ObstacleSet(TOBS)
    out = []
    while len(out) < n_states:
        t = float(rng.uniform(0.1, 0.9) * PATH.duration)
        p = np.array([14.0, 0.0, 5.0]) + rng.uniform(-3.0, 3.0, size=(3, 3))
        if geo.clearance(p).min() < 0.1 or geo.clearance(p).min() > 1.8:
            continue
        r = np.linalg.norm(p[:, None] - p[None], axis=-1)[np.triu_indices(3, 1)]
        if r.min() < 0.6:
            continue
        out.append((t, p, rng.normal(scale=2.0, size=(3, 3))))
    return out


@pytest.mark.parametrize("frame", ["relative", "absolute"])
def test_static_path_identical(frame):
    still = StraightPath(GOAL, GOAL, 1.0, 1.0)
    trk = TrackingController(TSLOTS, EDGES, TOBS, still, gyro_frame=frame)
    apf = APFController(TSLOTS, EDGES, TOBS)
    for t, p, v in tracking_states(np.random.default_rng(5), 40):
        np.testing.assert_array_equal(trk(t, p, v), apf(t, p, v))


def _gyro_term(frame, t, p, v):
    cfg = APFConfig()
    on = TrackingController(TSLOTS, EDGES, TOBS, PATH, cfg, gyro_frame=frame)
    off = TrackingController(
        TSLOTS, EDGES, TOBS, PATH, dataclasses.replace(cfg, kg=0.0), gyro_frame=frame
    )
    u_on, u_off = on(t, p, v), off(t, p, v)
    # k_g only enters ω, and ω only enters the gyro; round-off scales with |u|.
    size = np.linalg.norm(u_on, axis=1) + np.linalg.norm(u_off, axis=1)
    return u_on - u_off, size


def test_absolute_gyro_does_no_work_on_v():
    relative_work = 0
    for t, p, v in tracking_states(np.random.default_rng(6), 200):
        g_abs, size = _gyro_term("absolute", t, p, v)
        work = np.einsum("ij,ij->i", v, g_abs)
        assert np.all(np.abs(work) <= 1e-13 * np.linalg.norm(v, axis=1) * size + 1e-15)
        g_rel, _ = _gyro_term("relative", t, p, v)
        relative_work += int(np.any(np.abs(np.einsum("ij,ij->i", v, g_rel)) > 1e-6))
    assert relative_work > 0  # ω × e does work on v when ċ ≠ 0


def test_frames_differ_by_omega_cross_cdot():
    rel = TrackingController(TSLOTS, EDGES, TOBS, PATH)
    ab = TrackingController(TSLOTS, EDGES, TOBS, PATH, gyro_frame="absolute")
    assert rel.gyro_frame == "relative"
    for t, p, v in tracking_states(np.random.default_rng(7), 50):
        omega = rel.components(p, v, slots=rel.slots_at(t)).omega
        want = np.cross(omega, np.broadcast_to(PATH.velocity(t), p.shape))
        np.testing.assert_allclose(ab(t, p, v) - rel(t, p, v), want, rtol=1e-9, atol=1e-9)


def test_unknown_gyro_frame_rejected():
    with pytest.raises(ValueError):
        TrackingController(TSLOTS, EDGES, TOBS, PATH, gyro_frame="world")
