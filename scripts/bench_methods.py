"""Time every whole-swarm controller call inside closed-loop runs, per method and swarm size.

T23; spec: docs/specs/T21-icuas-draft.md, section T23 (replaces the open-loop timing of T22).
Each run is experiments/runner.py::simulate_job with the frozen parameters of
configs/experiments/main-core.yaml; only runner.simulate is wrapped so that the controller
calls are timed. Cells: S1-medium, wedge, a_max 5, at development seeds 0-4. No result file
is written unless --out is given (keep it outside the repo).

Run on an idle PC:  uv run python scripts/bench_methods.py [--out FILE]
"""

from __future__ import annotations

import os

# Single thread: must be set before NumPy, SciPy or OSQP are imported.
_THREAD_VARS = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "BLIS_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
)
for _name in _THREAD_VARS:
    os.environ[_name] = "1"

import argparse  # noqa: E402
import contextlib  # noqa: E402
import dataclasses  # noqa: E402
import importlib.metadata  # noqa: E402
import json  # noqa: E402
import platform  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from collections import Counter  # noqa: E402
from collections.abc import Iterator, Sequence  # noqa: E402
from dataclasses import dataclass  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

import numpy as np  # noqa: E402

from uavapf.experiments import load_experiment  # noqa: E402
from uavapf.experiments import runner as runner_mod  # noqa: E402
from uavapf.experiments.spec import Cell  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
METHODS = {  # paper name -> (config in main-core.yaml, frozen hash of D024)
    "Proposed": ("apf-13-cap", "69716de551560b20"),
    "CBF-QP": ("b4-17", "74667b54203b58f9"),
    "Flocking": ("b2-28", "4129e57011f9bfcb"),
    "Khatib APF": ("b1-48", "19de63396dc55949"),
}
SIZES = (5, 10, 20, 40)
SEEDS = range(0, 5)  # development seeds (D018)
FIRST_MAIN_SEED = 1000
A_MAX = 5.0  # m/s², the a_max of the main cells
DISCARD = 100  # first calls of each run that are not timed (start-up, warm start)
IGNORED = runner_mod.TIMING_FIELDS  # row fields that may differ between two runs


def frozen_configs(root: Path = ROOT) -> dict[str, Any]:
    """RunConfig per paper name, after checking the frozen hashes."""
    exp = load_experiment(root / "configs" / "experiments" / "main-core.yaml")
    configs = {c.name: c for c in exp.configs}
    out = {}
    for label, (name, digest) in METHODS.items():
        if configs[name].hash != digest:
            raise ValueError(f"{name}: hash {configs[name].hash}, expected {digest}")
        out[label] = configs[name]
    return out


def cell(n: int) -> Cell:
    """S1-medium wedge cell for ``n`` UAVs at a_max 5, as in main-core.yaml."""
    return Cell("S1", "medium", n, "wedge", A_MAX, False)


def job(config, n: int, seed: int) -> runner_mod.Job:
    """Runner job at a development ``seed``."""
    if seed >= FIRST_MAIN_SEED:
        raise ValueError("only development seeds (< 1000) may be used here")
    return runner_mod.Job("t23-bench", config, cell(n), seed)


class TimedController:
    """Calls the controller and records each call's duration in ns; forwards attributes."""

    def __init__(self, controller) -> None:
        self.controller = controller
        self.durations_ns: list[int] = []

    def __call__(self, t, p, v):
        t0 = time.perf_counter_ns()
        u = self.controller(t, p, v)
        self.durations_ns.append(time.perf_counter_ns() - t0)
        return u

    def __getattr__(self, name: str):
        return getattr(self.controller, name)


@contextlib.contextmanager
def timed_simulate() -> Iterator[list[TimedController]]:
    """Replace runner.simulate for the block; yields the proxies of the simulated runs."""
    original = runner_mod.simulate
    proxies: list[TimedController] = []

    def wrapper(controller, *args, **kwargs):
        proxy = TimedController(controller)
        proxies.append(proxy)
        return original(proxy, *args, **kwargs)

    runner_mod.simulate = wrapper
    try:
        yield proxies
    finally:
        runner_mod.simulate = original


def timed_run(j: runner_mod.Job) -> tuple[dict, list[int]]:
    """(row, call durations in ns) of one closed-loop run through runner.simulate_job."""
    with timed_simulate() as proxies:
        row = runner_mod.simulate_job(j)
    if len(proxies) != 1:
        raise RuntimeError(f"expected one simulated run, got {len(proxies)}")
    return row, proxies[0].durations_ns


def stats(samples_ms: Sequence[float]) -> tuple[float, float, float]:
    """(median, 95th, 99th percentile) in ms; percentiles with linear interpolation."""
    x = np.asarray(samples_ms, dtype=np.float64)
    if x.size == 0:
        raise ValueError("no samples")
    med, p95, p99 = np.percentile(x, [50, 95, 99])
    return float(med), float(p95), float(p99)


