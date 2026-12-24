"""Experiment files: configurations x cells x seeds (spec: docs/specs/T16-runner-tuning.md §1)."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from uavapf.baselines import HOCBFConfig, KhatibConfig, OlfatiSaberConfig
from uavapf.control import PRESETS, APFConfig, law_preset
from uavapf.scenarios.generate import FORMATIONS, SCENARIOS, VARIANTS

METHODS = ("apf", "b1", "b2", "b4")  # T14: b2 added; the order of apf, b1, b4 is unchanged
FINAL_SEED = 1000  # seeds >= 1000 are reserved for the main experiment (--final)
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]*")
_FIXED = ("d_min",)  # scenario collision distance, shared with the collision metric
_LAW = {"obstacle_damping": "absolute", "gyro_frame": "relative"}
_OPTIONAL_LAW = {"saturation_cap": "none"}
_LAW_CHOICES = {
    "obstacle_damping": ("absolute", "relative"),
    "gyro_frame": ("relative", "absolute"),
    "saturation_cap": ("none", "auto"),
}
_DATACLASS = {"apf": APFConfig, "b1": KhatibConfig, "b2": OlfatiSaberConfig, "b4": HOCBFConfig}


class ExperimentError(ValueError):
    """Invalid experiment or search file."""


def _check_keys(where: str, data: Any, required: set[str], optional: set[str]) -> None:
    if not isinstance(data, Mapping):
        raise ExperimentError(f"{where}: expected a mapping, got {type(data).__name__}")
    unknown = set(data) - required - optional
    if unknown:
        raise ExperimentError(f"{where}: unknown key(s) {sorted(unknown)}")
    missing = required - set(data)
    if missing:
        raise ExperimentError(f"{where}: missing key(s) {sorted(missing)}")


def _check_name(where: str, value: Any) -> str:
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        raise ExperimentError(f"{where}: name must match {_NAME.pattern}, got {value!r}")
    return value


def method_defaults(method: str) -> dict[str, Any]:
    """Full default parameters of ``method`` (the "defaults" base)."""
    if method not in METHODS:
        raise ExperimentError(f"method must be one of {METHODS}, got {method!r}")
    params = dataclasses.asdict(_DATACLASS[method]())
    if method == "apf":
        params.update(_LAW)
    return params


def _coerce(name: str, value: Any, default: Any) -> Any:
    if isinstance(value, bool):
        raise ExperimentError(f"param {name}: booleans are not allowed")
    if isinstance(default, float):
        if isinstance(value, str) and value.strip().lower() in ("inf", "+inf", "infinity"):
            return math.inf
        if not isinstance(value, int | float):
            raise ExperimentError(f"param {name}: expected a number, got {value!r}")
        return float(value)
    if isinstance(default, int):
        if not isinstance(value, int):
            raise ExperimentError(f"param {name}: expected an integer, got {value!r}")
        return value
    if not isinstance(value, str):
        raise ExperimentError(f"param {name}: expected a string, got {value!r}")
    return value


def resolve_params(method: str, base: str, overrides: Mapping[str, Any]) -> dict[str, Any]:
    """Full parameter dict of one configuration: base, then coerced overrides.

    Raises ExperimentError for an unknown base, an unknown or fixed parameter name, a wrong
    type, or values the configuration dataclass rejects.
    """
    params = method_defaults(method)
    if method == "apf":
        params.update(_OPTIONAL_LAW)
    if base != "defaults":
        if method != "apf" or base not in PRESETS:
            allowed = ["defaults", *sorted(PRESETS)] if method == "apf" else ["defaults"]
            raise ExperimentError(f"base for {method} must be one of {allowed}, got {base!r}")
        preset = law_preset(base)
        params.update(dataclasses.asdict(preset.config(APFConfig())))
        params.update(preset.tracking_options())
    for key, value in overrides.items():
        if key in _FIXED:
            raise ExperimentError(f"param {key} is fixed by the scenario and cannot be set")
        if key not in params:
            raise ExperimentError(f"unknown parameter {key!r} for method {method}")
        params[key] = _coerce(key, value, params[key])
    fields = {k: v for k, v in params.items() if k not in _LAW and k not in _OPTIONAL_LAW}
    try:
        _DATACLASS[method](**fields)
    except (TypeError, ValueError) as exc:
        raise ExperimentError(f"invalid {method} parameters: {exc}") from exc
    if method == "apf":
        for key, choices in _LAW_CHOICES.items():
            if params[key] not in choices:
                raise ExperimentError(f"{key} must be one of {choices}")
        if params["saturation_cap"] == "none":
            # T13h: preserve the original canonical parameters and hashes.
            del params["saturation_cap"]
        elif (
            params["gyro_frame"] != "absolute"
            or params["obstacle_damping"] != "absolute"
            or not math.isfinite(params["attraction_cap"])
        ):
            raise ExperimentError(
                "saturation_cap auto requires absolute frames and finite attraction_cap"
            )
    return params


def config_hash(method: str, params: Mapping[str, Any]) -> str:
    """First 16 hex digits of the sha256 of the canonical JSON of (method, full params)."""
    text = json.dumps(
        {"method": method, "params": dict(params)}, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


@dataclass(frozen=True)
class RunConfig:
    """One named configuration: method, base, overrides and the resolved full parameters."""

    name: str
    method: str
    base: str
    overrides: tuple[tuple[str, Any], ...]
    params: tuple[tuple[str, Any], ...]  # full, sorted by name
    hash: str

    def params_dict(self) -> dict[str, Any]:
        return dict(self.params)

    def to_yaml(self) -> dict[str, Any]:
        out: dict[str, Any] = {"name": self.name, "method": self.method, "base": self.base}
        if self.overrides:
            out["params"] = dict(self.overrides)
        return out


def make_config(
    name: str, method: str, base: str = "defaults", overrides: Mapping[str, Any] | None = None
) -> RunConfig:
    """Validated :class:`RunConfig`; overrides are stored coerced."""
    _check_name("config", name)
    if method not in METHODS:
        raise ExperimentError(f"config {name}: method must be one of {METHODS}")
    if not isinstance(base, str):
        raise ExperimentError(f"config {name}: base must be a string")
    overrides = dict(overrides or {})
    if not all(isinstance(k, str) for k in overrides):
        raise ExperimentError(f"config {name}: parameter names must be strings")
    try:
        params = resolve_params(method, base, overrides)
    except ExperimentError as exc:
        raise ExperimentError(f"config {name}: {exc}") from None
    coerced = tuple((k, params[k]) for k in overrides if k in params)
    full = tuple(sorted(params.items()))
    return RunConfig(name, method, base, coerced, full, config_hash(method, params))


@dataclass(frozen=True)
class Cell:
    """One scenario setting; ``a_max`` None means unsaturated, ``dt`` None the default."""

    scenario: str
    variant: str | None
    n: int
    formation: str
    a_max: float | None
    random_geometry: bool
    dt: float | None = None

    @property
    def scenario_name(self) -> str:
        return self.scenario if self.variant is None else f"{self.scenario}-{self.variant}"

    @property
    def id(self) -> str:
        a = "inf" if self.a_max is None else f"{self.a_max:g}"
        out = f"{self.scenario_name}/N{self.n}/{self.formation}/a{a}"
        if self.random_geometry:
            out += "/rg"
        if self.dt is not None:
            out += f"/dt{self.dt:g}"
        return out

    def to_yaml(self) -> dict[str, Any]:
        out: dict[str, Any] = {"scenario": self.scenario}
        if self.variant is not None:
            out["variant"] = self.variant
        out |= {
            "n": self.n,
            "formation": self.formation,
            "a_max": "inf" if self.a_max is None else self.a_max,
            "random_geometry": self.random_geometry,
        }
        if self.dt is not None:
            out["dt"] = self.dt
        return out


_CELL_REQ = {"scenario", "n", "a_max"}
_CELL_OPT = {"variant", "formation", "random_geometry", "dt"}


def parse_cell(data: Any, where: str = "cell") -> Cell:
    """Validated :class:`Cell` from a YAML mapping (defaults in the spec §1)."""
    _check_keys(where, data, _CELL_REQ, _CELL_OPT)
    sid = data["scenario"]
    if sid not in SCENARIOS:
        raise ExperimentError(f"{where}: scenario must be one of {SCENARIOS}, got {sid!r}")
    variant = data.get("variant", VARIANTS[sid][0])
    if variant not in VARIANTS[sid]:
        raise ExperimentError(f"{where}: {sid} variant must be one of {VARIANTS[sid]}")
    n = data["n"]
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ExperimentError(f"{where}: n must be an integer >= 1")
    formation = data.get("formation", "wedge")
    if formation not in FORMATIONS:
        raise ExperimentError(f"{where}: formation must be one of {FORMATIONS}")
    a_raw = data["a_max"]
    if isinstance(a_raw, str) and a_raw.strip().lower() in ("inf", "+inf", "infinity"):
        a_raw = math.inf
    if isinstance(a_raw, bool) or not isinstance(a_raw, int | float) or not a_raw > 0:
        raise ExperimentError(f"{where}: a_max must be a number > 0 or inf")
    a_max = None if math.isinf(a_raw) else float(a_raw)
    rg = data.get("random_geometry", False)
    if not isinstance(rg, bool):
        raise ExperimentError(f"{where}: random_geometry must be true or false")
    dt = data.get("dt")
    if dt is not None:
        if isinstance(dt, bool) or not isinstance(dt, int | float) or not 0 < dt < math.inf:
            raise ExperimentError(f"{where}: dt must be a positive number or null")
        dt = float(dt)
    return Cell(sid, variant, n, formation, a_max, rg, dt)


def parse_seeds(data: Any, where: str = "seeds") -> tuple[int, int]:
    """(first, last), inclusive, 0 <= first <= last."""
    _check_keys(where, data, {"first", "last"}, set())
    first, last = data["first"], data["last"]
    for v in (first, last):
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise ExperimentError(f"{where}: first and last must be integers >= 0")
    if first > last:
        raise ExperimentError(f"{where}: need first <= last")
    return first, last


@dataclass(frozen=True)
class Experiment:
    """A parsed experiment file."""

    name: str
    configs: tuple[RunConfig, ...]
    cells: tuple[Cell, ...]
    seeds: tuple[int, int]
    description: str = ""
    search_digest: str = ""  # T16a: digest of the search file a tuning stage was written from

    @property
    def seed_list(self) -> list[int]:
        return list(range(self.seeds[0], self.seeds[1] + 1))

    def to_yaml(self) -> dict[str, Any]:
        out: dict[str, Any] = {"name": self.name}
        if self.description:
            out["description"] = self.description
        if self.search_digest:
            out["search_digest"] = self.search_digest
        out["seeds"] = {"first": self.seeds[0], "last": self.seeds[1]}
        out["configs"] = [c.to_yaml() for c in self.configs]
        out["cells"] = [c.to_yaml() for c in self.cells]
        return out


def parse_experiment(data: Any) -> Experiment:
    """Validate an experiment mapping (spec §1); raises ExperimentError."""
    _check_keys(
        "experiment", data, {"name", "seeds", "configs", "cells"}, {"description", "search_digest"}
    )
    name = _check_name("experiment", data["name"])
    description = data.get("description", "")
    if not isinstance(description, str):
        raise ExperimentError("experiment: description must be a string")
    digest = data.get("search_digest", "")
    if not isinstance(digest, str):
        raise ExperimentError("experiment: search_digest must be a string")
    if not isinstance(data["configs"], list) or not data["configs"]:
        raise ExperimentError("experiment: configs must be a non-empty list")
    if not isinstance(data["cells"], list) or not data["cells"]:
        raise ExperimentError("experiment: cells must be a non-empty list")
    configs = []
    for i, item in enumerate(data["configs"]):
        _check_keys(f"configs[{i}]", item, {"name", "method"}, {"base", "params"})
        params = item.get("params") or {}
        if not isinstance(params, Mapping):
            raise ExperimentError(f"configs[{i}]: params must be a mapping")
        configs.append(
            make_config(item["name"], item["method"], item.get("base", "defaults"), params)
        )
    names = [c.name for c in configs]
    if len(set(names)) != len(names):
        raise ExperimentError("experiment: config names must be unique")
    cells = [parse_cell(c, f"cells[{i}]") for i, c in enumerate(data["cells"])]
    ids = [c.id for c in cells]
    if len(set(ids)) != len(ids):
        raise ExperimentError("experiment: cells must be unique")
    seeds = parse_seeds(data["seeds"])
    return Experiment(name, tuple(configs), tuple(cells), seeds, description, digest)


def load_experiment(path: Path) -> Experiment:
    """Read and validate an experiment YAML file."""
    with Path(path).open(encoding="utf-8") as fh:
        return parse_experiment(yaml.safe_load(fh))


def dump_yaml(data: Mapping[str, Any]) -> str:
    """Deterministic YAML text (keys in insertion order, inf as .inf)."""
    return yaml.safe_dump(dict(data), sort_keys=False, allow_unicode=True, width=100)
