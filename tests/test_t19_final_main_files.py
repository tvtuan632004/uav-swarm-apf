"""T19: final main experiment files (spec: docs/specs/T19-final-main-files.md, D024)."""

import dataclasses
import math
from pathlib import Path

import numpy as np
import pytest

from uavapf.experiments import load_experiment, plan_experiment
from uavapf.experiments import runner as runner_mod
from uavapf.experiments.tuning import load_search

ROOT = Path(__file__).resolve().parents[1]
EXPERIMENTS = ROOT / "configs" / "experiments"
TRIAL_SEED = 33  # controllers are built at a development seed, never at a seed >= 1000

HASHES = {
    "apf-13-cap": "69716de551560b20",
    "apf-13": "c85adca1ad9f0842",
    "b1-48": "19de63396dc55949",
    "b2-28": "4129e57011f9bfcb",
    "b4-17": "74667b54203b58f9",
    "apf-13-cap-no-gyro": "45040d3bc0ebe958",
    "apf-13-cap-no-hessian-damping": "b28064149e87ccc3",
}
MAIN = ["apf-13-cap", "apf-13", "b1-48", "b2-28", "b4-17"]
ABLATION = [
    "apf-13-cap",
    "apf-13",
    "apf-13-no-gyro",
    "apf-13-relative-gyro",
    "apf-13-uncapped-goal",
    "apf-13-uncapped-attraction",
    "apf-13-relative-obstacle-damping",
    "apf-13-no-hessian-damping",
    "apf-13-cap-no-gyro",
    "apf-13-cap-no-hessian-damping",
]
CELLS = {  # unchanged from T18
    "main-core": [
        "S1-medium/N5/wedge/a5",
        "S1-medium/N10/wedge/a5",
        "S2/N5/wedge/a5",
        "S2/N10/wedge/a5",
        "S4/N5/wedge/a5/rg",
        "S4/N10/wedge/a5/rg",
        "S4-closed/N5/wedge/a5/rg",
        "S4-closed/N10/wedge/a5/rg",
        "S3-line/N10/wedge/a5/rg",
    ],
    "main-amax": [
        "S1-medium/N5/wedge/a2",
        "S1-medium/N10/wedge/a2",
        "S2/N10/wedge/a2",
        "S4-closed/N5/wedge/a2/rg",
        "S1-medium/N5/wedge/a3",
        "S1-medium/N10/wedge/a3",
        "S2/N10/wedge/a3",
        "S4-closed/N5/wedge/a3/rg",
    ],
    "main-scale": [
        "S1-medium/N20/wedge/a5",
        "S2/N20/wedge/a5",
        "S3-line/N20/wedge/a5/rg",
        "S4-closed/N20/wedge/a5/rg",
    ],
    "main-ablation": [
        "S1-medium/N10/wedge/a5",
        "S1-medium/N10/wedge/a3",
        "S1-medium/N10/wedge/a2",
        "S2/N5/wedge/a5",
        "S4-closed/N5/wedge/a5/rg",
    ],
    "main-unsat": [
        "S1-medium/N5/wedge/ainf",
        "S1-medium/N10/wedge/ainf",
        "S2/N5/wedge/ainf",
        "S2/N10/wedge/ainf",
        "S4-closed/N5/wedge/ainf/rg",
    ],
}
PLAN = {  # file: (configurations in order, runs)
    "main-core": (MAIN, 4500),
    "main-amax": (MAIN, 4000),
    "main-scale": (MAIN, 2000),
    "main-ablation": (ABLATION, 5000),
    "main-unsat": (["apf-13"], 500),
}
EXPS = {name: load_experiment(EXPERIMENTS / f"{name}.yaml") for name in PLAN}


def by_name(file):
    return {c.name: c for c in EXPS[file].configs}


def differing(a, b):
    pa, pb = a.params_dict(), b.params_dict()
    return {k for k in pa.keys() | pb.keys() if k not in pa or k not in pb or pa[k] != pb[k]}


# ---------------------------------------------------------------- 1. order and counts


@pytest.mark.parametrize("file", list(PLAN))
def test_order_cells_and_counts(file):
    names, runs = PLAN[file]
    exp = EXPS[file]
    assert exp.name == file
    assert list(exp.seed_list) == list(range(1000, 1100))
    assert [c.name for c in exp.configs] == names
    assert [c.id for c in exp.cells] == CELLS[file]
    assert len(exp.configs) * len(exp.cells) * len(exp.seed_list) == runs


def test_total_runs():
    assert sum(runs for _, runs in PLAN.values()) == 16000
    assert sum(len(e.configs) * len(e.cells) * len(e.seed_list) for e in EXPS.values()) == 16000


def test_unsat_description_states_caps_off():
    text = EXPS["main-unsat"].description
    assert "caps are off at unlimited a_max" in text and "apf-13-cap" in text


# ---------------------------------------------------------------- 2-3. hashes and parameters