def same_row(a: dict, b: dict, ignore: Sequence[str] = IGNORED) -> list[str]:
    """Fields (other than ``ignore``) in which two runner rows differ."""
    keys = (set(a) | set(b)) - set(ignore)
    return sorted(k for k in keys if a.get(k) != b.get(k))


@dataclass(frozen=True)
class Run:
    method: str
    n: int
    seed: int
    outcome: str
    calls: int  # timed calls (after DISCARD)
    median_ms: float
    p95_ms: float
    p99_ms: float
    solver_failures: int | None  # CBF-QP only


def measure(
    label: str, config, n: int, seed: int, discard: int = DISCARD
) -> tuple[Run, dict, list[float]]:
    """One timed run: summary, runner row and the kept durations in ms."""
    row, durations = timed_run(job(config, n, seed))
    if row.get("error"):
        raise RuntimeError(f"{label} N{n} seed {seed}: {row['error']}")
    kept = [d / 1e6 for d in durations[discard:]]
    med, p95, p99 = stats(kept)
    run = Run(label, n, seed, row["outcome"], len(kept), med, p95, p99, row["solver_failures"])
    return run, row, kept


def cpu_name() -> str:
    """Processor brand string (registry on Windows, /proc/cpuinfo on Linux)."""
    if sys.platform == "win32":
        import winreg

        key = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as k:
            return str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def machine() -> dict[str, str]:
    """CPU, OS and package versions of this run."""
    versions = {name: importlib.metadata.version(name) for name in ("numpy", "scipy", "osqp")}
    return {
        "cpu": cpu_name(),
        "os": platform.platform(),
        "python": platform.python_version(),
        **versions,
        "threads": ",".join(f"{v}={os.environ[v]}" for v in _THREAD_VARS),
    }


def _fmt(failures: int | None) -> str:
    return "-" if failures is None else str(failures)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, help="also write the result as JSON (not in the repo)")
    ap.add_argument("--sizes", type=int, nargs="+", default=list(SIZES))
    ap.add_argument("--seeds", type=int, nargs="+", default=list(SEEDS))
    ap.add_argument("--methods", nargs="+", default=list(METHODS), choices=list(METHODS))
    args = ap.parse_args(argv)
    if max(args.seeds) >= FIRST_MAIN_SEED:
        ap.error("only development seeds (< 1000) may be used here")
    info = machine()
    for key, value in info.items():
        print(f"{key}: {value}")
    configs = frozen_configs()
    runs: list[Run] = []
    summary = []
    checks: dict[str, dict] = {}
    head = f"{'method':<11} {'N':>3} {'seed':>4} {'outcome':<9} {'calls':>7}"
    print(f"{head} {'median':>7} {'p95':>7} {'p99':>7} {'fail':>4}  (ms)", flush=True)
    for label in args.methods:
        config = configs[label]
        for n in args.sizes:
            pooled: list[float] = []
            outcomes: Counter[str] = Counter()
            failures = None
            for seed in args.seeds:
                run, row, kept = measure(label, config, n, seed)
                runs.append(run)
                pooled += kept
                outcomes[run.outcome] += 1
                if run.solver_failures is not None:
                    failures = (failures or 0) + run.solver_failures
                print(
                    f"{label:<11} {n:>3} {seed:>4} {run.outcome:<9} {run.calls:>7}"
                    f" {run.median_ms:>7.3f} {run.p95_ms:>7.3f} {run.p99_ms:>7.3f}"
                    f" {_fmt(run.solver_failures):>4}",
                    flush=True,
                )
                if label not in checks:  # identity check: the same run without timing
                    diff = same_row(row, runner_mod.simulate_job(job(config, n, seed)))
                    checks[label] = {"n": n, "seed": seed, "differing_fields": diff}
                    print(f"  identity check N{n} seed {seed}: {diff or 'OK'}", flush=True)
            med, p95, p99 = stats(pooled)
            outcome_text = ", ".join(f"{k} {v}" for k, v in sorted(outcomes.items()))
            summary.append(
                {
                    "method": label,
                    "n": n,
                    "outcomes": dict(outcomes),
                    "calls": len(pooled),
                    "median_ms": med,
                    "p95_ms": p95,
                    "p99_ms": p99,
                    "solver_failures": failures,
                }
            )
            print(
                f"{label:<11} {n:>3}  all {outcome_text:<22} {len(pooled):>7}"
                f" {med:>7.3f} {p95:>7.3f} {p99:>7.3f} {_fmt(failures):>4}",
                flush=True,
            )
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "machine": info,
            "discard": DISCARD,
            "runs": [dataclasses.asdict(r) for r in runs],
            "summary": summary,
            "identity_checks": checks,
        }
        args.out.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return 1 if any(c["differing_fields"] for c in checks.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
