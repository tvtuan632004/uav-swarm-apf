"""T20: paper tables and figures from the main results (spec: docs/specs/T20-paper-results.md).

Synthetic result files only; the stored main results are never read here.
"""

import importlib.util
import json
import math
import random
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pytest
from matplotlib.figure import Figure

from uavapf.geometry import Cylinder

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "make_paper_results_t20", ROOT / "scripts" / "make_paper_results.py"
)
mpr = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = mpr  # dataclasses look their module up here
_spec.loader.exec_module(mpr)

SEEDS = range(1000, 1100)
METHOD = {"b1-48": "b1", "b2-28": "b2", "b4-17": "b4"}


def make_row(name, config, cell, seed, outcome, **extra):
    ok = outcome == "success"
    jerk = 1.0 + (seed % 7) / 10 + (1.0 if "no-hessian" in config else 0.0)
    return {
        "experiment": name,
        "config": config,
        "config_hash": mpr.HASHES.get(config, "h-" + config),
        "method": METHOD.get(config, "apf"),
        "cell": cell,
        "seed": seed,
        "outcome": outcome,
        "arrived_fraction": 1.0 if ok else 0.4,
        "formation_error": 0.1 + seed % 3 / 100,
        "completion_time": 30.0 + seed % 5,
        "min_clearance": 0.2 + seed % 4 / 100,
        "control_effort": 20.0 + seed % 6,
        "rms_jerk": jerk,
        "solver_failures": 0 if METHOD.get(config) == "b4" else None,
        "git_commit": mpr.COMMIT,
        "git_dirty": False,
        "wall_s": random.random(),  # volatile: may differ between files
        "call_ms_swarm": None,
    } | extra


def synthetic(counts=None):
    """Full-size main files; counts[(config, cell)] = (successes, collisions), else (100, 0).

    Seeds 1000.. succeed, the next ones collide, the rest time out, so shared rows agree.
    """
    counts = counts or {}
    expected = mpr.frozen_expected()
    data = {}
    for name in mpr.FILES:
        rows = []
        for config, cell in sorted(expected.pairs[name]):
            s, c = counts.get((config, cell), (100, 0))
            for seed in SEEDS:
                i = seed - 1000
                outcome = "success" if i < s else "collision" if i < s + c else "timeout"
                rows.append(make_row(name, config, cell, seed, outcome))
        data[name] = rows
    return data


@pytest.fixture(scope="module")
def full():
    return synthetic(
        {
            ("apf-13-cap", mpr.PRIMARY): (88, 0),
            ("b4-17", mpr.PRIMARY): (12, 0),
            ("apf-13", mpr.PRIMARY): (67, 0),
            ("b1-48", mpr.S1N10): (74, 26),
            ("apf-13-cap", "S2/N5/wedge/a5"): (73, 0),
            ("apf-13-relative-obstacle-damping", mpr.S1N10): (5, 95),
        }
    )


# ---------------------------------------------------------------- validation, small files


def small():
    pairs = {"fa": {("x", "c1"), ("x", "c2"), ("y", "c1")}, "fb": {("x", "c1")}}
    expected = mpr.Expected(
        counts={"fa": 9, "fb": 3},
        commit=mpr.COMMIT,
        seeds=(1000, 1002),
        hashes={"x": "hx", "y": "hy"},
        pairs={k: frozenset(v) for k, v in pairs.items()},
        shared=3,
    )
    data = {
        name: [
            make_row(name, c, cell, s, "success", config_hash={"x": "hx", "y": "hy"}[c])
            for c, cell in sorted(p)
            for s in range(1000, 1003)
        ]
        for name, p in pairs.items()
    }
    return data, expected


def test_small_files_validate_and_volatile_fields_may_differ():
    data, expected = small()
    data["fb"][0]["wall_s"], data["fb"][0]["experiment"] = 99.0, "other"
    mpr.validate(data, expected)


def _drop(d):
    d["fa"].pop()


def _commit(d):
    d["fa"][0]["git_commit"] = "0" * 40


def _dirty(d):
    d["fa"][0]["git_dirty"] = True


