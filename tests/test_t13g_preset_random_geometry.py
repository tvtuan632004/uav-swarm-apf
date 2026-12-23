"""T13g: "proposed" law preset, seeded random S3/S4 geometry, pilot arrived_fraction.

Spec: docs/specs/T13g-preset-random-geometry.md (D016 proposed).
"""

from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pytest

from uavapf.control import (
    PRESETS,
    APFConfig,
    APFController,
    LawPreset,
    TrackingController,
    law_preset,
)
from uavapf.geometry import ObstacleSet, Sphere
from uavapf.scenarios import (
    FORMATIONS,
    GeneratorParams,
    blocked_paths,
    formation_offsets,
    make_scenario,
    scenario_to_dict,
)
from uavapf.scenarios.generate import _rng  # the draw-order test re-creates the scenario rng

ROOT = Path(__file__).resolve().parents[1]
PRM = GeneratorParams()
RANDOM = dataclasses.replace(PRM, random_geometry=True)
TOL = 1e-9

# Digests of (geometry, starts, slots, sim, reference) for N in {5, 10} and seeds {0, 3, 7},
# floats rounded to 1e-9, taken at commit 881515e (before T13g).
GOLDEN = {
    ("S1", "medium", "line"): "292bed98df8e42d9",
    ("S1", "medium", "wedge"): "1f9d45d3b2ef6b4a",
    ("S1", "medium", "grid"): "6161b9b4a6579c7c",
    ("S1", "sparse", "line"): "97f8a90a15c5212c",
    ("S1", "sparse", "wedge"): "597d0564f0b9f3de",
    ("S1", "sparse", "grid"): "5b54f191b2b9600c",
    ("S1", "dense", "line"): "7e1475575d07e811",
    ("S1", "dense", "wedge"): "bcd3eba1820e3f2a",
    ("S1", "dense", "grid"): "3e3c7adacc268d73",
    ("S2", None, "line"): "819ca7d7307e479d",
    ("S2", None, "wedge"): "aa09197bf3793781",
    ("S2", None, "grid"): "93f749d49b6f12f0",
    ("S3", "line", "line"): "a3a9ab04edc1b498",
    ("S3", "line", "wedge"): "2d7b1567bebc47f0",
    ("S3", "line", "grid"): "de4baa550f99403c",
    ("S3", "u", "line"): "4cb7aa69039d41ce",
    ("S3", "u", "wedge"): "a858ad1257ddd958",
    ("S3", "u", "grid"): "ca38b1ceacf9ba94",
    ("S4", None, "line"): "733a5da161562c4d",
    ("S4", None, "wedge"): "9ec6b496c7551a67",
    ("S4", None, "grid"): "dee8a89546f530d9",
    ("S5", "groups", "line"): "7d1de1c7b9cf8f81",
    ("S5", "swap", "line"): "87326c1779fd910b",
}
UNCHANGED = [c for c in GOLDEN if c[0] in ("S1", "S2", "S5")]
CHANGED = [c for c in GOLDEN if c[0] in ("S3", "S4")]
RANDOM_CASES = [("S3", "line"), ("S3", "u"), ("S4", None)]


