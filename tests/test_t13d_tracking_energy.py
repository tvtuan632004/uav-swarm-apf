"""T13d: energy identity and bound for the tracking law (proposed proposition, D012).

Spec: docs/specs/T13d-tracking-safety.md. With x = p − p*(t), e = v − ċ and
W = ½‖v‖² + ½k_a‖x‖² + U_r + U_pair, the closed loop of the new law satisfies

    dW/dt = Σ v·c̈ − (K_d + K_r k_a) Σ v·e − K_r vᵀ[Q]_+v − K_r vᵀD_pair v
            − Σ v·(ω × ċ) − k_a Σ x·ċ,

so dW/dt ≤ B (the same expression without the two damping terms). The relative law of
main.tex Remark "Moving formation" adds +K_r ċᵀ[Q]_+v and can exceed B.
"""

from __future__ import annotations

import numpy as np
import pytest

from uavapf.control import APFConfig, APFController, StraightPath, TrackingController
from uavapf.geometry import Cylinder, ObstacleSet, Sphere

CFG = APFConfig()
SLOTS = np.array([[20.0, -2.0, 5.0], [20.0, 0.0, 5.0], [20.0, 2.0, 5.0]])
EDGES = [(0, 1), (1, 2)]
GOAL = tuple(SLOTS.mean(axis=0))
PATH = StraightPath(start=(0.0, 0.0, 5.0), goal=GOAL, v_ref=1.5, a_ref=0.5)
OBS = [Sphere((8.0, 0.0, 5.0), 1.0), Cylinder((12.0, 3.0), 0.8)]
GEO = ObstacleSet(OBS)
FREE = APFController(SLOTS, EDGES, [])
CTRL = {
    mode: TrackingController(SLOTS, EDGES, OBS, PATH, obstacle_damping=mode)
    for mode in ("absolute", "relative")
}
K_EFF = CFG.kd + CFG.kr * CFG.ka


def energy(trk, t, p, v):
    """W in m²/s²: ½‖v‖² + U(p; p*(t)), U with attraction to the moving slots."""
    pot = trk.base.components(p, np.zeros_like(p), slots=trk.slots_at(t)).potential
    return 0.5 * float(np.sum(v * v)) + pot


def wdot_fd(trk, t, p, v):
    """Central difference of W along the closed-loop vector field (t, v, u)."""
    u = trk(t, p, v)
    clear = float(GEO.clearance(p).min())
    h = 1e-6 * min(1.0, clear) / (1.0 + float(np.abs(v).max()))
    w_plus = energy(trk, t + h, p + h * v, v + h * u)
    w_minus = energy(trk, t - h, p - h * v, v - h * u)
    return (w_plus - w_minus) / (2 * h), u


def identity_terms(trk, t, p, v):
    """The six terms of the identity (new law), each summed over agents, in m²/s³."""
    cd, cdd = PATH.velocity(t), PATH.acceleration(t)
    e = v - cd
    x = p - trk.slots_at(t)
    q_v = trk.base.components(p, v).damping - FREE.components(p, v).damping  # [Q]_+ v
    dpair_v = FREE.components(p, v).damping - CFG.ka * v
    omega = trk.base.components(p, e, slots=trk.slots_at(t)).omega
    return {
        "feedforward": float(np.sum(v @ cdd)),
        "kd": -K_EFF * float(np.sum(v * e)),
        "obstacle_damping": -CFG.kr * float(np.sum(v * q_v)),
        "pair_damping": -CFG.kr * float(np.sum(v * dpair_v)),
        "gyro": -float(np.sum(v * np.cross(omega, cd))),
        "attraction": -CFG.ka * float(np.sum(x @ cd)),
    }


def bound(terms):
    """B: the identity without the two (non-positive) damping terms."""
    return sum(val for k, val in terms.items() if k not in ("obstacle_damping", "pair_damping"))


def fd_scale(trk, t, p, v, u):
    """Size of the cancelling pieces of ∇W·f, for a relative FD tolerance."""
    force = trk.base.components(p, v, slots=trk.slots_at(t)).force
    x = p - trk.slots_at(t)
    return float(
        np.sum(np.abs(v * u)) + np.sum(np.abs(v * force)) + CFG.ka * np.sum(np.abs(x * v)) + 1.0
    )


