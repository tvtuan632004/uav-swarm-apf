"""T16 tuning stages, score and statistics against hand-computed values (spec §3-5)."""

from __future__ import annotations

import copy
import math
from pathlib import Path

import numpy as np
import pytest
import yaml

from uavapf.experiments import ExperimentError, make_config, parse_experiment
from uavapf.experiments.report import cell_table, paired_table, write_report
from uavapf.experiments.spec import dump_yaml
from uavapf.experiments.stats import (
    bootstrap_mean_ci,
    config_score,
    holm,
    mcnemar_exact,
    median_formation_error,
    run_score,
    wilson_interval,
)
from uavapf.experiments.tuning import next_stage, parse_search, rank_stage, stage1, unit_points

ROOT = Path(__file__).resolve().parents[1]
SEARCH_FILE = ROOT / "configs" / "tuning" / "search.yaml"


def search_data() -> dict:
    return yaml.safe_load(SEARCH_FILE.read_text(encoding="utf-8"))


def row(config, cell, seed, outcome, af=1.0, ef=0.1, clear=1.0, sep=1.0, **extra):
    r = {
        "experiment": "x",
        "config": config,
        "config_hash": extra.pop("config_hash", "h-" + config),
        "method": extra.pop("method", "apf"),
        "cell": cell,
        "seed": seed,
        "outcome": outcome,
        "arrived_fraction": None if outcome == "error" else af,
        "formation_error": None if outcome == "error" else ef,
        "min_clearance": None if outcome == "error" else clear,
        "min_separation": None if outcome == "error" else sep,
        "git_commit": "c",
        "git_dirty": False,
    }
    return r | extra


# ---------------------------------------------------------------- score


def test_run_score_hand_values():
    assert run_score(row("a", "c", 0, "success", af=1.0)) == 1.0
    assert run_score(row("a", "c", 0, "timeout", af=0.6)) == pytest.approx(0.3)
    assert run_score(row("a", "c", 0, "collision", af=1.0)) == -1.0
    assert run_score(row("a", "c", 0, "error")) == -1.0


def test_config_score_is_mean_over_cells_of_mean_over_seeds():
    rows = [
        row("a", "A", 0, "success", af=1.0),  # 1.0
        row("a", "A", 1, "timeout", af=0.6),  # 0.3   -> cell A 0.65
        row("a", "A", 2, "timeout", af=0.6),  # 0.3   -> (1 + 0.3 + 0.3)/3 = 0.5333
        row("a", "B", 0, "collision"),  # -1
        row("a", "B", 1, "error"),  # -1          -> cell B -1
    ]
    # cell A has 3 seeds, cell B 2: (0.5333 + (-1)) / 2, not the mean of the 5 runs
    assert config_score(rows, ["A", "B"]) == pytest.approx((1.6 / 3 - 1) / 2)
    with pytest.raises(ValueError, match="no rows"):
        config_score(rows, ["A", "B", "C"])


def test_median_formation_error_uses_success_and_timeout_only():
    rows = [
        row("a", "A", 0, "success", ef=0.1),
        row("a", "A", 1, "timeout", ef=0.5),
        row("a", "A", 2, "timeout", ef=0.3),
        row("a", "A", 3, "collision", ef=0.0),
        row("a", "A", 4, "error"),
    ]
    assert median_formation_error(rows) == pytest.approx(0.3)
    assert median_formation_error(rows[3:]) == math.inf


# ---------------------------------------------------------------- Wilson, McNemar, Holm


def test_wilson_hand_values():
    # 12/16: p = 0.75, z^2/n = 0.240091, centre 0.870046/1.240091 = 0.701602,
    # half 1.580502 * sqrt(0.0117188 + 0.0037514) = 0.196584 -> (0.50502, 0.89819)
    lo, hi = wilson_interval(12, 16)
    assert lo == pytest.approx(0.50502, abs=2e-5) and hi == pytest.approx(0.89819, abs=2e-5)
    assert wilson_interval(0, 10) == pytest.approx((0.0, 0.27753), abs=2e-5)
    assert wilson_interval(10, 10) == pytest.approx((0.72247, 1.0), abs=2e-5)
    assert all(math.isnan(x) for x in wilson_interval(0, 0))


@pytest.mark.parametrize(
    ("b", "c", "p"),
    [
        (1, 6, 16 / 128),  # 2 (C(7,0) + C(7,1)) / 2^7
        (6, 1, 16 / 128),
        (0, 5, 2 / 32),
        (2, 10, 2 * (1 + 12 + 66) / 4096),
        (3, 3, 1.0),  # 2 * 42/64 > 1 -> 1
        (0, 0, 1.0),
    ],
)
def test_mcnemar_exact_hand_values(b, c, p):
    assert mcnemar_exact(b, c) == pytest.approx(p, rel=1e-12)