def _round(x):
    if isinstance(x, float):
        return round(x, 9) + 0.0 if math.isfinite(x) else x
    if isinstance(x, dict):
        return {k: _round(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_round(v) for v in x]
    return x


def geometry(s) -> dict:
    d = scenario_to_dict(s)
    del d["controller"], d["version"]  # law options are not part of the scenario geometry
    return _round(d)


def digest(sid, var, form, params=None) -> str:
    h = hashlib.sha256()
    for n in (5, 10):
        for seed in (0, 3, 7):
            s = make_scenario(sid, n, seed, formation=form, variant=var, params=params)
            h.update(json.dumps(geometry(s), sort_keys=True).encode())
    return h.hexdigest()[:16]


def layout(form, n, prm=PRM):
    """Nominal start, slots and gap centre exactly as make_scenario builds them (T13 §1)."""
    off, _ = formation_offsets(form, n, prm.spacing)
    depth = float(np.ptp(off[:, 0]))
    slots = np.array([prm.length + depth, 0.0, prm.altitude]) + off
    start = np.array([0.0, 0.0, prm.altitude]) + off
    mid = 0.5 * (float(start[:, 0].max()) + float(slots[:, 0].min()))
    return start, slots, mid


# --------------------------------------------------------------------------- #
# random_geometry off / on
# --------------------------------------------------------------------------- #
def test_default_is_off():
    assert PRM.random_geometry is False


@pytest.mark.parametrize(("sid", "var", "form"), list(GOLDEN))
def test_off_is_unchanged(sid, var, form):
    assert digest(sid, var, form) == GOLDEN[(sid, var, form)]


@pytest.mark.parametrize(("sid", "var", "form"), UNCHANGED)
def test_random_leaves_s1_s2_s5_unchanged(sid, var, form):
    assert digest(sid, var, form, RANDOM) == GOLDEN[(sid, var, form)]


@pytest.mark.parametrize(("sid", "var", "form"), CHANGED)
def test_random_changes_s3_s4(sid, var, form):
    assert digest(sid, var, form, RANDOM) != GOLDEN[(sid, var, form)]


@pytest.mark.parametrize(("sid", "var"), RANDOM_CASES)
@pytest.mark.parametrize("form", FORMATIONS)
def test_random_same_seed_same_scenario(sid, var, form):
    for seed in (0, 11):
        a = make_scenario(sid, 10, seed, formation=form, variant=var, params=RANDOM)
        b = make_scenario(sid, 10, seed, formation=form, variant=var, params=RANDOM)
        assert scenario_to_dict(a) == scenario_to_dict(b)


def drawn_values(sid, var, s, start, slots, mid) -> dict:
    """Recover the drawn numbers from the generated obstacles."""
    if (sid, var) == ("S3", "line"):
        (ob,) = s.obstacles
        assert isinstance(ob, Sphere) and ob.center[2] == PRM.altitude
        return {"radius": ob.radius, "dx": ob.center[0] - mid, "dy": ob.center[1]}
    xs = np.array([ob.center_xy[0] for ob in s.obstacles])
    ys = np.array([ob.center_xy[1] for ob in s.obstacles])
    if (sid, var) == ("S3", "u"):
        y_arm = 0.5 * float(ys.max() - ys.min())
        ptp_y = float(np.ptp(np.r_[start[:, 1], slots[:, 1]]))
        return {
            "depth": float(xs.max() - xs.min()),
            "extra": 2 * (y_arm - PRM.u_cyl_radius) - ptp_y,
            "dx": 0.5 * float(xs.max() + xs.min()) - mid,
            "dy": 0.5 * float(ys.max() + ys.min()),
        }
    exit_wall = np.isclose(xs, xs.max())  # the two corridor walls end at the largest x
    assert exit_wall.sum() == 2
    return {
        "corridor": float(np.ptp(ys[exit_wall])) - 2 * PRM.wall_radius,
        "length": float(xs.max() - xs.min()),
        "dx": 0.5 * float(xs.max() + xs.min()) - mid,
        "dy": float(ys[exit_wall].mean()),
    }


def inside(value, bounds):
    return bounds[0] - TOL <= value <= bounds[1] + TOL


@pytest.mark.parametrize(("sid", "var"), RANDOM_CASES)
@pytest.mark.parametrize("form", FORMATIONS)
@pytest.mark.parametrize("n", [5, 10, 20])
def test_random_geometry_properties(sid, var, form, n):
    start, slots, mid = layout(form, n)
    width = float(np.ptp(slots[:, 1]))
    seen = set()
    unblocked = 0
    for seed in range(200):
        s = make_scenario(sid, n, seed, formation=form, variant=var, params=RANDOM)
        np.testing.assert_array_equal(s.slots, slots)
        seen.add(s.obstacles)
        geo = ObstacleSet(s.obstacles)
        assert geo.clearance(s.p0).min() >= PRM.keep_clear
        assert geo.clearance(s.slots).min() >= PRM.keep_clear
        assert blocked_paths(start, s.slots, s.obstacles).any()  # the generator's criterion
        # From the actual start the 0.2 m noise can clear a grazing hit: 3 of the 5400 cases
        # here (S3-line, line formation, seeds 60 / 8 / 168 for N = 5 / 10 / 20).
        unblocked += not blocked_paths(s.p0, s.slots, s.obstacles).any()
        got = drawn_values(sid, var, s, start, slots, mid)
        if (sid, var) == ("S3", "line"):
            assert inside(got["radius"], RANDOM.rg_sphere_radius)
            assert inside(got["dx"], RANDOM.rg_line_dx) and inside(got["dy"], RANDOM.rg_line_dy)
        elif (sid, var) == ("S3", "u"):
            assert inside(got["depth"], RANDOM.rg_u_depth)
            assert inside(got["extra"], RANDOM.rg_u_extra_width)
            assert inside(got["dx"], RANDOM.rg_u_dx) and inside(got["dy"], RANDOM.rg_u_dy)
        else:
            lo = max(PRM.corridor_min_width, PRM.corridor_ratio * width)
            assert inside(got["corridor"], (lo, RANDOM.rg_corridor_ratio_max * width))
            assert got["corridor"] < width  # narrower than the formation
            assert inside(got["length"], RANDOM.rg_corridor_length)
            assert inside(got["dx"], RANDOM.rg_corridor_dx)
            assert inside(got["dy"], RANDOM.rg_corridor_dy)
    assert len(seen) == 200  # obstacles differ between seeds
    assert unblocked <= 2  # at least 99 % of the actual starts have a blocked straight path


@pytest.mark.parametrize(("sid", "var"), RANDOM_CASES)
@pytest.mark.parametrize(("form", "n"), [("wedge", 5), ("line", 10), ("grid", 20)])
def test_draw_order(sid, var, form, n):
    """Independent re-implementation of the draws reproduces obstacles and start state."""
    start, slots, mid = layout(form, n)
    width = float(np.ptp(slots[:, 1]))
    for seed in range(10):
        s = make_scenario(sid, n, seed, formation=form, variant=var, params=RANDOM)
        rng = _rng(sid, n, form, var, seed)
        got = drawn_values(sid, var, s, start, slots, mid)
        if (sid, var) == ("S3", "line"):
            for _ in range(RANDOM.rg_max_draws):
                want = {"radius": rng.uniform(1, 2), "dx": rng.uniform(-3, 3)}
                want["dy"] = rng.uniform(-1, 1)
                ball = Sphere((mid + want["dx"], want["dy"], PRM.altitude), want["radius"])
                if blocked_paths(start, slots, [ball]).any():
                    break
        elif (sid, var) == ("S3", "u"):  # the bottom wall spans every agent: first draw kept
            want = {"depth": rng.uniform(3, 5), "extra": rng.uniform(2, 4)}
            want |= {"dx": rng.uniform(-2, 2), "dy": rng.uniform(-0.5, 0.5)}
        else:
            lo = max(3.0, 0.5 * width)
            want = {"corridor": rng.uniform(lo, 0.8 * width), "length": rng.uniform(4, 10)}
            want |= {"dx": rng.uniform(-2, 2), "dy": rng.uniform(-1, 1)}
        assert got == pytest.approx(want, rel=1e-12, abs=1e-9)
        # the start noise comes right after the geometry draws
        np.testing.assert_array_equal(
            s.p0, start + rng.normal(scale=PRM.start_noise, size=start.shape)
        )


def test_s4_random_needs_wide_formation():
    narrow = dataclasses.replace(PRM, spacing=1.8)  # line N = 3: W = 3.6 m in (3, 3.75]
    make_scenario("S4", 3, 0, formation="line", params=narrow)  # fixed corridor: 3 m < W
    with pytest.raises(ValueError, match="corridor"):
        make_scenario(
            "S4", 3, 0, formation="line", params=dataclasses.replace(narrow, random_geometry=True)
        )


def test_s3_random_gives_up_after_max_draws():
    never = dataclasses.replace(RANDOM, rg_line_dy=(5.0, 6.0), rg_sphere_radius=(1.0, 1.5))
    with pytest.raises(ValueError, match="blocked"):
        make_scenario("S3", 1, 0, variant="line", params=never)


# --------------------------------------------------------------------------- #
# Law preset
# --------------------------------------------------------------------------- #
def test_preset_values_and_defaults_unchanged():
    p = law_preset("proposed")
    assert p == LawPreset(
        goal_cap=1.5, attraction_cap=2.0, obstacle_damping="absolute", gyro_frame="absolute"
    )
    assert set(PRESETS) == {"proposed"}
    with pytest.raises(TypeError):
        PRESETS["other"] = p  # read-only mapping
    with pytest.raises(ValueError, match="unknown preset"):
        law_preset("nope")
    cfg = APFConfig()
    assert math.isinf(cfg.goal_cap) and math.isinf(cfg.attraction_cap)
    s = make_scenario("S1", 5, 0)
    trk = TrackingController(s.slots, s.edges, s.obstacles, s.reference)
    assert (trk.obstacle_damping, trk.gyro_frame) == ("absolute", "relative")
    kept = p.config(APFConfig(kd=2.0, kr=0.3))
    assert (kept.kd, kept.kr, kept.goal_cap, kept.attraction_cap) == (2.0, 0.3, 1.5, 2.0)


def test_preset_same_output_as_explicit_options():
    s = make_scenario("S1", 5, 3)
    p = law_preset("proposed")
    explicit_cfg = dataclasses.replace(s.controller, goal_cap=1.5, attraction_cap=2.0)
    via_preset = TrackingController(
        s.slots, s.edges, s.obstacles, s.reference, p.config(s.controller), **p.tracking_options()
    )
    explicit = TrackingController(
        s.slots,
        s.edges,
        s.obstacles,
        s.reference,
        explicit_cfg,
        obstacle_damping="absolute",
        gyro_frame="absolute",
    )
    default = TrackingController(s.slots, s.edges, s.obstacles, s.reference, s.controller)
    static_a = APFController(s.slots, s.edges, s.obstacles, p.config(s.controller))
    static_b = APFController(s.slots, s.edges, s.obstacles, explicit_cfg)
    rng = np.random.default_rng(13)
    differs = False
    for _ in range(50):
        t = float(rng.uniform(0.0, s.reference.duration))
        pos = s.p0 + rng.normal(scale=0.1, size=s.p0.shape)
        vel = rng.normal(scale=1.0, size=s.p0.shape)
        u = via_preset(t, pos, vel)
        np.testing.assert_array_equal(u, explicit(t, pos, vel))
        np.testing.assert_array_equal(static_a(t, pos, vel), static_b(t, pos, vel))
        differs |= not np.allclose(u, default(t, pos, vel))
    assert differs  # the preset is not the default law


# --------------------------------------------------------------------------- #
# Pilot CLI and arrived_fraction
# --------------------------------------------------------------------------- #
def load_pilot():
    spec = importlib.util.spec_from_file_location("pilot_t13g", ROOT / "scripts" / "pilot.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "flag",
    [
        ["--goal-cap", "3"],
        ["--attraction-cap", "2"],
        ["--obstacle-damping", "absolute"],
        ["--gyro-frame", "absolute"],
    ],
)
def test_pilot_preset_with_law_flag_is_an_error(flag):
    pilot = load_pilot()
    ap = pilot.build_parser()
    args = ap.parse_args(["--preset", "proposed", *flag])
    with pytest.raises(SystemExit) as err:
        pilot.resolve_law(ap, args)
    assert err.value.code == 2


def test_pilot_law_resolution():
    pilot = load_pilot()
    ap = pilot.build_parser()
    law = pilot.resolve_law(ap, ap.parse_args([]))
    assert law == {
        "obstacle_damping": "absolute",
        "goal_cap": math.inf,
        "gyro_frame": "relative",
        "attraction_cap": math.inf,
    }  # unchanged defaults
    law = pilot.resolve_law(ap, ap.parse_args(["--preset", "proposed"]))
    p = law_preset("proposed")
    assert law == {
        "obstacle_damping": p.obstacle_damping,
        "goal_cap": p.goal_cap,
        "gyro_frame": p.gyro_frame,
        "attraction_cap": p.attraction_cap,
    }
    law = pilot.resolve_law(ap, ap.parse_args(["--goal-cap", "3", "--gyro-frame", "absolute"]))
    assert (law["goal_cap"], law["gyro_frame"], law["obstacle_damping"]) == (
        3.0,
        "absolute",
        "absolute",
    )
    assert ap.parse_args(["--random-geometry"]).random_geometry is True


def test_pilot_arrived_fraction():
    pilot = load_pilot()
    slots = np.zeros((4, 3))
    p = np.array([[0.0, 0.0, 0.0], [0.3, 0.0, 0.0], [0.0, 0.31, 0.0], [5.0, 0.0, 0.0]])
    assert pilot.arrived_fraction(p, slots) == 0.5  # <= EPS_P counts, as for success
    assert pilot.EPS_P == 0.3
