"""Experiment runner: one row per (config, cell, seed), appended as it finishes.

Spec: docs/specs/T16-runner-tuning.md §2. A run reproduces ``scripts/pilot.py::one_run``.
"""

from __future__ import annotations

import dataclasses
import importlib.metadata
import json
import multiprocessing
import os
import subprocess
import time
from collections import deque
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

import uavapf
from uavapf.baselines import (
    HOCBFConfig,
    HOCBFController,
    KhatibConfig,
    KhatibController,
    OlfatiSaberConfig,
    OlfatiSaberController,
)
from uavapf.control import APFController, StallReset, TrackingController, safe_push_cap
from uavapf.experiments.spec import FINAL_SEED, Cell, Experiment, RunConfig
from uavapf.metrics import (
    RunMetrics,
    collision_mask,
    entrance_wall,
    evaluate_run,
    passage_counts,
    run_outcome,
)
from uavapf.paths import ensure_dir, results_root
from uavapf.scenarios import GeneratorParams, make_scenario
from uavapf.sim import simulate

BLAS_ENV = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "BLIS_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
)
EPS_P = 0.3  # m, Table 4 (same as scripts/pilot.py)
STOP_SPEED = 0.05  # m/s, stop rule of scripts/pilot.py
METRIC_FIELDS = tuple(f.name for f in dataclasses.fields(RunMetrics))
B4_FIELDS = ("solver_failures", "solver_inaccurate", "max_slack", "call_ms_swarm")
PASSAGE_FIELDS = ("s4_through", "s4_around", "s4_never")  # T17 §2: S4 only, else null
TIMING_FIELDS = ("wall_s", "call_ms_swarm")  # the only fields that may differ on a repeat
LAW_KEYS = ("obstacle_damping", "gyro_frame", "saturation_cap")


class RunnerError(ValueError):
    """The batch cannot start (invalid request or unreadable results file)."""


class MixedResultsError(RunnerError):
    """Stored rows come from another commit or another config hash (see --allow-mixed)."""


class DirtyTreeError(RunnerError):
    """The source tree, or the tree of stored rows, has uncommitted changes (see --allow-dirty)."""


def limit_blas_threads() -> None:
    """Set every BLAS/OpenMP thread variable to "1" (inherited by spawned workers)."""
    for key in BLAS_ENV:
        os.environ[key] = "1"


def worker_env() -> dict[str, str | None]:
    """BLAS variables as seen by the calling process (used by tests inside workers)."""
    return {key: os.environ.get(key) for key in BLAS_ENV}


@dataclass(frozen=True)
class Job:
    """One run: configuration, cell and seed of an experiment."""

    experiment: str
    config: RunConfig
    cell: Cell
    seed: int

    @property
    def key(self) -> tuple[str, str, str, int]:
        """(config name, config hash, cell id, seed): a stored row with it is finished."""
        return (self.config.name, self.config.hash, self.cell.id, self.seed)


def _plain(value: Any) -> Any:
    return value.item() if isinstance(value, np.generic) else value


def _identity(job: Job) -> dict[str, Any]:
    c = job.cell
    return {
        "experiment": job.experiment,
        "config": job.config.name,
        "config_hash": job.config.hash,
        "method": job.config.method,
        "base": job.config.base,
        "cell": c.id,
        "scenario": c.scenario,
        "variant": c.variant,
        "n": c.n,
        "formation": c.formation,
        "a_max": "inf" if c.a_max is None else c.a_max,
        "random_geometry": c.random_geometry,
        "seed": job.seed,
    }


def error_row(job: Job, message: str, wall: float | None = None) -> dict[str, Any]:
    """Row of a run that raised: outcome "error", success false, every metric null."""
    row = _identity(job) | {"dt": job.cell.dt, "outcome": "error", "error": message}
    row |= {"arrived_fraction": None} | dict.fromkeys(METRIC_FIELDS)
    row |= {"success": False, "max_speed": None} | dict.fromkeys(B4_FIELDS)
    row |= dict.fromkeys(PASSAGE_FIELDS)
    return row | {"wall_s": wall, "params": job.config.params_dict()}