def test_holm_hand_values():
    # sorted 0.005 (x4 = 0.02), 0.01 (x3 = 0.03), 0.03 (x2 = 0.06), 0.04 (x1, max -> 0.06)
    assert holm([0.01, 0.04, 0.03, 0.005]) == pytest.approx([0.03, 0.06, 0.06, 0.02])
    assert holm([0.5, 0.6]) == pytest.approx([1.0, 1.0])
    out = holm([0.02, math.nan, 0.04])
    assert out[0] == pytest.approx(0.04) and math.isnan(out[1]) and out[2] == pytest.approx(0.04)


def test_bootstrap_ci():
    d = [-0.4, 0.2, 0.8, 0.0, 0.2]
    lo, hi = bootstrap_mean_ci(d)
    assert lo < np.mean(d) < hi
    assert bootstrap_mean_ci(d) == (lo, hi)  # fixed seed
    assert bootstrap_mean_ci([0.25] * 7) == pytest.approx((0.25, 0.25))
    assert bootstrap_mean_ci([0.3]) == (0.3, 0.3)
    assert all(math.isnan(x) for x in bootstrap_mean_ci([]))


# ---------------------------------------------------------------- report tables


def report_rows():
    ref = {
        0: row("r", "c1", 0, "success"),
        1: row("r", "c1", 1, "success", af=1.0),
        2: row("r", "c1", 2, "success"),
        3: row("r", "c1", 3, "timeout", af=0.8),
        4: row("r", "c1", 4, "collision", af=0.2),
    }
    oth = {
        1: row("o", "c1", 1, "timeout", af=0.6, ef=0.5),
        2: row("o", "c1", 2, "error"),
        3: row("o", "c1", 3, "success", af=1.0, ef=0.2),
        4: row("o", "c1", 4, "success", af=1.0, ef=0.3, clear=0.4),
        5: row("o", "c1", 5, "success", af=1.0, ef=0.4, sep=0.7),
    }
    extra = [row("r", "c2", 0, "success"), row("r", "c2", 1, "success")]
    return list(ref.values()) + list(oth.values()) + extra


def test_paired_table_accounting():
    table = paired_table(report_rows(), "r")
    c1 = next(p for p in table if p["cell"] == "c1")
    # common seeds 1-4; seed 2 has an error; seeds 0 and 5 are on one side only
    assert (c1["n_pairs"], c1["n_missing"], c1["n_error_pairs"]) == (4, 2, 1)
    # T16a: the error counts as "not success": seeds 1, 2 reference only (b), 3, 4 config only (c)
    assert (c1["success_b"], c1["success_c"], c1["success_ref"], c1["success_cfg"]) == (2, 2, 2, 2)
    assert c1["p_success"] == pytest.approx(1.0)  # 2 * (1 + 4 + 6)/16 -> 1
    assert (c1["collision_b"], c1["collision_c"]) == (1, 0)  # error pair left out
    # T16a: the error counts as arrived 0 (seed 2: 0 - 1)
    assert c1["arrived_diff"] == pytest.approx((-0.4 - 1.0 + 0.2 + 0.8) / 4)
    c2 = next(p for p in table if p["cell"] == "c2")
    assert (c2["n_pairs"], c2["n_missing"], c2["n_error_pairs"]) == (0, 2, 0)
    assert math.isnan(c2["p_success"]) and math.isnan(c2["p_success_holm"])
    assert math.isnan(c2["arrived_diff"])
    with pytest.raises(ValueError, match="reference"):
        paired_table(report_rows(), "nobody")
    with pytest.raises(ValueError, match="duplicate"):
        paired_table(report_rows() + [row("o", "c1", 5, "success")], "r")


def test_cell_table_counts(tmp_path):
    table = cell_table(report_rows())
    o = next(t for t in table if t["config"] == "o")
    assert (o["n"], o["success"], o["collision"], o["timeout"], o["error"]) == (5, 3, 0, 1, 1)
    assert o["success_rate"] == pytest.approx(0.6)
    assert (o["success_ci_low"], o["success_ci_high"]) == pytest.approx(wilson_interval(3, 5))
    assert o["arrived_fraction"] == pytest.approx((0.6 + 0 + 1 + 1 + 1) / 5)  # T16a: error = 0
    assert o["median_formation_error"] == pytest.approx(0.35)
    assert (o["min_clearance"], o["min_separation"]) == (0.4, 0.7)
    paths = write_report(report_rows(), "r", tmp_path, "rep")
    assert [p.name for p in paths] == ["rep_cells.csv", "rep_paired.csv", "rep_report.md"]
    text = paths[-1].read_text(encoding="utf-8")
    assert "## c1" in text and "Paired comparison" in text and "Provenance" in text


