"""T22: first revision of the ICUAS draft (spec: docs/specs/T21-icuas-draft.md, section T22).

No stored results: the crossover and the run count use synthetic rows. The timing script
(T23) is exercised on one Khatib APF closed-loop run at development seed 0 and on stand-ins.
"""

import importlib.util
import json
import math
import os
import re
import sys
from pathlib import Path

import numpy as np
import pytest

from uavapf.control import TrackingController, safe_push_cap
from uavapf.experiments import runner as runner_mod

ROOT = Path(__file__).resolve().parents[1]
DRAFT = ROOT / "paper" / "icuas2027.tex"
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")


def _load(name):
    spec = importlib.util.spec_from_file_location(f"{name}_t22", ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up here
    spec.loader.exec_module(module)
    return module


pm = _load("paper_margins")
cl = _load("check_latex")
mpr = _load("make_paper_results")


@pytest.fixture(scope="module")
def bm():
    """bench_methods, with the thread variables it sets restored afterwards."""
    saved = {k: os.environ.get(k) for k in THREAD_VARS}
    module = _load("bench_methods")
    module.thread_values = {k: os.environ.get(k) for k in THREAD_VARS}
    yield module
    for key, value in saved.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value


@pytest.fixture(scope="module")
def cfg():
    return pm.frozen_config()


def _text():
    """Comment-free draft with whitespace collapsed."""
    return " ".join(cl.strip_comments(DRAFT.read_text(encoding="utf-8")).split())


def _paragraph(text, start):
    i = text.index(start)
    j = text.find(r"\emph{", i + len(start))
    return text[i : j if j > 0 else None]


# --------------------------------------------------------------------------- #
# Crossover clearance (spec T22.2)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("rho", [0.1, 0.3, 0.4677, 1.0, 2.0, 2.6])
def test_phi_derivatives_match_central_differences(cfg, rho):
    h = 1e-6
    d1 = (pm.phi(rho + h, cfg) - pm.phi(rho - h, cfg)) / (2 * h)
    d2 = (pm.phi_prime(rho + h, cfg) - pm.phi_prime(rho - h, cfg)) / (2 * h)
    assert pm.phi_prime(rho, cfg) == pytest.approx(d1, rel=1e-6)
    assert pm.phi_second(rho, cfg) == pytest.approx(d2, rel=1e-6)
    assert pm.phi_prime(rho, cfg) < 0 < pm.phi_second(rho, cfg)


def test_derivatives_vanish_beyond_the_influence_radius(cfg):
    assert pm.phi_prime(cfg.rho0, cfg) == 0.0 == pm.phi_second(cfg.rho0 + 1.0, cfg)


@pytest.mark.parametrize("rho", [0.05, 0.4, 1.3, 2.5])
def test_damping_ratio_is_damping_over_repulsion(cfg, rho):
    speed = 1.5
    expected = cfg.kr * speed * pm.phi_second(rho, cfg) / abs(pm.phi_prime(rho, cfg))
    assert pm.damping_ratio(rho, cfg, speed) == pytest.approx(expected, rel=1e-12)


def test_crossover_roots_with_the_frozen_gains(cfg):
    rho_c, rho_c2 = pm.damping_crossover(cfg)
    assert pm.damping_ratio(rho_c, cfg, 1.5) == pytest.approx(1.0, rel=1e-10)
    assert pm.damping_ratio(rho_c2, cfg, 1.5) == pytest.approx(1.0, rel=1e-10)
    # the damping wins below rho_c and above rho_c2, the repulsion in between
    assert pm.damping_ratio(rho_c - 1e-4, cfg, 1.5) > 1 > pm.damping_ratio(rho_c + 1e-4, cfg, 1.5)
    assert pm.damping_ratio(rho_c2 - 1e-4, cfg, 1.5) < 1 < pm.damping_ratio(rho_c2 + 1e-4, cfg, 1.5)
    assert f"{math.floor(rho_c * 1e4) / 1e4:.4f}" == "0.4677"  # the draft's value
    assert round(rho_c, 6) == 0.467724 and round(rho_c2, 6) == 2.467166  # D026
    assert 0 < rho_c < rho_c2 < cfg.rho0


def test_crossover_ignores_eta_and_grows_with_speed(cfg):
    import dataclasses

    other = dataclasses.replace(cfg, eta=10 * cfg.eta)
    assert pm.damping_crossover(other) == pytest.approx(pm.damping_crossover(cfg), rel=1e-9)
    assert pm.damping_crossover(cfg, 3.0)[0] > pm.damping_crossover(cfg, 1.5)[0]
    with pytest.raises(ValueError, match="every clearance"):
        pm.damping_crossover(cfg, 100.0)


def test_count_below_counts_one_config_and_cell_strictly():
    cell, other_cell = pm.CROSSOVER_CELL, "S2/N10/wedge/a5"
    rows = [
        {"config": "apf-13", "cell": cell, "min_clearance": 0.1},
        {"config": "apf-13", "cell": cell, "min_clearance": 0.5},  # equal: not below
        {"config": "apf-13", "cell": cell, "min_clearance": 0.49},
        {"config": "apf-13", "cell": cell, "min_clearance": 0.9},
        {"config": "apf-13-cap", "cell": cell, "min_clearance": 0.1},
        {"config": "apf-13", "cell": other_cell, "min_clearance": 0.1},
    ]
    assert pm.count_below(rows, 0.5) == (2, 4)
    assert pm.count_below(rows, 0.5, config="apf-13-cap") == (1, 1)
    assert pm.count_below(rows, 0.5, cell=other_cell) == (1, 1)
    assert pm.count_below([], 0.5) == (0, 0)


def test_margin_script_prints_the_count_from_a_results_folder(tmp_path, capsys):
    rows = [
        {"config": "apf-13", "cell": pm.CROSSOVER_CELL, "min_clearance": 0.3, "x": 1},
        {"config": "apf-13", "cell": pm.CROSSOVER_CELL, "min_clearance": 0.6, "x": 2},
        {"config": "b4-17", "cell": pm.CROSSOVER_CELL, "min_clearance": 0.1, "x": 3},
    ]
    text = "\n".join(json.dumps(r) for r in rows) + "\n\n"
    (tmp_path / "main-core.jsonl").write_text(text, encoding="utf-8")
    assert pm.main(["--results", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "rho_c = 0.467724 m" in out
    assert "apf-13 S1-medium/N10/wedge/a5: 1 of 2 runs below rho_c" in out
    assert out.isascii()


# --------------------------------------------------------------------------- #
# Timing script: closed-loop runs (spec T23.1; replaces the open-loop T22.3)
# --------------------------------------------------------------------------- #


class _Captured(Exception):
    """Raised by a stand-in for runner.simulate to stop a job once its controller is built."""

    def __init__(self, controller):
        super().__init__()
        self.controller = controller


def _built(bm, monkeypatch, label, n=5):
    """Controller that runner.simulate_job builds for ``label``, as seen by the timing proxy."""

    def fake(controller, *args, **kwargs):
        raise _Captured(controller)

    monkeypatch.setattr(runner_mod, "simulate", fake)
    with bm.timed_simulate() as proxies, pytest.raises(_Captured) as caught:
        runner_mod.simulate_job(bm.job(bm.frozen_configs()[label], n, 0))
    assert len(proxies) == 1 and caught.value.controller is proxies[0]
    return proxies[0].controller


def test_bench_sets_single_thread_before_numpy(bm):
    assert all(value == "1" for value in bm.thread_values.values())
    source = (ROOT / "scripts" / "bench_methods.py").read_text(encoding="utf-8")
    assert source.index('os.environ[_name] = "1"') < source.index("import numpy")


def test_bench_random_state_code_is_gone(bm):
    for name in ("scene", "build", "states", "time_case", "TIMES", "SPREAD", "STAGE"):
        assert not hasattr(bm, name), name


def test_bench_stats_on_known_data(bm):
    med, p95, p99 = bm.stats(list(range(1, 101)))
    assert med == 50.5
    assert p95 == pytest.approx(95.05) and p99 == pytest.approx(99.01)
    with pytest.raises(ValueError):
        bm.stats([])


def test_bench_uses_the_frozen_configs(bm):
    configs = bm.frozen_configs()
    assert list(configs) == ["Proposed", "CBF-QP", "Flocking", "Khatib APF"]
    assert {k: c.hash for k, c in configs.items()} == {k: v[1] for k, v in bm.METHODS.items()}
    b4 = configs["CBF-QP"].params_dict()
    assert b4["deadlock_gain"] == 2.882  # the draft's description of the perturbation
    assert b4.get("deadlock_speed", 0.3) == 0.3
    assert bm.SIZES == (5, 10, 20, 40) and list(bm.SEEDS) == [0, 1, 2, 3, 4]
    assert bm.DISCARD == 100 and bm.IGNORED == runner_mod.TIMING_FIELDS


def test_bench_cells_are_s1_medium_wedge_at_a_max_5(bm):
    from uavapf.experiments import load_experiment

    main_cells = load_experiment(ROOT / "configs" / "experiments" / "main-core.yaml").cells
    for n in bm.SIZES:
        c = bm.cell(n)
        assert c.id == f"S1-medium/N{n}/wedge/a5" and not c.random_geometry and c.dt is None
    assert bm.cell(5) in main_cells and bm.cell(10) in main_cells  # the cells of Table main


def test_bench_refuses_main_seeds(bm):
    config = bm.frozen_configs()["Khatib APF"]
    assert bm.job(config, 5, 999).seed == 999
    with pytest.raises(ValueError, match="development"):
        bm.job(config, 5, 1000)
    with pytest.raises(SystemExit):
        bm.main(["--seeds", "0", "1000"])


def test_bench_proxy_returns_the_command_and_forwards_attributes(bm):
    class Law:
        a_max = 5.0

        def __call__(self, t, p, v):
            return 2.0 * p - v

    proxy = bm.TimedController(Law())
    p, v = np.ones((3, 3)), np.full((3, 3), 0.5)
    for k in range(3):
        np.testing.assert_array_equal(proxy(0.01 * k, p, v), 2.0 * p - v)
    assert len(proxy.durations_ns) == 3 and all(d >= 0 for d in proxy.durations_ns)
    assert proxy.a_max == 5.0
    with pytest.raises(AttributeError):
        _ = proxy.missing


def test_bench_restores_runner_simulate_after_an_error(bm):
    original = runner_mod.simulate
    with pytest.raises(RuntimeError, match="inside"), bm.timed_simulate():
        assert runner_mod.simulate is not original
        raise RuntimeError("inside")
    assert runner_mod.simulate is original


def test_bench_times_the_controllers_built_by_the_runner(bm, monkeypatch):
    prop = _built(bm, monkeypatch, "Proposed")
    assert isinstance(prop, TrackingController)
    assert prop.obstacle_damping == "absolute" and prop.gyro_frame == "absolute"
    assert prop.push_cap == pytest.approx(safe_push_cap(prop.config, 5.0))
    assert prop.gyro_cap == pytest.approx(prop.config.kg * (1 + prop.config.mu))
    qp = _built(bm, monkeypatch, "CBF-QP", n=10)
    assert type(qp).__name__ == "HOCBFController"
    assert qp.a_max == 5.0 and qp.config.deadlock_gain == 2.882
    assert type(_built(bm, monkeypatch, "Flocking")).__name__ == "OlfatiSaberController"
    assert type(_built(bm, monkeypatch, "Khatib APF")).__name__ == "KhatibController"


def test_bench_timed_run_equals_the_untimed_run(bm, monkeypatch):
    config = bm.frozen_configs()["Khatib APF"]
    row, durations = bm.timed_run(bm.job(config, 5, 0))
    untimed = runner_mod.simulate_job(bm.job(config, 5, 0))
    assert bm.same_row(row, untimed) == []
    assert row["outcome"] == untimed["outcome"] and not row["error"]
    assert len(durations) > 4 * bm.DISCARD and all(d > 0 for d in durations)
    # measure() drops the first DISCARD calls and summarises the rest in ms
    monkeypatch.setattr(bm, "timed_run", lambda j: (row, durations))
    run, same, kept = bm.measure("Khatib APF", config, 5, 0)
    assert same is row and run.calls == len(kept) == len(durations) - bm.DISCARD
    assert kept == [d / 1e6 for d in durations[bm.DISCARD :]]
    assert (run.median_ms, run.p95_ms, run.p99_ms) == bm.stats(kept)
    assert run.outcome == row["outcome"] and run.solver_failures is None


def test_bench_same_row_ignores_only_the_timing_fields(bm):
    a = {"outcome": "success", "min_clearance": 0.4, "wall_s": 1.0, "call_ms_swarm": 0.2}
    b = a | {"wall_s": 2.0, "call_ms_swarm": 0.3}
    assert bm.same_row(a, b) == []
    assert bm.same_row(a, b | {"min_clearance": 0.41}) == ["min_clearance"]
    assert bm.same_row(a, {k: v for k, v in a.items() if k != "outcome"}) == ["outcome"]


def test_bench_main_reports_a_failed_identity_check(bm, monkeypatch, tmp_path):
    row = {"outcome": "success", "error": "", "solver_failures": 2, "wall_s": 1.0}
    durations = list(range(1, 1001))
    monkeypatch.setattr(bm, "timed_run", lambda j: (row, durations))
    monkeypatch.setattr(runner_mod, "simulate_job", lambda j: row | {"wall_s": 5.0})
    out = tmp_path / "bench.json"
    args = ["--methods", "CBF-QP", "--sizes", "5", "10", "--seeds", "0", "1", "--out", str(out)]
    assert bm.main(args) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["discard"] == 100 and len(data["runs"]) == 4
    assert data["identity_checks"] == {"CBF-QP": {"n": 5, "seed": 0, "differing_fields": []}}
    first = data["summary"][0]
    assert first["calls"] == 2 * 900 and first["solver_failures"] == 4
    assert first["outcomes"] == {"success": 2}
    monkeypatch.setattr(runner_mod, "simulate_job", lambda j: row | {"outcome": "collision"})
    assert bm.main(["--methods", "Khatib APF", "--sizes", "5", "--seeds", "0"]) == 1


def test_bench_machine_record(bm):
    info = bm.machine()
    assert set(info) == {"cpu", "os", "python", "numpy", "scipy", "osqp", "threads"}
    assert info["cpu"] and "OMP_NUM_THREADS=1" in info["threads"]


# --------------------------------------------------------------------------- #
# Table main: S3 before S4, nothing else changed
# --------------------------------------------------------------------------- #


def test_core_cells_put_s3_before_s4():
    cells = list(mpr.CORE_CELLS)
    assert cells[4] == "S3-line/N10/wedge/a5/rg"
    assert all(c.startswith("S4") for c in cells[5:])
    assert mpr.POOL == tuple(cells[:4]) and all(c.startswith(("S1", "S2")) for c in mpr.POOL)
    assert len(set(cells)) == 9


def test_table_main_row_order():
    tex = (ROOT / "paper" / "tables" / "main.tex").read_text(encoding="utf-8")
    labels = re.findall(r"^(S\d[^&]*?) &", tex, re.MULTILINE)
    assert [lab.strip() for lab in labels] == [
        "S1, $N{=}5$",
        "S1, $N{=}10$",
        "S2, $N{=}5$",
        "S2, $N{=}10$",
        "S3, $N{=}10$",
        "S4 open, $N{=}5$",
        "S4 open, $N{=}10$",
        "S4 closed, $N{=}5$",
        "S4 closed, $N{=}10$",
    ]
    assert "Total (of 900) & 661/0 & 611/0 & 709/0 & 449/3 & 450/35" in tex


# --------------------------------------------------------------------------- #
# Draft text
# --------------------------------------------------------------------------- #


def test_c1_says_should_and_our_energy_argument():
    text = _text()
    abstract = text[text.index(r"\begin{abstract}") : text.index(r"\end{abstract}")]
    c1 = text[text.index(r"\item[(C1)]") : text.index(r"\item[(C2)]")]
    assert "should act on the absolute velocity" in abstract
    assert "our energy argument no longer applies" in abstract
    assert "should use the absolute velocity" in c1 and "our energy argument no" in c1
    assert "decides whether our energy argument gives a bound" in text
    for phrase in ("must act", "must use", "bound fails", "no bound like", "bound (i) is lost"):
        assert phrase not in text, phrase


def test_relative_damping_counts_say_without_retuning():
    text = _text()
    for quote in ("95 of 100 forest runs", "95 and 100 of 100 runs", "95 collisions in S1"):
        i = text.index(quote)
        start = text.rfind(". ", 0, i) + 2
        assert "without retuning" in text[start : i + len(quote)], quote


def test_cbf_qp_deadlock_perturbation_is_described_twice():
    text = _text()
    methods = _paragraph(text, r"\emph{Methods.}")
    assert "deadlock-breaking perturbation" in methods
    assert "2.882" in methods and r"0.3~\mathrm{m/s}" in methods and "[0,3]" in methods
    corridor = _paragraph(text, r"\emph{Open and closed corridor.}")
    assert "deadlock perturbation" in corridor
    assert "we did not measure how much it contributes" in corridor
    assert "only cause" not in text


def test_every_method_feeds_the_reference_acceleration_forward():
    assert "Every method feeds the reference acceleration" in _text()
    src = ROOT / "src" / "uavapf" / "baselines"
    assert "self.path.acceleration(t) + self._terms" in (src / "khatib.py").read_text("utf-8")
    assert "return a_ref - c1_gamma" in (src / "olfati_saber.py").read_text("utf-8")
    assert "u = cdd - grad" in (src / "hocbf.py").read_text("utf-8")


def test_crossover_paragraph_and_post_hoc_count():
    text = _text()
    i = text.index(r"\emph{Why the absolute velocity.}")
    j = text.index(r"\emph{Size of the effect.}")
    k = text.index(r"\emph{Braking bound.}")
    assert i < j < k
    effect = text[j:k]
    assert "1.5~m/s" in effect and r"\rho_c=0.4677" in effect
    ablation = _paragraph(text, r"\emph{Ablation.}")
    assert "88 of its 100 S1 runs" in ablation and "descriptive and post hoc" in ablation


def test_controller_time_paragraph_states_its_limits():
    """T23: closed-loop numbers, the limits kept, at most 70 words (a decimal is one word)."""
    timing = _paragraph(_text(), r"\emph{Controller time.}")
    for phrase in (
        "closed-loop S1 runs",
        "i9-14900K",
        "Python 3.12",
        "median of 0.29--0.38~ms for Proposed and 0.28--1.78~ms for CBF-QP",
        "95th percentile at most 0.54 and 3.22~ms",
        "no solver failure",
        "runs in Python and OSQP in C",
        "a distributed QP would cost less",
        "centralised one over all pairs",
    ):
        assert phrase in timing, phrase
    for gone in ("91", "converge", "iteration limit", "400 calls", "0.27", "2.35"):
        assert gone not in timing, gone
    assert cl.count_words(re.sub(r"(\d)\.(\d)", r"\1\2", timing)) <= 70
    decisions = (ROOT / "docs" / "decisions.md").read_text(encoding="utf-8")
    d026 = decisions[decisions.index("D026") : decisions.index("D025")]
    assert "withdrawn in T23" in d026 and "17–25%" in d026 and "warm" in d026
    assert "0.376 / 0.544 / 0.879" in d026 and "1.781 / 3.217 / 4.092" in d026
    assert "0.370 / 0.551" not in d026 and "2.346 / 91.371" not in d026  # old table gone


def test_code_review_sentence_removed_and_availability_todo_added():
    text = _text()
    assert "code review" not in text
    assert r"\section*{Code and Data Availability}" in text
    i = text.index(r"\section*{Code and Data Availability}")
    assert "TODO (authors)" in text[i : text.index(r"\section*{Acknowledgment}")]


def test_notation_has_one_meaning_per_symbol():
    raw = cl.strip_comments(DRAFT.read_text(encoding="utf-8"))
    for gone in (
        r"\mathbf{a}",
        r"\mathbf{e}_z",
        r"\hat\bx",
        r"\Delta t",
        "$W$,",
        "0.5W",
        "$\\beta$",
    ):
        assert gone not in raw, gone
    assert "formation width $B$" in raw and r"\max\{3~\mathrm{m},0.5B\}" in raw
    proof = raw[raw.index(r"\begin{proposition}[One obstacle]") : raw.index("With $h=R^n$")]
    assert r"\beta" not in proof and r"\kappa" in proof and r"\bt" not in proof
    assert raw.count(r"\beta") == 2  # the smoothstep and its use in eq. (omega)
    body = raw[raw.index(r"\begin{document}") :]
    assert not re.search(r"(?<![\\\w])G(?![\w_])", body)  # scalar G renamed to Gamma


def test_equation_5_is_split_over_two_lines():
    raw = cl.strip_comments(DRAFT.read_text(encoding="utf-8"))
    eq = raw[raw.index(r"\label{eq:Ur}") : raw.index(r"\end{equation}", raw.index("eq:Ur"))]
    assert r"\begin{gathered}" in eq and eq.count(r"\\") == 1
    # it is the fifth numbered equation
    labels = re.findall(r"\\begin\{(?:equation|multline)\}\\label\{([^}]*)\}", raw)
    assert labels[4] == "eq:Ur"


def test_limits_of_the_revision():
    report = cl.check(DRAFT)
    assert report.ok, report.problems
    assert report.abstract_words <= 180 and report.body_words <= 4500
    assert cl.MAX_BODY == 4500 and cl.MAX_ABSTRACT == 180
