"""Run an experiment file: one row per (config, cell, seed), resumable (T16, spec §2).

Rows go to $UAVAPF_RESULTS/experiments/<name>.jsonl, one JSON object per line, appended as
each run finishes. Rerun the same command to continue after an interruption.

Run: uv run python scripts/run_experiment.py FILE.yaml [--workers N] [--dry-run]
        [--allow-mixed] [--allow-dirty] [--final]
A dirty source tree is refused unless --allow-dirty (T16a).
"""

from __future__ import annotations

import os

# BLAS threads fixed to 1 before numpy is imported (inherited by the spawned workers)
for _key in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "BLIS_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[_key] = "1"

import argparse  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from collections import Counter  # noqa: E402
from pathlib import Path  # noqa: E402

from uavapf.experiments import (  # noqa: E402
    ExperimentError,
    RunnerError,
    load_experiment,
    plan_experiment,
    provenance,
    run_experiment,
)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", type=Path, help="experiment YAML file")
    ap.add_argument("--workers", type=int, default=1, help="worker processes (default 1)")
    ap.add_argument("--dry-run", action="store_true", help="validate and count, run nothing")
    ap.add_argument(
        "--allow-mixed", action="store_true", help="accept stored rows of another commit/hash"
    )
    ap.add_argument(
        "--allow-dirty", action="store_true", help="run from a tree with uncommitted changes"
    )
    ap.add_argument("--final", action="store_true", help="allow seeds >= 1000 (main experiment)")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.workers < 1:
        print("error: --workers must be >= 1", file=sys.stderr)
        return 1
    try:
        exp = load_experiment(args.file)
    except (OSError, ExperimentError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    prov = provenance()
    if prov["git_dirty"] is not False and args.allow_dirty:
        print(f"warning (--allow-dirty): the source tree at {prov['git_commit'][:12]} is not clean")
    t0 = time.perf_counter()
    state = {"done": 0, "total": 0}

    def progress(row: dict) -> None:
        state["done"] += 1
        print(
            f"[{state['done']}/{state['total']}] {row['config']} {row['cell']} seed {row['seed']}"
            f": {row['outcome']} ({row['wall_s'] or 0:.1f} s)",
            flush=True,
        )

    try:
        plan = plan_experiment(
            exp, prov, allow_mixed=args.allow_mixed, final=args.final, allow_dirty=args.allow_dirty
        )
        state["total"] = len(plan.todo)
        per_method = Counter(j.config.method for j in plan.todo)
        print(
            f"{exp.name}: {len(exp.configs)} configs x {len(exp.cells)} cells x "
            f"{len(exp.seed_list)} seeds = {len(plan.jobs)} jobs; stored rows {plan.stored}; "
            f"to run {len(plan.todo)} {dict(per_method)}\n-> {plan.path}"
        )
        if plan.partial_bytes:
            print(f"a partial last line ({plan.partial_bytes} bytes) will be dropped")
        for note in plan.mixed:
            print(f"warning (--allow-mixed): {note}")
        if args.dry_run:
            return 0
        _, written = run_experiment(
            exp,
            workers=args.workers,
            allow_mixed=args.allow_mixed,
            final=args.final,
            allow_dirty=args.allow_dirty,
            prov=prov,
            progress=progress,
        )
    except RunnerError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print(
            f"\ninterrupted: {state['done']} new rows on disk; rerun the same command to continue",
            file=sys.stderr,
        )
        return 130
    print(f"{written} new rows in {time.perf_counter() - t0:.0f} s -> {plan.path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
