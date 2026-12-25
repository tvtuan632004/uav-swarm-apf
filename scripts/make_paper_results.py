"""Paper tables and figures from the stored main results (T20, D025).

Validates the five main result files of D024 (spec: docs/specs/T20-paper-results.md §2),
checks the acceptance numbers of §4, then writes LaTeX tables to OUT/tables and vector
figures, each with one LaTeX float, to OUT/figures. Nothing is written if a check fails.
The only simulation is the trajectory figure: two runs at a development seed (§3), done only
with --trajectories (T23); without it the trajectory figure is left as it is.

Run: uv run python scripts/make_paper_results.py --results DIR --out paper
        [--trajectories]
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Circle
from matplotlib.text import Text

from uavapf.experiments import load_experiment
from uavapf.experiments import runner as runner_mod
from uavapf.experiments.report import PAIRED_METRICS, pooled_comparison
from uavapf.experiments.stats import mcnemar_exact, wilson_interval
from uavapf.geometry import Cylinder

ROOT = Path(__file__).resolve().parents[1]
FILES = ("main-core", "main-ablation", "main-amax", "main-scale", "main-unsat")
COUNTS = {
    "main-core": 4500,
    "main-ablation": 5000,
    "main-amax": 4000,
    "main-scale": 2000,
    "main-unsat": 500,
}
COMMIT = "c7b4e174565449efc1358f030848a86916f8da3f"
SEEDS = (1000, 1099)
SHARED = 1000  # (config, hash, cell, seed) keys that appear in two files
HASHES = {  # D024; the six apf-13 ablations as frozen in D021
    "apf-13-cap": "69716de551560b20",
    "apf-13": "c85adca1ad9f0842",
    "b1-48": "19de63396dc55949",
    "b2-28": "4129e57011f9bfcb",
    "b4-17": "74667b54203b58f9",
    "apf-13-cap-no-gyro": "45040d3bc0ebe958",
    "apf-13-cap-no-hessian-damping": "b28064149e87ccc3",
    "apf-13-no-gyro": "e94fca17c50c3d34",
    "apf-13-relative-gyro": "d000391ddb703ac8",
    "apf-13-uncapped-goal": "c28ad07f642323df",
    "apf-13-uncapped-attraction": "e78a9e9e8a5e5b5d",
    "apf-13-relative-obstacle-damping": "a14bb8611ee26c26",
    "apf-13-no-hessian-damping": "6ad3b4d81878ef2c",
}
VOLATILE = frozenset({"experiment", "wall_s", "call_ms_swarm"})  # differ between files

METHODS = ("apf-13-cap", "apf-13", "b4-17", "b2-28", "b1-48")
NAMES = {
    "apf-13-cap": "Proposed",
    "apf-13": "Proposed w/o cap",
    "b4-17": "CBF-QP",
    "b2-28": "Flocking",
    "b1-48": "Khatib APF",
}
HEADS = {  # table column heads, two lines where needed
    "apf-13-cap": "Proposed",
    "apf-13": r"\begin{tabular}[b]{@{}c@{}}Proposed\\w/o cap\end{tabular}",
    "b4-17": "CBF-QP",
    "b2-28": "Flocking",
    "b1-48": r"\begin{tabular}[b]{@{}c@{}}Khatib\\APF\end{tabular}",
}
ABLATION = (  # (config, table label, figure label); parents first in each group
    ("apf-13-cap", "Proposed", "Proposed"),
    ("apf-13-cap-no-gyro", r"\enspace no gyro ($k_g=0$)", "Proposed, no gyro"),
    ("apf-13-cap-no-hessian-damping", r"\enspace no Hessian damping", "Proposed, no Hessian damp."),
    ("apf-13", "Proposed w/o cap", "w/o cap"),
    ("apf-13-no-gyro", r"\enspace no gyro ($k_g=0$)", "w/o cap, no gyro"),
    ("apf-13-relative-gyro", r"\enspace relative gyro frame", "w/o cap, relative gyro"),
    ("apf-13-uncapped-goal", r"\enspace uncapped goal factor", "w/o cap, uncapped goal"),
    ("apf-13-uncapped-attraction", r"\enspace uncapped attraction", "w/o cap, uncapped attraction"),
    (
        "apf-13-relative-obstacle-damping",
        r"\enspace relative obstacle damping",
        "w/o cap, relative damping",
    ),
    ("apf-13-no-hessian-damping", r"\enspace no Hessian damping", "w/o cap, no Hessian damp."),
)

CORE_CELLS = (
    "S1-medium/N5/wedge/a5",
    "S1-medium/N10/wedge/a5",
    "S2/N5/wedge/a5",
    "S2/N10/wedge/a5",
    "S3-line/N10/wedge/a5/rg",
    "S4/N5/wedge/a5/rg",
    "S4/N10/wedge/a5/rg",
    "S4-closed/N5/wedge/a5/rg",
    "S4-closed/N10/wedge/a5/rg",
)
AMAX_BASE = ("S1-medium/N5/wedge", "S1-medium/N10/wedge", "S2/N10/wedge", "S4-closed/N5/wedge")
SCALE_CELLS = (
    "S1-medium/N20/wedge/a5",
    "S2/N20/wedge/a5",
    "S3-line/N20/wedge/a5/rg",
    "S4-closed/N20/wedge/a5/rg",
)
ABLATION_CELLS = (
    "S1-medium/N10/wedge/a5",
    "S1-medium/N10/wedge/a3",
    "S1-medium/N10/wedge/a2",
    "S2/N5/wedge/a5",
    "S4-closed/N5/wedge/a5/rg",
)
PRIMARY = "S4-closed/N5/wedge/a5/rg"
S1N10 = "S1-medium/N10/wedge/a5"
POOL = CORE_CELLS[:4]  # S1 and S2, N5 and N10, a_max 5 (D021, D022)

ACCEPTANCE: dict[str, Any] = {  # spec §4; floats compared at the digits shown
    "primary": (88, 100, 12, 100, 76, 0, "2.6e-23"),
    "pool": (373, 400, 400, 400, "-6.75", "-9.25", "-4.25"),
    "d021": (67, 12, 58, 3),
    "core": {
        "apf-13-cap": (661, 0, 900),
        "apf-13": (611, 0, 900),
        "b4-17": (709, 0, 900),
        "b2-28": (449, 3, 900),
        "b1-48": (450, 35, 900),
    },
    "amax2": {
        "apf-13-cap": (372, 0, 400),
        "apf-13": (293, 61, 400),
        "b4-17": (313, 0, 400),
        "b2-28": (97, 268, 400),
        "b1-48": (113, 239, 400),
    },
    "amax3": {
        "apf-13-cap": (377, 0, 400),
        "apf-13": (348, 8, 400),
        "b4-17": (312, 0, 400),
        "b2-28": (168, 113, 400),
        "b1-48": (204, 88, 400),
    },
    "ablation": {
        "apf-13-relative-obstacle-damping": ((5, 95), (0, 100)),
        "apf-13-cap-no-gyro": ((98, 0), (44, 0)),
        "apf-13-cap-no-hessian-damping": ((95, 0), (91, 0)),
    },
    "jerk": (95, "2.80", "4.14", 95),
    "unsat": (0, 500),
    "cap": (0, 2100),
}

TRAJECTORY_START = 32  # lowest development seed considered (D018: 0-99)
TRAJECTORY_STOP = 99
MIN_FONT = 7.0  # pt
WIDTH = 3.5  # in, one IEEE column
STYLE = {
    "font.family": "STIXGeneral",
    "mathtext.fontset": "stix",
    "font.size": 8,
    "axes.titlesize": 8,
    "axes.labelsize": 8,
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
    "legend.fontsize": 7,
    "axes.linewidth": 0.6,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "pdf.fonttype": 42,
}
LOOK = {  # Okabe-Ito colours; marker and line style also tell the methods apart
    "apf-13-cap": {"color": "#0072B2", "marker": "o", "linestyle": "-"},
    "apf-13": {"color": "#56B4E9", "marker": "s", "linestyle": "--"},
    "b4-17": {"color": "#D55E00", "marker": "^", "linestyle": "-."},
    "b2-28": {"color": "#009E73", "marker": "D", "linestyle": ":"},
    "b1-48": {"color": "#CC79A7", "marker": "v", "linestyle": (0, (5, 1, 1, 1, 1, 1))},
}
AGENT_COLORS = ("#0072B2", "#E69F00", "#009E73", "#CC79A7", "#D55E00")
HEADER = "% Generated by scripts/make_paper_results.py (T20, D025) from the main results at"
HEADER += f" commit {COMMIT[:7]}. Do not edit.\n"


class ValidationError(Exception):
    """The result files differ from the frozen main experiment, or a number differs."""


# ---------------------------------------------------------------- loading and validation


@dataclass(frozen=True)
class Expected:
    """What the five result files must contain (spec §2)."""

    counts: Mapping[str, int]
    commit: str
    seeds: tuple[int, int]
    hashes: Mapping[str, str]
    pairs: Mapping[str, frozenset[tuple[str, str]]]  # file -> {(config, cell)}
    shared: int


def frozen_expected(root: Path = ROOT) -> Expected:
    """Expectations from the frozen main-*.yaml files, checked against COUNTS and HASHES."""
    pairs, problems = {}, []
    for name in FILES:
        exp = load_experiment(root / "configs" / "experiments" / f"{name}.yaml")
        n = len(exp.configs) * len(exp.cells) * len(exp.seed_list)
        if n != COUNTS[name] or (exp.seeds[0], exp.seeds[1]) != SEEDS:
            problems.append(f"{name}.yaml plans {n} runs at seeds {exp.seeds}")
        for c in exp.configs:
            if HASHES.get(c.name) != c.hash:
                problems.append(f"{name}.yaml: {c.name} has hash {c.hash}")
        pairs[name] = frozenset((c.name, cell.id) for c in exp.configs for cell in exp.cells)
    if problems:
        raise ValidationError("frozen configuration changed: " + "; ".join(problems))
    return Expected(COUNTS, COMMIT, SEEDS, HASHES, pairs, SHARED)


def load_results(results: Path, files: Sequence[str] = FILES) -> dict[str, list[dict]]:
    """Rows of DIR/<file>.jsonl for each file; every nonempty line must be valid JSON."""
    data = {}
    for name in files:
        path = results / f"{name}.jsonl"
        if not path.is_file():
            raise ValidationError(f"{path}: missing")
        rows = []
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValidationError(f"{path}:{lineno}: invalid JSON ({exc.msg})") from exc
        data[name] = rows
    return data


def validate(data: Mapping[str, list[dict]], expected: Expected) -> None:
    """Raise ValidationError listing every way ``data`` differs from ``expected``."""
    problems = []
    seeds = set(range(expected.seeds[0], expected.seeds[1] + 1))
    seen: dict[tuple[str, str, str, int], tuple[str, dict]] = {}
    shared, disagree = 0, []
    for name, count in expected.counts.items():
        rows = data.get(name, [])
        if len(rows) != count:
            problems.append(f"{name}: {len(rows)} rows, expected {count}")
        if bad := sum(r.get("git_commit") != expected.commit for r in rows):
            problems.append(f"{name}: {bad} rows not from commit {expected.commit[:7]}")
        if bad := sum(r.get("git_dirty") is not False for r in rows):
            problems.append(f"{name}: {bad} rows from a dirty or unknown tree")
        wrong = sorted(
            {(r["config"], r["config_hash"]) for r in rows} - set(expected.hashes.items())
        )
        if wrong:
            problems.append(f"{name}: unknown config or hash {wrong[:3]}")
        keys = Counter((r["config"], r["cell"], r["seed"]) for r in rows)
        if dups := [k for k, n in keys.items() if n > 1]:
            problems.append(f"{name}: {len(dups)} duplicate (config, cell, seed), e.g. {dups[0]}")
        pairs = {(c, cell) for c, cell, _ in keys}
        if pairs != expected.pairs[name]:
            missing = sorted(expected.pairs[name] - pairs)[:2]
            extra = sorted(pairs - expected.pairs[name])[:2]
            problems.append(
                f"{name}: (config, cell) pairs differ; missing {missing}, extra {extra}"
            )
        by_pair: dict[tuple[str, str], set[int]] = {}
        for c, cell, s in keys:
            by_pair.setdefault((c, cell), set()).add(s)
        if off := sorted(p for p, got in by_pair.items() if got != seeds):
            problems.append(
                f"{name}: {len(off)} (config, cell) pairs without exactly seeds "
                f"{expected.seeds[0]}-{expected.seeds[1]}, e.g. {off[0]}"
            )
        for r in rows:
            key = (r["config"], r["config_hash"], r["cell"], r["seed"])
            if key in seen:
                other_name, other = seen[key]
                if other_name != name:
                    shared += 1
                    if _stable(other) != _stable(r):
                        disagree.append((other_name, name, key))
            else:
                seen[key] = (name, r)
    if disagree:
        problems.append(f"shared rows: {len(disagree)} disagree, e.g. {disagree[0]}")
    if shared != expected.shared:
        problems.append(f"shared rows: {shared} keys in two files, expected {expected.shared}")
    if problems:
        raise ValidationError("\n".join(problems))


def _stable(row: Mapping[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in row.items() if k not in VOLATILE}


# ---------------------------------------------------------------- counting


class Store:
    """Indexed rows of the five files."""

    def __init__(self, data: Mapping[str, list[dict]]):
        self.data = data
        self.index = {
            name: {(r["config"], r["cell"], r["seed"]): r for r in rows}
            for name, rows in data.items()
        }

    def counts(self, name: str, config: str, cells: Sequence[str]) -> tuple[int, int, int]:
        """(successes, collisions, runs) of ``config`` over ``cells`` in file ``name``."""
        rows = [r for r in self.data[name] if r["config"] == config and r["cell"] in cells]
        out = Counter(r["outcome"] for r in rows)
        return out["success"], out["collision"], len(rows)

    def pairs(self, name: str, a: str, b: str, cells: Sequence[str]) -> list[tuple[dict, dict]]:
        """Rows of ``a`` and ``b`` matched by (cell, seed), in cell then seed order."""
        index = self.index[name]
        out = []
        for cell in cells:
            seeds = sorted(s for c, ce, s in index if c == a and ce == cell)
            out += [(index[(a, cell, s)], index[(b, cell, s)]) for s in seeds]
        return out


def _ok(row: Mapping[str, Any]) -> bool:
    return row["outcome"] == "success"


def paired_test(store: Store, a: str, b: str, cell: str) -> dict[str, Any]:
    """Success counts, discordant pairs and the raw two-sided exact McNemar p (D021)."""
    pairs = store.pairs("main-core", a, b, [cell])
    only_a = sum(_ok(x) and not _ok(y) for x, y in pairs)
    only_b = sum(_ok(y) and not _ok(x) for x, y in pairs)
    return {
        "k": sum(_ok(x) for x, _ in pairs),
        "k_ref": sum(_ok(y) for _, y in pairs),
        "n": len(pairs),
        "only": only_a,
        "ref_only": only_b,
        "p": mcnemar_exact(only_b, only_a),
    }


def summary(store: Store) -> dict[str, Any]:
    """Every number that the tables, figures and acceptance checks use."""
    core = store.data["main-core"]
    pool = pooled_comparison(core, "b4-17", "apf-13-cap", list(POOL))
    pool["k"], _, pool["n"] = store.counts("main-core", "apf-13-cap", POOL)
    pool["k_ref"], _, pool["n_ref"] = store.counts("main-core", "b4-17", POOL)
    jerk_pairs = [
        (x["rms_jerk"], y["rms_jerk"])
        for x, y in store.pairs(
            "main-ablation", "apf-13-cap", "apf-13-cap-no-hessian-damping", [S1N10]
        )
        if _ok(x) and _ok(y)
    ]
    distinct: dict[tuple[str, int], dict] = {}
    for rows in store.data.values():
        for r in rows:
            if r["config"] == "apf-13-cap":
                distinct[(r["cell"], r["seed"])] = r
    outside = sorted(
        {
            (r["config"], r["cell"], r["seed"])
            for rows in store.data.values()
            for r in rows
            if _ok(r) and r["arrived_fraction"] < 1
        }
    )
    failures = Counter()
    for rows in store.data.values():
        for r in rows:
            if r["method"] == "b4" and r.get("solver_failures"):
                failures[r["cell"]] += r["solver_failures"]
    amax = {
        a: {
            m: store.counts(
                "main-amax", m, [f"{c}/a{a}" + ("/rg" if "S4" in c else "") for c in AMAX_BASE]
            )
            for m in METHODS
        }
        for a in (2, 3)
    }
    return {
        "primary": paired_test(store, "apf-13-cap", "b4-17", PRIMARY),
        "d021": paired_test(store, "apf-13", "b4-17", PRIMARY),
        "pool": pool,
        "core": {m: store.counts("main-core", m, CORE_CELLS) for m in METHODS},
        "amax": amax,
        "ablation": {
            c: tuple(store.counts("main-ablation", c, [cell])[:2] for cell in (S1N10, PRIMARY))
            for c, _, _ in ABLATION
        },
        "jerk": {
            "n": len(jerk_pairs),
            "with": statistics.median(x for x, _ in jerk_pairs) if jerk_pairs else float("nan"),
            "without": statistics.median(y for _, y in jerk_pairs) if jerk_pairs else float("nan"),
            "lower": sum(x < y for x, y in jerk_pairs),
        },
        "unsat": (
            sum(r["outcome"] == "collision" for r in store.data["main-unsat"]),
            len(store.data["main-unsat"]),
        ),
        "cap": (sum(r["outcome"] == "collision" for r in distinct.values()), len(distinct)),
        "solver_failures": dict(sorted(failures.items())),
        "outside_slot": outside,
    }


def acceptance_view(s: Mapping[str, Any]) -> dict[str, Any]:
    """The numbers of spec §4, in the form of ACCEPTANCE."""
    p, d, pool, jerk = s["primary"], s["d021"], s["pool"], s["jerk"]
    return {
        "primary": (p["k"], p["n"], p["k_ref"], p["n"], p["only"], p["ref_only"], f"{p['p']:.1e}"),
        "pool": (
            pool["k"],
            pool["n"],
            pool["k_ref"],
            pool["n_ref"],
            f"{100 * pool['success_diff']:.2f}",
            f"{100 * pool['success_diff_ci_low']:.2f}",
            f"{100 * pool['success_diff_ci_high']:.2f}",
        ),
        "d021": (d["k"], d["k_ref"], d["only"], d["ref_only"]),
        "core": dict(s["core"]),
        "amax2": dict(s["amax"][2]),
        "amax3": dict(s["amax"][3]),
        "ablation": {c: s["ablation"][c] for c in ACCEPTANCE["ablation"]},
        "jerk": (jerk["n"], f"{jerk['with']:.2f}", f"{jerk['without']:.2f}", jerk["lower"]),
        "unsat": s["unsat"],
        "cap": s["cap"],
    }


def check_acceptance(s: Mapping[str, Any], accepted: Mapping[str, Any] = ACCEPTANCE) -> None:
    """Raise ValidationError naming every acceptance number that differs (spec §4)."""
    view = acceptance_view(s)
    bad = [f"{k}: got {view[k]}, expected {v}" for k, v in accepted.items() if view[k] != v]
    if bad:
        raise ValidationError("acceptance numbers differ:\n" + "\n".join(bad))


# ---------------------------------------------------------------- LaTeX tables


def cell_label(cell: str, *, tex: bool = True) -> str:
    """'S4-closed/N5/wedge/a5/rg' -> 'S4 closed, $N{=}5$' (no a_max)."""
    scen, n = cell.split("/")[:2]
    name = {"S1-medium": "S1", "S3-line": "S3", "S4": "S4 open", "S4-closed": "S4 closed"}
    n = n.removeprefix("N")
    return f"{name.get(scen, scen)}, " + (f"$N{{=}}{n}$" if tex else f"$N={n}$")


def _sc(k: tuple[int, int, int]) -> str:
    """Success/collision per 100 runs (the counts themselves when there are 100 runs)."""
    s, c, n = k
    if n == 100:
        return f"{s}/{c}"
    return f"{100 * s / n:.0f}/{100 * c / n:.0f}" if n else "--"


def _tex_p(p: float, prefix: str = "") -> str:
    mant, exp = f"{p:.1e}".split("e")
    return f"${prefix}{mant}\\times10^{{{int(exp)}}}$"


def _table(label: str, caption: str, columns: str, body: list[str], sep: str = "3.5pt") -> str:
    lines = [
        HEADER.rstrip("\n"),
        r"\begin{table}[t]",
        r"\centering",
        rf"\caption{{{caption}}}",
        rf"\label{{tab:{label}}}",
        r"\footnotesize",
        rf"\setlength{{\tabcolsep}}{{{sep}}}",
        rf"\begin{{tabular}}{{{columns}}}",
        r"\toprule",
        *body,
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{table}",
    ]
    return "\n".join(lines) + "\n"


def _method_rows(store: Store, name: str, cells: Sequence[str]) -> list[str]:
    return [
        f"{cell_label(cell)} & "
        + " & ".join(_sc(store.counts(name, m, [cell])) for m in METHODS)
        + r" \\"
        for cell in cells
    ]


def _total_row(store: Store, name: str, cells: Sequence[str]) -> str:
    totals = [store.counts(name, m, cells) for m in METHODS]
    n = totals[0][2]
    return f"Total (of {n}) & " + " & ".join(f"{s}/{c}" for s, c, _ in totals) + r" \\"


def _method_head(first: str) -> str:
    return f"{first} & " + " & ".join(HEADS[m] for m in METHODS) + r" \\"


def table_main(store: Store) -> str:
    body = [_method_head("Cell"), r"\midrule", *_method_rows(store, "main-core", CORE_CELLS)]
    body += [r"\midrule", _total_row(store, "main-core", CORE_CELLS)]
    caption = (
        r"Success/collision per 100 runs at $a_{\max}=5$~m/s$^2$ (seeds 1000--1099); "
        r"the remaining runs timed out. S3 and S4 use random geometry."
    )
    return _table("main", caption, "@{}lccccc@{}", body)


def table_amax(store: Store) -> str:
    body = [_method_head("Cell")]
    for a in (2, 3):
        cells = [f"{c}/a{a}" + ("/rg" if "S4" in c else "") for c in AMAX_BASE]
        body += [r"\midrule", rf"\multicolumn{{6}}{{@{{}}l}}{{$a_{{\max}}={a}$~m/s$^2$}} \\"]
        body += _method_rows(store, "main-amax", cells) + [_total_row(store, "main-amax", cells)]
    caption = (
        r"Success/collision per 100 runs at lower acceleration limits. "
        r"All methods were tuned at $a_{\max}=5$~m/s$^2$ only."
    )
    return _table("amax", caption, "@{}lccccc@{}", body)


def table_scale(store: Store) -> str:
    body = [_method_head("Cell"), r"\midrule", *_method_rows(store, "main-scale", SCALE_CELLS)]
    body += [r"\midrule", _total_row(store, "main-scale", SCALE_CELLS)]
    caption = r"Success/collision per 100 runs with $N=20$ UAVs at $a_{\max}=5$~m/s$^2$."
    return _table("scale", caption, "@{}lccccc@{}", body)


def table_ablation(store: Store) -> str:
    head = [
        r" & \multicolumn{3}{c}{S1, $N{=}10$} & S2 & S4 closed \\",
        r"\cmidrule(lr){2-4}",
        r"Variant & $a_{\max}{=}5$ & 3 & 2 & $N{=}5$ & $N{=}5$ \\",
        r"\midrule",
    ]
    body = []
    for i, (config, label, _) in enumerate(ABLATION):
        if i == 3:
            body.append(r"\midrule")
        cells = " & ".join(_sc(store.counts("main-ablation", config, [c])) for c in ABLATION_CELLS)
        body.append(f"{label} & {cells}" + r" \\")
    caption = (
        r"Ablation without retuning: success/collision per 100 runs. Each indented variant "
        r"changes one option of the unindented variant above it. S2 and S4 closed at "
        r"$a_{\max}=5$~m/s$^2$."
    )
    return _table("ablation", caption, "@{}lccccc@{}", head + body, sep="3pt")


def table_tests(s: Mapping[str, Any]) -> str:
    p, d, pool = s["primary"], s["d021"], s["pool"]
    ci = (
        f"${100 * pool['success_diff']:.2f}$ [${100 * pool['success_diff_ci_low']:.2f}$, "
        f"${100 * pool['success_diff_ci_high']:.2f}$]"
    )
    body = [
        r"Comparison & Successes & Discordant & Result \\",
        r"\midrule",
        rf"Primary: Proposed vs CBF-QP, S4 closed, $N{{=}}5$, {p['n']} pairs & "
        rf"{p['k']} / {p['k_ref']} & "
        rf"{p['only']} / {p['ref_only']} & {_tex_p(p['p'], 'p=')} \\",
        rf"Cost: Proposed vs CBF-QP, S1+S2, $N{{=}}5,10$, {pool['n']} pairs & "
        rf"{pool['k']} / {pool['k_ref']} & "
        rf"{pool['config_only']} / {pool['reference_only']} & {ci} \\",
        r"\midrule",
        rf"Secondary: Proposed w/o cap vs CBF-QP, S4 closed, $N{{=}}5$, {d['n']} pairs & "
        rf"{d['k']} / {d['k_ref']} & "
        rf"{d['only']} / {d['ref_only']} & {_tex_p(d['p'], 'p=')} \\",
    ]
    caption = (
        r"Pre-specified comparisons at $a_{\max}=5$~m/s$^2$, paired by seed (1000--1099). "
        r"Successes: first / second method. Discordant: pairs where only the first / only the "
        r"second method succeeds. "
        r"$p$: raw two-sided exact McNemar. Cost: success difference in percentage points "
        r"over the four S1/S2 cells, with a 95\% bootstrap interval resampling whole seeds."
    )
    return _table("tests", caption, r"@{}p{2.75cm}ccc@{}", body)


def table_secondary(store: Store) -> str:
    pairs = [
        (x, y)
        for x, y in store.pairs("main-core", "apf-13-cap", "b4-17", POOL)
        if _ok(x) and _ok(y)
    ]
    digits = {
        "formation_error": 3,
        "completion_time": 1,
        "min_clearance": 3,
        "control_effort": 1,
        "rms_jerk": 2,
    }
    names = {
        "formation_error": "Formation error",
        "completion_time": "Completion time",
        "min_clearance": "Min.\\ obstacle clearance",
        "control_effort": "Control effort",
        "rms_jerk": "RMS jerk",
    }
    units = dict(PAIRED_METRICS, control_effort="m$^2$/s$^3$", rms_jerk="m/s$^3$")
    body = [r"Metric & Proposed & CBF-QP & Paired diff. \\", r"\midrule"]
    for key, nd in digits.items():
        a = statistics.median(x[key] for x, _ in pairs)
        b = statistics.median(y[key] for _, y in pairs)
        diff = statistics.median(x[key] - y[key] for x, y in pairs)
        body.append(
            f"{names[key]} ({units[key]}) & ${a:.{nd}f}$ & ${b:.{nd}f}$ & ${diff:.{nd}f}$" + r" \\"
        )
    caption = (
        rf"Medians over the {len(pairs)} S1/S2 cell-seed pairs ($N=5,10$, $a_{{\max}}=5$~m/s$^2$) "
        r"in which both methods succeed. Paired diff.: median of Proposed minus CBF-QP. "
        r"Descriptive, secondary."
    )
    return _table("secondary", caption, "@{}lccc@{}", body)


def tables(store: Store, s: Mapping[str, Any]) -> dict[str, str]:
    """File name -> content of every table."""
    return {
        "main.tex": table_main(store),
        "tests.tex": table_tests(s),
        "amax.tex": table_amax(store),
        "scale.tex": table_scale(store),
        "ablation.tex": table_ablation(store),
        "secondary.tex": table_secondary(store),
    }


# ---------------------------------------------------------------- figures


def min_font_size(fig: Figure) -> float:
    """Smallest font size (pt) of any visible, nonempty text in ``fig``."""
    sizes = [
        t.get_fontsize() for t in fig.findobj(Text) if t.get_visible() and t.get_text().strip()
    ]
    return min(sizes)


def _rate(k: int, n: int) -> tuple[float, float, float]:
    lo, hi = wilson_interval(k, n)
    rate = k / n
    # The interval contains the rate; clamp float rounding at k = 0 and k = n.
    return 100 * rate, 100 * min(lo, rate), 100 * max(hi, rate)


def figure_amax(store: Store) -> Figure:
    panels = {
        "S1, $N=10$": "S1-medium/N10/wedge",
        "S4 closed, $N=5$": "S4-closed/N5/wedge",
    }
    limits = (2, 3, 5)
    fig = Figure(figsize=(WIDTH, 3.3), layout="constrained")
    axes = fig.subplots(2, 2, sharex=True, sharey=True)
    for col, (title, base) in enumerate(panels.items()):
        for row, event in enumerate(("success", "collision")):
            ax = axes[row, col]
            for i, m in enumerate(METHODS):
                ys, err = [], [[], []]
                for a in limits:
                    cell = f"{base}/a{a}" + ("/rg" if "S4" in base else "")
                    s, c, n = store.counts("main-core" if a == 5 else "main-amax", m, [cell])
                    y, lo, hi = _rate(s if event == "success" else c, n)
                    ys.append(y)
                    err[0].append(y - lo)
                    err[1].append(hi - y)
                x = np.array(limits, dtype=float) + 0.1 * (i - 2)
                ax.errorbar(
                    x,
                    ys,
                    yerr=err,
                    label=NAMES[m],
                    markersize=3.2,
                    capsize=1.2,
                    elinewidth=0.5,
                    linewidth=0.9,
                    **LOOK[m],
                )
            ax.set_xticks(limits)
            ax.set_ylim(-4, 104)
            ax.set_yticks([0, 25, 50, 75, 100])
            ax.grid(axis="y", linewidth=0.3, color="0.85")
            if row == 0:
                ax.set_title(title)
            if row == 1:
                ax.set_xlabel(r"$a_{\max}$ (m/s$^2$)")
            if col == 0:
                ax.set_ylabel(f"{event.capitalize()} rate (%)")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        loc="outside upper center",
        ncol=3,
        frameon=False,
        handlelength=2.6,
        columnspacing=1.0,
    )
    return fig


def figure_ablation(store: Store) -> Figure:
    panels = {"S1, $N=10$": S1N10, "S4 closed, $N=5$": PRIMARY}
    fig = Figure(figsize=(WIDTH, 2.9), layout="constrained")
    axes = fig.subplots(1, 2, sharey=True)
    ys = np.arange(len(ABLATION), dtype=float)
    for ax, (title, cell) in zip(axes, panels.items(), strict=True):
        for event, dy, look in (
            ("success", -0.17, {"color": "#0072B2", "marker": "o", "label": "Success"}),
            ("collision", 0.17, {"color": "#D55E00", "marker": "^", "label": "Collision"}),
        ):
            rates = [
                _rate(*_pick(store.counts("main-ablation", c, [cell]), event))
                for c, _, _ in ABLATION
            ]
            x = np.array([r[0] for r in rates])
            err = [x - [r[1] for r in rates], [r[2] for r in rates] - x]
            ax.errorbar(
                x,
                ys + dy,
                xerr=err,
                linestyle="none",
                markersize=3.2,
                capsize=1.2,
                elinewidth=0.5,
                **look,
            )
        ax.axhline(2.5, color="0.6", linewidth=0.5)
        ax.set_xlim(-4, 104)
        ax.set_xticks([0, 50, 100])
        ax.grid(axis="x", linewidth=0.3, color="0.85")
        ax.set_title(title)
        ax.set_xlabel("Rate (%)")
    axes[0].set_yticks(ys, [lab for _, _, lab in ABLATION])
    axes[0].invert_yaxis()
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside upper center", ncol=2, frameon=False)
    return fig


def _pick(k: tuple[int, int, int], event: str) -> tuple[int, int]:
    s, c, n = k
    return (s if event == "success" else c), n


@dataclass(frozen=True)
class Panel:
    """One trajectory panel: positions (T, N, 3) in m, slots and starts (N, 3), obstacles."""

    title: str
    p: np.ndarray
    slots: np.ndarray
    obstacles: tuple
    outcome: str
    through: int | None


def figure_trajectories(panels: Sequence[Panel]) -> Figure:
    fig = Figure(figsize=(WIDTH, 1.85), layout="constrained")
    axes = fig.subplots(1, len(panels), sharex=True, sharey=True)
    pts = np.concatenate([np.concatenate([q.p.reshape(-1, 3), q.slots]) for q in panels])
    x0, x1 = pts[:, 0].min() - 1.5, pts[:, 0].max() + 1.5
    y0, y1 = pts[:, 1].min() - 1.5, pts[:, 1].max() + 1.5
    for ax, panel in zip(np.atleast_1d(axes), panels, strict=True):
        for ob in panel.obstacles:
            centre = ob.center_xy if isinstance(ob, Cylinder) else ob.center[:2]
            ax.add_patch(
                Circle(centre, ob.radius, facecolor="0.8", edgecolor="0.45", linewidth=0.4)
            )
        for j in range(panel.p.shape[1]):
            colour = AGENT_COLORS[j % len(AGENT_COLORS)]
            ax.plot(panel.p[:, j, 0], panel.p[:, j, 1], color=colour, linewidth=0.8)
            ax.plot(*panel.p[0, j, :2], marker="o", markersize=2.8, color=colour)
            ax.plot(
                *panel.slots[j, :2], marker="x", markersize=3.5, markeredgewidth=0.8, color=colour
            )
        ax.set_xlim(x0, x1)
        ax.set_ylim(y0, y1)
        ax.set_aspect("equal")
        ax.set_title(f"{panel.title} ({panel.outcome})")
        ax.set_xlabel("$x$ (m)")
    np.atleast_1d(axes)[0].set_ylabel("$y$ (m)")
    return fig


def figure_float(name: str, caption: str) -> str:
    lines = [
        HEADER.rstrip("\n"),
        r"\begin{figure}[t]",
        r"\centering",
        rf"\includegraphics[width=\columnwidth]{{figures/{name}.pdf}}",
        rf"\caption{{{caption}}}",
        rf"\label{{fig:{name}}}",
        r"\end{figure}",
    ]
    return "\n".join(lines) + "\n"


CAPTIONS = {
    "amax": (
        r"Success and collision rates against $a_{\max}$ for S1, $N=10$ and S4 closed, $N=5$; "
        r"100 runs per point (seeds 1000--1099) with 95\% Wilson intervals. Points are offset "
        r"horizontally for legibility. All methods were tuned at $a_{\max}=5$~m/s$^2$ only."
    ),
    "ablation": (
        r"Ablation without retuning at $a_{\max}=5$~m/s$^2$: success and collision rates with "
        r"95\% Wilson intervals, 100 runs per point. Each variant changes one option of Proposed "
        r"or of Proposed w/o cap."
    ),
}


def trajectory_caption(seed: int, panels: Sequence[Panel]) -> str:
    def through(q: Panel) -> str:
        return "" if q.through is None else f", {q.through} of {q.p.shape[1]} through the entrance"

    left, right = panels
    return (
        rf"Illustrative top view of S4 closed, $N=5$, $a_{{\max}}=5$~m/s$^2$, at development "
        rf"seed {seed} (not part of the main experiment): "
        rf"{left.title} ({left.outcome}{through(left)}) "
        rf"and {right.title} ({right.outcome}{through(right)}). "
        rf"Seed {seed} is the lowest development "
        rf"seed $\geq {TRAJECTORY_START}$ at which Proposed succeeds and CBF-QP times out. "
        r"Circles: starts; crosses: slots; grey: obstacles."
    )


def find_trajectory_seed(
    run: Callable[[str, int], str], start: int = TRAJECTORY_START, stop: int = TRAJECTORY_STOP
) -> int:
    """Lowest seed in [start, stop] where run('apf-13-cap') succeeds and run('b4-17') times out.

    ``run(config, seed)`` returns the outcome. CBF-QP is simulated only when Proposed succeeds.
    """
    for seed in range(start, stop + 1):
        if run("apf-13-cap", seed) == "success" and run("b4-17", seed) == "timeout":
            return seed
    raise ValidationError(f"no development seed in {start}-{stop} with the required outcomes")


def simulate_with_trajectory(job: runner_mod.Job) -> tuple[dict, Any, Any]:
    """The runner's own simulate_job, also returning the scenario and the trajectory."""
    captured = {}
    make, sim = runner_mod.make_scenario, runner_mod.simulate

    def make_and_keep(*args, **kwargs):
        captured["scn"] = make(*args, **kwargs)
        return captured["scn"]

    def simulate_and_keep(*args, **kwargs):
        captured["traj"] = sim(*args, **kwargs)
        return captured["traj"]

    runner_mod.make_scenario, runner_mod.simulate = make_and_keep, simulate_and_keep
    try:
        row = runner_mod.simulate_job(job)
    finally:
        runner_mod.make_scenario, runner_mod.simulate = make, sim
    return row, captured["scn"], captured["traj"]


