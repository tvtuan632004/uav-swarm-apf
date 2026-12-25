"""T21: ICUAS 2027 draft, its margin script and its LaTeX checker.

Spec: docs/specs/T21-icuas-draft.md.

No simulation: the margin tests only generate development-seed scenarios (seeds < 1000) and
evaluate the controller at single states.
"""

import dataclasses
import importlib.util
import math
import re
import sys
from pathlib import Path

import numpy as np
import pytest

from uavapf.control import TrackingController
from uavapf.scenarios import GeneratorParams, make_scenario

ROOT = Path(__file__).resolve().parents[1]
DRAFT = ROOT / "paper" / "icuas2027.tex"
SPEC = ROOT / "docs" / "specs" / "T21-icuas-draft.md"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"{name}_t21", ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up here
    spec.loader.exec_module(module)
    return module


pm = _load("paper_margins")
cl = _load("check_latex")


@pytest.fixture(scope="module")
def cfg():
    return pm.frozen_config()


@pytest.fixture(scope="module")
def margins(cfg):
    return pm.s1_margins(cfg)


def _draft():
    return DRAFT.read_text(encoding="utf-8")


def _floor(x, digits):
    return f"{math.floor(x * 10**digits) / 10**digits:.{digits}f}"


def _ceil(x, digits):
    return f"{math.ceil(x * 10**digits) / 10**digits:.{digits}f}"


# --------------------------------------------------------------------------- #
# scripts/paper_margins.py: formulas
# --------------------------------------------------------------------------- #


def test_frozen_config_values_appear_in_parameter_table(cfg):
    table = re.search(r"\\label\{tab:params\}(.*?)\\end\{tabular\}", _draft(), re.DOTALL).group(1)
    tuned = {
        "F": (cfg.attraction_cap, "2.621"),
        "eta": (cfg.eta, "0.1537"),
        "rho0": (cfg.rho0, "2.723"),
        "R": (cfg.goal_cap, "2.216"),
        "K_d": (cfg.kd, "1.69"),
        "K_r": (cfg.kr, "0.07063"),
        "k_g": (cfg.kg, "0.4496"),
    }
    for name, (value, text) in tuned.items():
        assert value == float(text), name
        assert text in table, name
    defaults = {"k_a": (cfg.ka, 1), "m": (cfg.m, 3), "n": (cfg.n, 2), "D_e": (cfg.de, 1)}
    defaults |= {"alpha": (cfg.alpha, 1), "k_b": (cfg.kb, 0.5), "d_min": (cfg.d_min, 0.5)}
    defaults |= {"d_s": (cfg.d_s, 1.2), "mu": (cfg.mu, 0.2), "rho1": (cfg.rho1, 0.5)}
    for name, (value, expected) in defaults.items():
        assert value == expected, name


def test_rate_constant_formula(cfg):
    c = dataclasses.replace(cfg, kd=2.0, kr=0.5, ka=1.0)
    # N ((K_d + K_r k_a) vbar + abar)^2 / (4 K_d) = 3 (2.5 + 0.5)^2 / 8
    assert pm.rate_constant(c, 3, 1.0, 0.5) == pytest.approx(27 / 8, rel=1e-15)
    assert pm.energy_bound(1.0, 2.0, 3.0, 4, 0.5, 6.0) == pytest.approx(1 + 6 + 12, rel=1e-15)


def test_pair_margin_inverts_the_barrier(cfg):
    def barrier(r):
        return cfg.kb / cfg.m * (1 / (r - cfg.d_min) - 1 / (cfg.d_s - cfg.d_min)) ** cfg.m

    for w_bar in (0.1, 10.0, 509.0, 1e4):
        r = pm.pair_margin(w_bar, cfg)
        assert cfg.d_min < r < cfg.d_s
        assert barrier(r) == pytest.approx(w_bar, rel=1e-10)
        assert barrier(r + 1e-6) < w_bar < barrier(r - 1e-6)