def _hash(d):
    d["fa"][0]["config_hash"] = "changed"


def _duplicate(d):
    d["fa"][-1] = dict(d["fa"][0])


def _seed(d):
    d["fa"][0]["seed"] = 1005


def _pair(d):
    for r in d["fa"]:
        if r["cell"] == "c2":
            r["cell"] = "c3"


def _disagree(d):
    d["fb"][1]["outcome"] = "timeout"


@pytest.mark.parametrize(
    ("break_it", "message"),
    [
        (_drop, "8 rows, expected 9"),
        (_commit, "not from commit c7b4e17"),
        (_dirty, "dirty"),
        (_hash, "unknown config or hash"),
        (_duplicate, "duplicate"),
        (_seed, "without exactly seeds 1000-1002"),
        (_pair, "pairs differ"),
        (_disagree, "1 disagree"),
    ],
)
def test_validation_rejects(break_it, message):
    data, expected = small()
    break_it(data)
    with pytest.raises(mpr.ValidationError, match=message):
        mpr.validate(data, expected)


def test_validation_counts_shared_keys():
    data, expected = small()
    with pytest.raises(mpr.ValidationError, match="3 keys in two files, expected 4"):
        mpr.validate(data, mpr.Expected(**{**expected.__dict__, "shared": 4}))


def test_load_results_rejects_missing_and_invalid(tmp_path):
    with pytest.raises(mpr.ValidationError, match="missing"):
        mpr.load_results(tmp_path, ["main-core"])
    (tmp_path / "main-core.jsonl").write_text('{"a": 1}\n{"a": \n', encoding="utf-8")
    with pytest.raises(mpr.ValidationError, match=r"main-core.jsonl:2: invalid JSON"):
        mpr.load_results(tmp_path, ["main-core"])


def test_frozen_expectations_from_the_main_files():
    expected = mpr.frozen_expected()
    assert dict(expected.counts) == mpr.COUNTS and sum(expected.counts.values()) == 16000
    assert {k: len(v) for k, v in expected.pairs.items()} == {
        "main-core": 45,
        "main-ablation": 50,
        "main-amax": 40,
        "main-scale": 20,
        "main-unsat": 5,
    }
    assert expected.shared == 1000 and expected.seeds == (1000, 1099)


# ---------------------------------------------------------------- full-size synthetic files


def test_full_synthetic_files_validate(full):
    mpr.validate(full, mpr.frozen_expected())


def test_main_table_content(full):
    text = mpr.table_main(mpr.Store(full))
    assert text.startswith("% Generated by scripts/make_paper_results.py")
    assert r"\begin{tabular}{@{}lccccc@{}}" in text and r"\toprule" in text
    head = text.split(r"\midrule")[0]
    names = ["Proposed", "Proposed\\\\w/o cap", "CBF-QP", "Flocking", "Khatib\\\\APF"]
    assert [head.index(n) for n in names] == sorted(head.index(n) for n in names)
    assert r"S4 closed, $N{=}5$ & 88/0 & 67/0 & 12/0 & 100/0 & 100/0 \\" in text
    assert r"S1, $N{=}10$ & 100/0 & 100/0 & 100/0 & 100/0 & 74/26 \\" in text
    assert r"Total (of 900) & 861/0 & 867/0 & 812/0 & 900/0 & 874/26 \\" in text
    assert "color" not in text


def test_tests_and_ablation_tables(full):
    store = mpr.Store(full)
    s = mpr.summary(store)
    text = mpr.table_tests(s)
    assert r"88 / 12 & 76 / 0 & $p=2.6\times10^{-23}$" in text
    assert r"373 / 400 & 0 / 27 & $-6.75$ [$" in text
    assert r"67 / 12 & 55 / 0 & $p=5.6\times10^{-17}$" in text
    ablation = mpr.table_ablation(store)
    row = r"\enspace relative obstacle damping & 5/95 & 100/0 & 100/0 & 100/0 & 100/0 \\"
    assert row in ablation
    assert ablation.count(r"\midrule") == 2


