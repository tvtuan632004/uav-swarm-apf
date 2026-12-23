"""Score and statistics of experiment rows (spec: docs/specs/T16-runner-tuning.md §3-4)."""

from __future__ import annotations

import math
import statistics
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import numpy as np

Z95 = 1.959963984540054  # standard normal 97.5 % quantile
FAILED = ("collision", "error")


def run_score(row: Mapping[str, Any]) -> float:
    """-1 for a collision or an error, else 0.5 * success + 0.5 * arrived_fraction (D018)."""
    if row["outcome"] in FAILED:
        return -1.0
    return 0.5 * float(row["outcome"] == "success") + 0.5 * float(row["arrived_fraction"])


def median_formation_error(rows: Iterable[Mapping[str, Any]]) -> float:
    """Median formation error in m over success and timeout runs; inf if there are none."""
    values = [r["formation_error"] for r in rows if r["outcome"] in ("success", "timeout")]
    return float(statistics.median(values)) if values else math.inf


def config_score(rows: Iterable[Mapping[str, Any]], cells: Sequence[str]) -> float:
    """Mean over ``cells`` of the mean run score over the seeds of that cell.

    Raises ValueError if a cell has no row.
    """
    by_cell: dict[str, list[float]] = {c: [] for c in cells}
    for r in rows:
        if r["cell"] in by_cell:
            by_cell[r["cell"]].append(run_score(r))
    empty = [c for c, v in by_cell.items() if not v]
    if empty:
        raise ValueError(f"no rows for cell(s) {empty}")
    return float(np.mean([np.mean(v) for v in by_cell.values()]))


def wilson_interval(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """Wilson score interval for k successes in n trials; (nan, nan) if n = 0."""
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z / den * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, centre - half), min(1.0, centre + half))


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value from the discordant counts b and c."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(b, c) + 1))
    return min(1.0, 2 * tail / 2**n)


def holm(pvalues: Sequence[float]) -> list[float]:
    """Holm step-down adjusted p-values in the input order; NaN entries are left out."""
    idx = [i for i, p in enumerate(pvalues) if not math.isnan(p)]
    order = sorted(idx, key=lambda i: pvalues[i])
    m = len(order)
    out = [math.nan] * len(pvalues)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[i]))
        out[i] = running
    return out


def bootstrap_mean_ci(
    diffs: Sequence[float], *, n_boot: int = 10_000, level: float = 0.95, seed: int = 0
) -> tuple[float, float]:
    """Percentile bootstrap CI of the mean of paired differences (fixed rng seed)."""
    d = np.asarray(diffs, dtype=np.float64)
    if d.size == 0:
        return (math.nan, math.nan)
    if d.size == 1:
        return (float(d[0]), float(d[0]))
    rng = np.random.default_rng(seed)
    means = d[rng.integers(0, d.size, size=(n_boot, d.size))].mean(axis=1)
    lo, hi = np.quantile(means, [(1 - level) / 2, (1 + level) / 2])
    return (float(lo), float(hi))