def test_obstacle_margin_solves_its_equation_and_is_monotone(cfg):
    previous = 0.0
    for sigma in (0.4, 1.0, 1.5, 3.0, 10.0):
        rho = pm.obstacle_margin(sigma, 509.0, cfg)
        assert 0 < rho < min(sigma, cfg.rho0)
        lhs = pm.phi(rho, cfg) * pm.h_factor(sigma - rho, cfg)
        assert lhs == pytest.approx(509.0, rel=1e-8)
        assert rho >= previous  # a slot farther from the obstacle gives a larger margin
        previous = rho
    assert pm.obstacle_margin(1.0, 50.0, cfg) > pm.obstacle_margin(1.0, 500.0, cfg)
    with pytest.raises(ValueError):
        pm.obstacle_margin(0.0, 1.0, cfg)


def test_h_factor_matches_the_paper_formula(cfg):
    for g in (0.0, 0.3, 1.0, 2.216, 7.0, 40.0):
        expected = g**cfg.n / (1 + (g / cfg.goal_cap) ** cfg.n)
        assert pm.h_factor(g, cfg) == pytest.approx(expected, rel=1e-12, abs=1e-15)


# --------------------------------------------------------------------------- #
# Proposition 2 (braking) with the frozen gains
# --------------------------------------------------------------------------- #

PAPER_CAP = {2.0: "2.027", 3.0: "2.432", 5.0: "3.060"}  # D019 and Table II
PAPER_CLEARANCE = {2.0: "0.0275", 3.0: "0.0265", 5.0: "0.0253"}  # Section V


@pytest.mark.parametrize("a_max", pm.LIMITS)
def test_push_cap_solves_the_cap_equation(cfg, a_max):
    b = pm.braking(cfg, a_max)
    speed = b.push_cap / cfg.kd
    omega = cfg.kg * (1 + cfg.mu)
    k = cfg.kd + cfg.kr * cfg.ka
    rho = speed**2 / (math.sqrt(2) * a_max)  # eq. (cap): V^2 = sqrt(2) a_max rho*
    assert b.rho_star == pytest.approx(rho, rel=1e-12)
    push = cfg.goal_cap**cfg.n * cfg.eta / rho**2 * (1 / rho - 1 / cfg.rho0) ** (cfg.m - 1)
    assert push == pytest.approx(2 * b.push_cap + 2 * omega * speed + k * speed, rel=1e-6)


@pytest.mark.parametrize("a_max", pm.LIMITS)
def test_braking_reproduces_d019_and_the_draft(cfg, a_max):
    b = pm.braking(cfg, a_max)
    assert f"{b.push_cap:.3f}" == PAPER_CAP[a_max]
    assert b.rho_star2 > b.rho_star  # condition a_max / sqrt(2) < 2S + G of Section V
    assert a_max / math.sqrt(2) < 2 * b.push_cap + cfg.kg * (1 + cfg.mu) * b.push_cap / cfg.kd
    assert _floor(b.clearance, 4) == PAPER_CLEARANCE[a_max]  # rounded down: a valid bound
    assert round(b.clearance, 3) == {2.0: 0.028, 3.0: 0.027, 5.0: 0.025}[a_max]  # D019
    draft = _draft()
    assert PAPER_CAP[a_max] in draft and PAPER_CLEARANCE[a_max] in draft


# --------------------------------------------------------------------------- #
# Proposition 1 margin for S1 N5 (development seeds only)
# --------------------------------------------------------------------------- #


def test_s1_margins_refuse_main_seeds(cfg):
    with pytest.raises(ValueError, match="development"):
        pm.s1_margins(cfg, seeds=range(998, 1001))


def test_s1_margins_support_the_rounded_numbers_of_the_draft(margins):
    m = margins
    assert m.seeds == (0, 99)
    assert f"{m.duration:.1f}" == "28.5" and f"{m.length:.1f}" == "22.8"
    assert (m.vbar, m.abar) == (1.5, 0.5)
    assert _ceil(m.rate, 2) == "7.30"  # upper bounds rounded up
    assert _ceil(m.w0_max, 2) == "1.69"
    assert _ceil(m.w_bar_max, 1) == "509.1"
    assert _floor(m.pair, 3) == "0.562"  # lower bounds rounded down
    assert _floor(m.obstacle, 3) == "0.054"
    assert _floor(m.obstacle_keep_clear, 3) == "0.042"
    assert m.pair > 0.5 and m.obstacle > 0 and m.obstacle_keep_clear > 0