def test_secondary_table_uses_jointly_successful_pairs(full):
    text = mpr.table_secondary(mpr.Store(full))
    assert "Medians over the 373 S1/S2 cell-seed pairs" in text
    assert r"RMS jerk (m/s$^3$) & $1.30$ & $1.30$ & $0.00$ \\" in text


def test_summary_counts_distinct_runs_and_reports(full):
    data = json.loads(json.dumps(full))
    for name in ("main-core", "main-ablation"):  # one Proposed collision, stored in both files
        for r in data[name]:
            if (r["config"], r["cell"], r["seed"]) == ("apf-13-cap", mpr.S1N10, 1099):
                r["outcome"] = "collision"
    data["main-core"][0]["arrived_fraction"] = 0.8
    b4 = next(r for r in data["main-scale"] if r["method"] == "b4")
    b4["solver_failures"] = 2
    s = mpr.summary(mpr.Store(data))
    assert s["cap"] == (1, 2100) and s["unsat"] == (0, 500)
    assert s["outside_slot"] == [tuple(data["main-core"][0][k] for k in ("config", "cell", "seed"))]
    assert s["solver_failures"] == {b4["cell"]: 2}
    assert s["jerk"]["n"] == 99 and s["jerk"]["lower"] == 99  # 1099 now collides


def test_acceptance_checker(full):
    s = mpr.summary(mpr.Store(full))
    view = mpr.acceptance_view(s)
    mpr.check_acceptance(s, accepted=view)
    changed = view | {"unsat": (1, 500)}
    with pytest.raises(mpr.ValidationError, match=r"unsat: got \(0, 500\), expected \(1, 500\)"):
        mpr.check_acceptance(s, accepted=changed)
    with pytest.raises(mpr.ValidationError, match="d021"):
        mpr.check_acceptance(s)  # the synthetic files differ from the real acceptance numbers


def test_tex_identical_for_shuffled_rows(full):
    store = mpr.Store(full)
    shuffled = {name: random.Random(7).sample(rows, len(rows)) for name, rows in full.items()}
    other = mpr.Store(shuffled)
    assert mpr.tables(store, mpr.summary(store)) == mpr.tables(other, mpr.summary(other))


