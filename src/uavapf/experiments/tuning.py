"""Equal-budget tuning stages from one search file (spec: docs/specs/T16-runner-tuning.md §3)."""

from __future__ import annotations

import hashlib
import json
import math
import zlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import yaml
from scipy.stats import qmc

from uavapf.experiments.spec import (
    FINAL_SEED,
    METHODS,
    Cell,
    Experiment,
    ExperimentError,
    RunConfig,
    _check_keys,
    _check_name,
    make_config,
    method_defaults,
    parse_cell,
    parse_seeds,
)
from uavapf.experiments.stats import config_score, median_formation_error

STAGES = ("stage1", "stage2", "validation")
SIG_DIGITS = 4  # sampled values are rounded to 4 significant digits
SCORE_DECIMALS = 9  # T16a: scores are compared rounded (distinct scores differ by >= 2e-4)


@dataclass(frozen=True)
class Dim:
    """One sampled parameter: kind "linear", "log" or "choice"."""

    name: str
    kind: str
    low: float = 0.0
    high: float = 0.0
    choices: tuple[Any, ...] = ()

    def value(self, u: float) -> Any:
        """Map u in [0, 1) to a parameter value."""
        if self.kind == "choice":
            return self.choices[min(int(u * len(self.choices)), len(self.choices) - 1)]
        if self.kind == "log":
            x = math.exp(math.log(self.low) + u * (math.log(self.high) - math.log(self.low)))
        else:
            x = self.low + u * (self.high - self.low)
        return min(max(float(f"{x:.{SIG_DIGITS}g}"), self.low), self.high)


@dataclass(frozen=True)
class MethodSpace:
    """Search space of one method: base, sampled dims (sorted by name), tied parameters."""

    method: str
    base: str
    dims: tuple[Dim, ...]
    tied: tuple[tuple[str, str], ...]  # (parameter, same_as)


@dataclass(frozen=True)
class Search:
    """A parsed search file."""

    name: str
    sobol_seed: int
    per_method: int
    spaces: tuple[MethodSpace, ...]
    cells: tuple[Cell, ...]
    extra_cells: tuple[Cell, ...]
    seeds: Mapping[str, tuple[int, int]]
    keep: Mapping[str, int]
    digest: str


def _parse_dim(method: str, name: str, spec: Any) -> Dim | tuple[str, str]:
    where = f"methods.{method}.space.{name}"
    if isinstance(spec, Mapping) and "same_as" in spec:
        _check_keys(where, spec, {"same_as"}, set())
        return (name, spec["same_as"])
    if isinstance(spec, Mapping) and "choices" in spec:
        _check_keys(where, spec, {"choices"}, set())
        if not isinstance(spec["choices"], list) or len(spec["choices"]) < 2:
            raise ExperimentError(f"{where}: choices must be a list of >= 2 values")
        return Dim(name, "choice", choices=tuple(spec["choices"]))
    _check_keys(where, spec, {"low", "high"}, {"log"})
    low, high, log = spec["low"], spec["high"], spec.get("log", False)
    if not all(isinstance(v, int | float) and not isinstance(v, bool) for v in (low, high)):
        raise ExperimentError(f"{where}: low and high must be numbers")
    if not (math.isfinite(low) and math.isfinite(high) and low < high):
        raise ExperimentError(f"{where}: need finite low < high")
    if not isinstance(log, bool) or (log and low <= 0):
        raise ExperimentError(f"{where}: log must be true/false, and log needs low > 0")
    return Dim(name, "log" if log else "linear", float(low), float(high))