def test_derived_numbers_of_the_checker_are_the_computed_ones(cfg, margins):
    m = margins
    computed = {
        _ceil(m.rate, 2),
        _ceil(m.w0_max, 2),
        _ceil(m.w_bar_max, 1),
        _floor(m.pair, 3),
        _floor(m.obstacle, 3),
        _floor(m.obstacle_keep_clear, 3),
    }
    computed |= {_floor(pm.braking(cfg, a).clearance, 4) for a in pm.LIMITS}
    computed.add(_floor(pm.damping_crossover(cfg)[0], 4))  # T22: rho_c
    assert set(cl.DERIVED) == computed
    text = cl.strip_comments(_draft())
    for number in cl.DERIVED:
        assert number in text, number


def _s1_controller(cfg, seed, obstacle_damping):
    gen = dataclasses.replace(GeneratorParams(), a_max=None)
    scn = make_scenario("S1", 5, seed, variant="medium", formation="wedge", params=gen)
    ctrl = TrackingController(
        scn.slots,
        scn.edges,
        scn.obstacles,
        scn.reference,
        cfg,
        obstacle_damping=obstacle_damping,
        gyro_frame="absolute",
    )
    return scn, ctrl


def _energy_rate(ctrl, t, p, v, dt=1e-5):
    """dW/dt of the unsaturated law: v.u + dU/dp.v + dU/dt (U by central differences in t)."""
    u = ctrl(t, p, v)
    force = ctrl.components(p, v, slots=ctrl.slots_at(t)).force  # -grad_p U

    def potential(s):
        return ctrl.components(p, v, slots=ctrl.slots_at(s)).potential

    du_dt = (potential(t + dt) - potential(t - dt)) / (2 * dt)
    return float(np.sum(v * u) - np.sum(v * force)) + du_dt


def _in_free_set(scn, p, d_min, gap=0.02):
    rho = scn.obstacle_set().clearance(p).min()
    diff = p[:, None, :] - p[None, :, :]
    r = np.sqrt(np.einsum("ijk,ijk->ij", diff, diff))
    r[np.diag_indices(len(p))] = np.inf
    return rho > gap and r.min() > d_min + gap


def test_rate_bound_of_proposition_1_holds_on_random_states(cfg):
    """dW/dt <= A_F + N F |c'(t)| for t <= T and dW/dt <= 0 for t >= T (Proposition 1)."""
    rng = np.random.default_rng(2101)
    n, checked, near = 5, 0, 0
    for seed in (0, 7, 23):
        scn, ctrl = _s1_controller(cfg, seed, "absolute")
        ref = scn.reference
        rate = pm.rate_constant(cfg, n, ref.v_ref, ref.a_ref)
        for frac in (0.1, 0.5, 0.9, 1.2):
            t = frac * ref.duration
            speed = float(np.linalg.norm(ref.velocity(t)))
            bound = rate + n * cfg.attraction_cap * speed if frac < 1 else 0.0
            for _ in range(40):
                p = ctrl.slots_at(t) + rng.normal(scale=1.5, size=(n, 3))
                v = rng.normal(scale=1.5, size=(n, 3))
                if not _in_free_set(scn, p, cfg.d_min):
                    continue
                checked += 1
                near += scn.obstacle_set().clearance(p).min() < 0.5
                assert _energy_rate(ctrl, t, p, v) <= bound + 1e-6
    assert checked >= 300 and near >= 20