# ---------------------------------------------------------------- search file and Sobol


def test_search_file_matches_the_protocol():
    s = parse_search(search_data())
    assert s.per_method == 64
    ranges = {
        sp.method: {d.name: (d.kind, d.low, d.high, d.choices) for d in sp.dims} for sp in s.spaces
    }
    log, lin = "log", "linear"
    assert ranges["apf"] == {
        "eta": (log, 0.1, 3.0, ()),
        "rho0": (lin, 1.0, 3.0, ()),
        "goal_cap": (log, 0.75, 4.0, ()),
        "attraction_cap": (lin, 1.0, 4.0, ()),
        "kg": (log, 0.3, 3.0, ()),
        "kr": (log, 0.03, 0.3, ()),
        "kd": (lin, 1.0, 2.5, ()),
    }
    assert ranges["b4"] == {
        "barrier": ("choice", 0.0, 0.0, ("hocbf", "braking")),
        "k1": (log, 0.5, 5.0, ()),
        "k2": (log, 0.5, 5.0, ()),
        "gamma": (log, 0.3, 3.0, ()),
        "obstacle_margin": (lin, 0.05, 0.3, ()),
        "deadlock_gain": (lin, 0.0, 3.0, ()),
        "attraction_cap": (lin, 1.0, 4.0, ()),
        "k_track": (lin, 1.0, 2.5, ()),
    }
    assert ranges["b1"] == {
        "ka": (log, 0.5, 2.0, ()),
        "eta": (log, 0.03, 3.0, ()),
        "rho0": (lin, 1.0, 3.0, ()),
        "kd": (lin, 1.0, 3.0, ()),
    }
    b4 = next(sp for sp in s.spaces if sp.method == "b4")
    assert b4.tied == (("pair_margin", "obstacle_margin"),)
    assert {sp.method: sp.base for sp in s.spaces} == {
        "apf": "proposed",
        "b1": "defaults",
        "b4": "defaults",
    }
    assert [c.id for c in s.cells] == [
        "S1-medium/N5/wedge/a5",
        "S1-medium/N10/wedge/a5",
        "S2/N5/wedge/a5",
        "S2/N10/wedge/a5",
        "S4/N5/wedge/a5/rg",
        "S4/N10/wedge/a5/rg",
    ]
    assert [c.id for c in s.extra_cells] == ["S3-line/N10/wedge/a5/rg"]
    assert dict(s.seeds) == {"stage1": (100, 103), "stage2": (104, 115), "validation": (200, 231)}
    assert dict(s.keep) == {"stage2": 8, "validation": 1}


def test_stage1_is_reproducible_and_seed_dependent():
    text = dump_yaml(stage1(parse_search(search_data())).to_yaml())
    assert text == dump_yaml(stage1(parse_search(search_data())).to_yaml())
    other = search_data() | {"sobol_seed": 7}
    assert dump_yaml(stage1(parse_search(other)).to_yaml()) != text
    assert parse_experiment(yaml.safe_load(text)).configs[5].name == "apf-05"  # round trip


def test_stage1_defaults_ranges_and_budget():
    s = parse_search(search_data())
    exp = stage1(s)
    by_method = {}
    for c in exp.configs:
        by_method.setdefault(c.method, []).append(c)
    assert {m: len(v) for m, v in by_method.items()} == {"apf": 64, "b1": 64, "b4": 64}
    assert len(exp.cells) == 6 and exp.seed_list == [100, 101, 102, 103]
    assert by_method["apf"][0].params == make_config("x", "apf", "proposed").params
    assert by_method["b1"][0].params == make_config("x", "b1").params
    assert by_method["b4"][0].params == make_config("x", "b4").params
    for space in s.spaces:
        configs = by_method[space.method]
        assert all(not c.overrides for c in configs[:1])
        for c in configs[1:]:
            p = dict(c.overrides)
            for d in space.dims:
                if d.kind == "choice":
                    assert p[d.name] in d.choices
                else:
                    assert d.low <= p[d.name] <= d.high
            for name, src in space.tied:
                assert p[name] == p[src]
        assert len({c.hash for c in configs}) == 64
    braking = sum(dict(c.overrides)["barrier"] == "braking" for c in by_method["b4"][1:])
    assert braking in (31, 32)  # one Sobol point (0) is replaced by the default


