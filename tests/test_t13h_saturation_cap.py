import math
from hashlib import sha256
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import brentq

from uavapf.control import APFConfig, StraightPath, TrackingController, safe_push_cap
from uavapf.control import apf as apf_module
from uavapf.experiments import load_experiment, make_config
from uavapf.experiments.spec import ExperimentError
from uavapf.experiments.tuning import load_search, stage1
from uavapf.geometry import Cylinder, Sphere
from uavapf.sim import SimConfig, saturate_norm, simulate

CONFIGS = Path(__file__).resolve().parents[1] / "configs"
CORE = load_experiment(CONFIGS / "experiments" / "main-core.yaml")
APF13 = next(c for c in CORE.configs if c.name == "apf-13")  # T19: apf-13-cap is listed first
FROZEN = APFConfig(**{k: v for k, v in APF13.params if k not in {"gyro_frame", "obstacle_damping"}})


def constant_goal_factor(g, n, cap):
    return np.full_like(g, cap**n), np.zeros_like(g), np.zeros_like(g)


def controller(obstacle, push, *, goal=(12, 0, 0)):
    return TrackingController(
        [goal],
        [],
        [obstacle],
        StraightPath(goal, goal, 1, 1),
        FROZEN,
        gyro_frame="absolute",
        push_cap=push,
        gyro_cap=FROZEN.kg * (1 + FROZEN.mu),
    )


@pytest.mark.parametrize(("limit", "expected"), [(2, 2.026969), (3, 2.432179), (5, 3.059532)])
def test_root_and_approach_inequalities(monkeypatch, limit, expected):
    monkeypatch.setattr(apf_module, "goal_factor", constant_goal_factor)
    c = FROZEN
    push = safe_push_cap(c, limit)
    assert push == pytest.approx(expected, abs=1e-6)
    speed = push / c.kd
    layer = speed**2 / (math.sqrt(2) * limit)
    omega = c.kg * (1 + c.mu)
    assert 2 * push + omega * speed >= limit / math.sqrt(2)
    rng = np.random.default_rng(211)
    for obstacle in (Cylinder((0, 0), 0.5), Sphere((0, 0, 0), 0.5)):
        ctrl = controller(obstacle, push, goal=(-4, 5, 2))
        for rho in rng.uniform(0.1 * layer, 2 * c.rho0, size=120):
            n = rng.normal(size=3)
            if isinstance(obstacle, Cylinder):
                n[2] = 0
            n /= np.linalg.norm(n)
            p = (rho + obstacle.radius) * n
            v = rng.normal(size=3)
            if np.dot(n, v) > 0:
                v = -v
            v *= speed / np.linalg.norm(v)
            u = ctrl(0, p[None], v[None])[0]
            applied = saturate_norm(u, limit)
            assert np.dot(v, applied) <= 1e-10
            if rho <= layer:
                radial = np.dot(n, u)
                assert radial + 1e-10 >= np.linalg.norm(u - radial * n)
                assert np.dot(n, applied) + 1e-10 >= limit / math.sqrt(2)


def test_braking_in_wider_layer(monkeypatch):
    monkeypatch.setattr(apf_module, "goal_factor", constant_goal_factor)
    c = FROZEN
    rng = np.random.default_rng(214)

    def balance(rho, threshold):
        return c.goal_cap**c.n * c.eta * (1 / rho - 1 / c.rho0) ** (c.m - 1) / rho**2 - threshold

    for limit, expected in [(2, 0.027509), (3, 0.026546), (5, 0.025365)]:
        push = safe_push_cap(c, limit)
        speed = push / c.kd
        gyro = c.kg * (1 + c.mu) * speed
        rho_star = speed**2 / (math.sqrt(2) * limit)
        braking = limit / math.sqrt(2)
        threshold = max(
            math.sqrt(2) * (push + gyro) + (c.kd + c.kr * c.ka) * speed,
            push + gyro + c.kr * c.ka * speed + braking,
        )

        assert balance(rho_star, threshold) > 0
        rho_double_star = brentq(balance, rho_star, c.rho0, args=(threshold,))
        assert rho_double_star - rho_star == pytest.approx(expected, abs=1e-6)
        for obstacle in (Cylinder((0, 0), 0.5), Sphere((0, 0, 0), 0.5)):
            ctrl = controller(obstacle, push, goal=(-4, 5, 2))
            for rho in [*rng.uniform(rho_star, rho_double_star, size=60), rho_double_star]:
                n = rng.normal(size=3)
                if isinstance(obstacle, Cylinder):
                    n[2] = 0
                n /= np.linalg.norm(n)
                p = (rho + obstacle.radius) * n
                v = rng.normal(size=3)
                v -= 2 * max(0, n @ v) * n
                v *= rng.uniform(0, speed) / np.linalg.norm(v)
                applied = saturate_norm(ctrl(0, p[None], v[None]), limit)[0]
                assert n @ applied + 1e-10 >= braking


