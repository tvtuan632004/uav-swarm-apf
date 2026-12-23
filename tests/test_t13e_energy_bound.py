"""T13e: energy bound with the gyro in the absolute frame (proposed refinement, D014).

Spec: docs/specs/T13e-goal-cap-gyro.md. With gyro_frame="absolute" and the T13c obstacle
damping, x = p − p*(t), K = K_d + K_r k_a and W = ½‖v‖² + ½k_a‖x‖² + U_r + U_pair,

    dW/dt ≤ Σ_i ‖K ċ + c̈‖²/(4K) − k_a Σ_i x_i·ċ   for every velocity.

The maximising velocity is v_i = (K ċ + c̈)/(2K). With gyro_frame="relative" the gyro adds
−Σ v_i·(ω_i × ċ), maximised by v_i = (K ċ + c̈ − ω_i × ċ)/(2K); random velocities do not
separate the two laws, so the worst-case velocities are used.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from uavapf.control import APFConfig, StraightPath, TrackingController
from uavapf.geometry import Cylinder, ObstacleSet, Sphere

SLOTS = np.array([[40.0, -3.0, 5.0], [40.0, 0.0, 5.0], [40.0, 3.0, 5.0]])
EDGES = [(0, 1), (1, 2)]
GOAL = tuple(SLOTS.mean(axis=0))
PATH = StraightPath((0.0, 0.0, 5.0), GOAL, 1.5, 0.5)
OBS = [
    Sphere((6.0, 2.0, 5.0), 1.0),
    Cylinder((10.0, -2.5), 0.8),
    Sphere((15.0, -1.0, 4.0), 1.2),
    Cylinder((19.0, 2.0), 0.6),
    Sphere((24.0, 0.5, 6.0), 0.9),
    Cylinder((28.0, -3.0), 1.0),
    Sphere((33.0, 3.0, 5.0), 1.1),
]
GEO = ObstacleSet(OBS)


def make(cap, frame):
    return TrackingController(SLOTS, EDGES, OBS, PATH, APFConfig(goal_cap=cap), gyro_frame=frame)


CFG = APFConfig()
K = CFG.kd + CFG.kr * CFG.ka


def energy(trk, t, p, v):
    pot = trk.base.components(p, np.zeros_like(p), slots=trk.slots_at(t)).potential
    return 0.5 * float(np.sum(v * v)) + pot


def wdot_fd(trk, t, p, v):
    """Central difference of W along the closed-loop field (t, v, u) and a scale for tol."""
    u = trk(t, p, v)
    h = 1e-6 * min(1.0, float(GEO.clearance(p).min())) / (1.0 + float(np.abs(v).max()))
    fd = (energy(trk, t + h, p + h * v, v + h * u) - energy(trk, t - h, p - h * v, v - h * u)) / (
        2 * h
    )
    force = trk.base.components(p, v, slots=trk.slots_at(t)).force
    x = p - trk.slots_at(t)
    scale = float(
        np.sum(np.abs(v * u)) + np.sum(np.abs(v * force)) + CFG.ka * np.sum(np.abs(x * v)) + 1.0
    )
    return fd, scale


def bound(trk, t, p):
    cd, cdd = PATH.velocity(t), PATH.acceleration(t)
    x = p - trk.slots_at(t)
    n = len(p)
    return n * float(np.sum((K * cd + cdd) ** 2)) / (4 * K) - CFG.ka * float(np.sum(x @ cd))


def worst_velocity(trk, t, p, frame):
    cd, cdd = PATH.velocity(t), PATH.acceleration(t)
    w = np.broadcast_to(K * cd + cdd, p.shape).copy()
    if frame == "relative":
        omega = trk.base.components(p, np.zeros_like(p), slots=trk.slots_at(t)).omega
        w -= np.cross(omega, np.broadcast_to(cd, p.shape))
    return w / (2 * K)


def random_states(rng, n):
    """Agents 1.0-1.95 m from obstacles and up to ~20 m behind their moving slots."""
    centres = np.array(
        [[*(ob.center if isinstance(ob, Sphere) else (*ob.center_xy, 5.0))] for ob in OBS]
    )
    out = []
    delta = SLOTS - np.asarray(GOAL)
    while len(out) < n:
        t = float(rng.uniform(0.15, 0.85) * PATH.duration)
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
            ob = OBS[rng.choice(behind)]
            d = rng.normal(size=3)
            if isinstance(ob, Cylinder):
                d[2] = 0.0
                c = np.array([*ob.center_xy, rng.uniform(3.0, 7.0)])
            else:
                c = np.asarray(ob.center)
            d /= np.linalg.norm(d)
            p[i] = c + (ob.radius + rng.uniform(1.0, 1.95)) * d
        if not ok:
            continue
        clear = GEO.clearance(p).min(axis=1)
        if clear.min() < 1.0 or clear.max() > 1.95:
            continue
        x = p - star
        if np.any(np.linalg.norm(x, axis=1) > 21.0):
            continue
        r = np.linalg.norm(p[:, None] - p[None], axis=-1)[np.triu_indices(3, 1)]
        if r.min() < CFG.d_min + 0.05:
            continue
        out.append((t, p))
    return out


STATES = random_states(np.random.default_rng(1313), 3000)


@pytest.mark.parametrize("cap", [math.inf, 3.0])
def test_absolute_never_exceeds_bound(cap):
    trk = make(cap, "absolute")
    rng = np.random.default_rng(7)
    for t, p in STATES:
        b = bound(trk, t, p)
        for v in (
            worst_velocity(trk, t, p, "absolute"),
            worst_velocity(trk, t, p, "relative"),
            rng.normal(scale=2.0, size=p.shape),
        ):
            fd, scale = wdot_fd(trk, t, p, v)
            assert fd <= b + 1e-6 * scale, (t, p, v, fd, b)


@pytest.mark.parametrize("cap", [math.inf, 3.0])
def test_relative_exceeds_bound_at_worst_velocity(cap):
    trk = make(cap, "relative")
    exceed = 0
    for t, p in STATES:
        v = worst_velocity(trk, t, p, "relative")
        fd, scale = wdot_fd(trk, t, p, v)
        exceed += fd > bound(trk, t, p) + 1e-6 * scale
    assert exceed > 0