def passage_columns(cell: Cell, obstacles, p: np.ndarray) -> dict[str, int | None]:
    """T17 §2: agents through the corridor, around the wall, never across (S4 only)."""
    if cell.scenario != "S4":
        return dict.fromkeys(PASSAGE_FIELDS)
    counts = passage_counts(p, entrance_wall(obstacles))
    return {f"s4_{key}": value for key, value in counts.items()}


def simulate_job(job: Job) -> dict[str, Any]:
    """Run one job exactly as ``scripts/pilot.py::one_run`` does; may raise."""
    cell, method, p = job.cell, job.config.method, job.config.params_dict()
    gen = dataclasses.replace(
        GeneratorParams(), a_max=cell.a_max, random_geometry=cell.random_geometry
    )
    scn = make_scenario(
        cell.scenario, cell.n, job.seed, variant=cell.variant, formation=cell.formation, params=gen
    )
    geo = scn.obstacle_set()
    d_min = scn.controller.d_min
    sim = scn.sim if cell.dt is None else dataclasses.replace(scn.sim, dt=cell.dt)
    if method == "apf":
        cfg = dataclasses.replace(
            scn.controller, **{k: v for k, v in p.items() if k not in LAW_KEYS}
        )
        caps = {}
        if p.get("saturation_cap") == "auto" and cell.a_max is not None:
            if scn.reference is None:
                raise ValueError("saturation_cap auto requires a tracking reference")
            # T13h, paper-notes.md: the cap depends on a_max, a cell field.
            caps = {"push_cap": safe_push_cap(cfg, cell.a_max), "gyro_cap": cfg.kg * (1 + cfg.mu)}
        if scn.reference is not None:
            ctrl = TrackingController(
                scn.slots,
                scn.edges,
                scn.obstacles,
                scn.reference,
                cfg,
                obstacle_damping=p["obstacle_damping"],
                gyro_frame=p["gyro_frame"],
                **caps,
            )
        else:
            ctrl = APFController(scn.slots, scn.edges, scn.obstacles, cfg)
        reset = StallReset(ctrl)
    elif method == "b4":  # D017: centralised HOCBF-QP, no reset
        b4 = HOCBFConfig(**(p | {"d_min": d_min}))
        ctrl = HOCBFController(scn.slots, scn.obstacles, b4, scn.reference, a_max=cell.a_max)
        reset = None
    elif method == "b2":  # T14 / D023: Olfati-Saber Algorithm 3 on assigned slots, no reset
        b2 = OlfatiSaberConfig(**p)
        ctrl = OlfatiSaberController(scn.slots, scn.obstacles, b2, path=scn.reference)
        reset = None
    else:  # b1
        ctrl = KhatibController(scn.slots, scn.obstacles, KhatibConfig(**p), path=scn.reference)
        reset = None

    def stop(t, pos, vel):  # same rule as scripts/pilot.py
        if bool(collision_mask(pos, geo, d_min)):
            return True
        done = np.linalg.norm(pos - scn.slots, axis=1).max() <= EPS_P
        return done and np.linalg.norm(vel, axis=1).max() < STOP_SPEED

    t0 = time.perf_counter()
    traj = simulate(ctrl, scn.p0, scn.v0, sim, stop=stop, reset=reset)
    wall = time.perf_counter() - t0
    m = evaluate_run(
        traj,
        ctrl.slots_at(traj.t),
        geo,
        d_min=d_min,
        eps_p=EPS_P,
        a_max=cell.a_max,
        final_slots=scn.slots,
    )
    arrived = np.linalg.norm(traj.p[-1] - scn.slots, axis=1) <= EPS_P  # as success (T13g)
    row = _identity(job) | {"dt": sim.dt, "outcome": run_outcome(m), "error": ""}
    row["arrived_fraction"] = float(np.mean(arrived))
    row |= {k: _plain(v) for k, v in m.as_dict().items()}
    row["max_speed"] = float(np.linalg.norm(traj.v, axis=-1).max())
    if method == "b4":
        row |= {
            "solver_failures": ctrl.failures,
            "solver_inaccurate": ctrl.inaccurate,
            "max_slack": float(ctrl.max_slack),
            "call_ms_swarm": 1e3 * ctrl.call_time / max(ctrl.calls, 1),
        }
    else:
        row |= dict.fromkeys(B4_FIELDS)
    row |= passage_columns(cell, scn.obstacles, traj.p)
    return row | {"wall_s": wall, "params": job.config.params_dict()}


