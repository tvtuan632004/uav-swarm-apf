"""T16 runner: pilot-identical rows, resume, error rows, refusals, workers (spec §2, §5).

Spec: docs/specs/T16-runner-tuning.md. Runs use dt = 0.05 s and small cells to stay short.
"""

from __future__ import annotations

import importlib.util
import json
import math
import os
from pathlib import Path

import pytest

from uavapf.experiments import (
    TIMING_FIELDS,
    ExperimentError,
    Job,
    MixedResultsError,
    RunnerError,
    make_config,
    parse_experiment,
    plan_experiment,
    read_rows,
    results_path,
    run_experiment,
)
from uavapf.experiments import runner as runner_mod
from uavapf.experiments.spec import parse_cell

ROOT = Path(__file__).resolve().parents[1]
PROV = {
    "git_commit": "c0ffee",
    "git_dirty": False,
    "package_version": "test",
    "dependency_versions": {},
}
FAST = {"scenario": "S5", "variant": "swap", "n": 2, "a_max": 5, "dt": 0.05}
FAST2 = {"scenario": "S2", "n": 2, "a_max": 5, "dt": 0.05}


@pytest.fixture
def results(tmp_path, monkeypatch):
    monkeypatch.setenv("UAVAPF_RESULTS", str(tmp_path / "res"))
    return tmp_path / "res"


def experiment(**over) -> dict:
    data = {
        "name": "t16-test",
        "seeds": {"first": 0, "last": 1},
        "configs": [{"name": "a", "method": "apf"}],
        "cells": [FAST],
    }
    return data | over


def strip(rows):
    """Rows keyed by (config, cell, seed) without the timing fields."""
    out = {}
    for r in rows:
        out[(r["config"], r["cell"], r["seed"])] = {
            k: v for k, v in r.items() if k not in TIMING_FIELDS
        }
    return out


def fake_run(job):  # picklable, instant
    return runner_mod.error_row(job, "fake", 0.0)


def interrupt_on_seed_2(job):
    if job.seed == 2:
        raise KeyboardInterrupt
    return runner_mod.run_job(job)


def crash_on_seed_1(job):
    if job.seed == 1:
        os._exit(3)  # hard worker death, not an exception
    return fake_run(job)


