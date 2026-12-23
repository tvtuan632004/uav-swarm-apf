"""T16a: rounded ranking ties, duplicate rows, dirty-tree refusal, parameters reaching the
controller, previous-stage checks of make_tuning (spec: docs/specs/T16-runner-tuning.md §6).

No simulation runs here: the controller test stops ``simulate`` before the first step.
"""

from __future__ import annotations

import dataclasses
import importlib.util
import json
from fractions import Fraction
from pathlib import Path

import pytest
import yaml

from uavapf.experiments import (
    DirtyTreeError,
    ExperimentError,
    MixedResultsError,
    load_experiment,
    make_config,
    parse_experiment,
    plan_experiment,
    read_rows,
    results_path,
    run_experiment,
)
from uavapf.experiments import runner as runner_mod
from uavapf.experiments.spec import method_defaults, parse_cell, resolve_params
from uavapf.experiments.stats import config_score, run_score
from uavapf.experiments.tuning import load_search, rank_stage

ROOT = Path(__file__).resolve().parents[1]
CLEAN = {
    "git_commit": "c0ffee",
    "git_dirty": False,
    "package_version": "t",
    "dependency_versions": {},
}
DIRTY = CLEAN | {"git_dirty": True}
CELL = {"scenario": "S5", "variant": "swap", "n": 2, "a_max": 5, "dt": 0.05}
CELL_ID = "S5-swap/N2/wedge/a5/dt0.05"


@pytest.fixture
def results(tmp_path, monkeypatch):
    monkeypatch.setenv("UAVAPF_RESULTS", str(tmp_path / "res"))
    return tmp_path / "res"