def test_relative_obstacle_damping_breaks_the_rate_bound(cfg):
    """Section V: with e_i in the obstacle block, dW/dt gains K_r v^T [Q]_+ c' (unbounded)."""
    n = 5
    for seed in range(10):
        scn, abs_ctrl = _s1_controller(cfg, seed, "absolute")
        _, rel_ctrl = _s1_controller(cfg, seed, "relative")
        ref = scn.reference
        t = 0.5 * ref.duration
        cdot = ref.velocity(t)
        ahead = cdot / np.linalg.norm(cdot)
        bound = pm.rate_constant(cfg, n, ref.v_ref, ref.a_ref)
        bound += n * cfg.attraction_cap * float(np.linalg.norm(cdot))
        slots = abs_ctrl.slots_at(t)
        for ob in scn.obstacles:
            p = slots.copy()
            centre = np.array([*ob.center_xy, p[0, 2]])
            p[0] = centre - (ob.radius + 0.1) * ahead  # 0.1 m in front of the tree
            if _in_free_set(scn, p, cfg.d_min, gap=0.05):
                break
        else:
            continue
        v = np.broadcast_to(cdot, (n, 3)).copy()  # e_i = 0 for the other UAVs
        v[0] = 0.5 * cdot  # UAV 0 moves into the obstacle at half the reference speed
        assert _energy_rate(rel_ctrl, t, p, v) > 10 * bound
        assert _energy_rate(abs_ctrl, t, p, v) <= bound
        return
    pytest.fail("no development seed gave a free state in front of a tree")


# --------------------------------------------------------------------------- #
# scripts/check_latex.py on synthetic files
# --------------------------------------------------------------------------- #

MINIMAL = r"""\documentclass[conference]{IEEEtran}
\begin{document}
\begin{abstract}
One two three $x+y=1$ four. % five six
\end{abstract}
\section{Intro}\label{sec:a}
Alpha beta~\cite{key}, see Section~\ref{sec:a} and \eqref{eq:b}.
\begin{equation}\label{eq:b} a = b + 12.5 \end{equation}
\begin{table}[t]\caption{Hidden words here}\label{tab:c}\end{table}
Gamma.
\bibliographystyle{IEEEtran}
\bibliography{references}
\end{document}
"""
BIB = "@article{key,\n  title = {T},\n  year = {2020}\n}\n"


def _write(tmp_path, tex, bib=BIB):
    path = tmp_path / "paper.tex"
    path.write_text(tex, encoding="utf-8")
    if bib is not None:
        (tmp_path / "references.bib").write_text(bib, encoding="utf-8")
    return path


def _check(path, **kw):
    kw.setdefault("sources", "")
    kw.setdefault("derived", {"12.5": "test"})
    return cl.check(path, **kw)


def test_checker_passes_and_counts_words(tmp_path):
    report = _check(_write(tmp_path, MINIMAL))
    assert report.ok, report.problems
    assert report.abstract_words == 4  # math and comment excluded
    # body: "Intro", "Alpha beta", "see Section and", "Gamma"; float and equation excluded
    assert report.body_words == 7


def test_checker_finds_unbalanced_environments_and_braces(tmp_path):
    tex = MINIMAL.replace("Gamma.", r"\begin{itemize}\item x \end{enumerate} Gamma {.")
    problems = " ".join(_check(_write(tmp_path, tex)).problems)
    assert "closes \\begin{itemize}" in problems
    assert "unclosed brace" in problems
    tex = MINIMAL.replace("Gamma.", r"\begin{itemize} Gamma.")
    assert any("never closed" in p for p in _check(_write(tmp_path, tex)).problems)
    tex = MINIMAL.replace("Gamma.", "Gamma}.")
    assert any("unmatched closing brace" in p for p in _check(_write(tmp_path, tex)).problems)


def test_checker_ignores_escaped_braces_and_comments(tmp_path):
    tex = MINIMAL.replace("Gamma.", r"Set $\{1\}$ and 50\% done. % {{ \begin{x}")
    report = _check(_write(tmp_path, tex), derived={"12.5": "t", "50": "t"})
    assert report.ok, report.problems


def test_checker_finds_bad_references_labels_and_cites(tmp_path):
    tex = MINIMAL.replace(r"\ref{sec:a}", r"\ref{sec:missing}")
    assert "undefined reference sec:missing" in _check(_write(tmp_path, tex)).problems
    tex = MINIMAL.replace("Gamma.", r"Gamma.\label{sec:a}")
    assert "label sec:a defined 2 times" in _check(_write(tmp_path, tex)).problems
    tex = MINIMAL.replace(r"\cite{key}", r"\cite{key,nokey}")
    assert any("unknown cite nokey" in p for p in _check(_write(tmp_path, tex)).problems)
    lonely = tmp_path / "lonely"
    lonely.mkdir()
    assert any("references.bib" in p for p in _check(_write(lonely, MINIMAL, bib=None)).problems)


