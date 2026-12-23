"""Per-cell tables and paired comparisons of experiment rows (spec: T16 §4)."""

from __future__ import annotations

import csv
import math
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from uavapf.experiments.stats import (
    bootstrap_mean_ci,
    holm,
    mcnemar_exact,
    median_formation_error,
    wilson_interval,
)
from uavapf.paths import ensure_dir

OUTCOMES = ("success", "collision", "timeout", "error")


def arrived(row: dict[str, Any]) -> float:
    """Arrived fraction of a row; 0 for an error row (T16a)."""
    return 0.0 if row["outcome"] == "error" else float(row["arrived_fraction"])


def index_rows(rows: Sequence[dict[str, Any]]) -> dict[tuple[str, str], dict[int, dict]]:
    """{(cell, config): {seed: row}}; raises ValueError on a duplicate (config, cell, seed)."""
    index: dict[tuple[str, str], dict[int, dict]] = {}
    dups = []
    for r in rows:
        bucket = index.setdefault((r["cell"], r["config"]), {})
        if r["seed"] in bucket:
            dups.append((r["config"], r["cell"], r["seed"]))
        bucket[r["seed"]] = r
    if dups:
        raise ValueError(
            f"duplicate rows for (config, cell, seed), e.g. {dups[:3]} ({len(dups)} in all); "
            "a changed configuration needs a new name"
        )
    return index


def _order(rows: Sequence[dict[str, Any]], key: str) -> list[str]:
    return list(dict.fromkeys(r[key] for r in rows))


