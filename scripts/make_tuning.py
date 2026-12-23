"""Write the tuning stage files from one search file (T16, spec §3, D018).

Stage 1 is written from the search file alone. Stage 2 and validation need the complete
rows of the previous stage ($UAVAPF_RESULTS/experiments/<name>-stage1.jsonl, ...) and also
write the ranking of that stage. Files go to $UAVAPF_RESULTS/tuning/<name>/ unless --out-dir.

Run: uv run python scripts/make_tuning.py configs/tuning/search.yaml --stage 1|2|validation
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from uavapf.experiments import ExperimentError, load_experiment, read_rows, results_path
from uavapf.experiments.spec import dump_yaml
from uavapf.experiments.tuning import load_search, next_stage, stage1
from uavapf.paths import ensure_dir, results_root

PREVIOUS = {"stage2": "stage1", "validation": "stage2"}


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("search", type=Path, help="search YAML file")
    ap.add_argument("--stage", choices=("1", "2", "validation"), required=True)
    ap.add_argument("--out-dir", type=Path, default=None, help="default results_root()/tuning/NAME")
    ap.add_argument("--force", action="store_true", help="overwrite a different stage file")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        search = load_search(args.search)
    except (OSError, ExperimentError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    out_dir = ensure_dir(args.out_dir or results_root() / "tuning" / search.name)
    stage = {"1": "stage1", "2": "stage2"}.get(args.stage, args.stage)
    if stage == "stage1":
        exp = stage1(search)
    else:
        prev_file = out_dir / f"{PREVIOUS[stage]}.yaml"
        try:
            prev = load_experiment(prev_file)
            rows, _ = read_rows(results_path(prev.name))
            exp, ranking = next_stage(search, stage, prev, rows)
        except (OSError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        rank_file = out_dir / f"ranking-{PREVIOUS[stage]}.csv"
        with rank_file.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(ranking[0]))
            writer.writeheader()
            writer.writerows(ranking)
        print(f"ranking of {prev.name} -> {rank_file}")
    text = dump_yaml(exp.to_yaml())
    out = out_dir / f"{stage}.yaml"
    if out.exists() and out.read_text(encoding="utf-8") != text and not args.force:
        print(f"error: {out} exists with other content (use --force)", file=sys.stderr)
        return 1
    out.write_text(text, encoding="utf-8")
    runs = len(exp.configs) * len(exp.cells) * len(exp.seed_list)
    print(f"{exp.name}: {len(exp.configs)} configs, {runs} runs -> {out}")
    print(f'next: uv run python scripts/run_experiment.py "{out}" --workers 16')
    return 0


if __name__ == "__main__":
    sys.exit(main())