def test_checker_resolves_inputs_and_graphics(tmp_path):
    (tmp_path / "tables").mkdir()
    (tmp_path / "tables" / "t.tex").write_text(
        "\\begin{table}\\includegraphics[width=1cm]{fig.pdf}\\label{tab:t}\\end{table}\n",
        encoding="utf-8",
    )
    tex = MINIMAL.replace("Gamma.", r"\input{tables/t} Table~\ref{tab:t}.")
    problems = _check(_write(tmp_path, tex)).problems
    assert problems == ["missing graphics file fig.pdf"]
    (tmp_path / "fig.pdf").write_bytes(b"%PDF")
    assert _check(_write(tmp_path, tex)).ok
    tex = MINIMAL.replace("Gamma.", r"\input{tables/none}")
    assert any("missing input tables/none" in p for p in _check(_write(tmp_path, tex)).problems)
    (tmp_path / "tables" / "bad.tex").write_text("\\begin{table}\n", encoding="utf-8")
    tex = MINIMAL.replace("Gamma.", r"\input{tables/bad}")
    assert any("never closed" in p for p in _check(_write(tmp_path, tex)).problems)


def test_checker_enforces_word_limits(tmp_path):
    path = _write(tmp_path, MINIMAL)
    problems = _check(path, max_abstract=3, max_body=6).problems
    assert "abstract has 4 words (max 3)" in problems
    assert "body has 7 words (max 6)" in problems


def test_checker_flags_numbers_without_source(tmp_path):
    tex = MINIMAL.replace(
        "Gamma.", r"Gamma 3.75 and 42 and 7 runs, $p=2.6\times10^{-23}$, $x_{11}$."
    )
    problems = _check(_write(tmp_path, tex)).problems
    flagged = {re.search(r"number (\S+)", p).group(1) for p in problems if "number" in p}
    # skipped: integers < 10, exponents, subscripts, and the base in \times10
    assert flagged == {"3.75", "42", "2.6"}
    report = _check(_write(tmp_path, tex), sources="x 3.75 y 42.0 z 2.6")
    assert report.ok, report.problems


def test_in_sources_matches_whole_numbers_only():
    assert cl._in_sources("20", "settle: float = 20.0")
    assert cl._in_sources("2.62", "F 2.62 m")
    assert not cl._in_sources("2.62", "F 2.621 m")
    assert not cl._in_sources("21", "F 2.621 m")
    assert not cl._in_sources("62", "F 2.621 m")
    assert not cl._in_sources("2.6", "2.62")


# --------------------------------------------------------------------------- #
# The draft itself
# --------------------------------------------------------------------------- #


def test_draft_passes_the_checker():
    report = cl.check(DRAFT)
    assert report.ok, report.problems
    assert report.abstract_words <= 180
    assert report.body_words <= 4500  # T22 limit (T21: 4300)


def test_draft_class_floats_and_inputs():
    text = cl.strip_comments(_draft())
    assert "\\documentclass[conference]{IEEEtran}" in text
    inputs = re.findall(r"\\input\{([^}]*)\}", text)
    assert sorted(inputs) == sorted(
        ["tables/main", "tables/tests", "tables/ablation", "figures/trajectories", "figures/amax"]
    )
    assert len(re.findall(r"\\begin\{table\}", text)) == 1  # the inline parameter table
    assert "\\begin{figure}" not in text


def test_draft_has_exactly_four_contributions():
    items = re.findall(r"\\item\[\((C\d)\)\]", cl.strip_comments(_draft()))
    assert items == ["C1", "C2", "C3", "C4"]