def parse_search(data: Any) -> Search:
    """Validate a search mapping (spec §3); raises ExperimentError."""
    req = {"name", "sobol_seed", "configs_per_method", "methods", "cells", "stages"}
    _check_keys("search", data, req, {"description", "validation_extra_cells"})
    name = _check_name("search", data["name"])
    seed, per = data["sobol_seed"], data["configs_per_method"]
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ExperimentError("search: sobol_seed must be an integer >= 0")
    if isinstance(per, bool) or not isinstance(per, int) or per < 2 or per & (per - 1):
        raise ExperimentError("search: configs_per_method must be a power of 2, >= 2")
    if not isinstance(data["methods"], Mapping) or not data["methods"]:
        raise ExperimentError("search: methods must be a non-empty mapping")
    spaces = []
    for method in METHODS:  # fixed order apf, b1, b2, b4
        if method not in data["methods"]:
            continue
        item = data["methods"][method]
        _check_keys(f"methods.{method}", item, {"space"}, {"base"})
        base, space = item.get("base", "defaults"), item["space"]
        if not isinstance(space, Mapping) or not space:
            raise ExperimentError(f"methods.{method}.space must be a non-empty mapping")
        known = method_defaults(method)
        dims, tied = [], []
        for pname in sorted(space):
            if pname not in known or pname == "d_min":
                raise ExperimentError(f"methods.{method}.space: unknown parameter {pname!r}")
            got = _parse_dim(method, pname, space[pname])
            (tied if isinstance(got, tuple) else dims).append(got)
        names = {d.name for d in dims}
        for pname, src in tied:
            if src not in names:
                raise ExperimentError(f"methods.{method}.space.{pname}: same_as must be sampled")
        make_config(f"{method}-check", method, base)  # validates the base
        spaces.append(MethodSpace(method, base, tuple(dims), tuple(tied)))
    unknown = set(data["methods"]) - set(METHODS)
    if unknown:
        raise ExperimentError(f"search.methods: unknown method(s) {sorted(unknown)}")
    cells = tuple(parse_cell(c, f"cells[{i}]") for i, c in enumerate(data["cells"]))
    extra = tuple(
        parse_cell(c, f"validation_extra_cells[{i}]")
        for i, c in enumerate(data.get("validation_extra_cells") or [])
    )
    if len({c.id for c in cells + extra}) != len(cells) + len(extra):
        raise ExperimentError("search: cells must be unique")
    _check_keys("stages", data["stages"], set(STAGES), set())
    seeds, keep = {}, {}
    for stage in STAGES:
        item = data["stages"][stage]
        _check_keys(
            f"stages.{stage}", item, {"seeds"} | ({"keep"} if stage != "stage1" else set()), set()
        )
        seeds[stage] = parse_seeds(item["seeds"], f"stages.{stage}.seeds")
        if seeds[stage][1] >= FINAL_SEED:
            raise ExperimentError(f"stages.{stage}: tuning seeds must be < {FINAL_SEED}")
        if stage != "stage1":
            k = item["keep"]
            if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= per:
                raise ExperimentError(f"stages.{stage}.keep must be an integer in [1, {per}]")
            keep[stage] = k
    spans = sorted(seeds.values())
    if any(a[1] >= b[0] for a, b in zip(spans, spans[1:], strict=False)):
        raise ExperimentError("stages: seed ranges must be disjoint")
    if keep["validation"] > keep["stage2"]:
        raise ExperimentError("stages: validation.keep must be <= stage2.keep")
    canon = json.dumps(data, sort_keys=True, default=str, separators=(",", ":"))
    digest = hashlib.sha256(canon.encode("utf-8")).hexdigest()[:16]
    return Search(name, seed, per, tuple(spaces), cells, extra, seeds, keep, digest)


def load_search(path: Path) -> Search:
    """Read and validate a search YAML file."""
    with Path(path).open(encoding="utf-8") as fh:
        return parse_search(yaml.safe_load(fh))


def unit_points(space: MethodSpace, sobol_seed: int, n: int) -> np.ndarray:
    """(n, d) scrambled Sobol points in [0, 1); n must be a power of 2."""
    rng = np.random.default_rng([sobol_seed, zlib.crc32(space.method.encode("ascii"))])
    sobol = qmc.Sobol(len(space.dims), scramble=True, rng=rng)
    return sobol.random_base2(int(round(math.log2(n))))


def config_name(method: str, k: int, per: int) -> str:
    return f"{method}-{k:0{len(str(per - 1))}d}"


def sample_configs(search: Search, space: MethodSpace) -> list[RunConfig]:
    """Configs 0..per-1 of one method: 0 is the base (current default), k uses Sobol point k."""
    u = unit_points(space, search.sobol_seed, search.per_method)
    out = [make_config(config_name(space.method, 0, search.per_method), space.method, space.base)]
    for k in range(1, search.per_method):
        params = {d.name: d.value(float(u[k, j])) for j, d in enumerate(space.dims)}
        params |= {pname: params[src] for pname, src in space.tied}
        name = config_name(space.method, k, search.per_method)
        out.append(make_config(name, space.method, space.base, params))
    return out


def _experiment(search: Search, stage: str, configs: Sequence[RunConfig]) -> Experiment:
    cells = search.cells + (search.extra_cells if stage == "validation" else ())
    text = f"make_tuning.py {stage} of search {search.name!r} (digest {search.digest})"
    name = f"{search.name}-{stage}"
    return Experiment(name, tuple(configs), cells, search.seeds[stage], text, search.digest)