def trajectory_panels(root: Path = ROOT) -> tuple[int, list[Panel]]:
    """Find the seed (spec §3) and return its two panels; prints every simulated run."""
    core = load_experiment(root / "configs" / "experiments" / "main-core.yaml")
    configs = {c.name: c for c in core.configs}
    (cell,) = [c for c in core.cells if c.id == PRIMARY]
    runs: dict[tuple[str, int], tuple[dict, Any, Any]] = {}

    def run(config: str, seed: int) -> str:
        runs[(config, seed)] = simulate_with_trajectory(
            runner_mod.Job("t20-trajectory", configs[config], cell, seed)
        )
        outcome = runs[(config, seed)][0]["outcome"]
        print(f"simulated {config} {PRIMARY} seed {seed}: {outcome}")
        return outcome

    seed = find_trajectory_seed(run)
    panels = []
    for config in ("apf-13-cap", "b4-17"):
        row, scn, traj = runs[(config, seed)]
        panels.append(
            Panel(
                NAMES[config],
                traj.p,
                scn.slots,
                tuple(scn.obstacles),
                row["outcome"],
                row["s4_through"],
            )
        )
    print(f"trajectory figure: seed {seed}, {len(runs)} simulated runs")
    return seed, panels


def check_figure(name: str, fig: Figure) -> None:
    """Raise ValidationError unless ``fig`` is WIDTH wide with no text below MIN_FONT."""
    if (size := min_font_size(fig)) < MIN_FONT:
        raise ValidationError(f"{name}: text of {size} pt is below {MIN_FONT} pt")
    if abs(fig.get_figwidth() - WIDTH) > 1e-9:
        raise ValidationError(f"{name}: width {fig.get_figwidth()} in, expected {WIDTH}")