def cell_table(rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """One summary row per (cell, config), in order of first appearance."""
    index = index_rows(rows)
    out = []
    for cell in _order(rows, "cell"):
        for config in _order(rows, "config"):
            runs = list(index.get((cell, config), {}).values())
            if not runs:
                continue
            counts = Counter(r["outcome"] for r in runs)
            ok = [r for r in runs if r["outcome"] != "error"]
            lo, hi = wilson_interval(counts["success"], len(runs))
            out.append(
                {
                    "cell": cell,
                    "config": config,
                    "method": runs[0]["method"],
                    "n": len(runs),
                    **{k: counts[k] for k in OUTCOMES},
                    "success_rate": counts["success"] / len(runs),
                    "success_ci_low": lo,
                    "success_ci_high": hi,
                    "arrived_fraction": float(np.mean([arrived(r) for r in runs])),  # error = 0
                    "median_formation_error": median_formation_error(runs),
                    "min_clearance": min((r["min_clearance"] for r in ok), default=math.nan),
                    "min_separation": min((r["min_separation"] for r in ok), default=math.nan),
                }
            )
    return out


def paired_table(
    rows: Sequence[dict[str, Any]], reference: str, *, n_boot: int = 10_000, seed: int = 0
) -> list[dict[str, Any]]:
    """Paired comparison of every other config against ``reference`` in every cell.

    Pairs are the seeds present for both (``n_pairs``); ``n_missing`` counts seeds present on
    one side only. An error counts as "not success" in the success test and as arrived
    fraction 0 in the difference (T16a). ``n_error_pairs`` counts pairs with an error on
    either side; only the collision test leaves them out. Holm correction is applied within
    the success family and within the collision family.
    """
    index = index_rows(rows)
    configs = _order(rows, "config")
    if reference not in configs:
        raise ValueError(f"reference {reference!r} not in the results ({configs})")
    out = []
    for cell in _order(rows, "cell"):
        ref = index.get((cell, reference), {})
        for config in configs:
            if config == reference:
                continue
            other = index.get((cell, config), {})
            common = sorted(set(ref) & set(other))
            pairs = [(ref[s], other[s]) for s in common]
            good = [(a, b) for a, b in pairs if "error" not in (a["outcome"], b["outcome"])]
            row: dict[str, Any] = {
                "cell": cell,
                "config": config,
                "reference": reference,
                "n_pairs": len(pairs),
                "n_missing": len(set(ref) ^ set(other)),
                "n_error_pairs": len(pairs) - len(good),
            }
            # success: every pair (an error is "not success"); collision: error pairs left out
            for event, used in (("success", pairs), ("collision", good)):
                b = sum(a["outcome"] == event and o["outcome"] != event for a, o in used)
                c = sum(a["outcome"] != event and o["outcome"] == event for a, o in used)
                row[f"{event}_ref"] = sum(a["outcome"] == event for a, _ in used)
                row[f"{event}_cfg"] = sum(o["outcome"] == event for _, o in used)
                row[f"{event}_b"], row[f"{event}_c"] = b, c
                row[f"p_{event}"] = mcnemar_exact(b, c) if used else math.nan
            diffs = [arrived(o) - arrived(a) for a, o in pairs]
            lo, hi = bootstrap_mean_ci(diffs, n_boot=n_boot, seed=seed)
            row["arrived_diff"] = float(np.mean(diffs)) if diffs else math.nan
            row["arrived_diff_ci_low"], row["arrived_diff_ci_high"] = lo, hi
            out.append(row)
    for event in ("success", "collision"):
        adjusted = holm([r[f"p_{event}"] for r in out])
        for r, p in zip(out, adjusted, strict=True):
            r[f"p_{event}_holm"] = p
    return out


def _write_csv(path: Path, table: list[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        if not table:
            return
        writer = csv.DictWriter(fh, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)


def _f(x: float, fmt: str = ".2f") -> str:
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else format(x, fmt)


def markdown(
    rows: Sequence[dict[str, Any]], cells: list[dict[str, Any]], paired: list[dict[str, Any]]
) -> str:
    """Markdown report: one table per cell, the paired table, provenance."""
    name = rows[0]["experiment"] if rows else "?"
    lines = [f"# Experiment report: {name}", "", f"{len(rows)} rows.", ""]
    for cell in dict.fromkeys(c["cell"] for c in cells):
        lines += [
            f"## {cell}",
            "",
            "| config | n | succ/coll/tout/err | success [Wilson 95%] | arrived (error = 0) | "
            "med. e_F (m) | min clear. (m) | min sep. (m) |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for c in (c for c in cells if c["cell"] == cell):
            lines.append(
                f"| {c['config']} | {c['n']} | {c['success']}/{c['collision']}/"
                f"{c['timeout']}/{c['error']} | {_f(100 * c['success_rate'], '.0f')} % "
                f"[{_f(100 * c['success_ci_low'], '.0f')}, {_f(100 * c['success_ci_high'], '.0f')}]"
                f" | {_f(c['arrived_fraction'], '.3f')} | {_f(c['median_formation_error'], '.3f')}"
                f" | {_f(c['min_clearance'], '.3f')} | {_f(c['min_separation'], '.3f')} |"
            )
        lines.append("")
    if paired:
        ref = paired[0]["reference"]
        lines += [
            f"## Paired comparison against `{ref}` (common seeds)",
            "",
            "McNemar exact tests, Holm-adjusted within each family; b = reference only, "
            "c = config only. Δ arrived = config − reference, bootstrap 95 % CI. An error "
            "counts as not success and as arrived 0; the collision test leaves error pairs out.",
            "",
            "| cell | config | pairs | missing | error pairs | success b/c | p (Holm) | "
            "collision b/c | p (Holm) | Δ arrived [95% CI] |",
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
        for p in paired:
            lines.append(
                f"| {p['cell']} | {p['config']} | {p['n_pairs']} | {p['n_missing']} | "
                f"{p['n_error_pairs']} | {p['success_b']}/{p['success_c']} | "
                f"{_f(p['p_success_holm'], '.3g')} | {p['collision_b']}/{p['collision_c']} | "
                f"{_f(p['p_collision_holm'], '.3g')} | {_f(p['arrived_diff'], '+.3f')} "
                f"[{_f(p['arrived_diff_ci_low'], '+.3f')}, "
                f"{_f(p['arrived_diff_ci_high'], '+.3f')}] |"
            )
        lines.append("")
    commits = Counter((r.get("git_commit"), r.get("git_dirty")) for r in rows)
    hashes = {}
    for r in rows:
        hashes.setdefault(r["config"], set()).add(r["config_hash"])
    lines += ["## Provenance", ""]
    lines += [f"- commit {c} (dirty: {d}): {k} rows" for (c, d), k in commits.items()]
    lines += [f"- {cfg}: config hash {', '.join(sorted(h))}" for cfg, h in hashes.items()]
    return "\n".join(lines) + "\n"


def write_report(
    rows: Sequence[dict[str, Any]], reference: str | None, out_dir: Path, stem: str
) -> list[Path]:
    """Write the cell CSV, the paired CSV (only with a reference) and the Markdown report."""
    out_dir = ensure_dir(Path(out_dir))
    cells = cell_table(rows)
    paired = paired_table(rows, reference) if reference is not None else []
    paths = [out_dir / f"{stem}_cells.csv"]
    _write_csv(paths[0], cells)
    if reference is not None:
        paths.append(out_dir / f"{stem}_paired.csv")
        _write_csv(paths[-1], paired)
    paths.append(out_dir / f"{stem}_report.md")
    paths[-1].write_text(markdown(rows, cells, paired), encoding="utf-8")
    return paths
