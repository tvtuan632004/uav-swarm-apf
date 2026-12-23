"""Per-cell table and paired comparison of an experiment (T16, spec §4).

Writes <stem>_cells.csv, <stem>_paired.csv and <stem>_report.md next to the results file
(or into --out-dir). Pairs are the seeds present for both configs; missing and error pairs
are counted, never dropped silently.

Run: uv run python scripts/report_experiment.py RESULTS.jsonl --reference NAME [--out-dir DIR]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from uavapf.experiments import read_rows
from uavapf.experiments.report import write_report


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("results", type=Path, help="results .jsonl file")
    ap.add_argument("--reference", default=None, help="config name for the paired comparison")
    ap.add_argument("--out-dir", type=Path, default=None)
    ap.add_argument("--pool-config", help="config to pool against --reference")
    ap.add_argument(
        "--pool-cells", nargs="+", default=(), help="cell IDs for the pooled comparison"
    )
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        rows, _ = read_rows(args.results)
        if not rows:
            raise ValueError(f"no rows in {args.results}")
        out_dir = args.out_dir or args.results.parent
        paths = write_report(
            rows,
            args.reference,
            out_dir,
            args.results.stem,
            pool_config=args.pool_config,
            pool_cells=args.pool_cells,
        )
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