def cylinder_approach(limit, push, radius, offset):
    obstacle = Cylinder((0, offset), radius)
    ctrl = controller(obstacle, push)
    x0 = -math.sqrt((radius + FROZEN.rho0 + 0.1) ** 2 - offset**2)

    def contact_or_turn(t, p, v):
        radial = p[0, :2] - obstacle.center_xy
        return np.linalg.norm(radial) <= radius or np.dot(radial, v[0, :2]) >= 0

    trace = simulate(
        ctrl,
        [[x0, 0, 0]],
        [[push / FROZEN.kd, 0, 0]],
        SimConfig(0.025, 8, a_max=limit),
        stop=contact_or_turn,
    )
    radial = trace.p[:, 0, :2] - obstacle.center_xy
    return float(np.min(np.linalg.norm(radial, axis=1)) - radius)


@pytest.mark.parametrize("limit", [2, 3, 5])
def test_head_on_cylinder_approaches(monkeypatch, limit):
    monkeypatch.setattr(apf_module, "goal_factor", constant_goal_factor)
    rng = np.random.default_rng(212)
    push = safe_push_cap(FROZEN, limit)
    for radius, fraction in zip(rng.uniform(0.3, 0.6, 60), rng.uniform(-0.3, 0.3, 60), strict=True):
        assert cylinder_approach(limit, push, radius, fraction * radius) > 0


def test_default_and_compatibility_guards():
    c = FROZEN
    assert safe_push_cap(c, None) == safe_push_cap(c, math.inf) == math.inf
    ctrl = controller(Cylinder((0, 0), 0.4), math.inf)
    p = np.array([[-1.0, 0.2, 0.0]])
    v = np.array([[0.8, 0.3, 0.1]])
    defaults = TrackingController(
        ctrl.slots, [], ctrl.obstacles, ctrl.path, c, gyro_frame="absolute"
    )
    terms = defaults.base.components(p, v, slots=defaults.slots_at(0), v_obstacle=v)
    expected = terms.force - c.kd * v - c.kr * terms.damping + np.cross(terms.omega, v)
    np.testing.assert_array_equal(defaults(0, p, v), expected)
    with pytest.raises(ValueError, match="absolute"):
        TrackingController(ctrl.slots, [], ctrl.obstacles, ctrl.path, c, push_cap=2)
    with pytest.raises(ValueError, match="finite attraction_cap"):
        TrackingController(
            ctrl.slots, [], ctrl.obstacles, ctrl.path, gyro_frame="absolute", push_cap=2
        )
    with pytest.raises(ExperimentError, match="absolute"):
        make_config("bad", "apf", overrides={"saturation_cap": "auto"})


def test_frozen_and_explicit_none_hashes():
    assert [c.hash for c in CORE.configs] == [
        "69716de551560b20",
        "c85adca1ad9f0842",
        "19de63396dc55949",
        "4129e57011f9bfcb",
        "74667b54203b58f9",
    ]
    apf = APF13
    overrides = dict(apf.overrides)
    off = make_config(apf.name, apf.method, apf.base, overrides | {"saturation_cap": "none"})
    auto = make_config(apf.name, apf.method, apf.base, overrides | {"saturation_cap": "auto"})
    assert off == apf
    assert auto.hash != apf.hash and auto.params_dict()["saturation_cap"] == "auto"


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        ("main-ablation", "0d3860026539569ce2c58330b347c16bdb5c021320c12da7a4493fbc8a65c953"),
        (
            "main-amax main-core main-scale",
            "91a6b56f139d8a84b4de9a14d6421a1389000feec78e10b0b397c18695e70924",
        ),
        ("main-unsat", "20966e1c1ddff53e4dbf7820b19b814fc136742a263c3ba1f2fc5c367f34f97d"),
        ("t16-trial", "9d2d7e1d5731a56ba4dbc08c7c847d6d9df1981c050ceae8f16c39bca170b0da"),
        ("t17-trial", "8ef7fba0f572203691d60a591d8549c966f2a800baafd2c69a1d56d7956cfb1c"),
        ("search search2", "03f357ba41e02b30ae3fd9271ed97839eae41c38014ffee6b024bfe96a55cb3e"),
    ],
)
def test_legacy_yaml_hash_snapshot(files, expected):
    import json

    for stem in files.split():
        if stem.startswith("search"):
            exp = stage1(load_search(CONFIGS / "tuning" / f"{stem}.yaml"))
        else:
            exp = load_experiment(CONFIGS / "experiments" / f"{stem}.yaml")
        snapshot = json.dumps({c.name: c.hash for c in exp.configs}, sort_keys=True)
        assert sha256(snapshot.encode()).hexdigest() == expected