def test_unit_points_are_stratified():
    s = parse_search(search_data())
    exp = stage1(s)
    for space in s.spaces:
        u = unit_points(space, s.sobol_seed, 64)
        configs = [c for c in exp.configs if c.method == space.method]
        for k in (1, 2, 63):  # config k uses Sobol point k (point 0 is dropped)
            got = dict(configs[k].overrides)
            assert got == {d.name: d.value(float(u[k, j])) for j, d in enumerate(space.dims)} | {
                a: got[b] for a, b in space.tied
            }
        assert u.shape == (64, len(space.dims))
        strata = np.floor(u[1:] * 64).astype(int)  # configs 1-63
        for j in range(u.shape[1]):
            assert len(set(strata[:, j])) == 63


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["stages"]["validation"]["seeds"].update(last=1000),
        lambda d: d["stages"]["stage2"]["seeds"].update(first=103),
        lambda d: d["methods"]["apf"]["space"].update(etaa={"low": 1, "high": 2}),
        lambda d: d["methods"]["apf"]["space"].update(eta={"low": 0, "high": 2, "log": True}),
        lambda d: d["methods"]["b4"]["space"].update(pair_margin={"same_as": "k9"}),
        lambda d: d.update(configs_per_method=48),
        lambda d: d.update(colour="red"),
        lambda d: d["stages"]["stage2"].update(keep=100),
        lambda d: d["methods"].update(b2={"space": {"x": {"low": 0, "high": 1}}}),
    ],
)
def test_invalid_search_rejected(change):
    data = copy.deepcopy(search_data())
    change(data)
    with pytest.raises(ExperimentError):
        parse_search(data)


# ---------------------------------------------------------------- stage selection


def small_search() -> dict:
    data = copy.deepcopy(search_data())
    data["configs_per_method"] = 8
    data["cells"] = data["cells"][:2]
    data["stages"]["stage2"]["keep"] = 2
    return data


def synthetic_rows(exp, good=(3, 5), best_ef=5):
    """Configs ``good`` succeed everywhere (score 1); config ``best_ef`` has the lowest e_F."""
    rows = []
    for c in exp.configs:
        k = int(c.name.split("-")[1])
        for cell in exp.cells:
            for seed in exp.seed_list:
                if k in good:
                    r = row(c.name, cell.id, seed, "success", ef=0.1 if k == best_ef else 0.2)
                else:
                    r = row(c.name, cell.id, seed, "timeout", af=k / 10)
                rows.append(r | {"config_hash": c.hash, "method": c.method})
    return rows


def test_stage2_and_validation_selection():
    s = parse_search(small_search())
    exp1 = stage1(s)
    rows = synthetic_rows(exp1)
    exp2, ranking = next_stage(s, "stage2", exp1, rows)
    assert exp2.name == "tuning-stage2" and exp2.seed_list == list(range(104, 116))
    names = [c.name for c in exp2.configs]
    assert names == ["apf-5", "apf-3", "b1-5", "b1-3", "b4-5", "b4-3"]  # tie -> lower e_F
    top = [r for r in ranking if r["rank"] == 1]
    assert [r["config"] for r in top] == ["apf-5", "b1-5", "b4-5"]
    assert all(r["score"] == pytest.approx(1.0) for r in top)
    assert exp2.configs[0].hash == next(c for c in exp1.configs if c.name == "apf-5").hash

    val, _ = next_stage(s, "validation", exp2, synthetic_rows(exp2))
    assert [c.name for c in val.configs] == ["apf-0", "apf-5", "b1-0", "b1-5", "b4-0", "b4-5"]
    assert val.seed_list == list(range(200, 232))
    assert [c.id for c in val.cells][-1] == "S3-line/N10/wedge/a5/rg"


def test_exact_tie_prefers_the_earlier_config():
    s = parse_search(small_search())
    exp1 = stage1(s)
    exp2, _ = next_stage(s, "stage2", exp1, synthetic_rows(exp1, good=(0, 6), best_ef=None))
    assert [c.name for c in exp2.configs][:2] == ["apf-0", "apf-6"]


def test_incomplete_stage_is_refused():
    s = parse_search(small_search())
    exp1 = stage1(s)
    rows = synthetic_rows(exp1)
    with pytest.raises(ValueError, match="1 of .* rows missing"):
        rank_stage(exp1, rows[1:])
    stale = [r | {"config_hash": "old"} if r["config"] == "b1-2" else r for r in rows]
    with pytest.raises(ValueError, match="missing"):
        next_stage(s, "stage2", exp1, stale)
