"""T15a: baseline B4, centralised high-order CBF quadratic program (OSQP).

Spec: docs/specs/T15a-b4-hocbf.md (D017 proposed). Barrier rows are checked against
finite-difference derivatives of the true clearance / pair distance along p(t) = p + vt + ½ut².
"""

from __future__ import annotations

import dataclasses
import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import minimize

from uavapf.baselines import HOCBFConfig, HOCBFController
from uavapf.baselines.hocbf import KIND_INPUT, KIND_OBSTACLE, KIND_PAIR, KIND_SLACK
from uavapf.control import StraightPath
from uavapf.geometry import Cylinder, ObstacleSet, Sphere
from uavapf.scenarios import GeneratorParams, make_scenario
from uavapf.sim import SimConfig, simulate

ROOT = Path(__file__).resolve().parents[1]
CFG = HOCBFConfig()
OBS = [
    Sphere((0.0, 0.0, 5.0), 1.0),
    Cylinder((4.0, 1.0), 0.6),
    Sphere((2.0, -3.0, 6.0), 0.8),
    Cylinder((-2.0, 3.0), 0.5),
]
GEO = ObstacleSet(OBS)
SLOTS = np.array([[10.0, 0.0, 5.0], [10.0, 2.0, 5.0], [10.0, -2.0, 5.0]])
BARRIERS = ["hocbf", "braking"]


def random_states(rng, n_states, *, speed, min_clear, min_pair, n=3):
    out = []
    while len(out) < n_states:
        p = rng.uniform([-4.0, -5.0, 3.5], [7.0, 5.0, 7.5], size=(n, 3))
        r = np.linalg.norm(p[:, None] - p[None], axis=-1)[np.triu_indices(n, 1)]
        if GEO.clearance(p).min() > min_clear and r.min() > min_pair:
            out.append((p, rng.normal(scale=speed, size=(n, 3))))
    return out


# --------------------------------------------------------------------------- #
# Configuration and construction
# --------------------------------------------------------------------------- #
def test_defaults_and_validation():
    assert (CFG.ka, CFG.attraction_cap, CFG.k_track) == (1.0, 2.0, 1.6)
    assert (CFG.barrier, CFG.k1, CFG.k2, CFG.gamma, CFG.brake_ratio) == ("hocbf", 1, 2, 1, 0.85)
    assert (CFG.obstacle_margin, CFG.pair_margin, CFG.n_obstacles) == (0.1, 0.1, 8)
    assert (CFG.slack_weight, CFG.eps, CFG.max_iter, CFG.deadlock_gain) == (1e4, 1e-5, 4000, 0)
    bad = [
        {"k1": 0.0},
        {"gamma": -1.0},
        {"slack_weight": math.nan},
        {"barrier": "qp"},
        {"n_obstacles": 0},
        {"max_iter": 1.5},
        {"input_ratio": 1.2},
        {"deadlock_gain": -0.1},
        {"obstacle_margin": math.inf},
    ]
    for kwargs in bad:
        with pytest.raises(ValueError):
            HOCBFConfig(**kwargs)
    with pytest.raises(ValueError, match="braking"):
        HOCBFController(SLOTS, OBS, HOCBFConfig(barrier="braking"))  # needs a_max
    with pytest.raises(ValueError, match="capped"):
        HOCBFController(SLOTS, [Cylinder((0.0, 0.0), 1.0, z_min=0.0, z_max=8.0)])
    with pytest.raises(ValueError, match="outside"):
        HOCBFController([[0.0, 0.0, 5.0]], OBS)
    with pytest.raises(ValueError, match="a_max"):
        HOCBFController(SLOTS, OBS, a_max=0.0)