def save_figure(fig: Figure, path: Path) -> None:
    """Vector PDF without creation dates, so the same figure gives the same bytes."""
    fig.savefig(path, format="pdf", metadata={"CreationDate": None, "ModDate": None})


# ---------------------------------------------------------------- main


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", type=Path, required=True, help="folder with main-*.jsonl")
    ap.add_argument("--out", type=Path, default=Path("paper"), help="output root (default paper)")
    ap.add_argument(
        "--trajectories",
        action="store_true",
        help="simulate the two runs of the trajectory figure (default: leave it as it is)",
    )
    ap.add_argument("--preview", type=Path, help="also write PNG copies of the figures here")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        data = load_results(args.results)
        validate(data, frozen_expected())
        store = Store(data)
        s = summary(store)
        check_acceptance(s)
    except ValidationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    import matplotlib

    with matplotlib.rc_context(STYLE):
        figures = {"amax": figure_amax(store), "ablation": figure_ablation(store)}
        captions = dict(CAPTIONS)
        if args.trajectories:  # T23: a table rebuild never simulates
            seed, panels = trajectory_panels()
            figures["trajectories"] = figure_trajectories(panels)
            captions["trajectories"] = trajectory_caption(seed, panels)
        try:
            for name, fig in figures.items():
                check_figure(name, fig)
        except ValidationError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        table_dir, figure_dir = args.out / "tables", args.out / "figures"
        table_dir.mkdir(parents=True, exist_ok=True)
        figure_dir.mkdir(parents=True, exist_ok=True)
        for name, text in tables(store, s).items():
            (table_dir / name).write_text(text, encoding="utf-8", newline="\n")
        for name, fig in figures.items():
            save_figure(fig, figure_dir / f"{name}.pdf")
            text = figure_float(name, captions[name])
            (figure_dir / f"{name}.tex").write_text(text, encoding="utf-8", newline="\n")
            if args.preview:
                args.preview.mkdir(parents=True, exist_ok=True)
                fig.savefig(args.preview / f"{name}.png", dpi=250)
    print(
        f"validated {sum(len(r) for r in data.values())} rows; acceptance numbers match; "
        f"solver failures {s['solver_failures']}; successes ending outside a slot "
        f"{len(s['outside_slot'])} {s['outside_slot']}"
    )
    print(
        f"wrote {len(tables(store, s))} tables to {table_dir} "
        f"and {len(figures)} figures to {figure_dir}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
