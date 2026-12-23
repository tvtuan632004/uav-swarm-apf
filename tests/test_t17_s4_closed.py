"""T17: S4 "closed" variant, S4 passage columns, search file of tuning round two.

Spec: docs/specs/T17-s4-closed-tuning2.md (D020 proposed).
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
import yaml

from uavapf.experiments import Job, load_experiment, make_config
from uavapf.experiments import runner as runner_mod
from uavapf.experiments.spec import parse_cell
from uavapf.experiments.tuning import load_search, stage1
from uavapf.metrics import EntranceWall, entrance_wall, passage_counts, passage_labels
from uavapf.scenarios import (
    FORMATIONS,
    VARIANTS,
    GeneratorParams,
    formation_offsets,
    make_scenario,
    scenario_to_dict,
)

ROOT = Path(__file__).resolve().parents[1]
PRM = GeneratorParams()
RANDOM = dataclasses.replace(PRM, random_geometry=True)
GEOMETRIES = {"fixed": PRM, "random": RANDOM}
R = PRM.wall_radius

# Default S4 (variant None): digests of (geometry, starts, slots, sim, reference) for N in
# {5, 10} and seeds {0, 3, 7}, floats rounded to 1e-9, taken at commit ea3e55e (before T17).
# The fixed ones equal the T13g GOLDEN values (commit 881515e).
GOLDEN_S4 = {
    ("fixed", "line"): "733a5da161562c4d",
    ("fixed", "wedge"): "9ec6b496c7551a67",
    ("fixed", "grid"): "dee8a89546f530d9",
    ("random", "line"): "3988c94646ca3152",
    ("random", "wedge"): "e5513bc0e8d3e6af",
    ("random", "grid"): "e87747b7936ffc09",
}


def _round(x):
    if isinstance(x, float):
        return round(x, 9) + 0.0 if math.isfinite(x) else x
    if isinstance(x, dict):
        return {k: _round(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_round(v) for v in x]
    return x


def s4_digest(form: str, params: GeneratorParams) -> str:
    h = hashlib.sha256()
    for n in (5, 10):
        for seed in (0, 3, 7):
            d = scenario_to_dict(make_scenario("S4", n, seed, formation=form, params=params))
            del d["controller"], d["version"]
            h.update(json.dumps(_round(d), sort_keys=True).encode())
    return h.hexdigest()[:16]


def pair(geom: str, form: str, n: int, seed: int):
    prm = GEOMETRIES[geom]
    return (
        make_scenario("S4", n, seed, formation=form, params=prm),
        make_scenario("S4", n, seed, formation=form, variant="closed", params=prm),
    )


def plane_ys(scn) -> np.ndarray:
    """Sorted axis y of the cylinders in the entrance plane (smallest axis x)."""
    xy = np.array([ob.center_xy for ob in scn.obstacles])
    return np.sort(xy[np.isclose(xy[:, 0], xy[:, 0].min(), rtol=0, atol=1e-9), 1])


CASES = [(g, f, n) for g in GEOMETRIES for f in FORMATIONS for n in (5, 10, 20)]


# --------------------------------------------------------------------------- #
# 1. default S4 and pilot cases unchanged
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(("geom", "form"), list(GOLDEN_S4))
def test_default_s4_is_unchanged(geom, form):
    assert s4_digest(form, GEOMETRIES[geom]) == GOLDEN_S4[(geom, form)]


def test_default_variant_and_pilot_cases_unchanged():
    assert VARIANTS["S4"] == (None, "closed")
    spec = importlib.util.spec_from_file_location("pilot_t17", ROOT / "scripts" / "pilot.py")
    pilot = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pilot)
    assert pilot.CASES == [
        ("S1", "medium"),
        ("S2", None),
        ("S3", "line"),
        ("S3", "u"),
        ("S4", None),
        ("S5", "groups"),
        ("S5", "swap"),
    ]


def test_names_and_cells():
    s = make_scenario("S4", 5, 0, variant="closed")
    assert s.name == "S4-closed-wedge-N5-s0"
    assert make_scenario("S4", 5, 0).name == "S4-default-wedge-N5-s0"
    cell = parse_cell(
        {"scenario": "S4", "variant": "closed", "n": 5, "a_max": 5, "random_geometry": True}
    )
    assert cell.id == "S4-closed/N5/wedge/a5/rg" and cell.variant == "closed"
    assert parse_cell({"scenario": "S4", "n": 5, "a_max": 5}).variant is None
    with pytest.raises(ValueError, match="variant"):
        make_scenario("S4", 5, 0, variant="open")
    with pytest.raises(ValueError, match="variant"):
        make_scenario("S2", 5, 0, variant="closed")


def test_closed_needs_a_longer_wall():
    short = dataclasses.replace(PRM, closed_wall_extent=0.0)
    with pytest.raises(ValueError, match="closed"):
        make_scenario("S4", 5, 0, variant="closed", params=short)
    make_scenario("S4", 5, 0, params=short)  # the open variant ignores the field


# --------------------------------------------------------------------------- #
# 2. same rng stream: same corridor, starts and slots
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(("geom", "form", "n"), CASES)
def test_closed_has_same_corridor_starts_and_slots(geom, form, n):
    for seed in range(20):
        op, cl = pair(geom, form, n, seed)
        np.testing.assert_array_equal(cl.p0, op.p0)
        np.testing.assert_array_equal(cl.v0, op.v0)
        np.testing.assert_array_equal(cl.slots, op.slots)
        assert cl.edges == op.edges and cl.sim == op.sim and cl.reference == op.reference
        # every obstacle of S4 is in S4-closed, in the same order and bit for bit
        assert cl.obstacles[: len(op.obstacles)] == op.obstacles
        extra = np.array([ob.center_xy for ob in cl.obstacles[len(op.obstacles) :]])
        w_op, w_cl = entrance_wall(op.obstacles), entrance_wall(cl.obstacles)
        assert len(extra) > 0 and np.all(extra[:, 0] == w_op.x)  # only the entrance wall grows
        assert (w_cl.x, w_cl.y_centre, w_cl.half_opening) == (
            w_op.x,
            w_op.y_centre,
            w_op.half_opening,
        )
        assert w_cl.y_high > w_op.y_high + 20 and w_cl.y_low < w_op.y_low - 20


# --------------------------------------------------------------------------- #
# 3. the closed wall covers every start and slot by >= 29 m and has no hole
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(("geom", "form", "n"), CASES)
def test_closed_wall_covers_starts_and_slots(geom, form, n):
    for seed in range(50):
        _, cl = pair(geom, form, n, seed)
        w = entrance_wall(cl.obstacles)
        for pts in (cl.p0, cl.slots):
            assert np.all(w.y_high - pts[:, 1] >= 29.0)
            assert np.all(pts[:, 1] - w.y_low >= 29.0)
        ys = plane_ys(cl)
        gaps = np.diff(ys)
        assert np.sum(gaps >= 2 * R) == 1  # the opening; everywhere else cylinders overlap
        # 30 m + r beyond the outermost nominal start or slot (same y offsets), moved by dy
        nominal_y, dy = cl.slots[:, 1], w.y_centre
        reach = PRM.closed_wall_extent + R
        assert w.y_high - nominal_y.max() == pytest.approx(reach + dy, abs=1e-9)
        assert nominal_y.min() - w.y_low == pytest.approx(reach - dy, abs=1e-9)
        assert abs(dy) < 1.0 if geom == "random" else dy == 0.0


# --------------------------------------------------------------------------- #
# 4. entrance wall read from the obstacles equals the generator's construction
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("form", FORMATIONS)
@pytest.mark.parametrize("n", [5, 10, 20])
def test_entrance_wall_fixed_geometry(form, n):
    off, _ = formation_offsets(form, n, PRM.spacing)
    depth = float(np.ptp(off[:, 0]))
    width = float(np.ptp(off[:, 1]))
    mid = 0.5 * (float(off[:, 0].max()) + PRM.length + depth + float(off[:, 0].min()))
    op, cl = pair("fixed", form, n, 0)
    w_op, w_cl = entrance_wall(op.obstacles), entrance_wall(cl.obstacles)
    for w in (w_op, w_cl):
        assert w.x == pytest.approx(mid - PRM.corridor_length / 2, abs=1e-9)
        assert w.y_centre == pytest.approx(0.0, abs=1e-9)
        assert w.half_opening == pytest.approx(
            max(PRM.corridor_min_width, PRM.corridor_ratio * width) / 2, abs=1e-9
        )
    assert w_op.y_high == pytest.approx(width / 2 + PRM.wall_extent + R, abs=1e-9)
    assert w_op.y_low == pytest.approx(-(width / 2 + PRM.wall_extent + R), abs=1e-9)
    assert w_cl.y_high == pytest.approx(off[:, 1].max() + PRM.closed_wall_extent + R, abs=1e-9)
    assert w_cl.y_low == pytest.approx(off[:, 1].min() - PRM.closed_wall_extent - R, abs=1e-9)


@pytest.mark.parametrize("variant", [None, "closed"])
def test_entrance_wall_random_geometry(variant):
    for seed in range(30):
        s = make_scenario("S4", 10, seed, variant=variant, params=RANDOM)
        w = entrance_wall(s.obstacles)
        xy = np.array([ob.center_xy for ob in s.obstacles])
        exit_wall = np.isclose(xy[:, 0], xy[:, 0].max())  # the two corridor walls end here
        assert exit_wall.sum() == 2
        dy = float(xy[exit_wall, 1].mean())
        corridor = float(np.ptp(xy[exit_wall, 1])) - 2 * R
        assert w.y_centre == pytest.approx(dy, abs=1e-9)
        assert w.half_opening == pytest.approx(corridor / 2, abs=1e-9)
        assert RANDOM.rg_corridor_length[0] <= xy[:, 0].max() - w.x <= RANDOM.rg_corridor_length[1]


def test_entrance_wall_rejects_other_obstacles():
    with pytest.raises(ValueError, match="cylinders"):
        entrance_wall(make_scenario("S3", 5, 0).obstacles)  # a sphere
    with pytest.raises(ValueError, match="radius"):
        entrance_wall(make_scenario("S1", 10, 0).obstacles)  # trees of random radius
    with pytest.raises(ValueError, match="4 cylinders"):
        entrance_wall(make_scenario("S4", 5, 0).obstacles[1:3])


# --------------------------------------------------------------------------- #
# 5. passage labels on hand-made trajectories
# --------------------------------------------------------------------------- #
WALL = EntranceWall(x=10.0, y_centre=0.5, half_opening=1.5, y_low=-20.0, y_high=21.0)


def path(*points) -> np.ndarray:
    """(K, 3) polyline through (x, y) points, 1 m steps along each segment, z = 5 m."""
    out = [np.array(points[0], dtype=float)]
    for a, b in zip(points, points[1:], strict=False):
        a, b = np.array(a, dtype=float), np.array(b, dtype=float)
        k = max(1, int(np.ceil(np.linalg.norm(b - a))))
        out += [a + (b - a) * i / k for i in range(1, k + 1)]
    xy = np.array(out)
    return np.c_[xy, np.full(len(xy), 5.0)]


def stack(*paths) -> np.ndarray:
    """(K, N, 3): paths padded by repeating their last point."""
    k = max(len(p) for p in paths)
    return np.stack([np.r_[p, np.repeat(p[-1:], k - len(p), axis=0)] for p in paths], axis=1)


HAND = {
    "through": path((0, 0.3), (20, 1.3)),
    "around +y": path((0, 0), (5, 25), (15, 25), (20, 0)),
    "around -y": path((0, 0), (5, -22), (15, -22), (20, 0)),
    "never": path((0, 0), (9, 0.5)),
    "around, back, through": path((0, 0), (5, 25), (15, 25), (5, 25), (0, 0.5), (20, 0.5)),
    "through, back, through": path((0, 0.5), (20, 0.5), (0, 0.5), (20, 0.5)),
    "through, back to the start side": path((0, 0.5), (20, 0.5), (0, 0.5)),
    "through, back, around": path((0, 0.5), (20, 0.5), (0, 0.5), (5, 25), (20, 25)),
    "around, back around": path((0, 0), (5, 25), (15, 25), (5, 25), (0, 0)),
    "inside the wall": path((0, 5.0), (20, 5.0)),
    "starts on the far side": path((12, 0), (30, 0)),
}
EXPECTED = {
    "through": "through",
    "around +y": "around",
    "around -y": "around",
    "never": "never",
    "around, back, through": "through",
    "through, back, through": "through",
    "through, back to the start side": "through",  # the last crossing decides, any direction
    "through, back, around": "around",
    "around, back around": "around",
    "inside the wall": "inside",
    "starts on the far side": "never",
}


def test_passage_labels_hand_made():
    names = list(HAND)
    labels = passage_labels(stack(*HAND.values()), WALL)
    assert dict(zip(names, labels.tolist(), strict=True)) == EXPECTED
    for name in names:  # one agent at a time gives the same label (vectorised vs loop)
        assert passage_labels(HAND[name][:, None, :], WALL).tolist() == [EXPECTED[name]]
    counts = passage_counts(stack(*HAND.values()), WALL)
    assert counts == {"through": 4, "around": 4, "never": 2}  # "inside" is in no column


def test_passage_interpolates_the_crossing():
    # one step from x = 9 to x = 11: y offset from the centre 1.0 -> 2.4. Crossing at s = 1/2:
    # offset 1.7 (wall). Shifted steps put the crossing at s = 1/4 (1.35, opening) or 3/4.
    cases = {
        (9.0, 11.0): "inside",
        (9.5, 11.5): "through",  # s = 1/4
        (8.5, 10.5): "inside",  # s = 3/4: offset 2.05
    }
    for (xa, xb), want in cases.items():
        p = np.array([[[xa, 0.5 + 1.0, 5.0]], [[xb, 0.5 + 2.4, 5.0]]])
        assert passage_labels(p, WALL).tolist() == [want], (xa, xb)
    on_plane = np.array([[[9.0, 0.5, 5.0]], [[10.0, 0.5, 5.0]], [[11.0, 0.5, 5.0]]])
    assert passage_labels(on_plane, WALL).tolist() == ["through"]  # x = wall.x is past it
    assert passage_labels(on_plane[:1], WALL).tolist() == ["never"]  # K = 1
    with pytest.raises(ValueError, match="shape"):
        passage_labels(np.zeros((4, 3)), WALL)


def test_passage_on_a_real_wall():
    s = make_scenario("S4", 5, 0, variant="closed", params=RANDOM)
    w = entrance_wall(s.obstacles)
    through = path((w.x - 5, w.y_centre), (w.x + 5, w.y_centre))
    around = path((w.x - 5, w.y_high + 1), (w.x + 5, w.y_high + 1))
    below = path((w.x - 5, w.y_low - 1), (w.x + 5, w.y_low - 1))
    blocked = path((w.x - 5, w.y_high - 1), (w.x + 5, w.y_high - 1))
    assert passage_labels(stack(through, around, below, blocked), w).tolist() == [
        "through",
        "around",
        "around",
        "inside",
    ]


# --------------------------------------------------------------------------- #
# 6. runner columns
# --------------------------------------------------------------------------- #
def run_cell(cell: dict, method: str = "apf", base: str = "proposed", seed: int = 0) -> dict:
    job = Job("t17", make_config("c", method, base), parse_cell(cell | {"dt": 0.05}), seed)
    return runner_mod.run_job(job)


def test_runner_passage_columns(monkeypatch):
    seen = []
    real = runner_mod.passage_counts

    def spy(p, wall):
        seen.append((np.array(p), wall))
        return real(p, wall)

    monkeypatch.setattr(runner_mod, "passage_counts", spy)
    row = run_cell(
        {"scenario": "S4", "variant": "closed", "n": 5, "a_max": 5, "random_geometry": True}
    )
    assert row["error"] == "" and row["variant"] == "closed"
    ((p, wall),) = seen
    scn = make_scenario("S4", 5, 0, variant="closed", params=RANDOM)
    assert wall == entrance_wall(scn.obstacles)
    assert p.shape[1:] == (5, 3) and np.array_equal(p[0], scn.p0)
    want = real(p, wall)
    assert {k: row[f"s4_{k}"] for k in want} == want
    assert all(isinstance(row[f"s4_{k}"], int) for k in want)
    assert sum(want.values()) == 5

    other = run_cell({"scenario": "S2", "n": 2, "a_max": 5})
    assert other["error"] == ""  # a run, not an error row (those are null anyway)
    assert [other[k] for k in runner_mod.PASSAGE_FIELDS] == [None, None, None]
    assert len(seen) == 1  # not computed for other scenarios
    error = run_cell({"scenario": "S4", "n": 2, "a_max": 5, "random_geometry": True})
    assert error["outcome"] == "error"
    assert [error[k] for k in runner_mod.PASSAGE_FIELDS] == [None, None, None]


# --------------------------------------------------------------------------- #
# 7. search2.yaml differs from search.yaml only in name, description, cells and seeds
# --------------------------------------------------------------------------- #
SEARCH, SEARCH2 = ROOT / "configs/tuning/search.yaml", ROOT / "configs/tuning/search2.yaml"


def test_search2_differs_only_in_name_description_cells_seeds():
    one = yaml.safe_load(SEARCH.read_text(encoding="utf-8"))
    two = yaml.safe_load(SEARCH2.read_text(encoding="utf-8"))
    assert set(one) == set(two)
    changed = {"name", "description", "cells", "validation_extra_cells", "stages"}
    for key in set(one) - changed:
        assert one[key] == two[key], key
    assert one["name"] == "tuning" and two["name"] == "tuning2"
    assert two["validation_extra_cells"] == one["validation_extra_cells"]
    for stage in one["stages"]:  # keep values equal, only the seeds differ
        a = {k: v for k, v in one["stages"][stage].items() if k != "seeds"}
        b = {k: v for k, v in two["stages"][stage].items() if k != "seeds"}
        assert a == b, stage
    assert two["stages"]["stage1"]["seeds"] == {"first": 116, "last": 119}
    assert two["stages"]["stage2"]["seeds"] == {"first": 120, "last": 131}
    assert two["stages"]["validation"]["seeds"] == {"first": 300, "last": 331}

    s1, s2 = load_search(SEARCH), load_search(SEARCH2)
    assert [c.id for c in s2.cells] == [
        "S1-medium/N5/wedge/a5",
        "S1-medium/N10/wedge/a5",
        "S2/N5/wedge/a5",
        "S2/N10/wedge/a5",
        "S4/N5/wedge/a5/rg",
        "S4/N10/wedge/a5/rg",
        "S4-closed/N5/wedge/a5/rg",
        "S4-closed/N10/wedge/a5/rg",
    ]
    assert [c.id for c in s2.extra_cells] == ["S3-line/N10/wedge/a5/rg"]
    assert s2.cells[:6] == s1.cells  # round one's cells, plus the two closed cells
    assert (s2.sobol_seed, s2.per_method, s2.spaces, s2.keep) == (
        s1.sobol_seed,
        s1.per_method,
        s1.spaces,
        s1.keep,
    )
    assert s2.digest != s1.digest
    # no seed of round two was used in round one (100-115, 200-231)
    used = set(range(100, 116)) | set(range(200, 232))
    for first, last in s2.seeds.values():
        assert not used & set(range(first, last + 1))
    # the same 192 configurations (names and hashes) as round one
    e1, e2 = stage1(s1), stage1(s2)
    assert [(c.name, c.hash) for c in e2.configs] == [(c.name, c.hash) for c in e1.configs]
    assert len(e2.configs) == 192
    assert len(e2.configs) // 3 * len(e2.cells) * len(e2.seed_list) == 64 * 8 * 4


def test_trial_file_uses_stage1_configs():
    trial = load_experiment(ROOT / "configs/experiments/t17-trial.yaml")
    stage = {c.name: c for c in stage1(load_search(SEARCH)).configs}
    assert [c.name for c in trial.configs] == ["apf-13", "b4-17"]
    for c in trial.configs:
        assert (c.method, c.base, c.hash) == (
            stage[c.name].method,
            stage[c.name].base,
            stage[c.name].hash,
        )
    assert [c.id for c in trial.cells] == [
        "S4-closed/N5/wedge/a5/rg",
        "S4-closed/N10/wedge/a5/rg",
        "S4/N5/wedge/a5/rg",
    ]
    assert trial.seeds == (0, 7)