def test_named_hashes_in_every_file():
    seen = set()
    for file in PLAN:
        for name, config in by_name(file).items():
            if name in HASHES:
                assert config.hash == HASHES[name], (file, name)
                seen.add(name)
    assert seen == set(HASHES)


@pytest.mark.parametrize("name", MAIN)
def test_main_methods_identical_across_files(name):
    found = [by_name(f)[name] for f in PLAN if name in by_name(f)]
    expected = 5 if name == "apf-13" else 4 if name == "apf-13-cap" else 3
    assert len(found) == expected
    first = found[0]
    for config in found[1:]:
        assert (config.method, config.base, config.params_dict(), config.hash) == (
            first.method,
            first.base,
            first.params_dict(),
            first.hash,
        )


def test_b2_28_is_the_tuned_point_inside_the_search_box():
    b2 = by_name("main-core")["b2-28"]
    assert (b2.method, b2.base) == ("b2", "defaults")
    assert b2.params_dict() == {
        "c1_alpha": 0.8136,
        "c1_beta": 258.8,
        "c1_gamma": 1.507,
        "d_obs": 0.4413,
    }
    (space,) = load_search(ROOT / "configs" / "tuning" / "search-b2.yaml").spaces
    dims = {d.name: d for d in space.dims}
    assert space.method == "b2" and set(dims) == set(b2.params_dict())
    for key, value in b2.params_dict().items():
        assert dims[key].low <= value <= dims[key].high, key


# ---------------------------------------------------------------- 4. one-parameter variants


def test_cap_differs_from_apf13_only_in_saturation_cap():
    configs = by_name("main-core")
    assert differing(configs["apf-13-cap"], configs["apf-13"]) == {"saturation_cap"}
    assert configs["apf-13-cap"].params_dict()["saturation_cap"] == "auto"


def test_every_variant_differs_from_its_parent_in_one_parameter():
    configs = by_name("main-ablation")
    variants = [n for n in ABLATION if n not in ("apf-13", "apf-13-cap")]
    assert len(variants) == 8
    for name in variants:
        parent = configs["apf-13-cap" if name.startswith("apf-13-cap-") else "apf-13"]
        variant = configs[name]
        assert (variant.method, variant.base) == (parent.method, parent.base) == ("apf", "proposed")
        assert len(differing(variant, parent)) == 1, name


# ---------------------------------------------------------------- 5. unique run keys


@pytest.mark.parametrize("file", list(PLAN))
def test_run_keys_unique(file, tmp_path, monkeypatch):
    monkeypatch.setenv("UAVAPF_RESULTS", str(tmp_path))
    exp = EXPS[file]
    # Planning only (what --dry-run does): nothing is simulated and nothing is written.
    plan = plan_experiment(exp, {"git_dirty": False, "git_commit": "t19"}, final=True)
    keys = [(j.config.name, j.cell.id, j.seed) for j in plan.jobs]
    assert len(keys) == len(set(keys)) == PLAN[file][1]
    assert len({c.hash for c in exp.configs}) == len(exp.configs)
    assert not list(tmp_path.iterdir())


# ---------------------------------------------------------------- 6. caps off at unlimited a_max


class Stop(Exception):
    pass


def built(monkeypatch, config, cell):
    def fake_simulate(ctrl, p0, v0, sim, stop=None, reset=None):
        raise Stop(ctrl, p0, v0)

    monkeypatch.setattr(runner_mod, "simulate", fake_simulate)
    with pytest.raises(Stop) as info:
        runner_mod.simulate_job(runner_mod.Job("t19", config, cell, TRIAL_SEED))
    return info.value.args


@pytest.mark.parametrize("cell_index", range(5))
def test_caps_off_at_unlimited_amax(monkeypatch, cell_index):
    cell = EXPS["main-unsat"].cells[cell_index]
    assert cell.a_max is None
    configs = by_name("main-core")
    capped, p0, v0 = built(monkeypatch, configs["apf-13-cap"], cell)
    plain, *_ = built(monkeypatch, configs["apf-13"], cell)
    assert capped.push_cap == plain.push_cap == math.inf
    assert capped.gyro_cap == plain.gyro_cap == math.inf
    rng = np.random.default_rng(19)
    for t in (0.0, 3.7, 11.2):
        p = p0 + rng.normal(scale=1.5, size=p0.shape)
        v = v0 + rng.normal(scale=2.0, size=v0.shape)
        np.testing.assert_array_equal(capped(t, p, v), plain(t, p, v))

    finite = dataclasses.replace(cell, a_max=5.0)
    capped, *_ = built(monkeypatch, configs["apf-13-cap"], finite)
    plain, *_ = built(monkeypatch, configs["apf-13"], finite)
    assert capped.push_cap == pytest.approx(3.059532, abs=1e-6) and plain.push_cap == math.inf
    assert math.isfinite(capped.gyro_cap) and plain.gyro_cap == math.inf
