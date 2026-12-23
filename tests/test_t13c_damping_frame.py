"""T13c: obstacle damping uses the absolute velocity under tracking.

Spec: docs/specs/T13c-damping-frame.md (intentional difference from main.tex Remark
"Moving formation", D012 proposed).
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import numpy as np
import pytest

from uavapf.control import APFConfig, APFController, StraightPath, TrackingController
from uavapf.geometry import Cylinder, ObstacleSet, Sphere
from uavapf.metrics import RunMetrics, run_outcome

CFG = APFConfig()

# --------------------------------------------------------------------------- #
# 1-2. One agent at rest in front of a sphere while its slot moves on
# --------------------------------------------------------------------------- #
SPHERE = Sphere((0.0, 0.0, 5.0), 1.0)
SLOT1 = np.array([[20.0, 0.0, 5.0]])
PATH1 = StraightPath(start=(-10.0, 0.0, 5.0), goal=(20.0, 0.0, 5.0), v_ref=1.5, a_ref=0.5)
T_MID = PATH1.duration / 2
OUT = np.array([-1.0, 0.0, 0.0])  # outward normal at the agent


def obstacle_contribution(clearance: float, mode: str) -> np.ndarray:
    p = np.array([[-(SPHERE.radius + clearance), 0.0, 5.0]])
    v = np.zeros((1, 3))
    with_obs = TrackingController(SLOT1, [], [SPHERE], PATH1, obstacle_damping=mode)
    without = TrackingController(SLOT1, [], [], PATH1, obstacle_damping=mode)
    return (with_obs(T_MID, p, v) - without(T_MID, p, v))[0]


def test_setup_matches_spec():
    np.testing.assert_allclose(PATH1.velocity(T_MID), [1.5, 0.0, 0.0], atol=1e-12)
    np.testing.assert_allclose(PATH1.acceleration(T_MID), 0.0, atol=1e-12)


@pytest.mark.parametrize("clearance", [0.8, 0.7, 0.6, 0.5, 0.3])
def test_agent_at_rest_is_pushed_away(clearance):
    assert obstacle_contribution(clearance, "absolute") @ OUT > 0


@pytest.mark.parametrize("clearance", [0.7, 0.6, 0.5, 0.3])
def test_relative_ablation_reproduces_old_failure(clearance):
    assert obstacle_contribution(clearance, "relative") @ OUT < 0


@pytest.mark.parametrize("mode", ["absolute", "relative"])
@pytest.mark.parametrize("clearance", [CFG.rho0, CFG.rho0 + 0.5])
def test_no_contribution_outside_influence(mode, clearance):
    np.testing.assert_array_equal(obstacle_contribution(clearance, mode), np.zeros(3))


@pytest.mark.parametrize("clearance", [0.8, 0.5, 0.3])
def test_default_is_absolute(clearance):
    trk = TrackingController(SLOT1, [], [SPHERE], PATH1)
    without = TrackingController(SLOT1, [], [], PATH1)
    assert trk.obstacle_damping == "absolute"
    p = np.array([[-(SPHERE.radius + clearance), 0.0, 5.0]])
    v = np.zeros((1, 3))
    got = (trk(T_MID, p, v) - without(T_MID, p, v))[0]
    np.testing.assert_array_equal(got, obstacle_contribution(clearance, "absolute"))


def test_unknown_mode_rejected():
    with pytest.raises(ValueError):
        TrackingController(SLOT1, [], [SPHERE], PATH1, obstacle_damping="moving")


# --------------------------------------------------------------------------- #
# Shared random states (3 agents, sphere + cylinder, moving path)
# --------------------------------------------------------------------------- #
SLOTS = np.array([[20.0, -2.0, 5.0], [20.0, 0.0, 5.0], [20.0, 2.0, 5.0]])
EDGES = [(0, 1), (1, 2)]
GOAL = tuple(SLOTS.mean(axis=0))
PATH = StraightPath(start=(0.0, 0.0, 5.0), goal=GOAL, v_ref=1.5, a_ref=0.5)
OBS = [Sphere((8.0, 0.0, 5.0), 1.0), Cylinder((12.0, 3.0), 0.8)]


def near_obstacle_states(rng, n):
    """Positions within the influence region of a random obstacle, random v and t."""
    geo = ObstacleSet(OBS)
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
            p[i] = center + (ob.radius + rng.uniform(0.05, 2.2)) * d
        if geo.clearance(p).min() < 0.05:
            continue
        v = rng.normal(scale=2.0, size=(3, 3))
        out.append((p, v, float(rng.uniform(0.0, PATH.duration + 5.0))))
    return out


def obstacle_damping_term(mode, p, v, t, cfg):
    """−K_r × (obstacle block of D) applied by the controller, isolated with k_g = 0."""
    with_obs = TrackingController(SLOTS, EDGES, OBS, PATH, cfg, obstacle_damping=mode)
    without = TrackingController(SLOTS, EDGES, [], PATH, cfg, obstacle_damping=mode)
    st = with_obs.slots_at(t)
    du = with_obs(t, p, v) - without(t, p, v)
    dforce = with_obs.components(p, v, slots=st).force - without.components(p, v, slots=st).force
    return du - dforce


# --------------------------------------------------------------------------- #
# 3. Dissipation of the obstacle damping
# --------------------------------------------------------------------------- #
def test_obstacle_damping_power_nonpositive():
    cfg = dataclasses.replace(CFG, kg=0.0)
    states = near_obstacle_states(np.random.default_rng(13), 2000)
    violations_relative = 0
    for p, v, t in states:
        term = obstacle_damping_term("absolute", p, v, t, cfg)
        power = np.einsum("ij,ij->i", v, term)
        scale = 1e-9 * (1.0 + np.linalg.norm(term, axis=1) * np.linalg.norm(v, axis=1))
        assert np.all(power <= scale), (p, v, t, power)
        old = obstacle_damping_term("relative", p, v, t, cfg)
        violations_relative += int(np.any(np.einsum("ij,ij->i", v, old) > 1e-6))
    assert violations_relative > 0  # the test discriminates the old law


# --------------------------------------------------------------------------- #
# 4. Static path ≡ APFController
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("mode", ["absolute", "relative"])
def test_static_path_identical_to_apf(mode):
    still = StraightPath(GOAL, GOAL, 1.0, 1.0)
    trk = TrackingController(SLOTS, EDGES, OBS, still, obstacle_damping=mode)
    apf = APFController(SLOTS, EDGES, OBS)
    for p, v, t in near_obstacle_states(np.random.default_rng(4), 50):
        np.testing.assert_array_equal(trk(t, p, v), apf(t, p, v))


# --------------------------------------------------------------------------- #
# 5-6. Attraction damping uses e; pair damping is invariant to a common velocity
# --------------------------------------------------------------------------- #
def test_attraction_damping_uses_e():
    slots = np.array([[20.0, -3.0, 5.0], [20.0, 0.0, 5.0], [20.0, 3.0, 5.0]])
    goal = tuple(slots.mean(axis=0))
    path = StraightPath((0.0, 0.0, 5.0), goal, 1.5, 0.5)
    trk = TrackingController(slots, [], [], path)
    rng = np.random.default_rng(5)
    for _ in range(50):
        t = float(rng.uniform(0.0, path.duration))
        st = trk.slots_at(t)
        p = st + rng.uniform(-0.3, 0.3, size=st.shape)  # pairs stay beyond d_s
        v = rng.normal(scale=2.0, size=st.shape)
        e = v - path.velocity(t)
        want = path.acceleration(t) - CFG.ka * (p - st) - CFG.kd * e - CFG.kr * CFG.ka * e
        np.testing.assert_allclose(trk(t, p, v), want, rtol=1e-12, atol=1e-12)


def test_pair_damping_invariant_and_through_e():
    slots = np.array([[20.0, -1.4, 5.0], [20.0, 0.0, 5.0], [20.0, 1.4, 5.0]])
    goal = tuple(slots.mean(axis=0))
    path = StraightPath((0.0, 0.0, 5.0), goal, 1.5, 0.5)
    trk = TrackingController(slots, EDGES, [], path)
    free = APFController(slots, EDGES, [])
    rng = np.random.default_rng(6)
    checked = 0
    while checked < 50:
        t = float(rng.uniform(0.0, path.duration))
        st = trk.slots_at(t)
        p = st + rng.uniform(-0.35, 0.35, size=st.shape)
        r = np.linalg.norm(p[[0, 1, 0]] - p[[1, 2, 2]], axis=1)
        if r.min() <= CFG.d_min + 0.05 or r.min() >= CFG.d_s:
            continue  # want an active barrier
        checked += 1
        v = rng.normal(scale=2.0, size=st.shape)
        offset = rng.normal(scale=2.0, size=3)

        def pair_part(vel, p=p):
            return free.components(p, vel).damping - CFG.ka * vel

        np.testing.assert_allclose(pair_part(v), pair_part(v + offset), rtol=1e-10, atol=1e-10)
        e = v - path.velocity(t)
        force = free.components(p, v, slots=st).force
        want = path.acceleration(t) + force - CFG.kd * e - CFG.kr * (CFG.ka * e + pair_part(v))
        np.testing.assert_allclose(trk(t, p, v), want, rtol=1e-10, atol=1e-10)


# --------------------------------------------------------------------------- #
# 7. Vectorised vs loop
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("mode", ["absolute", "relative"])
def test_vectorised_matches_single_agent_loop(mode):
    goal = np.asarray(GOAL)
    with_obs = TrackingController(SLOTS, [], OBS, PATH, obstacle_damping=mode)
    without = TrackingController(SLOTS, [], [], PATH, obstacle_damping=mode)
    singles = []
    for i in range(3):
        delta = SLOTS[i] - goal
        path_i = StraightPath(
            tuple(np.asarray(PATH.start) + delta), tuple(SLOTS[i]), PATH.v_ref, PATH.a_ref
        )
        singles.append(
            (
                TrackingController(SLOTS[i : i + 1], [], OBS, path_i, obstacle_damping=mode),
                TrackingController(SLOTS[i : i + 1], [], [], path_i, obstacle_damping=mode),
            )
        )
    for p, v, t in near_obstacle_states(np.random.default_rng(7), 30):
        many = with_obs(t, p, v) - without(t, p, v)
        for i, (a, b) in enumerate(singles):
            one = a(t, p[i : i + 1], v[i : i + 1]) - b(t, p[i : i + 1], v[i : i + 1])
            np.testing.assert_allclose(many[i], one[0], rtol=1e-9, atol=1e-9)


# --------------------------------------------------------------------------- #
# 9. Run outcome
# --------------------------------------------------------------------------- #
def _metrics(success, collided):
    return RunMetrics(
        success=success,
        collided=collided,
        completion_time=1.0 if success else float("inf"),
        min_separation=1.0,
        min_clearance=1.0,
        formation_error=0.0,
        control_effort=0.0,
        rms_jerk=0.0,
        saturation_fraction=0.0,
    )


def test_run_outcome():
    assert run_outcome(_metrics(True, False)) == "success"
    assert run_outcome(_metrics(False, True)) == "collision"
    assert run_outcome(_metrics(False, False)) == "timeout"


def test_cli_returns_2_on_timeout(tmp_path):
    yaml = pytest.importorskip("yaml")
    from uavapf.scenarios.run import main

    fixture = Path(__file__).resolve().parents[1] / "configs" / "scenarios" / "demo_sphere.yaml"
    d = yaml.safe_load(fixture.read_text(encoding="utf-8"))
    d.setdefault("sim", {})["t_final"] = 0.5  # far too short to reach the slots
    f = tmp_path / "short.yaml"
    f.write_text(yaml.safe_dump(d), encoding="utf-8")
    assert main([str(f), "--out", str(tmp_path / "short"), "--no-anim"]) == 2