def load_script(name: str):
    spec = importlib.util.spec_from_file_location(f"t16a_{name}", ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fake_run(job):  # picklable, instant
    return runner_mod.error_row(job, "fake", 0.0)


def row(cfg, seed, outcome, af=1.0, ef=0.1, **extra) -> dict:
    return {
        "config": cfg.name,
        "config_hash": cfg.hash,
        "method": cfg.method,
        "cell": CELL_ID,
        "seed": seed,
        "outcome": outcome,
        "arrived_fraction": af,
        "formation_error": ef,
        "git_commit": "c0ffee",
        "git_dirty": False,
    } | extra


def two_config_experiment(seeds=(50, 53)):
    return parse_experiment(
        {
            "name": "t16a-rank",
            "seeds": {"first": seeds[0], "last": seeds[1]},
            "configs": [{"name": "p", "method": "b1"}, {"name": "q", "method": "b1"}],
            "cells": [CELL],
        }
    )


# ---------------------------------------------------------------- 1. ranking ties


def test_equal_exact_scores_tie_and_lower_formation_error_wins():
    exp = two_config_experiment()
    p, q = exp.configs
    seeds = exp.seed_list
    # same four runs (two collisions, one success, one timeout with 1 of 5 arrived) per config,
    # in another seed order: the float sums differ, the exact scores do not
    runs_p = [("collision", 0.0, 9.0), ("collision", 0.0, 9.0), ("timeout", 0.2, 0.5)]
    runs_p += [("success", 1.0, 0.7)]  # median e_F 0.6
    runs_q = [("collision", 0.0, 9.0), ("collision", 0.0, 9.0), ("success", 1.0, 0.1)]
    runs_q += [("timeout", 0.2, 0.3)]  # median e_F 0.2
    rows = [row(p, s, o, af, ef) for s, (o, af, ef) in zip(seeds, runs_p, strict=True)]
    rows += [row(q, s, o, af, ef) for s, (o, af, ef) in zip(seeds, runs_q, strict=True)]

    score_p = config_score([r for r in rows if r["config"] == "p"], [CELL_ID])
    score_q = config_score([r for r in rows if r["config"] == "q"], [CELL_ID])
    assert score_p > score_q  # float noise favours p, and p is also first in the file

    def exact(cfg):  # 0.5 * success + 0.5 * k/5, or -1; exact rational arithmetic
        vals = [Fraction(run_score(r)).limit_denominator(100) for r in rows if r["config"] == cfg]
        return sum(vals) / len(vals)

    assert exact("p") == exact("q") == Fraction(-9, 40)

    ranking = rank_stage(exp, rows)
    assert [(r["config"], r["rank"]) for r in ranking] == [("q", 1), ("p", 2)]
    assert ranking[0]["score"] == ranking[1]["score"] == -0.225  # stored rounded
    assert ranking[0]["median_formation_error"] == pytest.approx(0.2)


def test_rounding_keeps_real_differences():
    exp = two_config_experiment()
    p, q = exp.configs
    rows = [row(p, s, "timeout", af=0.8, ef=0.1) for s in exp.seed_list]
    rows += [row(q, s, "timeout", af=1.0, ef=0.9) for s in exp.seed_list]
    ranking = rank_stage(exp, rows)  # q scores 0.5 > p 0.4 despite its higher e_F
    assert [r["config"] for r in ranking] == ["q", "p"]


# ---------------------------------------------------------------- 2. duplicate rows


def test_rank_stage_refuses_duplicate_rows():
    exp = two_config_experiment()
    p, q = exp.configs
    rows = [row(c, s, "success") for c in (p, q) for s in exp.seed_list]
    rank_stage(exp, rows)
    with pytest.raises(ValueError, match="duplicate"):
        rank_stage(exp, rows + [dict(rows[0])])
    with pytest.raises(ValueError, match="duplicate"):  # a stale hash is still a duplicate
        rank_stage(exp, rows + [rows[0] | {"config_hash": "old"}])


# ---------------------------------------------------------------- 3. dirty tree


def small_experiment():
    return parse_experiment(
        {
            "name": "t16a-dirty",
            "seeds": {"first": 50, "last": 51},
            "configs": [{"name": "a", "method": "b1"}],
            "cells": [CELL],
        }
    )


def test_dirty_or_unknown_tree_is_refused(results):
    exp = small_experiment()
    for prov in (DIRTY, CLEAN | {"git_dirty": None, "git_commit": "unknown"}):
        with pytest.raises(DirtyTreeError, match="--allow-dirty"):
            run_experiment(exp, prov=prov, run_fn=fake_run)
        with pytest.raises(DirtyTreeError):
            plan_experiment(exp, prov)
    assert not results_path(exp.name).exists()
    plan, n = run_experiment(exp, prov=DIRTY, run_fn=fake_run, allow_dirty=True)
    assert n == 2 and all(r["git_dirty"] is True for r in read_rows(plan.path)[0])


def test_stored_dirty_rows_are_refused_and_commit_check_stays(results):
    exp = small_experiment()
    run_experiment(exp, prov=DIRTY, run_fn=fake_run, allow_dirty=True)
    more = parse_experiment(
        {
            "name": "t16a-dirty",
            "seeds": {"first": 50, "last": 53},
            "configs": [{"name": "a", "method": "b1"}],
            "cells": [CELL],
        }
    )
    with pytest.raises(DirtyTreeError, match="stored rows"):
        run_experiment(more, prov=CLEAN, run_fn=fake_run)
    _, n = run_experiment(more, prov=CLEAN, run_fn=fake_run, allow_dirty=True)
    assert n == 2
    with pytest.raises(MixedResultsError, match="commit"):  # --allow-dirty is not --allow-mixed
        run_experiment(more, prov=DIRTY | {"git_commit": "beef"}, run_fn=fake_run, allow_dirty=True)


def test_cli_refuses_a_dirty_tree(results, tmp_path, capsys, monkeypatch):
    cli = load_script("run_experiment")
    monkeypatch.setattr(cli, "provenance", lambda: DIRTY)
    f = tmp_path / "e.yaml"
    f.write_text(yaml.safe_dump(small_experiment().to_yaml()), encoding="utf-8")
    assert cli.main([str(f), "--dry-run"]) == 1
    assert "--allow-dirty" in capsys.readouterr().err
    assert cli.main([str(f), "--dry-run", "--allow-dirty"]) == 0
    assert "warning (--allow-dirty)" in capsys.readouterr().out


# ---------------------------------------------------------------- 5. parameters reach controllers


class Stop(Exception):
    pass


def captured_controller(monkeypatch, cfg, cell):
    def fake_simulate(ctrl, *args, **kwargs):
        raise Stop(ctrl)

    monkeypatch.setattr(runner_mod, "simulate", fake_simulate)
    with pytest.raises(Stop) as info:
        runner_mod.simulate_job(runner_mod.Job("x", cfg, cell, 3))
    return info.value.args[0]


def tuned_overrides(space) -> dict:
    """A value for every searched parameter that differs from the method's base value."""
    base = resolve_params(space.method, space.base, {})
    out = {}
    for d in space.dims:
        if d.kind == "choice":
            out[d.name] = next(c for c in d.choices if c != base[d.name])
        else:
            out[d.name] = next(v for v in (d.value(0.73), d.value(0.31)) if v != base[d.name])
    out |= {name: out[src] for name, src in space.tied}
    return out


@pytest.mark.parametrize("method", ["apf", "b1", "b4"])
def test_every_tuned_parameter_reaches_the_controller(monkeypatch, method):
    search = load_search(ROOT / "configs" / "tuning" / "search.yaml")
    space = next(sp for sp in search.spaces if sp.method == method)
    overrides = tuned_overrides(space)
    if method == "apf":  # the two law options are not searched; check them too
        overrides |= {"obstacle_damping": "relative", "gyro_frame": "relative"}
    cfg = make_config(f"{method}-t", method, space.base, overrides)
    base = resolve_params(method, space.base, {})
    assert all(cfg.params_dict()[k] != base[k] for k in overrides)  # a dropped one shows

    cell = parse_cell({"scenario": "S2", "n": 2, "a_max": 5, "dt": 0.05})  # moving reference
    ctrl = captured_controller(monkeypatch, cfg, cell)
    params = cfg.params_dict()
    law = {k: params.pop(k) for k in ("obstacle_damping", "gyro_frame") if k in params}
    got = dataclasses.asdict(ctrl.config)
    if method == "b4":
        params["d_min"] = 0.5  # fixed by the scenario
        assert ctrl.a_max == 5.0
    assert got == params  # every field, not only the searched ones
    assert set(got) == set(method_defaults(method)) - set(law)
    if method == "apf":
        assert (ctrl.obstacle_damping, ctrl.gyro_frame) == ("relative", "relative")


# ---------------------------------------------------------------- 6. make_tuning checks


def mini_search(description="t16a mini search") -> dict:
    return {
        "name": "t16a-mini",
        "description": description,
        "sobol_seed": 7,
        "configs_per_method": 2,
        "methods": {"b1": {"space": {"eta": {"low": 0.1, "high": 1.0, "log": True}}}},
        "cells": [CELL],
        "stages": {
            "stage1": {"seeds": {"first": 50, "last": 51}},
            "stage2": {"seeds": {"first": 52, "last": 53}, "keep": 1},
            "validation": {"seeds": {"first": 54, "last": 55}, "keep": 1},
        },
    }


def write_rows(exp, change=None) -> None:
    path = results_path(exp.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for i, (c, s) in enumerate((c, s) for c in exp.configs for s in exp.seed_list):
        r = row(c, s, "success") | {"experiment": exp.name}
        lines.append(json.dumps(change(i, r) if change else r))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_make_tuning_checks_the_previous_stage(results, tmp_path, capsys):
    cli = load_script("make_tuning")
    search_file, out = tmp_path / "search.yaml", tmp_path / "stages"
    search_file.write_text(yaml.safe_dump(mini_search()), encoding="utf-8")
    args = [str(search_file), "--out-dir", str(out)]
    assert cli.main([*args, "--stage", "1"]) == 0
    stage1 = load_experiment(out / "stage1.yaml")
    assert stage1.search_digest == load_search(search_file).digest
    capsys.readouterr()

    refusals = [
        (lambda i, r: r | {"git_dirty": True} if i == 1 else r, "dirty"),
        (lambda i, r: r | {"git_dirty": None} if i == 1 else r, "dirty"),
        (lambda i, r: r | {"git_commit": "beef"} if i == 2 else r, "2 commits"),
    ]
    for change, message in refusals:
        write_rows(stage1, change)
        assert cli.main([*args, "--stage", "2"]) == 1
        assert message in capsys.readouterr().err
        assert not (out / "stage2.yaml").exists()

    write_rows(stage1)
    search_file.write_text(yaml.safe_dump(mini_search("edited")), encoding="utf-8")
    assert cli.main([*args, "--stage", "2"]) == 1  # stage 1 was written from another digest
    assert "digest" in capsys.readouterr().err
    search_file.write_text(yaml.safe_dump(mini_search()), encoding="utf-8")
    old = yaml.safe_load((out / "stage1.yaml").read_text(encoding="utf-8"))
    old.pop("search_digest")  # a stage file written before T16a
    (out / "stage1.yaml").write_text(yaml.safe_dump(old, sort_keys=False), encoding="utf-8")
    assert cli.main([*args, "--stage", "2"]) == 1
    assert "(none)" in capsys.readouterr().err

    assert cli.main([*args, "--stage", "1", "--force"]) == 0
    assert cli.main([*args, "--stage", "2"]) == 0
    stage2 = load_experiment(out / "stage2.yaml")
    assert stage2.search_digest == stage1.search_digest
    write_rows(stage2, lambda i, r: r | {"git_commit": "beef"} if i == 0 else r)
    assert cli.main([*args, "--stage", "validation"]) == 1
    assert "2 commits" in capsys.readouterr().err
    write_rows(stage2)
    assert cli.main([*args, "--stage", "validation"]) == 0


def test_search_digest_key_in_experiment_files():
    data = small_experiment().to_yaml() | {"search_digest": "abc"}
    assert parse_experiment(data).search_digest == "abc"
    assert parse_experiment(data).to_yaml()["search_digest"] == "abc"
    assert "search_digest" not in small_experiment().to_yaml()
    with pytest.raises(ExperimentError, match="search_digest"):
        parse_experiment(data | {"search_digest": 3})


# ---------------------------------------------------------------- 4. errors in the report


def test_report_errors_count_as_failure_except_in_the_collision_test():
    from uavapf.experiments.report import cell_table, paired_table

    def rep(config, seed, outcome, af):
        return {
            "experiment": "x",
            "config": config,
            "config_hash": "h",
            "method": "b1",
            "cell": CELL_ID,
            "seed": seed,
            "outcome": outcome,
            "arrived_fraction": None if outcome == "error" else af,
            "formation_error": None if outcome == "error" else 0.1,
            "min_clearance": None if outcome == "error" else 1.0,
            "min_separation": None if outcome == "error" else 1.0,
        }

    rows = [rep("r", 0, "collision", 0.4), rep("o", 0, "error", None)]
    rows += [rep("r", 1, "success", 1.0), rep("o", 1, "collision", 0.2)]
    (p,) = paired_table(rows, "r")
    assert (p["n_pairs"], p["n_missing"], p["n_error_pairs"]) == (2, 0, 1)
    # collision: seed 0 (reference collision, config error) is left out -> b = 0, c = 1
    assert (p["collision_b"], p["collision_c"], p["collision_ref"]) == (0, 1, 0)
    # success: both pairs; the error is "not success" -> b = 1 (seed 1), c = 0
    assert (p["success_b"], p["success_c"]) == (1, 0)
    assert p["arrived_diff"] == pytest.approx(((0 - 0.4) + (0.2 - 1.0)) / 2)
    o = next(t for t in cell_table(rows) if t["config"] == "o")
    assert (o["error"], o["arrived_fraction"]) == (1, pytest.approx(0.1))  # (0 + 0.2) / 2