def test_row_structure_and_nearest_obstacles():
    spheres = [Sphere((3.0 * k, 6.0, 5.0), 0.5) for k in range(10)]
    ctrl = HOCBFController(SLOTS, spheres, a_max=5.0)
    rng = np.random.default_rng(0)
    p = SLOTS + rng.normal(scale=0.5, size=SLOTS.shape)
    qp = ctrl.build_qp(0.0, p, np.zeros_like(p))
    n = len(SLOTS)
    counts = [int(np.sum(qp.kind == k)) for k in (KIND_OBSTACLE, KIND_PAIR, KIND_INPUT, KIND_SLACK)]
    assert counts == [8 * n, n * (n - 1) // 2, 9 * n, n]
    rho = ObstacleSet(spheres).clearance(p)
    for i in range(n):
        got = qp.other[(qp.kind == KIND_OBSTACLE) & (qp.agent == i)]
        assert set(got) == set(np.argsort(rho[i])[:8])
    # one sparsity pattern: a different state keeps indices and indptr
    qp2 = ctrl.build_qp(3.0, p + 1.0, rng.normal(size=p.shape))
    np.testing.assert_array_equal(qp.A.indices, qp2.A.indices)
    np.testing.assert_array_equal(qp.A.indptr, qp2.A.indptr)


# --------------------------------------------------------------------------- #
# Nominal input and the inactive case
# --------------------------------------------------------------------------- #
def test_nominal_input_and_left_perturbation():
    path = StraightPath((0.0, 0.0, 5.0), (30.0, 0.0, 5.0), 1.5, 0.5)
    slots = np.array([[30.0, 0.0, 5.0], [28.0, 3.0, 5.0]])
    plain = HOCBFController(slots, [], path=path, a_max=5.0)
    kp = HOCBFController(slots, [], HOCBFConfig(deadlock_gain=1.0), path=path, a_max=5.0)
    rng = np.random.default_rng(1)
    ell = CFG.attraction_cap / CFG.ka
    for _ in range(20):
        t = float(rng.uniform(0.0, path.duration))
        p = plain.slots_at(t) + rng.normal(scale=3.0, size=slots.shape)
        v = rng.normal(scale=0.5, size=slots.shape)
        x = p - plain.slots_at(t)
        grad = CFG.ka * x / np.sqrt(1.0 + np.sum(x * x, axis=1, keepdims=True) / ell**2)
        want = path.acceleration(t) - grad - CFG.k_track * (v - path.velocity(t))
        u0 = plain.nominal(t, p, v)
        np.testing.assert_allclose(u0, want, rtol=1e-12, atol=1e-12)
        w = np.exp(-((np.linalg.norm(v, axis=1) / CFG.deadlock_speed) ** 2))
        rot = np.c_[-u0[:, 1], u0[:, 0], np.zeros(2)]
        np.testing.assert_allclose(kp.nominal(t, p, v), u0 + w[:, None] * rot, atol=1e-12)
        assert np.all(np.cross(u0, rot)[:, 2] >= 0)  # to the left of u_nom


def test_far_from_everything_returns_nominal():
    path = StraightPath((0.0, 0.0, 5.0), (40.0, 0.0, 5.0), 1.5, 0.5)
    slots = np.array([[40.0, 0.0, 5.0], [36.0, 4.0, 5.0], [36.0, -4.0, 5.0]])
    far = [Sphere((20.0, 30.0, 5.0), 1.0), Cylinder((-20.0, -30.0), 1.0)]
    for kp in (0.0, 1.0):
        ctrl = HOCBFController(slots, far, HOCBFConfig(deadlock_gain=kp), path=path, a_max=5.0)
        rng = np.random.default_rng(2)
        for _ in range(30):
            t = float(rng.uniform(0.0, path.duration))
            p = ctrl.slots_at(t) + rng.normal(scale=0.3, size=slots.shape)
            v = path.velocity(t) + rng.normal(scale=0.2, size=slots.shape)
            np.testing.assert_allclose(ctrl(t, p, v), ctrl.nominal(t, p, v), atol=1e-4)
        assert ctrl.failures == 0 and ctrl.max_slack < 1e-6


# --------------------------------------------------------------------------- #
# Barrier rows against finite differences
# --------------------------------------------------------------------------- #
def barrier_value(kind, i, other, p, v, u, tau):
    """b(tau) along p(tau) = p + v tau + u tau² / 2 (true clearance / distance)."""
    q = p + v * tau + 0.5 * u * tau**2
    if kind == KIND_OBSTACLE:
        return float(GEO.clearance(q[i : i + 1])[0, other]) - CFG.obstacle_margin
    return float(np.linalg.norm(q[i] - q[other])) - CFG.d_min - CFG.pair_margin


@pytest.mark.parametrize("barrier", BARRIERS)
def test_rows_match_finite_difference_derivatives(barrier):
    a_max = 5.0
    ctrl = HOCBFController(SLOTS, OBS, HOCBFConfig(barrier=barrier), a_max=a_max)
    rng = np.random.default_rng(3)
    h = 1e-4
    checked = {KIND_OBSTACLE: set(), KIND_PAIR: 0}
    for p, v in random_states(rng, 40, speed=1.5, min_clear=0.2, min_pair=0.7):
        u = rng.normal(scale=3.0, size=p.shape)
        qp = ctrl.build_qp(0.0, p, v)
        dense = qp.A.toarray()[:, : u.size]
        for row in np.flatnonzero(np.isin(qp.kind, (KIND_OBSTACLE, KIND_PAIR))):
            kind, i, other = qp.kind[row], qp.agent[row], qp.other[row]
            b0, bp, bm = (barrier_value(kind, i, other, p, v, u, s) for s in (0.0, h, -h))
            bdot, bddot = (bp - bm) / (2 * h), (bp - 2 * b0 + bm) / h**2
            if barrier == "hocbf":
                want = bddot + (CFG.k1 + CFG.k2) * bdot + CFG.k1 * CFG.k2 * b0
            else:
                a = CFG.brake_ratio * a_max * (1.0 if kind == KIND_OBSTACLE else 2.0)
                root = math.sqrt(2.0 * a * b0)  # h = sqrt(2ab) + bdot, hdot by the chain rule
                want = a * bdot / root + bddot + CFG.gamma * (root + bdot) ** 3
            got = float(dense[row] @ u.ravel()) - qp.lower[row]  # slack = 0
            assert got == pytest.approx(want, rel=1e-5, abs=1e-5), (kind, i, other)
            if kind == KIND_OBSTACLE:
                checked[KIND_OBSTACLE].add(type(OBS[other]))
            else:
                checked[KIND_PAIR] += 1
            # the slack enters with coefficient 1 (pairs: s_i + s_j)
            slack_cols = qp.A.toarray()[row, u.size :]
            want_cols = np.zeros(len(SLOTS))
            want_cols[i] = 1.0
            if kind == KIND_PAIR:
                want_cols[other] = 1.0
            np.testing.assert_array_equal(slack_cols, want_cols)
    assert checked[KIND_OBSTACLE] == {Sphere, Cylinder} and checked[KIND_PAIR] > 0


# --------------------------------------------------------------------------- #
# Optimality: KKT residuals and an independent solver
# --------------------------------------------------------------------------- #
def kkt_residuals(qp, x, y):
    ax = qp.A @ x
    stationarity = np.abs(qp.P @ x + qp.q + qp.A.T @ y).max()
    stationarity /= max(1.0, np.abs(qp.q).max(), np.abs(qp.A.T @ y).max())
    primal = np.maximum(np.maximum(qp.lower - ax, ax - qp.upper), 0.0).max()
    gap_lo = np.where(np.isfinite(qp.lower), ax - qp.lower, 1e9)
    gap_hi = np.where(np.isfinite(qp.upper), qp.upper - ax, 1e9)
    comp = max(np.abs(np.minimum(y, 0) * gap_lo).max(), np.abs(np.maximum(y, 0) * gap_hi).max())
    return stationarity, primal, comp / max(1.0, np.abs(y).max())


@pytest.mark.parametrize("barrier", BARRIERS)
def test_kkt_residuals_and_independent_solver(barrier):
    ctrl = HOCBFController(SLOTS, OBS, HOCBFConfig(barrier=barrier), a_max=5.0)
    rng = np.random.default_rng(4)
    active = agree = solved = 0
    for p, v in random_states(rng, 200, speed=0.7, min_clear=0.3, min_pair=0.8):
        qp = ctrl.build_qp(0.0, p, v)
        x, y, status = ctrl.solve(qp)
        if status != 1:  # max_iter: states with an active slack converge slowly (handoff T15a)
            continue
        solved += 1
        stationarity, primal, comp = kkt_residuals(qp, x, y)
        assert stationarity < 1e-4 and primal < 1e-4 and comp < 1e-3
        bar = np.isin(qp.kind, (KIND_OBSTACLE, KIND_PAIR))
        active += bool(np.any(np.abs((qp.A @ x)[bar] - qp.lower[bar]) < 1e-4))
        P, A = qp.P.toarray(), qp.A.toarray()
        lo, hi = np.isfinite(qp.lower), np.isfinite(qp.upper)
        cons = [
            {"type": "ineq", "fun": lambda z, A=A, m=lo, b=qp.lower: A[m] @ z - b[m]},
            {"type": "ineq", "fun": lambda z, A=A, m=hi, b=qp.upper: b[m] - A[m] @ z},
        ]
        ref = minimize(
            lambda z, P=P, q=qp.q: 0.5 * z @ P @ z + q @ z,
            np.zeros_like(x),
            jac=lambda z, P=P, q=qp.q: P @ z + q,
            constraints=cons,
            method="SLSQP",
            options={"ftol": 1e-12, "maxiter": 1000},
        )
        if ref.success:
            agree += 1
            np.testing.assert_allclose(x[: p.size], ref.x[: p.size], atol=1e-3)
    assert solved >= 195  # 199 of 200 with this seed
    assert active >= 5 and agree >= 150  # constraints do bind; SLSQP converged on most states


# --------------------------------------------------------------------------- #
# Input limit, fallback, closed loop
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("a_max", [2.0, 5.0])
def test_input_inside_ball(a_max):
    rng = np.random.default_rng(5)
    peak = 0.0
    for barrier in BARRIERS:
        ctrl = HOCBFController(SLOTS, OBS, HOCBFConfig(barrier=barrier), a_max=a_max)
        for p, v in random_states(rng, 150, speed=2.0, min_clear=0.15, min_pair=0.65):
            u = ctrl(0.0, p, v)
            norms = np.linalg.norm(u, axis=1)
            assert norms.max() <= a_max * (1.0 + 1e-12)
            assert np.abs(u[:, 2]).max() <= CFG.vertical_ratio * a_max * (1 + 1e-4) or (
                ctrl.failures > 0
            )
            peak = max(peak, norms.max())
    assert peak > 0.9 * a_max  # the limit is reached, so the test is not vacuous


def test_failed_solve_brakes_and_counts():
    ctrl = HOCBFController(SLOTS, OBS, HOCBFConfig(max_iter=1), a_max=3.0)
    rng = np.random.default_rng(6)
    p, v = random_states(rng, 1, speed=1.5, min_clear=0.3, min_pair=0.8)[0]
    v[2] = 0.0
    u = ctrl(0.0, p, v)
    assert ctrl.calls == 1 and ctrl.failures == 1
    want = -3.0 * v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-300)
    np.testing.assert_allclose(u, want, atol=1e-12)
    np.testing.assert_array_equal(u[2], 0.0)