def run_job(job: Job) -> dict[str, Any]:
    """:func:`simulate_job`, with any exception turned into an error row (never raises)."""
    t0 = time.perf_counter()
    try:
        return simulate_job(job)
    except Exception as exc:  # a crashed run is a result, never the end of the batch
        return error_row(job, f"{type(exc).__name__}: {exc}", time.perf_counter() - t0)


def provenance() -> dict[str, Any]:
    """Git commit and dirty flag of the source tree, package and dependency versions."""
    root = Path(uavapf.__file__).resolve().parents[2]

    def git(*args: str) -> str:
        out = subprocess.run(
            ["git", "-C", str(root), *args], capture_output=True, text=True, timeout=60, check=True
        )
        return out.stdout.strip()

    try:
        commit, dirty = git("rev-parse", "HEAD"), bool(git("status", "--porcelain"))
    except (OSError, subprocess.SubprocessError):
        commit, dirty = "unknown", None
    deps = {name: importlib.metadata.version(name) for name in ("numpy", "scipy", "osqp")}
    return {
        "git_commit": commit,
        "git_dirty": dirty,
        "package_version": uavapf.__version__,
        "dependency_versions": deps,
    }


def results_path(name: str) -> Path:
    """``results_root()/experiments/<name>.jsonl`` (the only place rows are written)."""
    return results_root() / "experiments" / f"{name}.jsonl"


def read_rows(path: Path) -> tuple[list[dict[str, Any]], int]:
    """Stored rows and the byte length of the valid part (a partial last line is left out).

    Raises RunnerError for a corrupt line before the last newline.
    """
    path = Path(path)
    if not path.exists():
        return [], 0
    data = path.read_bytes()
    valid = data.rfind(b"\n") + 1
    rows = []
    for i, line in enumerate(data[:valid].split(b"\n")):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise RunnerError(f"{path}: corrupt line {i + 1}: {exc}") from None
    return rows, valid


@dataclass
class Plan:
    """What a batch will do: every job, the ones still to run, the stored rows."""

    path: Path
    jobs: list[Job]
    todo: list[Job]
    stored: int
    partial_bytes: int
    mixed: list[str]


def plan_experiment(
    exp: Experiment,
    prov: dict[str, Any],
    *,
    allow_mixed: bool = False,
    final: bool = False,
    allow_dirty: bool = False,
) -> Plan:
    """Check seeds, the source tree and stored rows, and list the jobs still to run (spec §2).

    Refuses (DirtyTreeError) when ``prov`` is not a clean tree (``git_dirty`` is not False)
    or a stored row was written from one, unless ``allow_dirty`` (T16a).
    """
    if exp.seeds[1] >= FINAL_SEED and not final:
        raise RunnerError(
            f"seeds >= {FINAL_SEED} are reserved for the main experiment; pass --final to use them"
        )
    path = results_path(exp.name)
    rows, valid = read_rows(path)
    if not allow_dirty:
        if prov["git_dirty"] is not False:
            raise DirtyTreeError(
                f"the source tree at {prov['git_commit']} has uncommitted changes (or git is "
                "unavailable); commit them first, or pass --allow-dirty"
            )
        dirty = sum(r.get("git_dirty") is not False for r in rows)
        if dirty:
            raise DirtyTreeError(
                f"{path}: {dirty} stored rows were written from a dirty or unknown source tree; "
                "use a new experiment name, or pass --allow-dirty"
            )
    size = path.stat().st_size if path.exists() else 0
    current = {c.name: c.hash for c in exp.configs}
    mixed = []
    commits = sorted({str(r.get("git_commit")) for r in rows} - {str(prov["git_commit"])})
    if commits:
        mixed.append(f"stored rows from other commit(s) {commits}, now {prov['git_commit']}")
    changed = sorted(
        {
            r["config"]
            for r in rows
            if r["config"] in current and r["config_hash"] != current[r["config"]]
        }
    )
    if changed:
        mixed.append(f"config hash changed for {changed}")
    if mixed and not allow_mixed:
        raise MixedResultsError(
            f"{path}: " + "; ".join(mixed) + ". Use a new experiment name, or pass --allow-mixed."
        )
    done = {(r["config"], r["config_hash"], r["cell"], r["seed"]) for r in rows}
    jobs = [
        Job(exp.name, c, cell, s) for c in exp.configs for cell in exp.cells for s in exp.seed_list
    ]
    todo = [j for j in jobs if j.key not in done]
    return Plan(path, jobs, todo, len(rows), size - valid, mixed)


