"""Time one controller call for the whole swarm, per method and swarm size.

T22; spec: docs/specs/T21-icuas-draft.md, section T22.3. Methods use the frozen parameters of
configs/experiments/main-core.yaml and are built as experiments/runner.py::simulate_job builds
them. Scenes are S1-medium wedge scenarios at development seeds 0-4; no run is simulated.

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
import dataclasses  # noqa: E402
import importlib.metadata  # noqa: E402
import json  # noqa: E402
import platform  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from collections.abc import Callable, Sequence  # noqa: E402
from dataclasses import dataclass  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

from uavapf.baselines import (  # noqa: E402
    HOCBFConfig,
    HOCBFController,
    KhatibConfig,
    KhatibController,
    OlfatiSaberConfig,
    OlfatiSaberController,
)
from uavapf.control import TrackingController, safe_push_cap  # noqa: E402
from uavapf.control.tracking import moving_slots  # noqa: E402
from uavapf.experiments import load_experiment  # noqa: E402
from uavapf.scenarios import GeneratorParams, make_scenario  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
METHODS = {  # paper name -> (config in main-core.yaml, frozen hash of D024)
    "Proposed": ("apf-13-cap", "69716de551560b20"),
    "CBF-QP": ("b4-17", "74667b54203b58f9"),
    "Flocking": ("b2-28", "4129e57011f9bfcb"),
    "Khatib APF": ("b1-48", "19de63396dc55949"),
}
LAW_KEYS = ("obstacle_damping", "gyro_frame", "saturation_cap")  # as experiments/runner.py
SIZES = (5, 10, 20, 40)
SEEDS = range(0, 5)  # development seeds (D018)
FIRST_MAIN_SEED = 1000
A_MAX = 5.0  # m/s², the a_max of the main cells
TIMES = (0.2, 0.4, 0.6, 0.8)  # fractions of the reference duration
SPREAD = 0.3  # m and m/s, std of the state around the reference
STEPS = 10  # consecutive states per start state
STAGE = 0.0025  # s, one RK4 stage at dt = 0.01 s
GAP = 0.05  # m, least obstacle clearance and separation margin of a timed state


def frozen_configs(root: Path = ROOT) -> dict[str, object]:
    """RunConfig per paper name, after checking the frozen hashes."""
    exp = load_experiment(root / "configs" / "experiments" / "main-core.yaml")
    configs = {c.name: c for c in exp.configs}
    out = {}
    for label, (name, digest) in METHODS.items():
        if configs[name].hash != digest:
            raise ValueError(f"{name}: hash {configs[name].hash}, expected {digest}")
        out[label] = configs[name]
    return out


def scene(n: int, seed: int):
    """S1-medium wedge scenario for ``n`` UAVs at a development ``seed`` (a_max 5)."""
    if seed >= FIRST_MAIN_SEED:
        raise ValueError("only development seeds (< 1000) may be used here")
    gen = dataclasses.replace(GeneratorParams(), a_max=A_MAX)
    return make_scenario("S1", n, seed, variant="medium", formation="wedge", params=gen)


def build(config, scn) -> Callable:
    """Controller of ``config`` for scenario ``scn``, as in runner.simulate_job."""
    method, p = config.method, config.params_dict()
    if method == "apf":
        cfg = dataclasses.replace(
            scn.controller, **{k: v for k, v in p.items() if k not in LAW_KEYS}
        )
        caps = {}
        if p.get("saturation_cap") == "auto":
            caps = {"push_cap": safe_push_cap(cfg, A_MAX), "gyro_cap": cfg.kg * (1 + cfg.mu)}
        return TrackingController(
            scn.slots,
            scn.edges,
            scn.obstacles,
            scn.reference,
            cfg,
            obstacle_damping=p["obstacle_damping"],
            gyro_frame=p["gyro_frame"],
            **caps,
        )
    if method == "b4":
        b4 = HOCBFConfig(**(p | {"d_min": scn.controller.d_min}))
        return HOCBFController(scn.slots, scn.obstacles, b4, scn.reference, a_max=A_MAX)
    if method == "b2":
        return OlfatiSaberController(
            scn.slots, scn.obstacles, OlfatiSaberConfig(**p), path=scn.reference
        )
    if method == "b1":
        return KhatibController(scn.slots, scn.obstacles, KhatibConfig(**p), path=scn.reference)
    raise ValueError(f"unknown method {method}")


def _free(scn, p: np.ndarray) -> bool:
    rho = scn.obstacle_set().clearance(p).min()
    diff = p[:, None, :] - p[None, :, :]
    r = np.sqrt(np.einsum("ijk,ijk->ij", diff, diff))
    r[np.diag_indices(len(p))] = np.inf
    return bool(rho > GAP and r.min() > scn.controller.d_min + GAP)


def states(scn, seed: int, times: Sequence[float] = TIMES, steps: int = STEPS):
    """(t, p, v) sequences near the reference: ``steps`` states STAGE apart per start time."""
    rng = np.random.default_rng(seed)
    ref, n = scn.reference, len(scn.slots)
    out = []
    for frac in times:
        t = frac * ref.duration
        slots = moving_slots(scn.slots, ref, t)
        for _ in range(1000):
            p = slots + rng.normal(scale=SPREAD, size=(n, 3))
            v = ref.velocity(t) + rng.normal(scale=SPREAD, size=(n, 3))
            if _free(scn, p):
                break
        else:
            raise RuntimeError("no free state near the reference")
        out.append([(t + k * STAGE, p + k * STAGE * v, v) for k in range(steps)])
    return out


def stats(samples_ms: Sequence[float]) -> tuple[float, float]:
    """(median, 95th percentile) in ms; percentile with linear interpolation."""
    x = np.asarray(samples_ms, dtype=np.float64)
    if x.size == 0:
        raise ValueError("no samples")
    return float(np.median(x)), float(np.percentile(x, 95))


@dataclass(frozen=True)
class Case:
    method: str
    n: int
    calls: int
    median_ms: float
    p95_ms: float
    solver_failures: int | None  # CBF-QP only: timed calls where OSQP did not converge


def time_case(
    label: str, config, n: int, seeds: Sequence[int] = SEEDS, passes: int = 2, steps: int = STEPS
) -> Case:
    """One warm-up pass, then ``passes`` timed passes over every state of every seed."""
    work = []
    for seed in seeds:
        scn = scene(n, seed)
        work.append((build(config, scn), states(scn, seed, steps=steps)))
    samples = []
    failures = 0
    for k in range(passes + 1):
        for ctrl, sequences in work:
            for seq in sequences:
                for t, p, v in seq:
                    before = getattr(ctrl, "failures", 0)
                    t0 = time.perf_counter_ns()
                    u = ctrl(t, p, v)
                    dt = time.perf_counter_ns() - t0
                    if k:
                        samples.append(dt / 1e6)
                        failures += getattr(ctrl, "failures", 0) - before
                    if not np.isfinite(u).all():
                        raise RuntimeError(f"{label}: non-finite command")
    med, p95 = stats(samples)
    has_solver = hasattr(work[0][0], "failures")
    return Case(label, n, len(samples), med, p95, failures if has_solver else None)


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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, help="also write the result as JSON (not in the repo)")
    ap.add_argument("--passes", type=int, default=2, help="timed passes (default 2)")
    args = ap.parse_args(argv)
    info = machine()
    for key, value in info.items():
        print(f"{key}: {value}")
    configs = frozen_configs()
    cases = []
    print(f"{'method':<11} {'N':>3} {'calls':>6} {'median ms':>10} {'p95 ms':>8} {'failed':>6}")
    for label, config in configs.items():
        for n in SIZES:
            c = time_case(label, config, n, passes=args.passes)
            cases.append(c)
            failed = "-" if c.solver_failures is None else str(c.solver_failures)
            print(
                f"{c.method:<11} {c.n:>3} {c.calls:>6} {c.median_ms:>10.3f} {c.p95_ms:>8.3f}"
                f" {failed:>6}"
            )
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        data = {"machine": info, "cases": [dataclasses.asdict(c) for c in cases]}
        args.out.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