def test_draft_wording_rules():
    text = _draft()
    assert "outperform" not in text.lower()
    assert "not present the gyroscopic force, potential-rate damping or goal-scaled repulsion" in (
        " ".join(text.split())
    )
    assert "%  Title options (choose one):" in text
    # every sentence based on the Han et al. abstract ends with a TODO(Han) marker
    for m in re.finditer("han2025time", text):
        marker = text.find("% TODO(Han)", m.end())
        assert marker > 0 and text.count("\n", m.end(), marker) <= 2, text[m.start() : marker]
    assert text.count("% TODO(Han)") == 4


def test_draft_keeps_author_and_ai_disclosure_todos():
    text = _draft()
    assert "TODO: affiliations" in text
    assert re.search(r"\\IEEEauthorblockN\{TODO", text)
    ack = text[text.index("\\section*{Acknowledgment}") :]
    assert "TODO (authors, IEEE AI-use disclosure)" in ack


DISCLOSURES = {  # phrase in the draft -> D025 item it discloses
    "5-point criterion": "criterion 3 of D020 failed",
    "S4 closed with ten or more UAVs remains unsolved": "S4-closed failure at N10/N20",
    "the APF methods also failed in open S4": "open-S4 N10 failure of the APF methods",
    "After the first round we found that CBF-QP passed S4 partly by": "open-S4 loophole",
    "The push cap was added after the second round": "cap added after round two",
    "development seeds 36--47 and checked once on seeds 48--59": "cap seeds (D022)",
    "All tuning used": "tuned at a_max 5 only",
    "It is centralised, knows $\\amax$, and has fixed limits that were not tuned": "B4 (D024)",
    "All 9 QP solver failures": "B4 solver failures",
    "after the other methods were frozen": "B2 tuned last (D023)",
    "illustrative": "trajectory figure",
    "The ablations were not retuned": "ablations not retuned (D021)",
    "five of six cells": "cap raised formation error (D022)",
    "Success is counted at the first such instant": "first arrival (D024)",
    "The stall reset was not ablated": "user requirement",
    "The Hessian damping lowered jerk but did not raise success": "Hessian damping",
}


def test_draft_contains_every_disclosure():
    text = " ".join(cl.strip_comments(_draft()).split())
    for phrase, item in DISCLOSURES.items():
        assert " ".join(phrase.split()) in text, item


def test_hessian_damping_is_not_claimed_to_raise_success():
    text = " ".join(cl.strip_comments(_draft()).split()).lower()
    for sentence in re.split(r"(?<=\.)\s", text):
        if "hessian" in sentence and "success" in sentence:
            assert "little" in sentence or "not" in sentence, sentence


def test_every_number_of_the_draft_has_a_row_in_the_spec():
    spec = SPEC.read_text(encoding="utf-8")
    table = spec[spec.index("## 6.") :]
    text = cl.strip_comments(_draft())
    start = text.index("\\begin{document}")
    missing = {tok for tok, _ in cl.number_tokens(text[start:]) if not cl._in_sources(tok, table)}
    assert not missing


def test_new_references_carry_verified_identifiers():
    bib = (ROOT / "paper" / "references.bib").read_text(encoding="utf-8").lower()
    for key, ident in {
        "chang2003gyro": "10.1109/cdc.2003.1272619",
        "sabattini2017gyro": "10.1177/1729881416687109",
        "smaili2024daf": "2410.02903",
        "stellato2020osqp": "10.1007/s12532-020-00179-2",
    }.items():
        entry = re.search(r"@\w+\{" + key + r",(.*?)\n\}", bib, re.DOTALL)
        assert entry, key
        assert ident in entry.group(1), key
    cited = set()
    for group in re.findall(r"\\cite\{([^}]*)\}", cl.strip_comments(_draft())):
        cited |= {k.strip() for k in group.split(",")}
    assert {"chang2003gyro", "sabattini2017gyro", "smaili2024daf", "stellato2020osqp"} <= cited


def test_script_reports_are_ascii(capsys):
    """Both CLIs must print on a Windows console (cp1252): ASCII output only."""
    assert pm.main([]) == 0
    assert cl.main([str(DRAFT)]) == 0
    out = capsys.readouterr().out
    assert out.isascii()
    assert "clearance = 0.027509 m" in out and "OK" in out