def write_jsonl(folder, data):
    for name, rows in data.items():
        lines = [json.dumps(r) for r in rows]
        (folder / f"{name}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _no_simulation(root=None):
    raise AssertionError("the trajectory figure was simulated")


def test_cli_is_deterministic_and_writes_nothing_on_failure(full, tmp_path, monkeypatch):
    results = tmp_path / "results"
    results.mkdir()
    write_jsonl(results, full)
    monkeypatch.setattr(mpr, "trajectory_panels", _no_simulation)  # T23: not by default
    out_bad = tmp_path / "bad"
    assert mpr.main(["--results", str(results), "--out", str(out_bad)]) == 1
    assert not out_bad.exists()  # acceptance numbers differ: nothing written

    monkeypatch.setattr(mpr, "check_acceptance", lambda s: None)
    outs = [tmp_path / "a", tmp_path / "b"]
    for out in outs:
        args = ["--results", str(results), "--out", str(out)]
        assert mpr.main(args) == 0
    files = sorted(p.relative_to(outs[0]) for p in outs[0].rglob("*") if p.is_file())
    assert [str(f).replace("\\", "/") for f in files] == [
        "figures/ablation.pdf",
        "figures/ablation.tex",
        "figures/amax.pdf",
        "figures/amax.tex",
        "tables/ablation.tex",
        "tables/amax.tex",
        "tables/main.tex",
        "tables/scale.tex",
        "tables/secondary.tex",
        "tables/tests.tex",
    ]
    for f in files:
        assert (outs[0] / f).read_bytes() == (outs[1] / f).read_bytes(), f
    assert (outs[0] / "figures" / "amax.pdf").read_bytes().startswith(b"%PDF")

    (results / "main-unsat.jsonl").write_text("", encoding="utf-8")
    out_bad = tmp_path / "bad2"
    assert mpr.main(["--results", str(results), "--out", str(out_bad)]) == 1
    assert not out_bad.exists()  # validation failed: nothing written


def test_cli_simulates_the_trajectory_figure_only_on_request(full, tmp_path, monkeypatch):
    """T23: skipping the trajectory simulation is the default; --trajectories asks for it."""
    results = tmp_path / "results"
    results.mkdir()
    write_jsonl(results, full)
    monkeypatch.setattr(mpr, "check_acceptance", lambda s: None)
    calls = []

    class Asked(Exception):
        pass

    def asked(root=None):
        calls.append(root)
        raise Asked

    monkeypatch.setattr(mpr, "trajectory_panels", asked)
    assert mpr.main(["--results", str(results), "--out", str(tmp_path / "a")]) == 0
    assert calls == []
    with pytest.raises(Asked):
        mpr.main(["--results", str(results), "--out", str(tmp_path / "b"), "--trajectories"])
    assert len(calls) == 1
    assert not mpr.build_parser().parse_args(["--results", "x"]).trajectories
    with pytest.raises(SystemExit):
        mpr.build_parser().parse_args(["--results", "x", "--skip-trajectories"])


# ---------------------------------------------------------------- figures


def test_figures_are_one_column_with_readable_text(full):
    store = mpr.Store(full)
    panels = [
        mpr.Panel(
            name,
            np.cumsum(np.ones((50, 5, 3)) * 0.1, axis=0),
            np.full((5, 3), 5.0),
            (Cylinder((2.0, 2.0), 0.5),),
            outcome,
            3,
        )
        for name, outcome in (("Proposed", "success"), ("CBF-QP", "timeout"))
    ]
    with matplotlib.rc_context(mpr.STYLE):
        figs = {
            "amax": mpr.figure_amax(store),
            "ablation": mpr.figure_ablation(store),
            "trajectories": mpr.figure_trajectories(panels),
        }
        for name, fig in figs.items():
            mpr.check_figure(name, fig)
            assert fig.get_figwidth() == 3.5 and mpr.min_font_size(fig) >= 7
        small_text = Figure(figsize=(3.5, 1))
        small_text.text(0.5, 0.5, "tiny", fontsize=6)
        with pytest.raises(mpr.ValidationError, match="below 7.0 pt"):
            mpr.check_figure("tiny", small_text)
    assert len({mpr.LOOK[m]["marker"] for m in mpr.METHODS}) == 5
    assert len({str(mpr.LOOK[m]["linestyle"]) for m in mpr.METHODS}) == 5
    caption = mpr.trajectory_caption(34, panels)
    assert caption.startswith("Illustrative") and "development seed 34" in caption
    assert "not part of the main experiment" in caption and "3 of 5 through" in caption


def test_trajectory_seed_search_simulates_cbf_only_after_a_success():
    outcomes = {
        ("apf-13-cap", 32): "timeout",
        ("apf-13-cap", 33): "success",
        ("b4-17", 33): "success",
        ("apf-13-cap", 34): "success",
        ("b4-17", 34): "timeout",
    }
    calls = []

    def run(config, seed):
        calls.append((config, seed))
        return outcomes[(config, seed)]

    assert mpr.find_trajectory_seed(run) == 34
    assert calls == [
        ("apf-13-cap", 32),
        ("apf-13-cap", 33),
        ("b4-17", 33),
        ("apf-13-cap", 34),
        ("b4-17", 34),
    ]
    with pytest.raises(mpr.ValidationError, match="no development seed"):
        mpr.find_trajectory_seed(lambda c, s: "timeout", start=40, stop=41)


def test_cell_labels():
    assert mpr.cell_label("S4-closed/N5/wedge/a5/rg") == "S4 closed, $N{=}5$"
    assert mpr.cell_label("S1-medium/N10/wedge/a5") == "S1, $N{=}10$"
    assert mpr.cell_label("S3-line/N20/wedge/a5/rg", tex=False) == "S3, $N=20$"
    assert [mpr.NAMES[m] for m in mpr.METHODS] == [
        "Proposed",
        "Proposed w/o cap",
        "CBF-QP",
        "Flocking",
        "Khatib APF",
    ]
    assert math.isclose(mpr.WIDTH, 3.5)
