import math
from pathlib import Path

import pytest

from uavapf.experiments import RunnerError, load_experiment, run_experiment
from uavapf.experiments.report import cell_table, paired_table, pooled_comparison, write_report

EXPERIMENTS = Path(__file__).resolve().parents[1] / "configs" / "experiments"
HASHES = {  # T19 (D024): apf-13-cap and b2-28 added
    "apf-13-cap": "69716de551560b20",
    "apf-13": "c85adca1ad9f0842",
    "b1-48": "19de63396dc55949",
    "b2-28": "4129e57011f9bfcb",
    "b4-17": "74667b54203b58f9",
}
ABLATIONS = {
    "no-gyro": ("kg", 0),
    "relative-gyro": ("gyro_frame", "relative"),
    "uncapped-goal": ("goal_cap", math.inf),
    "uncapped-attraction": ("attraction_cap", math.inf),
    "relative-obstacle-damping": ("obstacle_damping", "relative"),
    "no-hessian-damping": ("kr", 0),
    "cap-no-gyro": ("kg", 0),  # T19: variants of apf-13-cap
    "cap-no-hessian-damping": ("kr", 0),
}


@pytest.mark.parametrize(
    ("name", "n_runs", "names"),
    [
        ("main-core", 4500, set(HASHES)),
        ("main-ablation", 5000, {"apf-13", "apf-13-cap", *(f"apf-13-{k}" for k in ABLATIONS)}),
        ("main-amax", 4000, set(HASHES)),
        ("main-scale", 2000, set(HASHES)),
        ("main-unsat", 500, {"apf-13"}),
    ],
)
def test_main_freeze(name, n_runs, names, tmp_path, monkeypatch):
    monkeypatch.setenv("UAVAPF_RESULTS", str(tmp_path))
    exp = load_experiment(EXPERIMENTS / f"{name}.yaml")
    assert exp.name == name
    assert list(exp.seed_list) == list(range(1000, 1100))
    assert len(exp.configs) * len(exp.cells) * len(exp.seed_list) == n_runs
    assert {c.name for c in exp.configs} == names
    assert {c.name: c.hash for c in exp.configs if c.name in HASHES} == {
        name: HASHES[name] for name in names & HASHES.keys()
    }
    assert all(c.formation == "wedge" for c in exp.cells)
    assert all(c.random_geometry == (c.scenario in {"S3", "S4"}) for c in exp.cells)
    with pytest.raises(RunnerError, match="seeds >= 1000 are reserved"):
        run_experiment(exp, allow_dirty=True)
    assert not list(tmp_path.iterdir())


def test_ablation_changes_exactly_one_option():
    # T19: the parent of apf-13-cap-<x> is apf-13-cap, of every other apf-13-<x> apf-13.
    variants = {c.name: c for c in load_experiment(EXPERIMENTS / "main-ablation.yaml").configs}
    parents = {name: variants.pop(name) for name in ("apf-13", "apf-13-cap")}
    for variant in variants.values():
        kind = variant.name.removeprefix("apf-13-")
        candidate = parents["apf-13-cap" if kind.startswith("cap-") else "apf-13"]
        key, value = ABLATIONS[kind]
        assert candidate.params_dict()[key] != value
        assert candidate.base == variant.base == "proposed"
        assert candidate.method == variant.method == "apf"
        assert variant.params_dict() == {**candidate.params_dict(), key: value}


def row(config, cell, seed, outcome, metric=1.0, **passage):
    if outcome == "error":
        metric = None
    return dict(
        config=config,
        cell=cell,
        seed=seed,
        outcome=outcome,
        experiment="synthetic",
        method="apf",
        config_hash=config,
        arrived_fraction=1.0 if metric is not None else None,
        formation_error=metric,
        completion_time=metric,
        min_clearance=metric,
        min_separation=metric,
        control_effort=metric,
        rms_jerk=metric,
        **passage,
    )


def test_s4_and_joint_success_summary(tmp_path):
    rows = [
        row("r", "S4", 1, "success", 1, s4_through=4, s4_around=1, s4_never=0),
        row("o", "S4", 1, "success", 3, s4_through=5, s4_around=0, s4_never=0),
        row("r", "S4", 2, "success", 10, s4_through=3, s4_around=0, s4_never=2),
        row("o", "S4", 2, "error"),
        row("r", "S1", 1, "collision"),
        row("o", "S1", 1, "error", s4_through=None),
    ]
    s4, _, s1, empty = cell_table(rows)
    assert [s4[k] for k in ("s4_through", "s4_around", "s4_never")] == [7, 1, 2]
    assert s1["s4_through"] is None
    assert 0 < s1["collision_ci_low"] < s1["collision_ci_high"] == 1
    assert empty["collision_n"] == 0 and math.isnan(empty["collision_ci_low"])
    joint, failed = paired_table(rows, "r")
    assert joint["n_error_pairs"] == joint["n_joint_success"] == 1
    for metric in (
        "formation_error",
        "completion_time",
        "min_clearance",
        "control_effort",
        "rms_jerk",
    ):
        assert [joint[f"median_{metric}_{key}"] for key in ("ref", "cfg", "diff")] == [1, 3, 2]
    assert failed["n_joint_success"] == 0
    assert math.isnan(failed["median_formation_error_diff"])
    paths = write_report(rows, "r", tmp_path, "test", pool_config="o", pool_cells=["S4"])
    report = paths[-1].read_text(encoding="utf-8")
    assert "7/1/2" in report and "p raw | p Holm" in report
    assert "1.000 / 3.000 / 2.000" in report and "Pooled success comparison" in report


def test_pool_resamples_whole_seeds():
    # Every seed has one win and one loss across the two cells, hence a point CI.
    rows = [
        row(config, cell, seed, "success" if success else "error")
        for cell, winner in (("c1", "o"), ("c2", "r"))
        for seed in (1, 2)
        for config in ("r", "o")
        for success in ((config == winner) == (seed == 1),)
    ]
    rows.append(row("r", "c1", 3, "success"))
    pool = pooled_comparison(rows, "r", "o", ["c1", "c2"])
    assert pool["n_seeds"] == 2 and pool["n_pairs"] == 4 and pool["n_missing"] == 1
    assert pool["config_only"] == pool["reference_only"] == 2 and pool["p_success"] == 1
    assert pool["success_diff"] == pool["success_diff_ci_low"] == pool["success_diff_ci_high"] == 0
    with pytest.raises(ValueError, match="no common seeds"):
        pooled_comparison(rows, "r", "o", ["missing"])