def stage1(search: Search) -> Experiment:
    """All configs_per_method configs of every method (spec §3)."""
    configs = [c for space in search.spaces for c in sample_configs(search, space)]
    return _experiment(search, "stage1", configs)


def rank_stage(exp: Experiment, rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Score every config of a finished stage; raises ValueError if any row is missing or
    if a (config, cell, seed) has more than one row.

    Order: method (apf, b1, b2, b4), then higher score rounded to ``SCORE_DECIMALS`` decimals
    (equal results summed in another seed order are a tie, T16a), lower median formation
    error, earlier config in the stage file. ``rank`` is 1-based within the method.
    """
    seen: set[tuple[str, str, int]] = set()
    dups = []
    for r in rows:
        k = (r["config"], r["cell"], r["seed"])
        if k in seen:
            dups.append(k)
        seen.add(k)
    if dups:
        raise ValueError(
            f"stage {exp.name}: duplicate rows for (config, cell, seed), e.g. {dups[:3]} "
            f"({len(dups)} in all); a changed configuration needs a new name"
        )
    keyed = {(r["config"], r["config_hash"], r["cell"], r["seed"]): r for r in rows}
    cells = [c.id for c in exp.cells]
    missing, out = 0, []
    for i, cfg in enumerate(exp.configs):
        mine = [keyed.get((cfg.name, cfg.hash, c, s)) for c in cells for s in exp.seed_list]
        missing += sum(r is None for r in mine)
        if any(r is None for r in mine):
            continue
        out.append(
            {
                "method": cfg.method,
                "config": cfg.name,
                "score": round(config_score(mine, cells), SCORE_DECIMALS),
                "median_formation_error": median_formation_error(mine),
                "index": i,
                "runs": len(mine),
                "collisions": sum(r["outcome"] == "collision" for r in mine),
                "errors": sum(r["outcome"] == "error" for r in mine),
                "params": json.dumps(dict(cfg.overrides), sort_keys=True),
            }
        )
    if missing:
        total = len(exp.configs) * len(cells) * len(exp.seed_list)
        raise ValueError(f"stage {exp.name} is incomplete: {missing} of {total} rows missing")
    out.sort(
        key=lambda r: (
            METHODS.index(r["method"]),
            -r["score"],
            r["median_formation_error"],
            r["index"],
        )
    )
    for method in METHODS:
        for rank, r in enumerate((r for r in out if r["method"] == method), start=1):
            r["rank"] = rank
    return out


def check_previous_stage(
    search: Search, prev: Experiment, rows: Sequence[Mapping[str, Any]]
) -> None:
    """Refuse (ValueError) a previous stage written from another search file, or whose rows
    come from more than one commit or from a dirty (or unknown) source tree (T16a)."""
    if prev.search_digest != search.digest:
        raise ValueError(
            f"{prev.name} was written from search digest {prev.search_digest or '(none)'}, "
            f"but the search file has digest {search.digest}; write every stage from one file"
        )
    commits = sorted({str(r.get("git_commit")) for r in rows})
    if len(commits) > 1:
        raise ValueError(f"rows of {prev.name} come from {len(commits)} commits: {commits}")
    dirty = sum(r.get("git_dirty") is not False for r in rows)
    if dirty:
        raise ValueError(
            f"{dirty} rows of {prev.name} were written from a dirty or unknown source tree"
        )


def next_stage(
    search: Search, stage: str, prev: Experiment, rows: Sequence[Mapping[str, Any]]
) -> tuple[Experiment, list[dict[str, Any]]]:
    """Stage 2 (best ``keep`` per method of stage 1) or validation (best ``keep`` of stage 2
    plus the default config of each method). Returns the experiment and the ranking.

    Raises ValueError if :func:`check_previous_stage` or :func:`rank_stage` refuses."""
    if stage not in ("stage2", "validation"):
        raise ValueError("stage must be 'stage2' or 'validation'")
    check_previous_stage(search, prev, rows)
    ranking = rank_stage(prev, rows)
    by_name = {c.name: c for c in prev.configs}
    chosen = [by_name[r["config"]] for r in ranking if r["rank"] <= search.keep[stage]]
    if stage == "validation":
        for space in search.spaces:
            name = config_name(space.method, 0, search.per_method)
            default = make_config(name, space.method, space.base)
            if all(c.name != default.name for c in chosen):
                chosen.append(default)
        chosen.sort(key=lambda c: (METHODS.index(c.method), c.name))
    return _experiment(search, stage, chosen), ranking