@pytest.mark.parametrize("barrier", BARRIERS)
@pytest.mark.parametrize("a_max", [2.0, 5.0])
def test_head_on_sphere_and_pair_do_not_collide(a_max, barrier):
    cfg = HOCBFConfig(barrier=barrier)
    sim = SimConfig(dt=0.01, t_final=15.0, a_max=a_max)
    ball = [Sphere((10.0, 0.0, 5.0), 1.5)]
    path = StraightPath((0.0, 0.0, 5.0), (20.0, 0.0, 5.0), 1.5, 0.5)
    ctrl = HOCBFController([[20.0, 0.0, 5.0]], ball, cfg, path, a_max=a_max)
    traj = simulate(ctrl, np.array([[0.0, 0.0, 5.0]]), np.zeros((1, 3)), sim)
    assert ObstacleSet(ball).clearance(traj.p.reshape(-1, 3)).min() > 0.0
    assert traj.p[-1, 0, 0] > 7.0  # it did approach the sphere
    assert ctrl.failures == 0
    pair = HOCBFController([[10.0, 0.0, 5.0], [0.0, 0.0, 5.0]], [], cfg, a_max=a_max)
    start = np.array([[0.0, 0.0, 5.0], [10.0, 0.0, 5.0]])
    traj = simulate(pair, start, np.zeros((2, 3)), sim)
    r = np.linalg.norm(traj.p[:, 0] - traj.p[:, 1], axis=1)
    assert r.min() > CFG.d_min and r.min() < 1.5  # close approach, no collision
    assert pair.failures == 0