def load_pilot():
    spec = importlib.util.spec_from_file_location("pilot_t16", ROOT / "scripts" / "pilot.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------- parsing and hashing


def test_cell_defaults_and_id():
    c = parse_cell({"scenario": "S4", "n": 5, "a_max": 5, "random_geometry": True})
    assert (c.variant, c.formation, c.dt) == (None, "wedge", None)
    assert c.id == "S4/N5/wedge/a5/rg"
    c = parse_cell({"scenario": "S1", "n": 10, "a_max": "inf", "dt": 0.05})
    assert c.variant == "medium" and c.a_max is None
    assert c.id == "S1-medium/N10/wedge/ainf/dt0.05"
    assert parse_cell({"scenario": "S3", "n": 3, "a_max": math.inf, "variant": "u"}).a_max is None


def test_full_params_and_hash():
    p = make_config("p", "apf", "proposed").params_dict()
    assert (p["goal_cap"], p["attraction_cap"]) == (1.5, 2.0)
    assert (p["obstacle_damping"], p["gyro_frame"]) == ("absolute", "absolute")
    d = make_config("d", "apf").params_dict()
    assert (d["goal_cap"], d["gyro_frame"], d["obstacle_damping"]) == (
        math.inf,
        "relative",
        "absolute",
    )
    assert {"ka", "eta", "rho0", "kd", "kr", "kg", "d_min", "m", "n"} <= set(d)
    # hash: independent of name, base spelling and int-vs-float; changes with the params
    a = make_config("x", "apf", "proposed", {"eta": 1})
    b = make_config("y", "apf", "proposed", {"eta": 1.0})
    assert a.hash == b.hash == make_config("z", "apf", "proposed").hash
    assert make_config("x", "apf", "proposed", {"eta": 0.5}).hash != a.hash
    assert make_config("x", "b4").hash != make_config("x", "b4", "defaults", {"k1": 2}).hash
    assert make_config("x", "b4", overrides={"max_iter": 10}).params_dict()["max_iter"] == 10


@pytest.mark.parametrize(
    "change",
    [
        {"extra": 1},
        {"configs": [{"name": "a", "method": "apf", "gain": 1}]},
        {"configs": [{"name": "a", "method": "apf", "params": {"etaa": 1}}]},
        {"configs": [{"name": "a", "method": "b1", "params": {"deadlock_gain": 1}}]},
        {"configs": [{"name": "a", "method": "apf", "params": {"d_min": 0.6}}]},
        {"configs": [{"name": "a", "method": "apf", "params": {"m": 3.0}}]},
        {"configs": [{"name": "a", "method": "apf", "params": {"eta": True}}]},
        {"configs": [{"name": "a", "method": "apf", "params": {"rho0": 0.4}}]},
        {"configs": [{"name": "a", "method": "b4", "base": "proposed"}]},
        {"configs": [{"name": "a", "method": "not_a_method"}]},
        {"configs": [{"name": "a", "method": "apf"}, {"name": "a", "method": "b1"}]},
        {"configs": [{"name": "a b", "method": "apf"}]},
        {"cells": [FAST | {"colour": "red"}]},
        {"cells": [FAST | {"variant": "groupz"}]},
        {"cells": [FAST | {"a_max": 0}]},
        {"cells": [FAST, dict(FAST)]},
        {"seeds": {"first": 3, "last": 1}},
        {"seeds": {"first": 0, "last": 1, "step": 2}},
    ],
)
def test_invalid_files_rejected(change):
    with pytest.raises(ExperimentError):
        parse_experiment(experiment(**change))


# ---------------------------------------------------------------- same rows as the pilot

PILOT_KEYS = (
    "outcome",
    "arrived_fraction",
    "success",
    "collided",
    "completion_time",
    "min_separation",
    "min_clearance",
    "formation_error",
    "control_effort",
    "rms_jerk",
    "saturation_fraction",
    "max_speed",
    "dt",
    "random_geometry",
    "n",
    "seed",
)


@pytest.mark.parametrize(
    ("config", "pilot_job"),
    [
        (
            ("apf", "proposed", {}),
            ("apf", "absolute", 1.5, "absolute", 2.0, "proposed", 0.0),
        ),
        (
            ("b1", "defaults", {}),
            ("b1", "absolute", math.inf, "relative", math.inf, "", 0.0),
        ),
        (
            ("b4", "defaults", {"deadlock_gain": 1.0}),
            ("b4", "absolute", math.inf, "relative", math.inf, "", 1.0),
        ),
    ],
)
def test_rows_match_pilot(config, pilot_job):
    method, damping, goal_cap, gyro, att_cap, preset, kp = pilot_job
    pilot = load_pilot()
    job = ("S4", None, method, 5, 3, 5.0, False, damping, goal_cap, gyro, att_cap, 0.05)
    expected = pilot.one_run((*job, preset, True, kp, "hocbf"))
    cell = parse_cell({"scenario": "S4", "n": 5, "a_max": 5, "random_geometry": True, "dt": 0.05})
    row = runner_mod.run_job(Job("x", make_config("c", *config), cell, 3))
    assert row["error"] == ""
    for key in PILOT_KEYS:
        assert row[key] == expected[key], key
    for key in ("solver_failures", "solver_inaccurate", "max_slack"):
        assert row[key] == (expected[key] if method == "b4" else None), key
    assert row["scenario"] == "S4" and row["a_max"] == 5.0 and row["method"] == method
    assert row["params"] == make_config("c", *config).params_dict()


# ---------------------------------------------------------------- resume, errors, refusals


def test_resume_after_interrupt_gives_same_rows(results, monkeypatch, tmp_path):
    exp = parse_experiment(experiment(seeds={"first": 0, "last": 3}))
    _, n = run_experiment(exp, prov=PROV)
    assert n == 4
    full, _ = read_rows(results_path(exp.name))

    monkeypatch.setenv("UAVAPF_RESULTS", str(tmp_path / "res2"))
    with pytest.raises(KeyboardInterrupt):
        run_experiment(exp, prov=PROV, run_fn=interrupt_on_seed_2)
    path = results_path(exp.name)
    assert len(read_rows(path)[0]) == 2
    with path.open("ab") as fh:  # a hard kill in the middle of a write
        fh.write(b'{"experiment": "t16-te')
    plan = plan_experiment(exp, PROV)
    assert plan.stored == 2 and plan.partial_bytes > 0 and len(plan.todo) == 2
    _, n = run_experiment(exp, prov=PROV)
    assert n == 2
    resumed, valid = read_rows(path)
    assert valid == path.stat().st_size  # the partial line is gone
    assert strip(resumed) == strip(full)
    assert run_experiment(exp, prov=PROV)[1] == 0  # nothing left to do


def test_error_row_does_not_stop_the_batch(results):
    bad = {"scenario": "S4", "n": 2, "a_max": 5, "random_geometry": True, "dt": 0.05}
    exp = parse_experiment(
        experiment(
            configs=[{"name": "k", "method": "b1"}],
            cells=[bad, FAST2],
            seeds={"first": 0, "last": 0},
        )
    )
    _, n = run_experiment(exp, prov=PROV)
    assert n == 2
    rows = {r["cell"]: r for r in read_rows(results_path(exp.name))[0]}
    err = rows["S4/N2/wedge/a5/rg/dt0.05"]
    assert err["outcome"] == "error" and err["success"] is False
    assert err["error"].startswith("ValueError:") and "corridor" in err["error"]
    assert err["arrived_fraction"] is None and err["formation_error"] is None
    assert err["git_commit"] == "c0ffee" and err["params"]["kd"] == 1.5
    assert rows["S2/N2/wedge/a5/dt0.05"]["outcome"] in ("success", "collision", "timeout")
    assert run_experiment(exp, prov=PROV)[1] == 0  # error rows count as finished


def test_mixed_commit_and_changed_hash_are_refused(results):
    exp = parse_experiment(experiment())
    run_experiment(exp, prov=PROV, run_fn=fake_run)
    other = PROV | {"git_commit": "beef"}
    with pytest.raises(MixedResultsError, match="commit"):
        run_experiment(exp, prov=other, run_fn=fake_run)
    plan, n = run_experiment(exp, prov=other, run_fn=fake_run, allow_mixed=True)
    assert n == 0 and plan.mixed

    changed = parse_experiment(
        experiment(configs=[{"name": "a", "method": "apf", "params": {"eta": 0.5}}])
    )
    with pytest.raises(MixedResultsError, match="hash"):
        run_experiment(changed, prov=PROV, run_fn=fake_run)
    plan, n = run_experiment(changed, prov=PROV, run_fn=fake_run, allow_mixed=True)
    assert n == 2  # the changed config runs again under its new hash
    # adding a config or seeds to the same file is not "mixed"
    more = parse_experiment(
        experiment(configs=[{"name": "a", "method": "apf"}, {"name": "b", "method": "b1"}])
    )
    assert len(plan_experiment(more, PROV, allow_mixed=True).todo) == 2


def test_final_seeds_need_flag(results):
    exp = parse_experiment(experiment(seeds={"first": 998, "last": 1001}))
    with pytest.raises(RunnerError, match="--final"):
        run_experiment(exp, prov=PROV, dry_run=True)
    plan, n = run_experiment(exp, prov=PROV, dry_run=True, final=True)
    assert n == 0 and len(plan.todo) == 4
    assert not results_path(exp.name).exists()  # dry run writes nothing


def test_corrupt_middle_line_is_an_error(results):
    path = results_path("t16-test")
    path.parent.mkdir(parents=True)
    path.write_bytes(b'{"a": 1}\nnot json\n{"b": 2}\n')
    with pytest.raises(RunnerError, match="corrupt line 2"):
        read_rows(path)


def test_rows_are_json_with_provenance(results):
    exp = parse_experiment(experiment(seeds={"first": 0, "last": 0}))
    run_experiment(exp, prov=PROV)
    line = results_path(exp.name).read_text(encoding="utf-8").splitlines()[0]
    row = json.loads(line)
    for key in ("config", "config_hash", "cell", "seed", "outcome", "arrived_fraction", "params"):
        assert key in row
    for key, value in PROV.items():
        assert row[key] == value
    assert row["config_hash"] == exp.configs[0].hash


# ---------------------------------------------------------------- workers


def test_one_and_two_workers_give_identical_rows(results, monkeypatch, tmp_path):
    exp = parse_experiment(
        experiment(
            configs=[{"name": "a", "method": "apf"}, {"name": "q", "method": "b4"}],
            cells=[FAST, FAST2],
        )
    )
    run_experiment(exp, prov=PROV, workers=1)
    one, _ = read_rows(results_path(exp.name))
    monkeypatch.setenv("UAVAPF_RESULTS", str(tmp_path / "res2"))
    _, n = run_experiment(exp, prov=PROV, workers=2)
    two, _ = read_rows(results_path(exp.name))
    assert n == len(one) == len(two) == 8
    assert strip(one) == strip(two)


def test_workers_use_one_blas_thread():
    with runner_mod._spawn_pool(2) as pool:
        envs = [pool.submit(runner_mod.worker_env).result() for _ in range(2)]
    assert all(set(e.values()) == {"1"} for e in envs)


def test_worker_crash_becomes_an_error_row(results):
    exp = parse_experiment(experiment(seeds={"first": 0, "last": 5}))
    _, n = run_experiment(exp, prov=PROV, workers=2, run_fn=crash_on_seed_1)
    assert n == 6
    rows = {r["seed"]: r for r in read_rows(results_path(exp.name))[0]}
    assert sorted(rows) == list(range(6))  # every job exactly once
    assert rows[1]["outcome"] == "error" and rows[1]["error"].startswith("WorkerCrash")
    assert all(rows[s]["error"] == "fake" for s in (0, 2, 3, 4, 5))


# ---------------------------------------------------------------- CLI


def load_cli():
    spec = importlib.util.spec_from_file_location("run_t16", ROOT / "scripts" / "run_experiment.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_cli_dry_run_and_refusals(results, tmp_path, capsys, monkeypatch):
    import yaml

    cli = load_cli()
    monkeypatch.setattr(cli, "provenance", lambda: PROV)  # T16a: a dirty tree is refused
    f = tmp_path / "e.yaml"
    f.write_text(yaml.safe_dump(experiment()), encoding="utf-8")
    assert cli.main([str(f), "--dry-run"]) == 0
    assert "2 jobs" in capsys.readouterr().out
    assert not results_path("t16-test").exists()
    f.write_text(yaml.safe_dump(experiment(seeds={"first": 1000, "last": 1000})), encoding="utf-8")
    assert cli.main([str(f), "--dry-run"]) == 1
    assert "--final" in capsys.readouterr().err
    assert cli.main([str(f), "--dry-run", "--final"]) == 0
    f.write_text(yaml.safe_dump(experiment(bogus=1)), encoding="utf-8")
    assert cli.main([str(f), "--dry-run"]) == 1