def _spawn_pool(workers: int) -> ProcessPoolExecutor:
    limit_blas_threads()
    ctx = multiprocessing.get_context("spawn")
    return ProcessPoolExecutor(max_workers=workers, mp_context=ctx)


def _isolated(job: Job, run_fn: Callable[[Job], dict]) -> dict[str, Any]:
    with _spawn_pool(1) as pool:
        try:
            return pool.submit(run_fn, job).result()
        except BrokenProcessPool as exc:
            return error_row(job, f"WorkerCrash: worker process died ({exc})")


def execute(
    todo: list[Job],
    path: Path,
    prov: dict[str, Any],
    *,
    workers: int = 1,
    run_fn: Callable[[Job], dict] = run_job,
    progress: Callable[[dict[str, Any]], None] | None = None,
) -> int:
    """Run ``todo`` and append each row to ``path`` as it finishes; return the row count.

    workers <= 1 runs in this process. Otherwise at most ``workers`` jobs are in flight in a
    spawn pool. After a worker crash, the in-flight jobs are rerun one by one in fresh pools.
    KeyboardInterrupt cancels the queue; rows already written stay on disk.
    """
    path = Path(path)
    ensure_dir(path.parent)
    _, valid = read_rows(path)
    if path.exists() and path.stat().st_size > valid:
        with path.open("r+b") as fh:  # drop a partial last line (hard kill while writing)
            fh.truncate(valid)
    count = 0
    with path.open("ab") as fh:

        def write(row: dict[str, Any]) -> None:
            nonlocal count
            row = row | prov
            fh.write((json.dumps(row) + "\n").encode("utf-8"))
            fh.flush()
            os.fsync(fh.fileno())
            count += 1
            if progress is not None:
                progress(row)

        if workers <= 1:
            for job in todo:
                write(run_fn(job))
            return count

        queue = deque(todo)
        while queue:
            pool = _spawn_pool(workers)
            running: dict[Any, Job] = {}
            suspects: list[Job] = []
            broken = False
            try:
                while (queue or running) and not broken:
                    while queue and len(running) < workers:
                        job = queue.popleft()
                        try:
                            running[pool.submit(run_fn, job)] = job
                        except BrokenProcessPool:  # broke since the last wait()
                            queue.appendleft(job)
                            broken = True
                            break
                    if broken:
                        break
                    done, _ = wait(running, timeout=1.0, return_when=FIRST_COMPLETED)
                    for fut in done:
                        job = running.pop(fut)
                        exc = fut.exception()
                        if isinstance(exc, BrokenProcessPool):
                            suspects.append(job)
                            broken = True
                        elif exc is not None:
                            write(error_row(job, f"{type(exc).__name__}: {exc}"))
                        else:
                            write(fut.result())
                for fut, job in running.items():  # pool broke: keep finished results
                    if fut.done() and fut.exception() is None:
                        write(fut.result())
                    else:
                        suspects.append(job)
            except BaseException:
                pool.shutdown(wait=False, cancel_futures=True)
                raise
            pool.shutdown(wait=True)
            for job in suspects:
                write(_isolated(job, run_fn))
    return count


def run_experiment(
    exp: Experiment,
    *,
    workers: int = 1,
    dry_run: bool = False,
    allow_mixed: bool = False,
    final: bool = False,
    allow_dirty: bool = False,
    prov: dict[str, Any] | None = None,
    run_fn: Callable[[Job], dict] = run_job,
    progress: Callable[[dict[str, Any]], None] | None = None,
) -> tuple[Plan, int]:
    """Plan, then (unless ``dry_run``) execute; return the plan and the number of new rows."""
    prov = provenance() if prov is None else prov
    plan = plan_experiment(exp, prov, allow_mixed=allow_mixed, final=final, allow_dirty=allow_dirty)
    if dry_run or not plan.todo:
        return plan, 0
    return plan, execute(
        plan.todo, plan.path, prov, workers=workers, run_fn=run_fn, progress=progress
    )