@pytest.mark.parametrize("kp", [0.0, 1.0])
def test_two_fresh_runs_are_identical(kp):
    prm = dataclasses.replace(GeneratorParams(), a_max=5.0)
    scn = make_scenario("S1", 5, 16, params=prm)
    sim = dataclasses.replace(scn.sim, t_final=8.0)
    runs = []
    for _ in range(2):
        cfg = HOCBFConfig(d_min=scn.controller.d_min, deadlock_gain=kp)
        ctrl = HOCBFController(scn.slots, scn.obstacles, cfg, scn.reference, a_max=5.0)
        runs.append((simulate(ctrl, scn.p0, scn.v0, sim), ctrl))
    (a, ca), (b, cb) = runs
    np.testing.assert_array_equal(a.p, b.p)
    np.testing.assert_array_equal(a.v, b.v)
    assert (ca.calls, ca.failures, ca.max_slack) == (cb.calls, cb.failures, cb.max_slack)


# --------------------------------------------------------------------------- #
# Pilot integration
# --------------------------------------------------------------------------- #
def load_pilot():
    spec = importlib.util.spec_from_file_location("pilot_t15a", ROOT / "scripts" / "pilot.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_pilot_b4_columns():
    pilot = load_pilot()
    args = pilot.build_parser().parse_args(["--methods", "b4", "--deadlock-gain", "1"])
    assert args.methods == ["b4"] and args.deadlock_gain == 1.0 and args.barrier == "hocbf"
    job = ("S3", "line", "b4", 1, 0, 5.0, False, "absolute", math.inf, "relative", math.inf)
    row = pilot.one_run((*job, 0.05, "", False, 1.0, "hocbf"))  # dt = 0.05 s keeps it short
    assert row["method"] == "b4" and row["deadlock_gain"] == 1.0 and row["barrier"] == "hocbf"
    assert row["solver_failures"] >= 0 and row["solver_inaccurate"] >= 0
    assert row["max_slack"] >= 0.0 and row["call_ms_swarm"] > 0.0
    assert row["outcome"] in ("success", "collision", "timeout")