def random_states(rng, n):
    """Three agents, obstacle clearance in [0.05, 1.6] m, active pairs kept off contact."""
    out = []
    while len(out) < n:
        p = np.empty((3, 3))
        for i in range(3):
            ob = OBS[rng.integers(len(OBS))]
            d = rng.normal(size=3)
            if isinstance(ob, Cylinder):
                d[2] = 0.0
                center = np.array([*ob.center_xy, rng.uniform(2.0, 8.0)])
            else:
                center = np.asarray(ob.center)
            d /= np.linalg.norm(d)
            p[i] = center + (ob.radius + rng.uniform(0.05, 1.6)) * d
        if GEO.clearance(p).min() < 0.05:
            continue
        r = np.linalg.norm(p[[0, 1, 0]] - p[[1, 2, 2]], axis=1)
        if r.min() < CFG.d_min + 0.05:
            continue
        v = rng.normal(scale=2.0, size=(3, 3))
        out.append((float(rng.uniform(0.0, PATH.duration)), p, v))
    return out


STATES = random_states(np.random.default_rng(2026), 3000)


def test_identity_matches_closed_loop():
    trk = CTRL["absolute"]
    worst = 0.0
    for t, p, v in STATES:
        fd, u = wdot_fd(trk, t, p, v)
        rhs = sum(identity_terms(trk, t, p, v).values())
        err = abs(fd - rhs) / fd_scale(trk, t, p, v, u)
        worst = max(worst, err)
    assert worst < 1e-6, worst


def test_new_law_never_exceeds_bound():
    trk = CTRL["absolute"]
    for t, p, v in STATES:
        fd, u = wdot_fd(trk, t, p, v)
        tol = 1e-6 * fd_scale(trk, t, p, v, u)
        assert fd <= bound(identity_terms(trk, t, p, v)) + tol, (t, p, v)


def test_relative_law_exceeds_bound_somewhere():
    trk = CTRL["relative"]
    exceed = 0
    for t, p, v in STATES:
        fd, u = wdot_fd(trk, t, p, v)
        tol = 1e-6 * fd_scale(trk, t, p, v, u)
        # B does not depend on the damping law (same feed-forward, Kd, gyro, attraction).
        exceed += fd > bound(identity_terms(trk, t, p, v)) + tol
    assert exceed > 0


@pytest.mark.parametrize("clearance", [0.05, 1.6])
def test_identity_at_boundary_clearances(clearance):
    trk = CTRL["absolute"]
    sphere = OBS[0]
    p = SLOTS.copy()
    p[1] = np.asarray(sphere.center) + np.array([-(sphere.radius + clearance), 0.0, 0.0])
    p[0] = p[1] + np.array([0.0, -3.0, 0.0])
    p[2] = p[1] + np.array([0.0, 3.0, 0.0])
    rng = np.random.default_rng(int(clearance * 100))
    for _ in range(20):
        v = rng.normal(scale=2.0, size=(3, 3))
        t = float(rng.uniform(0.0, PATH.duration))
        fd, u = wdot_fd(trk, t, p, v)
        terms = identity_terms(trk, t, p, v)
        assert abs(fd - sum(terms.values())) <= 1e-6 * fd_scale(trk, t, p, v, u)
        assert fd <= bound(terms) + 1e-6 * fd_scale(trk, t, p, v, u)


@pytest.mark.parametrize("mode", ["absolute", "relative"])
def test_static_phase_is_dissipative(mode):
    """t ≥ T: ċ = c̈ = 0, both laws are the static law and dW/dt = −K_d‖v‖² − K_r vᵀDv ≤ 0."""
    trk = CTRL[mode]
    for t, p, v in STATES[:300]:
        t_after = PATH.duration + t
        fd, u = wdot_fd(trk, t_after, p, v)
        terms = identity_terms(trk, t_after, p, v)
        assert terms["gyro"] == 0.0 and terms["attraction"] == 0.0
        assert terms["feedforward"] == 0.0
        assert fd <= 1e-6 * fd_scale(trk, t_after, p, v, u)
